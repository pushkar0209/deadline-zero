import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.bids import BidDecision, BidStatus, BidTaskStatus


class BidTaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    assignee_user_id: uuid.UUID | None = None
    credential_id: uuid.UUID | None = None
    due_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class BidTaskUpdate(BaseModel):
    status: BidTaskStatus | None = None
    assignee_user_id: uuid.UUID | None = None
    credential_id: uuid.UUID | None = None
    due_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class BidTaskResponse(BaseModel):
    id: uuid.UUID
    bid_project_id: uuid.UUID
    title: str
    status: str
    assignee_user_id: uuid.UUID | None
    credential_id: uuid.UUID | None
    due_date: datetime | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class BidProjectCreate(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    opportunity_id: uuid.UUID | None = None
    tender_document_id: uuid.UUID | None = None
    decision: BidDecision = BidDecision.PENDING
    status: BidStatus = BidStatus.NEW
    submission_deadline: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class BidProjectUpdate(BaseModel):
    decision: BidDecision | None = None
    status: BidStatus | None = None
    submission_deadline: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class BidProjectResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    opportunity_id: uuid.UUID | None
    tender_document_id: uuid.UUID | None
    owner_user_id: uuid.UUID | None
    title: str
    decision: str
    status: str
    submission_deadline: datetime | None
    notes: str | None
    tasks: list[BidTaskResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID | None
    notification_type: str
    title: str
    message: str
    entity_type: str | None
    entity_id: str | None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardMetricsResponse(BaseModel):
    total_opportunities: int
    new_opportunities: int
    relevant_opportunities: int
    opportunities_requiring_review: int
    upcoming_deadlines: int
    active_bids: int
    pending_documentation: int
    expiring_credentials: int
    unread_notifications: int
    company_dna_completeness: int
    recent_opportunities: list[dict]
    recent_tenders: list[dict]
    active_bid_pipeline: list[dict]
