import asyncio
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, fetch_cdr, detect_type, warmup,
    parse_row7, parse_row9,
    payload7, payload9, TIMEOUT_LOGIN,
)


class GenericPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self.login_path  = cfg.get("login_path",  "/login")
        self.signin_path = cfg.get("signin_path", "/signin")
        self.data_prefix = cfg.get("data_prefix", "")
        self.cols        = cfg.get("cols", 7)
        self.do_warmup   = cfg.get("warmup", False)
        self._auto_type  = ""

    async def _do_login(self):
        name   = self.panel
        log_info(self.tag, "Login...")
        base   = self.base.rstrip('/')
        origin = base.split('/ints')[0] if '/ints' in base else base

        def _do():
            res = login_captcha(
                self.ns, base, self.login_path, self.signin_path,
                self.user, self.password, origin,
            )
            if not res['ok']:
                return res.get('transient', False)
            self._auto_type = detect_type(res['location'], self.atype or 'client')
            if self.do_warmup:
                atype = self._auto_type
                warmup(
                    self.ns,
                    f"{base}{self.data_prefix}/{atype}/",
                    f"{base}{self.data_prefix}/{atype}/SMSDashboard",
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
            pl  = payload9() if self.cols == 9 else payload7()
            url = f"{base}{self.data_prefix}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}{self.data_prefix}/{atype}/SMSCDRStats"
            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._auto_type = ""
                return None
            return rows or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        if self.cols == 9:
            return parse_row9(row)
        return parse_row7(row)
