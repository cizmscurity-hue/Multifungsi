import asyncio
import os
import re
import time
from typing import Optional

from helpers import log_info, log_ok, log_warn, log_err, extract_otp
from panel.base import BasePanelScraper
from panel.utils import TIMEOUT_LOGIN, TIMEOUT_DATA


# Updated API endpoint (thirdwave.im v1, api_key as query param)
DEFAULT_API_URL = "https://thirdwave.im/api/v1/traffic"


class TdhwPanel(BasePanelScraper):

    # Safe interval to respect the rate limit
    INTERVAL = 6

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._api_key = cfg.get("api_key") or os.environ.get("THDW_API_KEY", "")
        self._api_url = cfg.get("api_url") or DEFAULT_API_URL
        self._backoff_until = 0  # Timestamp to track rate-limit delay

    async def _do_login(self):
        log_info(self.tag, "Verifying ThirdWave API access (thirdwave.im)...")
        if not self._api_key:
            raise RuntimeError(
                "THDW_API_KEY is not set; provide an API key via environment "
                "or cfg['api_key']"
            )

        def _check_api():
            response = self.ns.get(
                self._api_url,
                params={"api_key": self._api_key.strip(), "limit": 1},
                timeout=TIMEOUT_LOGIN,
                headers=self._headers(),
            )

            # Handle authentication and account suspension errors
            if response.status_code in (401, 403):
                err_msg = "Access denied"
                try:
                    err_json = response.json()
                    err_msg = err_json.get("message") or err_json.get("error") or err_msg
                except Exception:
                    pass
                raise RuntimeError(f"API Error ({response.status_code}): {err_msg}")

            response.raise_for_status()

        await asyncio.to_thread(_check_api)
        log_ok(self.tag, "API access successful (API Key Verified)")

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json",
        }

    def _fetch_sms(self):
        # Pause requests if currently rate limited
        if time.time() < self._backoff_until:
            return []

        try:
            r = self.ns.get(
                self._api_url,
                params={"api_key": self._api_key.strip(), "limit": 50},
                timeout=TIMEOUT_DATA,
                headers=self._headers(),
            )

            if r.status_code in (401, 403):
                log_warn(self.tag, f"API Invalid Key/Suspended ({r.status_code})")
                return None

            # Handle HTTP 429 Rate Limit
            if r.status_code == 429:
                log_warn(self.tag, "API Rate Limited. Pausing for 15 seconds...")
                self._backoff_until = time.time() + 15
                return []

            r.raise_for_status()
            data = r.json()
            return data.get("items") or []

        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            # Map fields from the new API schema (number / sms / sender_id)
            phone = str(
                row.get("number")
                or row.get("destinationNumber")
                or row.get("destination_number")
                or row.get("phone")
                or ""
            ).strip()

            msg = str(
                row.get("sms")
                or row.get("message")
                or row.get("messageBody")
                or row.get("text")
                or ""
            ).strip()

            sender = str(
                row.get("sender_id")
                or row.get("sender")
                or row.get("sourceAddress")
                or ""
            ).strip()

            msg = re.sub(r"<[^>]+>", "", msg).strip()
            if not phone or not msg:
                return None

            otp = extract_otp(msg)
            return {"phone": phone, "message": msg, "otp": otp, "sender": sender}
        except Exception:
            return None