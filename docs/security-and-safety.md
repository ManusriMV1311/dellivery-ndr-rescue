# Security and Safety

## 1. Credential management

The backend reads configuration from `backend/.env`.

The following credentials must remain private:
- TMS API key.
- Gemini API key.

Environment files must not be committed.

Use the supplied environment templates as configuration references, not as credential storage.

## 2. Customer information

Shipment and conversation information may contain personally identifiable information.

Do not:
- Print raw customer records in public logs.
- Publish customer telephone numbers or addresses.
- Include unredacted API responses in screenshots.
- Share credentials in reports or demonstrations.

Use synthetic or approved sandbox data for demonstrations.

## 3. AI extraction boundary

AI-generated fields are candidate information.

They must pass deterministic validation and workflow requirements.

AI extraction must not independently:
- Confirm customer identity.
- Authorize a consequential shipment operation.
- Override application safety gates.
- Treat ambiguous customer language as definitive approval.

## 4. External AI data processing

When the evaluation endpoint invokes Gemini extraction, the customer message and existing collected conversation details are included in a request sent to the Google Gemini API.

This is an external data-processing boundary. Do not submit real customer personal information unless the use is explicitly approved and complies with applicable privacy, contractual and provider requirements.

Use synthetic or approved sandbox data for evaluation. Review the provider's current data-handling and retention terms before using this integration with real customer information.

Gemini extraction is currently limited to the evaluation endpoint and is not connected to the main NDR recovery workflow.

## 5. Customer confirmation

Consequential recovery actions require explicit confirmation through the implemented workflow.

A proposed action and an executed action are separate states.

## 6. Opt-out

Customer opt-out handling is part of the workflow.

An opted-out conversation must not proceed through normal consequential recovery execution.

## 7. Idempotency

Supported TMS write requests use idempotency keys to reduce duplicate execution risk.

Idempotency behaviour against the live sandbox has not been independently verified.

## 8. External service failures

The TMS client uses controlled retries for eligible requests.

A timeout or failed external request must not be reported as a confirmed successful write-back.

## 9. Logging and evidence

Public evidence should use redacted or synthetic information.

Never include:
- Environment-file contents.
- Bearer tokens.
- API keys.
- Unredacted shipment records.
- Private customer conversations.

## 10. Production security work

Before production deployment, additional work is required:
- Durable secure storage.
- Authentication and role-based authorization.
- Secret management.
- Audit retention and access controls.
- Deployment hardening.
- Monitoring and incident response.
- Security testing of all exposed API operations.
