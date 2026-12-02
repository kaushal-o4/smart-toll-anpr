"""Mock e-mail gateway.

A real deployment would call an SMS provider (e.g. MSG91/Twilio) and SMTP.
For the project demo we only *log* the message to the console and the audit
`logs` table, which proves the integration point without needing accounts.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.services.audit_service import log_action

logger = logging.getLogger("tollvision.messaging")


class EmailService:
    """Mock e-mail sender."""

    def send(self, db: Session, to: str | None, subject: str, body: str,
             attachment_name: str | None = None) -> bool:
        """'Send' an e-mail: log to console + audit table. Returns False if no address."""
        if not to:
            return False
        logger.info("[EMAIL -> %s] %s | %s%s", to, subject, body[:120],
                    f" (+{attachment_name})" if attachment_name else "")
        log_action(db, "EMAIL_SENT", "email", to, {"to": to, "subject": subject, "attachment": attachment_name})
        return True


email_service = EmailService()
