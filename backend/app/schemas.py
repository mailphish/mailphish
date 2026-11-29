from typing import Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime

class ScenarioMetadata(BaseModel):
    id: str
    file_path: str
    file_name: str
    is_reference: bool
    subject: str
    sender: str
    brand_impersonated: str
    category: str
    triggers: List[str] = []
    visual_details: List[str] = []
    red_flags: List[str] = []
    has_text_version: bool = False


class ScenarioDetail(ScenarioMetadata):
    html_content: str
    txt_content: Optional[str] = None


class RenderRequest(BaseModel):
    file_path: str = Field(..., example="templates/emails/05-google-drive-shared-file.html")
    recipient_name: str = "Jan Novák"
    recipient_email: EmailStr = "jan.novak@firma.example"
    sender_display_name: str = "Pavel Dvořák"
    tracking_url: str = "https://example.com/t/sample-token"
    custom_vars: Dict[str, str] = Field(default_factory=dict)


class RenderResponse(BaseModel):
    subject: str
    sender: str
    html_rendered: str
    txt_rendered: Optional[str] = None


class TrackClickRequest(BaseModel):
    tracking_token: str
    file_path: str


class DebriefResponse(BaseModel):
    scenario_id: str
    brand_impersonated: str
    subject: str
    sender: str
    is_reference: bool
    triggers: List[str]
    red_flags: List[str]
    visual_details: List[str]


class AggregateMetrics(BaseModel):
    total_clicks: int
    click_through_rate: float
    clicks_by_brand: Dict[str, int]
    clicks_by_trigger: Dict[str, int]


# --------------------------------------------------------------------------- #
# Campaign API schemas (see routers/campaigns.py). The SQLModel tables in
# models.py are the storage layer; these are the request/response shapes.
# --------------------------------------------------------------------------- #
class RecipientCreate(BaseModel):
    name: str = "Jan Novák"
    email: EmailStr = "jan.novak@firma.example"


class CampaignCreate(BaseModel):
    name: str = Field(..., example="Q4 Security Check")
    file_path: str = Field(..., example="templates/emails/05-google-drive-shared-file.html")
    recipients: List[RecipientCreate]


class Recipient(BaseModel):
    id: int
    name: str
    email: EmailStr
    tracking_token: str
    sent: bool = False
    sent_at: Optional[datetime] = None
    clicked: bool = False
    clicked_at: Optional[datetime] = None


class Campaign(BaseModel):
    id: int
    name: str
    file_path: str
    created_at: datetime
    recipients: List[Recipient] = []


class CampaignSummary(BaseModel):
    id: int
    name: str
    file_path: str
    created_at: datetime
    total_recipients: int
    emails_sent: int
    total_clicks: int
    click_through_rate: float


class CampaignSendFailure(BaseModel):
    email: EmailStr
    error: str


class CampaignSendResult(BaseModel):
    campaign_id: int
    status: str
    total_recipients: int
    sent: int
    failed: int
    failures: List[CampaignSendFailure] = []