# Dellivery NDR Rescue

AI-assisted, multilingual Non-Delivery Report (NDR) resolution platform.

## Overview

Dellivery NDR Rescue helps delivery operations teams handle failed delivery attempts through structured customer conversations, validated recovery workflows and TMS integration.

The prototype combines a React operations dashboard, a FastAPI backend, deterministic NDR recovery workflows and a Transport Management System (TMS) sandbox integration. A separate Gemini-assisted extraction capability is available through the evaluation endpoint.

## Core capabilities

- Retrieve and inspect paginated NDR records from the TMS.
- View shipment information and delivery failure details.
- Manage separate recovery conversations.
- Support English, Hindi, Hinglish and Tamil conversation flows.
- Collect and validate information according to NDR reason.
- Propose delivery reattempt, address correction, payment-mode change or other supported actions.
- Require customer confirmation before consequential TMS actions.
- Use idempotency keys for supported TMS write requests.
- Handle opt-outs and workflow exceptions.
- Provide an operations dashboard and recovery interface.

## Architecture

- Frontend: React, TypeScript, Vite and Lucide React.
- Backend: Python, FastAPI and Pydantic Settings.
- Main workflow extraction: deterministic detail collector.
- Evaluation capability: Gemini-assisted candidate extraction through the evaluation endpoint.
- External integration: Dellivery TMS sandbox API.
- Conversation storage: In-memory repository.

See [Architecture](docs/architecture.md) and [Workflow](docs/workflow.md).

## Prerequisites

- Python 3.11 or compatible supported Python version.
- Node.js and npm.
- Access to the Dellivery TMS sandbox.
- Optional Gemini API credentials for the evaluation endpoint's AI-assisted extraction capability.

Use the Python version supported by the project's installed dependencies and verify your environment before deployment.

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/ManusriMV1311/dellivery-ndr-rescue.git
cd dellivery-ndr-rescue
```

### 2. Configure the backend

Create the backend environment file from the template:

```powershell
Copy-Item backend/.env.example backend/.env
```

Configure the TMS credentials in `backend/.env`. Gemini credentials are optional and are needed only when using the Gemini-assisted evaluation capability.

Never commit actual credentials.

### 3. Install backend dependencies

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

### 4. Start the backend

From the repository root:

```powershell
uvicorn app.main:app --app-dir backend --reload
```

The application provides a health endpoint at:

`http://127.0.0.1:8000/health`

FastAPI documentation is available at:

`http://127.0.0.1:8000/docs`

### 5. Start the frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite.

### 6. Build the frontend

From the frontend directory:

```powershell
npm run build
```

## Testing

From the repository root:

```powershell
pytest backend/tests -q
```

Run Ruff:

```powershell
ruff check backend
```

Build the frontend:

```powershell
Set-Location frontend
npm run build
Set-Location ..
```

## TMS integration

The backend uses the sandbox configured through `TMS_BASE_URL` and `TMS_API_KEY`.

Read operations have been tested against the sandbox. Live mutation behaviour has not been independently verified as part of the final project checks.

See [API Integration](docs/api-integration.md).

## Security and safety

- Keep credentials in ignored environment files.
- Do not expose customer information in logs or public evidence.
- Require customer confirmation before consequential recovery actions.
- Respect customer opt-outs.
- Treat AI extraction as candidate information, not authorization.
- Escalate uncertain cases instead of assuming customer intent.

See [Security and Safety](docs/security-and-safety.md).

## Current limitations

This is a functional prototype, not a production deployment.

- Customer messaging is represented by a simulated interface.
- Conversations are held in memory and are lost when the backend restarts.
- Live TMS write operations have not been verified.
- Historical analytics and verified recovery performance metrics are not available from the current implementation.
- Production authentication, durable storage and operational deployment need further work.

See [Limitations](docs/limitations.md).

## Project documentation

- [Product Discovery](docs/discovery.md)
- [Architecture](docs/architecture.md)
- [Recovery Workflow](docs/workflow.md)
- [TMS API Integration](docs/api-integration.md)
- [Security and Safety](docs/security-and-safety.md)
- [Limitations](docs/limitations.md)

## Project status

The repository contains a tested prototype with automated backend tests, lint checks, frontend production builds and read-only sandbox integration verification.

The project should not be represented as production-ready until the remaining integration, persistence, deployment and security requirements are completed.
