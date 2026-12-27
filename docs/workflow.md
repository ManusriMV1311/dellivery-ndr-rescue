# NDR Recovery Workflow

## 1. Purpose

The recovery workflow converts a failed delivery event into a structured conversation and a validated proposed resolution.

## 2. General lifecycle

1. Retrieve an NDR from the TMS.
2. Inspect shipment and failure information.
3. Create or open a recovery conversation.
4. Receive customer-response text through the prototype interface.
5. Extract candidate information.
6. Validate required fields for the NDR reason.
7. Request missing information where necessary.
8. Propose an eligible resolution.
9. Obtain customer confirmation.
10. Execute the supported TMS operation when all execution gates pass.
11. Record the resulting workflow state.

## 3. Supported resolution categories

The backend contains workflow and service logic for supported actions including:

- Delivery reattempt.
- Address correction.
- COD-to-prepaid payment-mode change.
- Return to Origin handling.
- Customer opt-out.

Eligibility depends on the NDR reason, collected details and validation results.

## 4. Information collection

The main NDR workflow uses the deterministic detail collector to extract information from customer responses.

A separate Gemini integration is available through the evaluation endpoint for AI-assisted candidate extraction. Its output is not currently consumed by the main recovery workflow.

Deterministic validation and workflow rules remain responsible for deciding whether collected details are acceptable.

Examples of information that may be required include:
- Availability.
- Delivery date.
- Delivery slot.
- Address information.
- Pincode.
- Payment preference.

The exact required fields depend on the workflow and NDR reason.

## 5. Reattempt validation

The workflow validates delivery date and slot information.

The current implementation restricts reattempt dates to the configured permitted window, from the current date through three days ahead, and excludes Sundays.

Delivery slots are validated against supported values.

## 6. Customer confirmation

A proposed consequential action must not be treated as customer authorization merely because the AI extractor identified an intent.

The execution path requires the workflow to reach an eligible pending-action state and requires customer confirmation.

## 7. Execution safeguards

The TMS action executor checks the workflow state, confirmation state, opt-out state and action eligibility.

Supported write operations use idempotency keys.

A failed or uncertain external operation must not be represented as a successful delivery recovery.

## 8. Human oversight

Unresolved or uncertain cases require operational review rather than unrestricted autonomous execution.

## 9. Prototype boundary

The customer-facing messaging experience is simulated. This workflow documentation describes the implemented prototype path, not a deployed customer communication channel.
