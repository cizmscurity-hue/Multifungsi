import asyncio
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, fetch_cdr, fetch_sesskey, detect_type, warmup,
    parse_row9,
    payload_with_sesskey,
)


class SmsHadiPanel(BasePanelScraper):
    INTERVAL = 20

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._atype = ""

    async def _do_login(self):
        log_info(self.tag, "Login...")

        def _do():
            res = login_captcha(
                self.ns,
                self.base,
                "/login",
                "/signin",
                self.user,
                self.password,
            )
            if not res["ok"]:
                return res.get("transient", False)
            self._atype = detect_type(res["location"], "agent")
            warmup(
                self.ns,
                f"{self.base}/{self._atype}/",
                f"{self.base}/{self._atype}/SMSDashboard",
            )
            return None

        result = await asyncio.to_thread(_do)
        if result is None:
            log_ok(self.tag, f"Login berhasil ({self._atype})")
        elif result:
            log_warn(self.tag, "Network timeout saat login")
        else:
            log_fail(self.tag, "Login gagal (cek user/pass)")

    async def _post_login_setup(self):
        def _fetch_key():
            url = f"{self.base}/{self._atype or 'agent'}/SMSCDRStats"
            key, expired = fetch_sesskey(self.ns, url)
            return key, expired

        key, expired = await asyncio.to_thread(_fetch_key)
        if expired:
            self._atype = ""
        elif key:
            self.sesskey = key
            log_info(self.tag, f"sesskey ok ({key[:8]}…)")

    def _fetch_sms(self):
        atype = self._atype or "agent"
        base  = self.base.rstrip("/")
        sk    = self.sesskey

        if not sk:
            url_stats = f"{base}/{atype}/SMSCDRStats"
            key, expired = fetch_sesskey(self.ns, url_stats)
            if expired:
                self._atype = ""
                return None
            sk = key
            if sk:
                self.sesskey = sk

        try:
            pl  = payload_with_sesskey(sk, cols=9)
            url = f"{base}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}/{atype}/SMSCDRStats"
            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._atype = ""
                self.sesskey = ""
                return None
            if rows is None:
                return []
            # Last row is summary totals string — skip it
            clean = [r for r in rows if isinstance(r, list) and len(r) >= 4]
            return clean
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return parse_row9(row)
