from enum import Enum


class NDRReasonCode(str, Enum):
    CUSTOMER_NOT_REACHABLE = "CUSTOMER_NOT_REACHABLE"
    ADDRESS_ISSUE = "ADDRESS_ISSUE"
    FUTURE_DELIVERY_REQUESTED = "FUTURE_DELIVERY_REQUESTED"
    CUSTOMER_REFUSED = "CUSTOMER_REFUSED"
    COD_NOT_READY = "COD_NOT_READY"


class ConversationState(str, Enum):
    CREATED = "CREATED"
    AWAITING_CUSTOMER = "AWAITING_CUSTOMER"
    COLLECTING_DETAILS = "COLLECTING_DETAILS"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    ACTION_PENDING = "ACTION_PENDING"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"
    OPTED_OUT = "OPTED_OUT"
    CLOSED = "CLOSED"


class CustomerLanguage(str, Enum):
    ENGLISH = "en"
    HINDI = "hi"
    HINGLISH = "hinglish"
    TAMIL = "ta"
    UNKNOWN = "unknown"


class MessageRole(str, Enum):
    CUSTOMER = "customer"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ResolutionAction(str, Enum):
    NONE = "none"
    REATTEMPT = "reattempt"
    UPDATE_ADDRESS = "update_address"
    CHANGE_PAYMENT_MODE = "change_payment_mode"
    MARK_RTO = "mark_rto"
    OPT_OUT = "opt_out"
