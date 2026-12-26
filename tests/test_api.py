"""Smoke-test instructions for the first local release.

Run the server with:
    uvicorn app.main:app --reload --host 127.0.0.1 --port 8780

Then verify:
    GET  /health
    POST /api/projects
    GET  /api/projects
    POST /api/projects/{id}/approvals
    POST /api/approvals/{id}/decision

Automated TestClient tests will be added with the next hardening pass.
"""
