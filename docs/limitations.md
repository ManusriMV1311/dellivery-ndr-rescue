# Current Limitations and Verification Status

## 1. Purpose

This document distinguishes implemented prototype functionality from capabilities that are simulated, unverified or still required for production.

## 2. Implemented and tested

The current project includes:
- FastAPI backend and React frontend.
- NDR retrieval and shipment lookup integration.
- Pincode validation integration.
- Recovery workflow and field validation.
- Gemini candidate extraction is implemented and tested through the evaluation endpoint but is not integrated into the main NDR recovery workflow.
- Customer confirmation gates.
- Idempotency-key support in the TMS write path.
- Conversation session management in memory.
- Operations dashboard and Recovery Center.
- Automated backend tests.
- Frontend TypeScript and production build checks.

## 3. Live read-only integration verified

The following TMS read operations have been verified:
- NDR retrieval.
- Shipment lookup.
- Pincode validation and serviceability.

## 4. Implemented but not live-verified

The backend contains TMS mutation paths for supported recovery actions.

Live mutation success, resulting shipment state and sandbox idempotency behaviour have not been independently verified.

These operations must not be described as fully proven live integrations.

## 5. Simulated functionality

The customer messaging interface is a prototype simulation.

A deployed WhatsApp Business API or other production customer messaging integration is not established by the current implementation.

## 6. Persistence limitation

Conversation storage is in memory.

Conversations and their associated in-memory state are lost when the backend restarts.

A durable database-backed repository is required for production.

## 7. Analytics limitation

The current API does not provide verified historical recovery metrics.

Do not claim verified:
- Recovery rate.
- Successful delivery rate.
- Revenue saved.
- RTO reduction.
- Historical customer contact rate.

Current dashboard counts must not be represented as historical business outcomes.

## 8. Production readiness gaps

Further work is required in:
- Persistent conversation storage.
- Production customer messaging integration.
- Authentication and role-based access.
- Production secret management.
- Live TMS mutation verification.
- Operational monitoring and audit retention.
- Deployment and infrastructure hardening.
- End-to-end production acceptance testing.

## 9. Appropriate project description

Dellivery NDR Rescue is a tested functional prototype demonstrating multilingual NDR recovery workflows, operations visibility, AI-assisted information extraction and TMS sandbox read integration.

It is not yet a production-deployed autonomous NDR resolution platform.
