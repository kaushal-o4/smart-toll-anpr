"""Mock SMS gateway.

A real deployment would call an SMS provider (e.g. MSG91/Twilio) and SMTP.
For the project demo we only *log* the message to the console and the audit
`logs` table, which proves the integration point without needing accounts.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.services.audit_service import log_action

logger = logging.getLogger("tollvision.messaging")


class SMSService:
    """Mock SMS sender."""

    def send(self, db: Session, phone: str | None, text: str) -> bool:
        """'Send' an SMS: log to console + audit table. Returns False if no phone number."""
        if not phone:
            return False
        logger.info("[SMS -> %s] %s", phone, text)
        log_action(db, "SMS_SENT", "sms", phone, {"to": phone, "text": text})
        return True


sms_service = SMSService()
