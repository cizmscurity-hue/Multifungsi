import re
from datetime import datetime, timezone
from typing import Optional, Any

import requests

try:
    from panel.base import BasePanelScraper
except Exception:
    class BasePanelScraper:
        def __init__(self, cfg: dict, bot_app):
            self.cfg = cfg
            self.bot_app = bot_app
            self.base = (cfg.get("base") or cfg.get("url") or "").rstrip("/")
            self.user = cfg.get("user") or ""
            self.password = cfg.get("password") or ""
            self.api_key = cfg.get("api_key") or cfg.get("apiKey") or ""
            self.panel = cfg.get("panel", "LAMIX")
            self.account = cfg.get("account", "")
            self.tag = f"{self.panel}:{self.account}"
            self.ns = requests.Session()
            self.tz = timezone.utc


class LamixApiKeyPanel(BasePanelScraper):
    """
    Lamix response structure:
    {
      "records": [
        {
          "time": "2026-10-22T05:15:13.635Z",
          "cli": "WhatsApp",
          "number": "38343503161",
          "content": "...",
          "status": "pending"
        }
      ],
      "count": 5
    }
    """

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type = "agent"
        self._token = ""
        self._message_base_url = ""

    def _base_url(self) -> str:
        base = (self.base or "").rstrip("/")
        if not base:
            return ""
        if "://" not in base:
            return "https://" + base
        return base

    def _headers(self, extra: Optional[dict] = None) -> dict:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
        }
        if extra:
            headers.update(extra)
        return headers

    async def _do_login(self):
        base = self._base_url()
        if not base:
            return
        if not self.api_key:
            return

        self._token = self.api_key
        self._message_base_url = f"{base}/api/v1/messages"
        return

    def _normalize_row(self, row: dict) -> Optional[dict]:
        if not isinstance(row, dict):
            return None

        number = str(
            row.get("number")
            or row.get("msisdn")
            or row.get("phone")
            or row.get("to")
            or row.get("recipient")
            or ""
        ).strip()

        content = str(
            row.get("content")
            or row.get("message")
            or row.get("body")
            or row.get("text")
            or ""
        ).strip()

        sender = str(
            row.get("cli")
            or row.get("senderCli")
            or row.get("sender")
            or row.get("from")
            or ""
        ).strip()

        time_value = row.get("time") or row.get("date") or row.get("receivedAt") or ""

        if not number or not content:
            return None

        otp_match = re.search(r"\b\d{3,6}\b", content)
        otp = otp_match.group(0) if otp_match else ""

        return {
            "phone": number,
            "message": content,
            "sender": sender,
            "time": time_value,
            "otp": otp,
        }

    def _fetch_sms(self):
        if not self.api_key:
            return []

        base = self._base_url()
        if not base:
            return []

        url = f"{base}/api/v1/messages?token={self.api_key}&limit=500"

        try:
            r = self.ns.get(
                url,
                headers=self._headers(),
                timeout=25,
                allow_redirects=True,
            )
            if not r.ok:
                return []

            data = r.json()
            if isinstance(data, dict):
                return data.get("records") or []
            if isinstance(data, list):
                return data
            return []
        except Exception:
            return []

    def _parse_row(self, row: Any) -> Optional[dict]:
        return self._normalize_row(row)