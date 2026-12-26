"""Local-first API for Freefall AI Video Studio.

This initial version intentionally has no external integrations, shell access,
or unattended browser control.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

APP_NAME = "Freefall AI Video Studio"
DB_PATH = Path(os.getenv("FREEFALL_DATABASE", "./data/freefall_studio.sqlite3"))

app = FastAPI(
    title=APP_NAME,
    version="0.1.0",
    description="Local-first, approval-gated video production coordinator.",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def db_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with db_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'planning',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS approvals (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                action TEXT NOT NULL,
                details_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                decision_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                decided_at TEXT,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            CREATE TABLE IF NOT EXISTS stories (
                project_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'hi',
                full_text TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            CREATE TABLE IF NOT EXISTS story_versions (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                title TEXT NOT NULL,
                language TEXT NOT NULL,
                full_text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(project_id, version),
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            CREATE TABLE IF NOT EXISTS scenes (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                scene_number INTEGER NOT NULL,
                title TEXT NOT NULL,
                source_text TEXT NOT NULL,
                visual_prompt TEXT NOT NULL DEFAULT '',
                duration_seconds INTEGER NOT NULL DEFAULT 8,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(project_id, scene_number),
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            """
        )


@app.on_event("startup")
def startup() -> None:
    init_db()


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)


class ApprovalCreate(BaseModel):
    action: Literal[
        "paid_generation",
        "external_share",
        "accept_script",
        "replace_script",
        "accept_audio",
        "replace_audio",
        "accept_clip",
        "replace_clip",
        "final_render",
        "publish",
    ]
    details: dict[str, Any] = Field(default_factory=dict)


class ApprovalDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=2000)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "freefall-ai-video-studio",
        "version": "0.1.0",
    }


@app.post("/api/projects", status_code=201)
def create_project(payload: ProjectCreate) -> dict[str, Any]:
    project_id = str(uuid.uuid4())
    now = utc_now()
    with db_connection() as conn:
        conn.execute(
            """INSERT INTO projects
               (id, title, description, status, created_at, updated_at)
               VALUES (?, ?, ?, 'planning', ?, ?)""",
            (project_id, payload.title.strip(), payload.description, now, now),
        )
    return {
        "id": project_id,
        "title": payload.title.strip(),
        "description": payload.description,
        "status": "planning",
        "created_at": now,
        "updated_at": now,
    }


@app.get("/api/projects")
def list_projects() -> list[dict[str, Any]]:
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return dict(row)


@app.post("/api/projects/{project_id}/approvals", status_code=201)
def request_approval(project_id: str, payload: ApprovalCreate) -> dict[str, Any]:
    approval_id = str(uuid.uuid4())
    now = utc_now()
    with db_connection() as conn:
        project = conn.execute(
            "SELECT id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        conn.execute(
            """INSERT INTO approvals
               (id, project_id, action, details_json, status, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (
                approval_id,
                project_id,
                payload.action,
                json.dumps(payload.details, ensure_ascii=False),
                now,
            ),
        )
    return {
        "id": approval_id,
        "project_id": project_id,
        "action": payload.action,
        "details": payload.details,
        "status": "pending",
        "created_at": now,
    }


@app.get("/api/projects/{project_id}/approvals")
def list_approvals(project_id: str) -> list[dict[str, Any]]:
    with db_connection() as conn:
        project = conn.execute(
            "SELECT id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        rows = conn.execute(
            "SELECT * FROM approvals WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["details"] = json.loads(item.pop("details_json"))
        result.append(item)
    return result


@app.post("/api/approvals/{approval_id}/decision")
def decide_approval(approval_id: str, payload: ApprovalDecision) -> dict[str, Any]:
    now = utc_now()
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM approvals WHERE id = ?", (approval_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Approval not found")
        if row["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail=f"Approval already decided: {row['status']}",
            )
        conn.execute(
            """UPDATE approvals
               SET status = ?, decision_note = ?, decided_at = ?
               WHERE id = ? AND status = 'pending'""",
            (payload.decision, payload.note, now, approval_id),
        )
    return {
        "id": approval_id,
        "status": payload.decision,
        "decision_note": payload.note,
        "decided_at": now,
    }



class StorySave(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: str = Field(default="hi", min_length=2, max_length=20)
    full_text: str = Field(min_length=1, max_length=200000)


class SceneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    visual_prompt: str | None = Field(default=None, max_length=10000)
    duration_seconds: int | None = Field(default=None, ge=1, le=600)


def require_project(conn: sqlite3.Connection, project_id: str) -> None:
    row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found")


@app.put("/api/projects/{project_id}/story")
def save_story(project_id: str, payload: StorySave) -> dict[str, Any]:
    """Save a complete story and retain every prior saved version."""
    now = utc_now()
    with db_connection() as conn:
        require_project(conn, project_id)
        current = conn.execute(
            "SELECT version FROM stories WHERE project_id = ?", (project_id,)
        ).fetchone()
        version = (current["version"] + 1) if current else 1
        conn.execute(
            """INSERT INTO stories (project_id, title, language, full_text, version, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(project_id) DO UPDATE SET
                 title=excluded.title, language=excluded.language,
                 full_text=excluded.full_text, version=excluded.version,
                 updated_at=excluded.updated_at""",
            (project_id, payload.title.strip(), payload.language, payload.full_text, version, now),
        )
        conn.execute(
            """INSERT INTO story_versions
               (id, project_id, version, title, language, full_text, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), project_id, version, payload.title.strip(),
             payload.language, payload.full_text, now),
        )
    return {
        "project_id": project_id,
        "title": payload.title.strip(),
        "language": payload.language,
        "version": version,
        "character_count": len(payload.full_text),
        "updated_at": now,
        "message": "Full story saved; previous versions are retained.",
    }


