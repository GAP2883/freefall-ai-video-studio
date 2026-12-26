# Freefall AI Video Studio

A local-first, approval-gated production coordinator for devotional and other video projects.

## Architecture

- **Coordinator:** manages projects, complete story text, version history, scene plans, and approval records.
- **Central agent:** ChatGPT Termux Bridge is an optional future adapter. This repository does not modify or replace it.
- **Research and script/audio:** NotebookLM or Gemini may assist, but integrations must be explicitly configured; no undocumented API assumptions.
- **Visual generation:** Google Flow is browser-driven and user-supervised in the first phase.
- **Editing:** Antigravity runs on the user's PC as a separately approved local worker.
- **Storage:** project metadata and story versions are stored locally in SQLite; Google Drive integration is planned.
- **Approvals:** paid generation, external sharing, script/audio/clip acceptance or replacement, final render, and publishing must be approval-gated.

## Safety boundaries

- The API binds to localhost by default.
- No arbitrary shell execution or unattended browser control.
- No secrets are committed. Use `.env` locally.
- Existing repositories and Render services are out of scope and remain unchanged.
- Do not send content to external providers or incur generation costs without explicit approval.
- Scene planning is deterministic paragraph splitting; it does not rewrite or omit source narration.
- Replanning is blocked when scenes already exist, preventing accidental overwrites.

## Quick start (Windows PowerShell)

Requires Python 3.11 or newer.

```powershell
git clone https://github.com/GAP2883/freefall-ai-video-studio.git
cd freefall-ai-video-studio
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8780
```

Open http://127.0.0.1:8780/docs for the local API.

## Story Manager and Scene Planner

1. Create a project with `POST /api/projects`.
2. Save the entire story with `PUT /api/projects/{project_id}/story`.
3. Retrieve it with `GET /api/projects/{project_id}/story`.
4. Inspect saved drafts with `GET /api/projects/{project_id}/story/versions`.
5. Create the initial scene plan with `POST /api/projects/{project_id}/scenes/plan`.
6. List scenes with `GET /api/projects/{project_id}/scenes`.
7. Edit a scene's title, visual prompt, or duration with `PATCH /api/scenes/{scene_id}`.

Story text is stored as supplied. The first planner creates one scene per non-empty paragraph and copies each paragraph unchanged into that scene's narration source. It does not invent the story or generate video prompts automatically. Existing scenes are never silently replaced.

## API areas

- `/health` — service health
- `/api/projects` — project records
- `/api/projects/{project_id}/story` — complete story and version history
- `/api/projects/{project_id}/scenes` — scene plan
- `/api/projects/{project_id}/approvals` — approval requests
- `/api/approvals/{approval_id}/decision` — approval decisions

## Tests

Run `pytest` from the repository root.

## Planned phases

1. Project and approval workflow
2. Story Manager and deterministic Scene Planner
3. Google Drive project storage adapter
4. User-supervised Google Flow browser workflow
5. Antigravity PC worker contract and local handoff
6. Optional Termux Bridge adapter, without changing the existing bridge
7. End-to-end pilot using the user's complete Hindi devotional story
