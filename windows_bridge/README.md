# Freefall Windows Bridge (local read-only)

This optional helper runs on the same Windows PC as Freefall AI Video Studio.
It exposes a small authenticated API for reading project metadata, the saved
story, and scene plans. It deliberately has **no shell/PowerShell execution
endpoint** and no write endpoints.

## Install (PowerShell)

From the repository root:

```powershell
py -3 -m venv .venv-bridge
.\.venv-bridge\Scripts\Activate.ps1
python -m pip install -r windows_bridge\requirements.txt
$env:FREEFALL_BRIDGE_TOKEN = [Convert]::ToBase64String((1..48 | ForEach-Object { Get-Random -Maximum 256 }))
python windows_bridge\agent.py
```

Keep this PowerShell window open. The bridge binds only to 127.0.0.1:8781.
Do not configure port forwarding or expose it publicly.

## Verify (second PowerShell window)

```powershell
Invoke-RestMethod http://127.0.0.1:8781/health
```

Authenticated project listing:

```powershell
$headers = @{ "X-Bridge-Token" = $env:FREEFALL_BRIDGE_TOKEN }
Invoke-RestMethod http://127.0.0.1:8781/v1/projects -Headers $headers
```

The token must be set in the client PowerShell window too. For a separate
window, set it there using the same value; do not commit it or paste it into
chat.

## Current limits

This is a local adapter, not yet a remote ChatGPT connection. ChatGPT cannot
reach a loopback address on your PC. Remote access requires a separately
configured authenticated connector or a carefully secured outbound relay.
Do not use a public tunnel or unrestricted command runner. This initial
version supports read-only inspection only.
