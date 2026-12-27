# System Architecture

## 1. Overview

Dellivery NDR Rescue uses a frontend/backend architecture.

The React frontend provides the operations interface. The FastAPI backend exposes operations and evaluation APIs, coordinates recovery workflows and integrates with external services.

## 2. Components

### Frontend

Technologies:
- React
- TypeScript
- Vite
- Lucide React

Responsibilities:
- Display NDR records and operational information.
- Present recovery conversations.
- Display workflow states and collected information.
- Allow operators to inspect and switch between sessions.
- Present customer-response interactions in the prototype.

### Backend API

The FastAPI application is initialized in `backend/app/main.py`.

It includes:
- Operations API router.
- Evaluation API router.
- Health endpoint.
- Application lifecycle management.

The default health endpoint is `/health`.

FastAPI provides interactive API documentation through `/docs` when the application is running.

### Workflow agents and services

The backend contains workflow components responsible for:
- Identifying and collecting relevant delivery details.
- Validating customer-provided information.
- Managing conversation state.
- Determining eligible recovery actions.
- Coordinating supported TMS operations.

### Gemini integration

The Gemini extractor is integrated with the evaluation endpoint (`backend/app/api/eval.py`) to provide candidate structured information from customer messages.

It is not currently connected to the main NDR recovery workflow. The main workflow uses its existing deterministic detail collector and validation rules.

AI extraction does not independently authorize a consequential TMS operation. Extracted information must pass application validation and workflow confirmation requirements.

### TMS integration

The TMS client communicates with the configured external sandbox API.

It supports authenticated requests, controlled retries and idempotency-keyed write requests.

### Conversation repository

The current application initializes an in-memory conversation repository during FastAPI startup.

Conversation data is not durable and is lost after application restart.

## 3. High-level data flow

1. The operations interface requests NDR information.
2. The backend retrieves records from the configured TMS.
3. An operator selects an NDR and starts or opens a recovery conversation.
4. Customer-response input enters the evaluation workflow.
5. The main workflow uses deterministic detail extraction and validation. Gemini-assisted extraction is separately available through the evaluation endpoint.
6. Workflow rules validate required information.
7. The application proposes an eligible recovery action.
8. Customer confirmation is required before consequential execution.
9. The backend coordinates the relevant TMS operation.
10. The conversation and workflow state are updated in the current in-memory repository.

## 4. Application lifecycle

The FastAPI lifespan initializes the conversation repository and conversation API-key mapping.

On shutdown, the API-key mapping is cleared.

This implementation is suitable for prototype workflows but does not provide durable session persistence.

## 5. External dependencies

- Dellivery TMS sandbox.
- Gemini API when the separate evaluation extraction capability is enabled.

Both integrations depend on correctly configured credentials and external service availability.

## 6. Architecture limitations

- No durable conversation database is currently configured.
- No production customer messaging gateway is integrated.
- Multi-instance persistence and coordination are not established.
- Production identity and access management require further implementation.
- Live TMS mutation semantics require additional verification.
