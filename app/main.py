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
