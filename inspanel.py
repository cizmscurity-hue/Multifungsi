import asyncio
import re
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail, make_sms_id, extract_otp
from panel.base import BasePanelScraper
from panel.utils import TIMEOUT_LOGIN


class InspanelPanel(BasePanelScraper):
    async def _do_login(self):
        log_info(self.tag, "Verifikasi API key...")
        api_key = self.cfg.get("api_key", "") or self.user
        if not api_key:
            log_err(self.tag, "api_key kosong!")
            return
        self._api_key = api_key

        def _check():
            url = f"{self.base}/api/functions/agent-api/otp?limit=1"
            r = self.ns.get(url, headers={'x-api-key': api_key, 'Accept': 'application/json'}, timeout=TIMEOUT_LOGIN)
            return r.status_code == 200
        ok = await asyncio.to_thread(_check)
        if ok:
            log_ok(self.tag, "API key valid")
        else:
            log_fail(self.tag, "API key gagal")

    def _fetch_sms(self):
        api_key = getattr(self, '_api_key', "") or self.cfg.get("api_key", "") or self.user
        if not api_key:
            return []
        try:
            url = f"{self.base}/api/functions/agent-api/otp?limit=50"
            r = self.ns.get(url, headers={'x-api-key': api_key, 'Accept': 'application/json'}, timeout=TIMEOUT_LOGIN)
            if r.status_code != 200:
                return []
            data = r.json()
            messages = (
                data.get('data') or data.get('messages') or
                (data if isinstance(data, list) else [])
            )
            if not isinstance(messages, list):
                return []
            return messages
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            if isinstance(row, list):
                phone = str(row[2] if len(row) > 2 else row[1] if len(row) > 1 else "").strip()
                msg   = str(row[4] if len(row) > 4 else row[3] if len(row) > 3 else "").strip()
            else:
                phone = str(row.get('recipient') or row.get('number') or row.get('phone') or row.get('cli') or "").strip()
                msg   = str(row.get('message') or row.get('message_text') or row.get('content') or row.get('otp_code') or "").strip()

            msg = re.sub(r'<[^>]+>', '', msg).strip()
            if not phone or not msg or msg in ("0", "SMS"):
                return None
            otp = extract_otp(msg)
            return {"phone": phone, "message": msg, "otp": otp}
        except Exception:
            return None

    @property
    def cfg(self):
        return getattr(self, '_cfg_cache', {})

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._cfg_cache = cfg
        self._api_key   = cfg.get("api_key", "")