@app.get("/api/projects/{project_id}/story")
def get_story(project_id: str) -> dict[str, Any]:
    with db_connection() as conn:
        require_project(conn, project_id)
        row = conn.execute(
            "SELECT * FROM stories WHERE project_id = ?", (project_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Story not saved yet")
    return dict(row)


@app.get("/api/projects/{project_id}/story/versions")
def list_story_versions(project_id: str) -> list[dict[str, Any]]:
    with db_connection() as conn:
        require_project(conn, project_id)
        rows = conn.execute(
            """SELECT id, project_id, version, title, language,
                      length(full_text) AS character_count, created_at
               FROM story_versions WHERE project_id = ? ORDER BY version DESC""",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/projects/{project_id}/scenes/plan", status_code=201)
def plan_scenes(project_id: str) -> dict[str, Any]:
    """Create one scene per non-empty story paragraph without rewriting narration."""
    import re

    with db_connection() as conn:
        require_project(conn, project_id)
        story = conn.execute(
            "SELECT full_text FROM stories WHERE project_id = ?", (project_id,)
        ).fetchone()
        if story is None:
            raise HTTPException(status_code=409, detail="Save the complete story before planning scenes")
        existing = conn.execute(
            "SELECT COUNT(*) AS total FROM scenes WHERE project_id = ?", (project_id,)
        ).fetchone()["total"]
        if existing:
            raise HTTPException(
                status_code=409,
                detail="Scenes already exist. Existing scenes were not overwritten.",
            )
        paragraphs = [
            part.strip()
            for part in re.split(r"\\n[ \\t]*\\n", story["full_text"])
            if part.strip()
        ]
        now = utc_now()
        created = []
        for index, paragraph in enumerate(paragraphs, start=1):
            scene_id = str(uuid.uuid4())
            title = f"Scene {index}"
            conn.execute(
                """INSERT INTO scenes
                   (id, project_id, scene_number, title, source_text,
                    visual_prompt, duration_seconds, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, '', 8, ?, ?)""",
                (scene_id, project_id, index, title, paragraph, now, now),
            )
            created.append({
                "id": scene_id,
                "scene_number": index,
                "title": title,
                "source_text": paragraph,
                "visual_prompt": "",
                "duration_seconds": 8,
            })
    return {
        "project_id": project_id,
        "scene_count": len(created),
        "method": "paragraph_based",
        "source_text_preserved": True,
        "scenes": created,
        "message": "Scenes created from story paragraphs. Add visual prompts and adjust durations before generation.",
    }


@app.get("/api/projects/{project_id}/scenes")
def list_scenes(project_id: str) -> list[dict[str, Any]]:
    with db_connection() as conn:
        require_project(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_number",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


@app.patch("/api/scenes/{scene_id}")
def update_scene(scene_id: str, payload: SceneUpdate) -> dict[str, Any]:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Provide at least one scene field to update")
    allowed = {"title", "visual_prompt", "duration_seconds"}
    if not set(changes).issubset(allowed):
        raise HTTPException(status_code=400, detail="Unsupported scene field")
    changes["updated_at"] = utc_now()
    assignments = ", ".join(f"{key} = ?" for key in changes)
    with db_connection() as conn:
        row = conn.execute("SELECT id FROM scenes WHERE id = ?", (scene_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Scene not found")
        conn.execute(
            f"UPDATE scenes SET {assignments} WHERE id = ?",
            (*changes.values(), scene_id),
        )
        updated = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()
    return dict(updated)
