import os
import smtplib
from email.message import EmailMessage

# Connects to the Mailpit container defined in compose.yaml.
# Inside the Compose network the service is reachable by its name, "mailpit".
SMTP_HOST = os.environ.get("SMTP_HOST", "mailpit")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "1025"))
MAIL_FROM = os.environ.get("MAIL_FROM", "training@mailphish.example")


def send_email(
    to_email: str,
    subject: str,
    html_body: str,
    sender: str | None = None,
    text_body: str | None = None,
) -> None:
    """Sends one message through the SMTP server (Mailpit container by default)."""
    message = EmailMessage()
    message["From"] = sender or MAIL_FROM
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(text_body or "Security awareness training message.")
    message.add_alternative(html_body, subtype="html")

    # Mailpit speaks plain SMTP with no auth/TLS, so a bare connection is enough.
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
        smtp.send_message(message)