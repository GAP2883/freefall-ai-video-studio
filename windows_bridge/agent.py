"""Local, read-only Windows bridge for Freefall AI Video Studio.

This service intentionally exposes only fixed, read-only project inspection
operations. It does not execute PowerShell, shell commands, or arbitrary code.
Bind to loopback only; do not expose this port to the internet.
"""
from __future__ import annotations

import os
import secrets
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

STUDIO_URL = os.getenv("FREEFALL_STUDIO_URL", "http://127.0.0.1:8780").rstrip("/")
BRIDGE_TOKEN = os.getenv("FREEFALL_BRIDGE_TOKEN", "")
HOST = "127.0.0.1"
PORT = int(os.getenv("FREEFALL_BRIDGE_PORT", "8781"))

app = FastAPI(title="Freefall Windows Bridge", version="0.1.0")


def authorize(token: str | None) -> None:
    if not BRIDGE_TOKEN:
        raise HTTPException(status_code=503, detail="Bridge token is not configured.")
    if not token or not secrets.compare_digest(token, BRIDGE_TOKEN):
        raise HTTPException(status_code=401, detail="Invalid bridge token.")


async def studio_get(path: str) -> Any:
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(f"{STUDIO_URL}{path}")
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail="Studio API returned an error.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Cannot reach the local Freefall Studio API.") from exc


@app.get("/health")
async def health():
    return {"status": "ok", "service": "freefall-windows-bridge", "version": "0.1.0"}


@app.get("/v1/projects")
async def list_projects(x_bridge_token: str | None = Header(default=None)):
    authorize(x_bridge_token)
    return await studio_get("/api/projects")


@app.get("/v1/projects/{project_id}")
async def get_project(project_id: str, x_bridge_token: str | None = Header(default=None)):
    authorize(x_bridge_token)
    if len(project_id) > 80 or any(ch not in "0123456789abcdef-" for ch in project_id.lower()):
        raise HTTPException(status_code=400, detail="Invalid project ID.")
    return await studio_get(f"/api/projects/{project_id}")


@app.get("/v1/projects/{project_id}/story")
async def get_story(project_id: str, x_bridge_token: str | None = Header(default=None)):
    authorize(x_bridge_token)
    if len(project_id) > 80 or any(ch not in "0123456789abcdef-" for ch in project_id.lower()):
        raise HTTPException(status_code=400, detail="Invalid project ID.")
    return await studio_get(f"/api/projects/{project_id}/story")


@app.get("/v1/projects/{project_id}/scenes")
async def get_scenes(project_id: str, x_bridge_token: str | None = Header(default=None)):
    authorize(x_bridge_token)
    if len(project_id) > 80 or any(ch not in "0123456789abcdef-" for ch in project_id.lower()):
        raise HTTPException(status_code=400, detail="Invalid project ID.")
    return await studio_get(f"/api/projects/{project_id}/scenes")


@app.exception_handler(HTTPException)
async def http_error_handler(request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
