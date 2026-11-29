"""
Campaign management API.

This is the piece the proposal's month-1 prototype is built around: an admin
creates an exercise against one scenario and a list of recipients, sends the
simulation emails, and watches basic statistics (delivered / clicked / CTR).

Unlike the in-memory demo endpoints in main.py, everything here is persisted:
campaigns, recipients (with a unique tracking token each) and an append-only
Event log. Per-campaign analytics are derived from that log, so they survive a
restart and a recipient who clicks twice is counted correctly.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..config import BASE_URL
from ..database import get_session
from ..mailer import send_email
from ..models import (
    Campaign,
    CampaignStatus,
    Event,
    EventType,
    Recipient,
    utcnow,
)
from ..parser import TemplateParser
from ..rendering import render_scenario
from ..schemas import (
    Campaign as CampaignRead,
    CampaignCreate,
    CampaignSendResult,
    CampaignSummary,
    Recipient as RecipientRead,
    RenderRequest,
)

router = APIRouter(prefix="/api/v1/campaigns", tags=["campaigns"])

# Fallback sender label when a campaign does not set one.
DEFAULT_SENDER_DISPLAY_NAME = "MailPhish Training"


# --------------------------------------------------------------------------- #
# Serialisation helpers (SQLModel row -> API schema)
# --------------------------------------------------------------------------- #
def _recipient_read(recipient: Recipient) -> RecipientRead:
    return RecipientRead(
        id=recipient.id,
        name=recipient.name,
        email=recipient.email,
        tracking_token=recipient.tracking_token,
        sent=recipient.sent,
        sent_at=recipient.sent_at,
        clicked=recipient.clicked,
        clicked_at=recipient.clicked_at,
    )


def _campaign_read(campaign: Campaign) -> CampaignRead:
    return CampaignRead(
        id=campaign.id,
        name=campaign.name,
        file_path=campaign.scenario_path,
        created_at=campaign.created_at,
        recipients=[_recipient_read(r) for r in campaign.recipients],
    )


def _campaign_summary(campaign: Campaign) -> CampaignSummary:
    """Derives delivered/clicked/CTR from the denormalised recipient flags.

    CTR follows the standard phishing-simulation definition: the share of
    *delivered* messages whose link was followed, so it is 0 until something is
    sent and never exceeds 100%.
    """
    total = len(campaign.recipients)
    emails_sent = sum(1 for r in campaign.recipients if r.sent)
    total_clicks = sum(1 for r in campaign.recipients if r.clicked)
    ctr = (total_clicks / emails_sent * 100) if emails_sent else 0.0
    return CampaignSummary(
        id=campaign.id,
        name=campaign.name,
        file_path=campaign.scenario_path,
        created_at=campaign.created_at,
        total_recipients=total,
        emails_sent=emails_sent,
        total_clicks=total_clicks,
        click_through_rate=round(ctr, 2),
    )


def _get_campaign_or_404(campaign_id: int, session: Session) -> Campaign:
    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign {campaign_id} not found.",
        )
    return campaign


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #
@router.post("", response_model=CampaignRead, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    session: Session = Depends(get_session),
) -> CampaignRead:
    """Creates a draft campaign and one tracked recipient per address.

    The scenario path is validated the same way the render/inspect endpoints
    validate it, so a campaign can never reference a template outside the
    project or a non-.html file. No email is sent here.
    """
    if not payload.recipients:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A campaign needs at least one recipient.",
        )

    # Raises 404/400/403 if the template is missing, non-HTML or out of bounds.
    TemplateParser.safe_resolve_path(payload.file_path)

    campaign = Campaign(
        name=payload.name,
        scenario_path=payload.file_path,
        status=CampaignStatus.draft,
    )
    campaign.recipients = [
        Recipient(name=r.name, email=r.email) for r in payload.recipients
    ]

    session.add(campaign)
    session.commit()
    session.refresh(campaign)
    return _campaign_read(campaign)


@router.get("", response_model=List[CampaignSummary])
def list_campaigns(session: Session = Depends(get_session)) -> List[CampaignSummary]:
    """Lists every campaign with its aggregate counts, newest first."""
    campaigns = session.exec(
        select(Campaign).order_by(Campaign.created_at.desc())
    ).all()
    return [_campaign_summary(c) for c in campaigns]


@router.get("/{campaign_id}", response_model=CampaignRead)
def get_campaign(
    campaign_id: int,
    session: Session = Depends(get_session),
) -> CampaignRead:
    """Returns one campaign with its recipients and their lifecycle state."""
    return _campaign_read(_get_campaign_or_404(campaign_id, session))


@router.get("/{campaign_id}/summary", response_model=CampaignSummary)
def get_campaign_summary(
    campaign_id: int,
    session: Session = Depends(get_session),
) -> CampaignSummary:
    """Returns just the delivered/clicked/CTR numbers for one campaign."""
    return _campaign_summary(_get_campaign_or_404(campaign_id, session))


@router.post("/{campaign_id}/send", response_model=CampaignSendResult)
def send_campaign(
    campaign_id: int,
    session: Session = Depends(get_session),
) -> CampaignSendResult:
    """Renders and sends the scenario to every not-yet-sent recipient.

    Each recipient gets a personalised message whose `{{tracking_url}}` points
    at `{BASE_URL}/c/{token}`. Delivery is per-recipient: one address that the
    SMTP server rejects is reported in `failures` and does not stop the rest.
    A `sent` Event is logged for every delivered message.
    """
    campaign = _get_campaign_or_404(campaign_id, session)

    # Re-validate the template at send time (it may have been removed/renamed).
    TemplateParser.safe_resolve_path(campaign.scenario_path)

    campaign.status = CampaignStatus.sending
    session.add(campaign)
    session.commit()

    sent_count = 0
    failures: List[dict] = []

    for recipient in campaign.recipients:
        if recipient.sent:
            continue

        tracking_url = f"{BASE_URL}/c/{recipient.tracking_token}"
        request = RenderRequest(
            file_path=campaign.scenario_path,
            recipient_name=recipient.name,
            recipient_email=recipient.email,
            sender_display_name=campaign.sender_display_name
            or DEFAULT_SENDER_DISPLAY_NAME,
            tracking_url=tracking_url,
        )
        rendered = render_scenario(request)

        try:
            send_email(
                to_email=recipient.email,
                subject=rendered.subject,
                html_body=rendered.html_rendered,
                sender=rendered.sender,
                text_body=rendered.txt_rendered,
            )
        except Exception as error:  # SMTP down, address rejected, etc.
            failures.append({"email": recipient.email, "error": str(error)})
            continue

        now = utcnow()
        recipient.sent = True
        recipient.sent_at = now
        session.add(recipient)
        session.add(
            Event(
                recipient_id=recipient.id,
                campaign_id=campaign.id,
                type=EventType.sent,
                occurred_at=now,
            )
        )
        sent_count += 1

    # "sent" only when nothing is left undelivered; otherwise leave it partial.
    all_delivered = all(r.sent for r in campaign.recipients)
    campaign.status = CampaignStatus.sent if all_delivered else CampaignStatus.sending
    session.add(campaign)
    session.commit()

    return CampaignSendResult(
        campaign_id=campaign.id,
        status=campaign.status.value,
        total_recipients=len(campaign.recipients),
        sent=sent_count,
        failed=len(failures),
        failures=failures,
    )


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_campaign(
    campaign_id: int,
    session: Session = Depends(get_session),
) -> None:
    """Deletes a campaign and its recipients/events (cascade on the relations)."""
    campaign = _get_campaign_or_404(campaign_id, session)
    session.delete(campaign)
    session.commit()
