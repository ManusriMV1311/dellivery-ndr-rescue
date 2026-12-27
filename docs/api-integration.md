# TMS API Integration

## 1. Overview

The backend integrates with the Dellivery TMS sandbox using an authenticated HTTP client.

Configured values:
- Base URL: `TMS_BASE_URL`
- Authentication key: `TMS_API_KEY`

The API key must remain private.

## 2. Authentication

Requests use bearer-token authentication:

`Authorization: Bearer <key>`

Do not place real credentials in source code, documentation, screenshots or Git commits.

## 3. Verified read operations

The following read operations have been tested against the sandbox:

- NDR retrieval using pagination.
- Shipment lookup using an AWB.
- Pincode validation and serviceability lookup.

The tests confirmed successful authenticated responses for the tested requests.

Customer identifiers and raw shipment records should not be included in public evidence.

## 4. Sandbox API operations

The sandbox contract includes these operations:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/v1/ndr` | Retrieve NDR records |
| GET | `/v1/shipments/{awb}` | Retrieve shipment information |
| GET | `/v1/pincodes/{pincode}` | Validate pincode |
| POST | `/v1/shipments/{awb}/reattempt` | Request delivery reattempt |
| POST | `/v1/shipments/{awb}/address` | Submit address correction |
| POST | `/v1/shipments/{awb}/payment-mode` | Change payment mode |
| POST | `/v1/shipments/{awb}/rto` | Submit RTO action |
| POST | `/v1/shipments/{awb}/opt-out` | Submit customer opt-out |
| POST | `/v1/webhooks` | Register webhook |
| POST | `/v1/sandbox/ndr` | Create sandbox NDR |

The presence of an operation in the sandbox contract does not mean every operation has been live-tested by this project.

## 5. Pagination

NDR retrieval supports status, page and per-page parameters.

The response provides pagination information, including the next page when available.

The application should not assume that the first page contains all NDR records.

## 6. Retry and idempotency

The TMS client implements controlled retries for eligible requests.

Retryable response statuses include:
- 429
- 500
- 502
- 503
- 504

Write retries are restricted to requests with an idempotency key.

The action executor generates a stable idempotency key for a conversation/action combination.

## 7. Rate limits

The sandbox contract specifies a limit of 30 requests per minute per API key.

A 429 response may include a `Retry-After` header.

## 8. Reattempt constraints

The sandbox contract specifies a permitted date window from today through three days ahead, with Sundays excluded.

The application performs its own validation before attempting the operation.

## 9. Verification status

Verified:
- Authenticated NDR read.
- Pagination metadata retrieval.
- Shipment read.
- Pincode validation and serviceability read.

Not independently verified:
- Live mutation success and resulting shipment state.
- Live idempotency deduplication behaviour.
- Business-level error semantics returned inside successful HTTP responses.
- Production webhook delivery.

No claim of complete live TMS write-back verification should be made.

## 10. Safe testing

Use approved sandbox test records only.

Do not issue mutations against arbitrary real shipments. Do not include API keys or customer records in test output.
