import asyncio
import time
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, fetch_cdr, detect_type, warmup,
    fetch_sesskey, parse_row9,
    payload_with_sesskey, _DEFAULT_SESSKEY,
    url_origin, TIMEOUT_LOGIN,
)

_REFRESH_SECS = 300


class GreenSmsPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type  = ""
        self._sesskey    = _DEFAULT_SESSKEY
        self._sesskey_ts = 0.0

    def _ref_page(self, atype: str) -> str:
        return 'SMSCDRReports' if atype == 'agent' else 'SMSCDRStats'

    def _fetch_sesskey_now(self, base: str, atype: str) -> bool:
        """Returns False if session is expired (302 redirect to login)."""
        ref = self._ref_page(atype)
        sk, expired = fetch_sesskey(self.ns, f"{base}/{atype}/{ref}")
        if expired:
            return False
        self._sesskey    = sk
        self._sesskey_ts = time.monotonic()
        return True

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base   = self.base.rstrip('/')
        origin = url_origin(base)

        def _do():
            res = login_captcha(
                self.ns, base, '/login', '/signin',
                self.user, self.password, origin,
            )
            if not res['ok']:
                return res.get('transient', False)
            self._auto_type = detect_type(res['location'], 'client')
            atype = self._auto_type

            warmup(
                self.ns,
                f"{base}/{atype}/",
                f"{base}/{atype}/SMSDashboard",
            )
            ok = self._fetch_sesskey_now(base, atype)
            if not ok:
                self._auto_type = ""
                return False
            return None

        result = await asyncio.to_thread(_do)
        if result is None:
            log_ok(self.tag, f"Login berhasil ({self._auto_type})")
        elif result is True:
            log_fail(self.tag, "Login gagal")
        elif result:
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, "Login gagal")

    def _fetch_sms(self):
        atype = self._auto_type or self.atype or 'client'
        base  = self.base.rstrip('/')
        try:
            if not self._sesskey or time.monotonic() - self._sesskey_ts > _REFRESH_SECS:
                ok = self._fetch_sesskey_now(base, atype)
                if not ok:
                    self._auto_type  = ""
                    self._sesskey_ts = 0.0
                    return None

            ref_page = self._ref_page(atype)
            pl  = payload_with_sesskey(self._sesskey, cols=9)
            url = f"{base}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}/{atype}/{ref_page}"
            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._auto_type  = ""
                self._sesskey_ts = 0.0
                log_warn(self.tag, "session expired — relogin")
                return None
            return rows or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return parse_row9(row)
