import asyncio
import re
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail, extract_otp
from panel.base import BasePanelScraper
from panel.utils import TIMEOUT_LOGIN


class PscallPanel(BasePanelScraper):
    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._api_key = cfg.get("api_key") or cfg.get("token") or ""
        self._cfg     = cfg

    async def _do_login(self):
        log_info(self.tag, "Verifikasi API token...")
        token = self._api_key or self.user
        if not token:
            log_err(self.tag, "api_key / token kosong!")
            return
        self._api_key = token

        def _check():
            import requests
            url = f"{self.base}/api/v1/messages?limit=1"
            headers = {
                'Authorization': f"Bearer {token}",
                'Accept': 'application/json, text/plain, */*'
            }
            try:
                r = self.ns.get(url, timeout=TIMEOUT_LOGIN, headers=headers)
                return r.status_code == 200
            except Exception:
                return False

        ok = await asyncio.to_thread(_check)
        if ok:
            log_ok(self.tag, "API key valid")
        else:
            log_fail(self.tag, "API key gagal")

    def _fetch_sms(self):
        token = self._api_key or self.user
        if not token:
            return []
        try:
            import requests as _req
            url = f"{self.base}/api/v1/messages?limit=50"
            headers = {
                'Authorization': f"Bearer {token}",
                'Accept': 'application/json, text/plain, */*'
            }
            r = self.ns.get(url, timeout=TIMEOUT_LOGIN, headers=headers)
            if not r.ok:
                return []

            try:
                data = r.json()
            except Exception:
                log_err(self.tag, f"Invalid JSON response: {r.text[:100]}")
                return []

            # ডকুমেন্টেশন অনুযায়ী মেসেজগুলো 'records' কী-এর অধীনে থাকে
            if isinstance(data, dict):
                return data.get("records", [])
            elif isinstance(data, list):
                return data

            return []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            if not isinstance(row, dict):
                return None

            # ডকুমেন্টেশন ফিল্ড নেম অনুযায়ী ডাটা রিড করা
            phone = str(row.get('number') or row.get('cli') or "").strip()
            msg   = str(row.get('content') or "").strip()

            phone = re.sub(r'[^\d+]', '', phone)
            msg   = re.sub(r'<[^>]+>', '', msg).replace('\n', ' ').strip()

            if not phone or not msg:
                return None

            otp = extract_otp(msg)
            return {"phone": phone, "message": msg, "otp": otp}
        except Exception:
            return None
