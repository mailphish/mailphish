"""
Click tracking + redirect for campaign links.

Every recipient's email links to `{BASE_URL}/c/{token}`. Opening it records a
persistent `clicked` Event (with IP / user-agent / timestamp), flips the
recipient's `clicked` flag the first time, and then redirects to the
educational debrief page. Unknown tokens are redirected the same way and are
never confirmed, so the endpoint can't be used to probe which tokens are valid.
"""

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

    if recipient is not None:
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

    # Redirect every visitor (valid or not) to the educational page.
    return RedirectResponse(url=f"{BASE_URL}{DEMO_PATH}", status_code=302)
