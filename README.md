# Freefall AI Video Studio

A local-first, approval-gated production coordinator for devotional and other video projects.

## Architecture

- **Coordinator:** this project manages project metadata, workflow stages, and approval records.
- **Central agent:** ChatGPT Termux Bridge is an optional future adapter. This repository does not modify or replace it.
- **Research and script/audio:** NotebookLM or Gemini may assist, but integrations must be explicitly configured; no undocumented API assumptions.
- **Visual generation:** Google Flow is browser-driven and user-supervised in the first phase.
- **Editing:** Antigravity runs on the user's PC as a separately approved local worker.
- **Storage:** Google Drive integration is planned; local project metadata is used in this foundation.
- **Approvals:** paid generation, external sharing, script/audio/clip acceptance or replacement, final render, and publishing must be approval-gated.

## Safety boundaries

- The API binds to localhost by default.
- No arbitrary shell execution or unattended browser control.
- No secrets are committed. Use `.env` locally.
- Existing repositories and Render services are out of scope and remain unchanged.
- Do not send content to external providers or incur generation costs without explicit approval.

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

## Current foundation

- Health endpoint
- SQLite-backed project records
- Approval request and decision records
- Audit timestamps
- No external provider or device actions yet

## Planned phases

1. Project and approval workflow (current foundation)
2. Google Drive project storage adapter
3. Script and audio asset workflow
4. User-supervised Google Flow browser workflow
5. Antigravity PC worker contract and local handoff
6. Optional Termux Bridge adapter, without changing the existing bridge
7. End-to-end pilot using the complete Hindi devotional story
