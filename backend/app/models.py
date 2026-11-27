"""
Database models for MailPhish.

Stack: SQLModel (SQLAlchemy core + Pydantic v2), so each `table=True` class is
both the ORM table definition and a Pydantic model. Works on SQLite for the
prototype and Postgres for an internal deployment with no code changes.

Design notes
------------
* Email *scenarios/templates* stay on disk (templates/emails/*.html) and are
  referenced by their relative path, exactly as the current parser expects.
  They are versioned in git and parsed on demand, so they are deliberately NOT
  a table. Only data that must survive a restart lives here.
* Per-recipient booleans + timestamps (sent/opened/clicked/...) are a
  denormalised fast path for status views.
* The `Event` table is the append-only source of truth: one row per
  interaction. All aggregate analytics are derived from it, so a recipient who
  clicks twice is counted correctly and you keep IP / user-agent / timestamps.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp (SQLite stores naive by default)."""
    return datetime.now(timezone.utc)


def new_token() -> str:
    """Unique, URL-safe tracking token embedded in each recipient's link."""
    return secrets.token_urlsafe(16)


def new_session_token() -> str:
    """Opaque session token stored in the admin's cookie (longer than a tracking token)."""
    return secrets.token_urlsafe(32)


# --------------------------------------------------------------------------- #
# Enums
# --------------------------------------------------------------------------- #
class CampaignStatus(str, Enum):
    draft = "draft"          # created, no mail sent yet
    sending = "sending"      # send loop in progress
    sent = "sent"            # all recipients sent
    completed = "completed"  # exercise closed by the admin


class EventType(str, Enum):
    sent = "sent"            # simulation email handed to SMTP
    opened = "opened"        # email opened (tracking pixel) - optional
    clicked = "clicked"      # tracking link followed
    completed = "completed"  # finished the educational debrief page
    reported = "reported"    # recipient reported the mail as suspicious (best outcome)


# --------------------------------------------------------------------------- #
# Authentication
# --------------------------------------------------------------------------- #
class User(SQLModel, table=True):
    """An admin account that can log in to the MailPhish panel."""

    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    # NEVER store the plaintext password. Hash with bcrypt/argon2 (passlib) on
    # signup and verify on login; this column holds only the resulting hash.
    hashed_password: str
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utcnow)
    last_login_at: Optional[datetime] = None

    sessions: list["Session"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class Session(SQLModel, table=True):
    """A logged-in session. The token lives in an HttpOnly cookie; deleting the
    row logs the user out, which a stateless JWT cannot do."""

    __tablename__ = "sessions"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    token: str = Field(default_factory=new_session_token, unique=True, index=True)
    created_at: datetime = Field(default_factory=utcnow)
    expires_at: datetime  # set by the auth layer, e.g. utcnow() + timedelta(days=7)
    # Optional context for an "active sessions" view / audit.
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    user: Optional[User] = Relationship(back_populates="sessions")


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #
class Campaign(SQLModel, table=True):
    """A single training exercise against one scenario and a list of recipients."""

    __tablename__ = "campaigns"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    # Relative template path, e.g. "templates/emails/01-microsoft-account-alert.html".
    scenario_path: str
    sender_display_name: Optional[str] = None
    status: CampaignStatus = Field(default=CampaignStatus.draft)
    created_at: datetime = Field(default_factory=utcnow)

    recipients: list["Recipient"] = Relationship(
        back_populates="campaign",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    events: list["Event"] = Relationship(
        back_populates="campaign",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class Recipient(SQLModel, table=True):
    """One target within a campaign, with a unique token and lifecycle state."""

    __tablename__ = "recipients"

    id: Optional[int] = Field(default=None, primary_key=True)
    campaign_id: int = Field(foreign_key="campaigns.id", index=True)
    name: str
    email: str = Field(index=True)
    # Unique per recipient; the tracking URL is f"{BASE_URL}/c/{tracking_token}".
    tracking_token: str = Field(default_factory=new_token, unique=True, index=True)

    # Denormalised lifecycle flags (source of truth is the Event log below).
    sent: bool = Field(default=False)
    sent_at: Optional[datetime] = None
    opened: bool = Field(default=False)
    opened_at: Optional[datetime] = None
    clicked: bool = Field(default=False)
    clicked_at: Optional[datetime] = None
    completed: bool = Field(default=False)
    completed_at: Optional[datetime] = None
    reported: bool = Field(default=False)
    reported_at: Optional[datetime] = None

    campaign: Optional[Campaign] = Relationship(back_populates="recipients")
    events: list["Event"] = Relationship(
        back_populates="recipient",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class Event(SQLModel, table=True):
    """Append-only interaction log; every metric is aggregated from these rows."""

    __tablename__ = "events"

    id: Optional[int] = Field(default=None, primary_key=True)
    recipient_id: int = Field(foreign_key="recipients.id", index=True)
    campaign_id: int = Field(foreign_key="campaigns.id", index=True)
    type: EventType = Field(index=True)
    occurred_at: datetime = Field(default_factory=utcnow, index=True)

    # Request context captured when a link is followed (nullable for "sent").
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    recipient: Optional[Recipient] = Relationship(back_populates="events")
    campaign: Optional[Campaign] = Relationship(back_populates="events")