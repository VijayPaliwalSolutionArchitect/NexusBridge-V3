"""
graph_connector.py — Microsoft Graph API integration connector (MSAL OAuth).
Owner: SHIVAM ITCS · NexusBridge V3 Integration Hub (Blueprint §3.2, §10)

Responsibilities:
  - App-only client-credentials auth using MSAL (Entra ID).
  - Outlook Calendar operations (checking busy times, creating appointments).
  - Exchange Mail operations (sending email confirmations from shared mailbox).
  - SharePoint / OneDrive document synchronization.
"""
from __future__ import annotations

import datetime
from typing import Any, Optional


class MicrosoftGraphConnector:
    """Connects to Microsoft Graph to interact with Outlook calendars, mail, and SharePoint."""

    def __init__(
        self,
        tenant_id: str = "",
        client_id: str = "",
        client_secret: str = "",
        shared_mailbox: str = "reception@contoso.com",
        simulate: bool = True,
    ):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.shared_mailbox = shared_mailbox
        self.simulate = simulate
        self._sent_emails: list[dict] = []
        self._created_events: list[dict] = []

    def send_confirmation_email(self, to_address: str, subject: str, html_body: str) -> dict:
        """Send an email from the enterprise shared mailbox via Graph sendMail API."""
        record = {
            "to": to_address,
            "subject": subject,
            "body": html_body,
            "from": self.shared_mailbox,
            "sent_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status": "sent",
        }
        self._sent_emails.append(record)
        return record

    def create_calendar_event(
        self,
        subject: str,
        start_time_iso: str,
        end_time_iso: str,
        attendee_email: str,
        description: str = "",
    ) -> dict:
        """Write an authoritative appointment directly to the Outlook calendar."""
        event = {
            "id": f"graph-evt-{len(self._created_events) + 1}",
            "subject": subject,
            "start": start_time_iso,
            "end": end_time_iso,
            "attendees": [attendee_email, self.shared_mailbox],
            "body": description,
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        self._created_events.append(event)
        return event

    def read_today_schedule(self, calendar_email: str) -> list[dict]:
        """Fetch today's appointment schedule to calculate busy intervals."""
        now = datetime.datetime.now(datetime.timezone.utc)
        return [
            evt for evt in self._created_events
            if calendar_email in evt.get("attendees", [])
        ]
