"""
Click tracking + redirect for campaign links.

Every recipient's email links to `{BASE_URL}/c/{token}`. Opening it records a
persistent `clicked` Event (with IP / user-agent / timestamp), flips the
recipient's `clicked` flag the first time, and then redirects to the
scenario-specific educational debrief page. Unknown or unsent tokens open
the generic educational page without recording a click.
"""

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlmodel import Session, select

from ..config import BASE_URL, DEMO_PATH
from ..database import get_session
from ..models import Event, EventType, Recipient, utcnow

router = APIRouter(tags=["tracking"])


@router.get("/c/{token}", include_in_schema=False)
def track_click_and_redirect(
    token: str,
    request: Request,
    session: Session = Depends(get_session),
) -> RedirectResponse:
    """Logs a click for the recipient owning `token`, then redirects to debrief."""
    recipient = session.exec(
        select(Recipient).where(Recipient.tracking_token == token)
    ).first()

    debrief_url = f"{BASE_URL}{DEMO_PATH}"
    if recipient is not None and recipient.sent:
        debrief_url += "?" + urlencode({"file_path": recipient.campaign.scenario_path})
        now = utcnow()
        if not recipient.clicked:
            recipient.clicked = True
            recipient.clicked_at = now
            session.add(recipient)

        session.add(
            Event(
                recipient_id=recipient.id,
                campaign_id=recipient.campaign_id,
                type=EventType.clicked,
                occurred_at=now,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
        )
        session.commit()

    return RedirectResponse(url=debrief_url, status_code=302)
