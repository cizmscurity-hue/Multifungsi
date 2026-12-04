import asyncio
import re
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, fetch_cdr, detect_type, warmup,
    fetch_sesskey, parse_row7,
    payload_with_sesskey, _DEFAULT_SESSKEY,
    TIMEOUT_LOGIN,
)


class NpanelPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type = ""

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base   = self.base.rstrip('/')
        origin = base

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
            return None

        result = await asyncio.to_thread(_do)
        if result is None:
            log_ok(self.tag, f"Login berhasil ({self._auto_type})")
        elif result:
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, "Login gagal")

    def _fetch_sms(self):
        atype = self._auto_type or self.atype or 'client'
        base  = self.base.rstrip('/')
        try:
            sk, expired = fetch_sesskey(self.ns, f"{base}/{atype}/SMSCDRStats")
            if expired:
                self._auto_type = ""
                return None
            pl  = payload_with_sesskey(sk, cols=7)
            url = f"{base}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}/{atype}/SMSCDRStats"
            rows, exp2 = fetch_cdr(self.ns, url, ref)
            if exp2:
                self._auto_type = ""
                return None
            return rows or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return parse_row7(row)
