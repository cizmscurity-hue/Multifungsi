import asyncio
import time
import re
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, fetch_cdr, detect_type, warmup,
    fetch_sesskey, parse_row9,
    payload_with_sesskey, _DEFAULT_SESSKEY,
    BASE_UA, TIMEOUT_LOGIN,
)

_REFRESH_SECS = 300


class KonektaPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type   = ""
        self._sesskey     = _DEFAULT_SESSKEY
        self._sesskey_ts  = 0.0

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base   = self.base.rstrip('/')
        origin = base

        def _do():
            res = login_captcha(
                self.ns, base, '/sign-in', '/signin',
                self.user, self.password, origin,
            )
            if not res['ok']:
                return res.get('transient', False)
            self._auto_type = detect_type(res['location'], 'agent')
            atype = self._auto_type
            warmup(
                self.ns,
                f"{base}/{atype}/",
                f"{base}/{atype}/SMSDashboard",
            )
            sk, _ = fetch_sesskey(self.ns, f"{base}/{atype}/SMSCDRReports")
            self._sesskey    = sk
            self._sesskey_ts = time.monotonic()
            return None

        result = await asyncio.to_thread(_do)
        if result is None:
            log_ok(self.tag, f"Login berhasil ({self._auto_type})")
        elif result:
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, "Login gagal")

    def _refresh_sesskey_if_needed(self, base: str, atype: str):
        import time
        now = time.monotonic()
        if now - self._sesskey_ts < _REFRESH_SECS:
            return
        sk, expired = fetch_sesskey(self.ns, f"{base}/{atype}/SMSCDRReports")
        if expired:
            self._auto_type  = ""
            self._sesskey_ts = 0.0
            return
        self._sesskey    = sk
        self._sesskey_ts = now

    def _fetch_sms(self):
        atype = self._auto_type or self.atype or 'agent'
        base  = self.base.rstrip('/')
        try:
            self._refresh_sesskey_if_needed(base, atype)
            pl  = payload_with_sesskey(self._sesskey, cols=9)
            url = f"{base}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}/{atype}/SMSCDRReports"
            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._auto_type  = ""
                self._sesskey_ts = 0.0
                return None
            return rows or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return parse_row9(row)
