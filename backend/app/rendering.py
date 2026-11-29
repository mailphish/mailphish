"""
Scenario rendering helper shared by the ad-hoc /render and /send endpoints and
by the campaign send loop.

It was the module-level `_render_scenario` in main.py. Extracting it lets the
campaigns router render per-recipient messages without importing main (which
would be a circular import, since main registers the routers).
"""

from .parser import TemplateParser
from .schemas import RenderRequest, RenderResponse

# Demo merge values for fields a scenario may reference but a campaign does not
# collect per recipient. Override any of them through RenderRequest.custom_vars.
DEMO_MERGE_DEFAULTS = {
    "login_time": "Dnes, 14:32",
    "login_location": "Praha, Česká republika",
    "tracking_number": "Z78945612",
    "pickup_point": "Z-BOX Hlavní 12, Praha",
    "file_name": "Mzdy_Q4_navrh.xlsx",
}


def render_scenario(payload: RenderRequest) -> RenderResponse:
    """Loads a scenario and substitutes merge fields into all of its parts."""
    scenario = TemplateParser.load_scenario(payload.file_path)

    replacements = {
        "recipient_name": payload.recipient_name,
        "recipient_email": payload.recipient_email,
        "sender_display_name": payload.sender_display_name,
        "tracking_url": payload.tracking_url,
        **DEMO_MERGE_DEFAULTS,
        **payload.custom_vars,
    }

    txt_rendered = (
        TemplateParser.render(scenario.txt_content, replacements)
        if scenario.txt_content
        else None
    )

    return RenderResponse(
        subject=TemplateParser.render(scenario.subject, replacements),
        sender=TemplateParser.render(scenario.sender, replacements),
        html_rendered=TemplateParser.render(scenario.html_content, replacements),
        txt_rendered=txt_rendered,
    )
