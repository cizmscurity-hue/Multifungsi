import asyncio
import re
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, fetch_cdr, detect_type, warmup,
    parse_row7, payload_with_csstr,
    BASE_UA, TIMEOUT_LOGIN,
)


class FlexPanel(BasePanelScraper):
    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type = ""
        self._csstr     = ""

    def _get_csstr(self, base: str, prefix: str, atype: str) -> str:
        try:
            url = f"{base}{prefix}/{atype}/SMSCDRStats"
            r   = self.ns.get(url, timeout=TIMEOUT_LOGIN, allow_redirects=False,
                              headers={'User-Agent': BASE_UA})
            if r.status_code in (301, 302):
                return ''
            for pat in [r'csstr\s*=\s*["\']([^"\']+)["\']',
                        r'["\']csstr["\']\s*:\s*["\']([^"\']+)["\']',
                        r'csstr\s*=\s*([^&\'">\s;]+)']:
                m = re.search(pat, r.text or '')
                if m:
                    return m.group(1)
        except Exception:
            pass
        return ''

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base   = self.base.rstrip('/')
        prefix = self.prefix.rstrip('/')
        origin = base

        def _do():
            res = login_captcha(
                self.ns, f"{base}{prefix}", '/login', '/signin',
                self.user, self.password, origin,
            )
            if not res['ok']:
                return res.get('transient', False)
            self._auto_type = detect_type(res['location'], 'agent')
            atype = self._auto_type
            warmup(
                self.ns,
                f"{base}{prefix}/{atype}/",
                f"{base}{prefix}/{atype}/SMSDashboard",
            )
            self._csstr = self._get_csstr(base, prefix, atype)
            return None

        result = await asyncio.to_thread(_do)
        if result is None:
            log_ok(self.tag, f"Login berhasil ({self._auto_type}, csstr={'ok' if self._csstr else 'missing'})")
        elif result:
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, "Login gagal")

    def _fetch_sms(self):
        atype  = self._auto_type or self.atype or 'agent'
        base   = self.base.rstrip('/')
        prefix = self.prefix.rstrip('/')
        try:
            if not self._csstr:
                self._csstr = self._get_csstr(base, prefix, atype)
            pl  = payload_with_csstr(self._csstr)
            url = f"{base}{prefix}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}{prefix}/{atype}/SMSCDRStats"
            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._auto_type = ""
                self._csstr     = ""
                return None
            return rows or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return parse_row7(row)
