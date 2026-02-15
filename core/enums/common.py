from enum import StrEnum


class UserRole(StrEnum):
    CLIENT = "client"
    WORKER = "worker"
    ADMIN = "admin"


class OrderCategory(StrEnum):
    LOADERS = "loaders"
    HANDYMAN = "handyman"


class OrderStatus(StrEnum):
    DRAFT = "draft"
    PENDING_CONFIRM = "pending_confirm"
    PUBLISHED = "published"
    COLLECTING = "collecting"
    ASSIGNING = "assigning"
    ASSIGNED = "assigned"
    EN_ROUTE = "en_route"
    ON_SITE = "on_site"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    PAID_OUT = "paid_out"
    CANCELLED = "cancelled"
    FAILED = "failed"
    DISPUTE = "dispute"


class WorkerProfileStatus(StrEnum):
    NEW = "new"
    ON_REVIEW = "on_review"
    VERIFIED = "verified"
    BLOCKED = "blocked"


class OrderResponseType(StrEnum):
    SOLO = "solo"
    DUO = "duo"
    QUESTION = "question"


class AssignmentRole(StrEnum):
    MAIN = "main"
    RESERVE = "reserve"
    COORDINATOR = "coordinator"


class AssignmentStatus(StrEnum):
    ASSIGNED = "assigned"
    DECLINED = "declined"
    EN_ROUTE = "en_route"
    ON_SITE = "on_site"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class StrikeType(StrEnum):
    NO_SHOW = "no_show"


class PayoutStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
