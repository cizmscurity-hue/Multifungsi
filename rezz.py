import asyncio
import os
from datetime import datetime, timedelta
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, extract_otp
from panel.base import BasePanelScraper
from panel.utils import TIMEOUT_DATA, TIMEOUT_LOGIN

_RANGE_INIT = (-7, 1)
_RANGE_POLL = (-2, 1)
API_PATH = "/api/cdr.php"


class RezzPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._api_key = cfg.get("api_key") or os.getenv("REZZ_API_KEY", "")
        self._api_url = f"{self.base.rstrip('/')}{API_PATH}"
        self._rezz_fetched = False

    async def _do_login(self):
        log_info(self.tag, "Memeriksa akses API REZ SMS...")
        if not self._api_key:
            raise RuntimeError(
                "REZZ_API_KEY belum diatur; masukkan API key melalui environment "
                "atau cfg['api_key']"
            )

        def _check_api():
            response = self.ns.get(
                self._api_url,
                params=self._query_params(*_RANGE_POLL, records=1),
                timeout=TIMEOUT_LOGIN,
                headers={"Accept": "application/json"},
            )
            if response.status_code in (401, 403):
                raise RuntimeError(
                    f"API REZ menolak akses ({response.status_code}); periksa API key"
                )
            response.raise_for_status()
            payload = response.json()
            if payload.get("success") is False:
                raise RuntimeError(payload.get("message") or "API REZ mengembalikan gagal")

        await asyncio.to_thread(_check_api)
        self._rezz_fetched = False
        log_ok(self.tag, "Akses API REZ berhasil")

    def _query_params(self, start_days: int, end_days: int, records: int) -> dict:
        now = datetime.now()
        dt1 = (now + timedelta(days=start_days)).strftime("%Y-%m-%d %H:%M:%S")
        dt2 = (now + timedelta(days=end_days)).strftime("%Y-%m-%d %H:%M:%S")
        return {
            "token": self._api_key,
            "dt1": dt1,
            "dt2": dt2,
            "records": max(1, min(records, 1000)),
        }

    def _fetch_sms(self):
        d1, d2 = _RANGE_INIT if not self._rezz_fetched else _RANGE_POLL
        try:
            response = self.ns.get(
                self._api_url,
                params=self._query_params(d1, d2, records=1000),
                timeout=TIMEOUT_DATA,
                headers={"Accept": "application/json"},
            )
            if response.status_code in (401, 403):
                log_warn(self.tag, f"API REZ menolak akses ({response.status_code})")
                return None
            response.raise_for_status()
            payload = response.json()
            if payload.get("success") is False:
                log_warn(self.tag, payload.get("message") or "API REZ mengembalikan gagal")
                return []
            self._rezz_fetched = True
            return payload.get("data") or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            if not isinstance(row, dict):
                return None
            phone = str(
                row.get("destinationNumber")
                or row.get("destination_number")
                or row.get("number")
                or row.get("phone")
                or row.get("msisdn")
                or row.get("filter_num")
                or ""
            ).strip()
            message = str(
                row.get("messageBody")
                or row.get("message_body")
                or row.get("message")
                or row.get("sms")
                or row.get("text")
                or row.get("content")
                or ""
            ).strip()
            sender = str(
                row.get("sourceAddress")
                or row.get("source_address")
                or row.get("cli")
                or row.get("sender")
                or ""
            ).strip()
            if not phone or not message:
                return None
            return {
                "phone": phone,
                "message": message,
                "otp": extract_otp(message),
                "sender": sender,
            }
        except Exception:
            return None
