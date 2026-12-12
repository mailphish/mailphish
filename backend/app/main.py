from pathlib import Path
from typing import Dict, List
from fastapi import Depends, FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from .parser import PROJECT_ROOT, TEMPLATES_DIR, TemplateParser
from .database import init_db
from .config import BASE_URL, DEMO_PATH
from .rendering import render_scenario
from .routers import campaigns, tracking
from .schemas import (
    AggregateMetrics,
    DebriefResponse,
    RenderRequest,
    RenderResponse,
    ScenarioDetail,
    ScenarioMetadata,
    TrackClickRequest,
)
from .mailer import send_email
from .auth import initialize_admin, require_admin, router as auth_router

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "src"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables on startup (idempotent).
    init_db()
    initialize_admin()
    yield


app = FastAPI(
    title="Phishing Awareness Training Backend",
    version="1.0.0",
    lifespan=lifespan,
)

# In-memory storage for click events (legacy demo analytics; the persistent,
# per-campaign click tracking lives in routers/tracking.py and routers/campaigns.py).
db_click_events: List[Dict[str, str]] = []


@app.get("/api/v1/scenarios", response_model=List[ScenarioMetadata], dependencies=[Depends(require_admin)])
def list_scenarios():
    """Scans templates/emails/ and returns metadata for all .html scenarios."""
    if not TEMPLATES_DIR.exists():
        return []

    scenarios = []
    for file_path in sorted(TEMPLATES_DIR.glob("*.html")):
        try:
            detail = TemplateParser.load_scenario(file_path)
            meta = ScenarioMetadata(**detail.model_dump())
            scenarios.append(meta)
        except Exception:
            continue
    return scenarios


@app.get("/api/v1/scenarios/inspect", response_model=ScenarioDetail, dependencies=[Depends(require_admin)])
def inspect_scenario(file_path: str = Query(..., example="templates/emails/05-google-drive-shared-file.html")):
    """Parses and returns full scenario details by template path."""
    return TemplateParser.load_scenario(file_path)


@app.post("/api/v1/scenarios/render", response_model=RenderResponse, dependencies=[Depends(require_admin)])
def render_template(payload: RenderRequest):
    """Substitutes merge fields ({{recipient_name}}, {{tracking_url}}, etc.) into template."""
    return render_scenario(payload)


@app.post("/api/v1/track-click", dependencies=[Depends(require_admin)])
def track_click(payload: TrackClickRequest):
    """Registers recipient link click event (legacy in-memory demo counter)."""
    db_click_events.append({
        "token": payload.tracking_token,
        "file_path": payload.file_path
    })
    return {"status": "success", "token": payload.tracking_token}


@app.get("/api/v1/debrief", response_model=DebriefResponse)
def get_debrief(file_path: str = Query(..., example="templates/emails/05-google-drive-shared-file.html")):
    """Fetches psychological triggers, red flags, and brand checks for post-click debrief view."""
    scenario = TemplateParser.load_scenario(file_path)
    return DebriefResponse(
        scenario_id=scenario.id,
        brand_impersonated=scenario.brand_impersonated,
        subject=scenario.subject,
        sender=scenario.sender,
        is_reference=scenario.is_reference,
        triggers=scenario.triggers,
        red_flags=scenario.red_flags,
        visual_details=scenario.visual_details
    )


@app.get("/api/v1/analytics", response_model=AggregateMetrics, dependencies=[Depends(require_admin)])
def get_analytics():
    """Calculates click metrics broken down by brand and psychological trigger
    (legacy in-memory demo; per-campaign analytics live under /api/v1/campaigns)."""
    clicks_by_brand: Dict[str, int] = {}
    clicks_by_trigger: Dict[str, int] = {}

    for event in db_click_events:
        try:
            scenario = TemplateParser.load_scenario(event["file_path"])
            brand = scenario.brand_impersonated
            clicks_by_brand[brand] = clicks_by_brand.get(brand, 0) + 1

            for trigger in scenario.triggers:
                clicks_by_trigger[trigger] = clicks_by_trigger.get(trigger, 0) + 1
        except Exception:
            continue

    total_clicks = len(db_click_events)
    # The Click-Through Rate formula:
    # CTR = (Total Clicks / Total Delivered) * 100
    ctr = float(total_clicks)  # Base indicator

    return AggregateMetrics(
        total_clicks=total_clicks,
        click_through_rate=ctr,
        clicks_by_brand=clicks_by_brand,
        clicks_by_trigger=clicks_by_trigger
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/demo-exercise")
def demo_exercise_link() -> dict[str, str]:
    return {"url": f"{BASE_URL}{DEMO_PATH}"}


@app.get(DEMO_PATH, include_in_schema=False)
def demo_exercise() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "exercise.html")


@app.post("/api/v1/send", dependencies=[Depends(require_admin)])
def send_scenario(payload: RenderRequest):
    """Renders the chosen scenario and sends it to recipient_email via SMTP (Mailpit)."""
    rendered = render_scenario(payload)
    send_email(
        to_email=payload.recipient_email,
        subject=rendered.subject,
        html_body=rendered.html_rendered,
        sender=rendered.sender,
        text_body=rendered.txt_rendered,
    )
    return {"status": "sent", "to": payload.recipient_email, "subject": rendered.subject}


# Register API routers above the frontend mount so the API handles them first.
app.include_router(auth_router)
app.include_router(campaigns.router, dependencies=[Depends(require_admin)])
app.include_router(tracking.router)

# The frontend mount is last: it serves everything not claimed by an API route.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
