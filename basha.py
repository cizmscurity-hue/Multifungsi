import asyncio
import re
from typing import Optional

from bs4 import BeautifulSoup

from helpers import log_info, log_ok, log_err, log_warn, log_fail, extract_otp
from panel.base import BasePanelScraper
from panel.utils import (
    payload_basha, BASE_UA, TIMEOUT_LOGIN, TIMEOUT_DATA,
)

_CF_TRANSIENT = {502, 503, 522, 523, 524, 530}

_HDRS_AJAX = {
    'User-Agent':       BASE_UA,
    'Accept':           'application/json, text/javascript, */*; q=0.01',
    'X-Requested-With': 'XMLHttpRequest',
}


class BashaPanel(BasePanelScraper):
    async def _do_login(self):
        log_info(self.tag, "Login...")
        base = self.base.rstrip('/')

        def _do():
            try:
                r_get = self.ns.get(
                    f"{base}/login", timeout=TIMEOUT_LOGIN,
                    headers={'User-Agent': BASE_UA, 'Accept': 'text/html,*/*;q=0.8'},
                    allow_redirects=True,
                )
                if r_get.status_code in _CF_TRANSIENT:
                    return 'transient'

                soup = BeautifulSoup(r_get.text or '', 'html.parser')

                token = ''
                token_inp = soup.find('input', attrs={'name': '_token'})
                if token_inp:
                    token = token_inp.get('value', '') or ''
                if not token:
                    csrf_meta = soup.find('meta', attrs={'name': 'csrf-token'})
                    if csrf_meta:
                        token = csrf_meta.get('content', '') or ''
                if not token:
                    log_warn(self.tag, 'CSRF token tidak ditemukan')
                    return 'fail'

                payload = {
                    '_token':                token,
                    'email':                 self.user,
                    'password':              self.password,
                    'remember':              'on',
                    'g-recaptcha-response':  '',
                }

                form   = soup.find('form')
                action = form.get('action', '') if form else ''
                if action.startswith('http'):
                    post_url = action
                elif action:
                    post_url = f"{base}/{action.lstrip('/')}"
                else:
                    post_url = f"{base}/login"

                r2 = self.ns.post(
                    post_url, data=payload,
                    headers={
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'User-Agent':   BASE_UA,
                        'Origin':       base,
                        'Referer':      f"{base}/login",
                    },
                    timeout=TIMEOUT_LOGIN, allow_redirects=False,
                )
                if r2.status_code in _CF_TRANSIENT:
                    return 'transient'
                if r2.status_code in (301, 302, 303):
                    loc = r2.headers.get('Location', '')
                    if 'login' in loc.lower():
                        return 'fail'
                    return 'ok'
                if r2.status_code == 200 and 'login' not in (r2.url or '').lower():
                    return 'ok'
                return 'fail'
            except Exception:
                return 'transient'

        result = await asyncio.to_thread(_do)
        if result == 'ok':
            log_ok(self.tag, "Login berhasil")
        elif result == 'transient':
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, "Login gagal")

    def _fetch_sms(self):
        base = self.base.rstrip('/')
        try:
            pl  = payload_basha()
            url = f"{base}/my/messages/data?{pl}"
            ref = f"{base}/my/messages"
            r   = self.ns.get(url, headers={**_HDRS_AJAX, 'Referer': ref},
                              timeout=TIMEOUT_DATA, allow_redirects=False)
            if r.status_code in (301, 302, 303):
                return None
            if r.status_code != 200:
                return []
            data = r.json()
            return data.get('aaData') or data.get('data') or []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            if isinstance(row, list):
                phone = str(row[1] if len(row) > 1 else '').strip()
                msg   = str(row[3] if len(row) > 3 else '').strip()
            else:
                phone = str(row.get('destination_number') or row.get('number') or row.get('phone') or '').strip()
                msg   = str(row.get('message_text') or row.get('message') or row.get('body') or '').strip()

            msg   = re.sub(r'<[^>]+>', '', msg).strip()
            phone = re.sub(r'[^\d+]', '', phone)
            if not phone or len(phone) < 5 or not msg:
                return None
            return {'phone': phone, 'message': msg, 'otp': extract_otp(msg)}
        except Exception:
            return None
