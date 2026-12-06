# OpenRouter-Powered Render SRE Agent

## 1. Project Overview



This project runs as two Render Web Services:

```text
Render Project
|
+-- demo-app  -> public FastAPI demo application
|
+-- sre-agent -> FastAPI dashboard/API + Google ADK + MCP + OpenRouter
```

The Demo App creates real HTTP 503 incidents. The SRE Agent retrieves real telemetry, uses a free OpenRouter model for reasoning, proposes rollback, waits for human approval, executes a typed MCP remediation, and validates fresh telemetry.

## 2. Architecture

```text
React Dashboard
      |
      v
SRE Agent API
      |
      +-- Google ADK
      +-- OpenRouter free model
      +-- MCP v2
             |
             +-- Demo App health
             +-- Demo App logs
             +-- Demo App metrics
             +-- Deployment tools
             +-- Typed rollback tool
      |
      v
Demo App FastAPI
```

## 3. Prerequisites

- Python 3.11+
- Node.js 20+
- Git and GitHub
- Render account
- OpenRouter account and API key

Free-model IDs can change. Confirm availability in OpenRouter before deployment.

## 4. Environment Variables

Create `.env` from `.env.example`:

```env
LLM_PROVIDER=openrouter
LLM_MODEL=nvidia/nemotron-3-ultra:free
OPENROUTER_API_KEY=
DEMO_APP_URL=
APP_URL=http://127.0.0.1:8080
MCP_URL=http://127.0.0.1:8081/mcp
MCP_PORT=8081
MODE=local
```

Never commit a real key.

## 5. Local Development

Windows:

```powershell
git clone <your-repository-url>
cd <repository-directory>
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS/Linux:

```bash
git clone <your-repository-url>
cd <repository-directory>
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Set `OPENROUTER_API_KEY` in `.env` for real LLM analysis.

## 6. Running the Demo App

```powershell
python scripts/start_app.py
```

Verify:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
Invoke-RestMethod http://127.0.0.1:8080/metrics
```

## 7. Running the SRE Agent

Combined service-compatible startup:

```powershell
python scripts/start_sre_agent.py
```

It starts the FastAPI dashboard/API on `PORT` and MCP v2 internally on `MCP_PORT`.

Frontend:

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

Open:

```text
http://127.0.0.1:5173
```

## 8. Configuring OpenRouter

Dashboard **LLM CONFIGURATION**:

```text
Provider: OpenRouter
Model: nvidia/nemotron-3-ultra:free
API Token: <your-secret>
```

Runtime API endpoints:

```text
GET  /api/llm/config
PUT  /api/llm/config
```

The backend never returns the complete token. It returns a masked value or `Configured ✓`.

## 9. Configuring the LLM from the Dashboard

Enter any supported OpenRouter model ID and optionally replace the token. Saving model/provider settings changes runtime configuration without source-code edits.

For persistent Render configuration, set environment variables as well.

## 10. Deploying Demo App to Render

Push the repository to GitHub, then create a Render Web Service:

```text
Service Type: Web Service
Name: demo-app
Runtime: Python
Build Command: pip install -r requirements.txt
Start Command: python scripts/start_app.py
Health Check Path: /health
Instance: Free
```

After deployment, copy:

```text
DEMO_APP_URL=https://<demo-app-name>.onrender.com
```

Verify:

```text
https://<demo-app-name>.onrender.com/health
https://<demo-app-name>.onrender.com/metrics
```

## 11. Deploying SRE Agent to Render

Create a second Render Web Service:

```text
Service Type: Web Service
Name: sre-agent
Runtime: Python
Build Command: pip install -r requirements.txt
Start Command: python scripts/start_sre_agent.py
Health Check Path: /api/llm/config
Instance: Free
```

Environment variables:

```text
MODE=render
LLM_PROVIDER=openrouter
LLM_MODEL=nvidia/nemotron-3-ultra:free
OPENROUTER_API_KEY=<secret>
DEMO_APP_URL=https://<demo-app-name>.onrender.com
MCP_URL=http://127.0.0.1:8081/mcp
MCP_PORT=8081
```

Do not commit a real key.

## 12. Render Environment Variables

Use Render's environment-variable/secret controls:

- `OPENROUTER_API_KEY`: secret
- `DEMO_APP_URL`: public Demo App URL
- `LLM_PROVIDER`: `openrouter`
- `LLM_MODEL`: free model ID
- `MODE`: `render`

Redeploy `sre-agent` after changing `DEMO_APP_URL` or `LLM_MODEL`.

## 13. Testing Incident Scenarios

Trigger v2:

```powershell
Invoke-RestMethod -Method Post https://<demo-app-name>.onrender.com/demo/deploy/v2
```

Generate public traffic if configured:

```powershell
python scripts/generate_traffic.py --count 30
```

The script defaults to local `127.0.0.1:8080`; set `DEMO_APP_URL` or modify its target for public testing.

Reset:

```powershell
Invoke-RestMethod -Method Post https://<demo-app-name>.onrender.com/demo/reset
```

## 14. Running an SRE Investigation

1. Open the `sre-agent` dashboard.
2. Trigger v2.
3. Generate failing traffic.
4. Click **Investigate Incident**.
5. Review MCP activity and real evidence.
6. Review the probable root cause and remediation recommendation.
7. Approve or reject rollback.

## 15. Human Approval / Remediation

Rollback is not automatic. The MCP tool requires explicit `approved=true`.

```text
v2 incident
  -> investigation
  -> RCA
  -> approval required
  -> rollback v1
  -> fresh telemetry
  -> validation
```

## 16. Recovery Validation

The system validates deployment v1, passing health, low error rate, stopped database errors, and fresh HTTP status telemetry.

If telemetry is unavailable:

```text
Fix validation could not be completed because telemetry was unavailable.
```

## 17. Troubleshooting

### Missing API key

Set `OPENROUTER_API_KEY` locally or in Render. Missing configuration produces an unavailable LLM status, not false recovery.

### Model unavailable

Set `LLM_MODEL` to an available OpenRouter model ID.

### Demo App unreachable

Check `DEMO_APP_URL`, ensure it uses `https://`, and redeploy `sre-agent`.

### MCP unavailable

Confirm `MCP_PORT=8081` and `MCP_URL=http://127.0.0.1:8081/mcp`.

### Dashboard cannot reach backend

Set:

```text
VITE_API_URL=https://<sre-agent-name>.onrender.com
```

## 18. Security Notes

- Secrets must remain server-side
- Never commit `.env`
- Never return complete API tokens
- No browser storage for secrets
- No shell-command MCP tool
- Remediation requires explicit approval

## 19. Free-Tier / Cost Considerations

- OpenRouter free-model usage is subject to OpenRouter limits
- Render free services may spin down when inactive
- Polling and repeated traffic can increase usage
- Avoid continuous workers and continuous polling
- Add paid infrastructure only when free-tier limits block required testing

## 20. Future GCP Migration

The POC can later replace Demo App MCP sources with:

- Cloud Logging MCP
- Cloud Monitoring MCP
- Cloud Run MCP
- Google Developer Knowledge MCP

Cloud remediation must remain typed and approval-gated.

## Testing

```powershell
python -m pytest -q
cd frontend
npm test
npm run build
```
