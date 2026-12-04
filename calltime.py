import asyncio
import re
from typing import Optional

from bs4 import BeautifulSoup

from helpers import log_info, log_ok, log_err, log_warn, log_fail, extract_otp
from panel.base import BasePanelScraper
from panel.utils import BASE_UA, TIMEOUT_LOGIN, TIMEOUT_DATA


class CalltimePanel(BasePanelScraper):
    _POST_HDRS = {
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent':   BASE_UA,
    }

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base     = self.base.rstrip('/')
        login_url = f"{base}/"

        def _do():
            payload = {'olay': 'ok', 'email': self.user, 'password': self.password}
            try:
                r = self.ns.post(
                    login_url, data=payload,
                    headers={**self._POST_HDRS, 'Referer': login_url, 'Origin': base},
                    timeout=TIMEOUT_LOGIN, allow_redirects=True,
                )
                if r.status_code == 200 and 'login' not in r.url.lower() and len(r.text) > 500:
                    return True
            except Exception:
                pass
            return False

        ok = await asyncio.to_thread(_do)
        if ok:
            log_ok(self.tag, "Login berhasil")
        else:
            log_fail(self.tag, "Login gagal")

    def _fetch_sms(self):
        base = self.base.rstrip('/')
        url  = f"{base}/SMS/"
        try:
            r = self.ns.get(url, timeout=TIMEOUT_DATA, allow_redirects=True,
                            headers={'User-Agent': BASE_UA})
            if r.status_code != 200 or len(r.text) < 200:
                return []
            if 'login' in r.url.lower():
                log_warn(self.tag, "session expired — relogin")
                return None
            soup   = BeautifulSoup(r.text, 'html.parser')
            result = []
            for tbl in soup.find_all('table'):
                ths = [th.get_text(strip=True) for th in tbl.find_all('th')]
                if 'Sender' not in ths:
                    continue
                for tr in tbl.find_all('tr')[1:]:
                    tds = [td.get_text(separator=' ', strip=True) for td in tr.find_all('td')]
                    if len(tds) >= 3:
                        result.append({'_tds': tds})
                break
            return result
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            if not isinstance(row, dict):
                return None
            tds = row.get('_tds', [])
            if len(tds) < 3:
                return None
            number = str(tds[1]).strip()
            if ' - ' in number:
                number = number.split(' - ', 1)[1].strip()
            msg = re.sub(r'<[^>]+>', '', str(tds[2])).strip()
            number = re.sub(r'[^\d+]', '', number)
            if not number or not msg or msg in ('SMS', '0'):
                return None
            return {'phone': number, 'message': msg, 'otp': extract_otp(msg)}
        except Exception:
            return None
