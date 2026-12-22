# Dellivery NDR Rescue — Product Discovery

## 1. Problem Statement

Dellivery handles shipments for approximately 2,000 D2C brands. Around 18% of Cash on Delivery (COD) orders fail on the first delivery attempt, resulting in Non-Delivery Reports (NDRs).

Common failure reasons include:
- Customer not reachable.
- Incorrect or incomplete delivery address.
- Customer not ready with COD payment.
- Customer refusal.
- Customer requesting a future delivery.

Currently, operations teams rely heavily on manual customer calls to understand these failures and coordinate another delivery attempt. This process consumes operational time, delays resolution and increases the likelihood of Return to Origin (RTO).

Each RTO costs brands approximately ₹150–₹200, creating avoidable financial losses.

**Problem to solve:** How can Dellivery contact customers promptly, understand their delivery issues in their preferred language, collect a valid resolution and reliably update the Transport Management System (TMS)?

## 2. Users and Stakeholders

**Primary users**
- **Customers:** Need a simple way to clarify delivery issues and communicate their preferred resolution.
- **Delivery operations team:** Needs visibility into failed deliveries, customer responses and pending resolutions.
- **Brand operations teams:** Need fewer failed deliveries, reduced RTO costs and better shipment recovery.

**System stakeholders**
- Dellivery TMS, which supplies NDR information and receives shipment updates.
- Operations personnel responsible for reviewing exceptions and taking over unresolved cases.

## 3. Existing Workflow

1. A delivery attempt fails.
2. The courier records an NDR with a failure reason.
3. Operations identifies the affected shipment.
4. An operations executive manually contacts the customer.
5. The customer explains the issue or requests another delivery attempt.
6. Operations coordinates the appropriate action.
7. The shipment status is updated in the TMS.
8. If resolution fails, the shipment may proceed towards RTO.

**Operational gaps:** Manual follow-ups, delayed responses, language barriers, inconsistent customer communication and the risk of incorrect or duplicate shipment updates.

## 4. Proposed Solution

Dellivery NDR Rescue is an AI-assisted, multilingual NDR resolution system.

The system will:

1. Retrieve NDR events from the TMS.
2. Identify the shipment, failure reason and customer communication language.
3. Initiate a customer conversation through a WhatsApp-style interface.
4. Understand the customer's response and identify the appropriate resolution.
5. Collect and validate required information.
6. Confirm the proposed action with the customer.
7. Execute the corresponding TMS operation using an idempotency key.
8. Record the conversation and shipment outcome for operations visibility.
9. Escalate unresolved or uncertain cases to a human operator.

The agent will support English, Hindi, Hinglish and Tamil.

## 5. MVP Scope

**Included**
- TMS authentication and NDR retrieval.
- Paginated NDR processing.
- Customer conversations and language-aware responses.
- Failure-reason-based resolution flows.
- Delivery reattempt scheduling.
- Address correction and pincode validation.
- COD-to-prepaid conversion.
- RTO and customer opt-out handling.
- Idempotent TMS write-backs.
- Conversation history and shipment event timeline.
- Operations dashboard with filtering and human takeover.
- PII protection and safe response handling.

**Not included in the initial MVP**
- Autonomous refunds, discounts or compensation.
- Unverified delivery guarantees.
- Unrestricted changes to shipment information.
- Fully autonomous handling of ambiguous or high-risk cases.
- Replacement of human operations personnel.

## 6. Success Metrics

| Metric | Measurement |
|---|---|
| Customer contact rate | Percentage of NDR cases where customer contact is established |
| Resolution rate | Percentage of contacted cases reaching a recorded outcome |
| Reattempt success rate | Percentage of reattempted shipments successfully delivered |
| RTO reduction | Reduction in RTO rate compared with the baseline |
| Time to resolution | Time between NDR creation and recorded resolution |
| Automation rate | Percentage of cases resolved without human intervention |
| Write-back reliability | Percentage of confirmed actions correctly reflected in the TMS |

The initial 18% first-attempt failure rate is the operational baseline provided in the challenge brief. Actual improvement targets will be established after evaluating the available pilot data.

## 7. Risks and Safeguards

| Risk | Safeguard |
|---|---|
| Incorrect customer intent | Confirm the proposed resolution before execution |
| Duplicate TMS updates | Use idempotency keys for write operations |
| TMS failures or rate limits | Retry eligible requests with controlled backoff |
| Incorrect address information | Validate required fields and pincode |
| Customer language misunderstanding | Support language-aware conversation and escalation |
| Exposure of personal information | Mask PII in logs and AI prompts |
| Abusive or irrelevant messages | Respond politely and maintain conversation boundaries |
| Customer opt-out | Recognise STOP and submit the opt-out request |
| Uncertain cases | Escalate to human operations |

## 8. MVP Acceptance Criteria

The MVP will be considered functionally ready when it can:

- Retrieve and process paginated NDR records.
- Start and maintain a conversation for a shipment.
- Identify customer intent and select an appropriate resolution.
- Obtain customer confirmation before executing consequential actions.
- Perform valid TMS write-backs without duplicate execution.
- Preserve a traceable conversation and shipment event history.
- Provide operations personnel with visibility and human takeover.
- Protect customer information and handle opt-outs safely.

**Product objective:** Reduce avoidable RTOs by turning failed delivery attempts into structured, customer-confirmed and operationally traceable resolution workflows.