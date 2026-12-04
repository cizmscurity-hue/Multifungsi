import asyncio
import re
from typing import Optional

import requests
from bs4 import BeautifulSoup

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    fetch_cdr, is_login_url, detect_type, warmup,
    parse_purple, payload_purple,
    BASE_UA, TIMEOUT_LOGIN, TIMEOUT_DATA,
)

_CF_TRANSIENT = {502, 503, 522, 523, 524, 530}


class PurplePanel(BasePanelScraper):
    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type = ""

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base = f"{self.base}{self.prefix}".rstrip('/')

        def _do():
            try:
                r = self.ns.get(
                    f"{base}/SignIn",
                    timeout=TIMEOUT_LOGIN,
                    allow_redirects=False,
                    headers={'User-Agent': BASE_UA},
                )
                if r.status_code in _CF_TRANSIENT:
                    return False, "cf_error"

                soup = BeautifulSoup(r.text or '', 'html.parser')
                payload = {}

                csrf_meta = soup.find('meta', attrs={'name': 'csrf-token'})
                if csrf_meta:
                    csrf_param_meta = soup.find('meta', attrs={'name': 'csrf-param'})
                    csrf_param = (csrf_param_meta.get('content') if csrf_param_meta else None) or '_csrf-frontend'
                    payload[csrf_param] = csrf_meta.get('content') or ''

                plain = re.sub(r'<[^>]+>', '', r.text or '')
                cm = re.search(r'(\d+)\s*\+\s*(\d+)', plain)
                captcha = str(int(cm.group(1)) + int(cm.group(2))) if cm else '10'

                for inp in soup.find_all('input'):
                    name = inp.get('name')
                    if not name or name in payload:
                        continue
                    val   = inp.get('value', '') or ''
                    ph    = str(inp.get('placeholder') or '').lower()
                    itype = str(inp.get('type') or '').lower()
                    nl    = name.lower()
                    if any(k in ph or k in nl for k in ['user', 'login', 'email', 'name']):
                        payload[name] = self.user
                    elif any(k in ph or k in nl for k in ['pass', 'pwd']) or itype == 'password':
                        payload[name] = self.password
                    elif any(k in ph or k in nl for k in ['ans', 'capt', 'security']):
                        payload[name] = captcha
                    else:
                        payload[name] = val

                form = soup.find('form')
                action = form.get('action', '') if form else ''
                if action.startswith('http'):
                    post_url = action
                elif action:
                    post_url = f"{base}/{action.lstrip('/')}"
                else:
                    post_url = f"{base}/SignIn"

                r2 = self.ns.post(
                    post_url,
                    data=payload,
                    headers={
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'User-Agent':   BASE_UA,
                        'Origin':       base,
                        'Referer':      f"{base}/SignIn",
                    },
                    allow_redirects=False,
                    timeout=TIMEOUT_LOGIN,
                )
                if r2.status_code in _CF_TRANSIENT:
                    return False, "cf_error"

                loc = r2.headers.get('Location', '')
                if r2.status_code in (301, 302, 303):
                    loc_l = loc.lower().lstrip('./')
                    if 'login' in loc_l or 'signin' in loc_l:
                        return False, "login_fail"
                    if 'dialer' in loc_l:
                        atype = 'dialer'
                    elif 'reseller' in loc_l:
                        atype = 'reseller'
                    elif 'agent' in loc_l:
                        atype = 'agent'
                    else:
                        atype = 'client'
                    warmup(self.ns, f"{base}/{atype}/")
                    return True, atype
                elif any(k in self.ns.cookies for k in ('session', 'PHPSESSID')):
                    return True, 'dialer'
                else:
                    return False, "no_cookie"
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                return False, "transient"

        ok, detail = await asyncio.to_thread(_do)
        if ok:
            self._auto_type = detail
            log_ok(self.tag, f"Login berhasil ({detail})")
        elif detail == "transient":
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, f"Login gagal ({detail})")

    def _fetch_sms(self):
        atype = self._auto_type or self.atype or 'reseller'
        base  = f"{self.base}{self.prefix}".rstrip('/')
        try:
            pl  = payload_purple()
            url = f"{base}/{atype}/ajax/dt_reports.php?{pl}"
            ref = f"{base}/{atype}/SMSReports"
            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._auto_type = ""
                return None
            return rows or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return parse_purple(row)
