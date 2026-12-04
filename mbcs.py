import asyncio
import re
from datetime import datetime, timezone, timedelta
from typing import Optional

from bs4 import BeautifulSoup

from helpers import log_info, log_ok, log_err, log_warn, log_fail, extract_otp
from panel.base import BasePanelScraper
from panel.utils import (
    login_captcha, detect_type, is_login_url,
    _make_sms, BASE_UA, TIMEOUT_LOGIN, TIMEOUT_DATA,
)


def _date_simple(offset: int = 0) -> str:
    d = datetime.now(timezone.utc) + timedelta(days=offset)
    return d.strftime('%Y-%m-%d')


class MbcsPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._auto_type = ""

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base   = self.base.rstrip('/')
        origin = base

        def _do():
            res = login_captcha(
                self.ns, base, '/login', '/login',
                self.user, self.password, origin,
            )
            if not res['ok']:
                return res.get('transient', False)
            self._auto_type = detect_type(res['location'], 'agent')
            return None

        result = await asyncio.to_thread(_do)
        if result is None:
            log_ok(self.tag, f"Login berhasil ({self._auto_type})")
        elif result:
            log_warn(self.tag, "network timeout")
        else:
            log_fail(self.tag, "Login gagal")

    def _fetch_sms(self):
        atype  = self._auto_type or self.atype or 'agent'
        base   = self.base.rstrip('/')
        today  = _date_simple(0)
        before = _date_simple(-2)
        url = f"{base}/{atype}/SMSCDRReports?fdate1={before}&fdate2={today}"
        ref = f"{base}/{atype}/SMSCDRReports"
        try:
            r = self.ns.get(
                url, timeout=TIMEOUT_DATA, allow_redirects=False,
                headers={'User-Agent': BASE_UA, 'Accept': 'text/html,*/*;q=0.8', 'Referer': ref},
            )
            if r.status_code == 302:
                loc = r.headers.get('Location', '')
                if 'login' in loc.lower():
                    self._auto_type = ""
                    return None
                return []
            if r.status_code != 200:
                return []
            text = r.text or ''
            if re.search(r'type=["\']password["\']|name=["\']password["\']', text, re.I) and re.search(r'<form', text, re.I):
                self._auto_type = ""
                return None
            soup = BeautifulSoup(text, 'html.parser')
            rows = []
            for tr in soup.select('table tbody tr'):
                cells = [td.get_text(strip=True) for td in tr.find_all('td')]
                if len(cells) >= 5:
                    rows.append(cells)
            return rows if rows else []
        except Exception as e:
            log_err(self.tag, str(e))
            return []

    def _parse_row(self, row) -> Optional[dict]:
        try:
            if not isinstance(row, list) or len(row) < 5:
                return None
            number = re.sub(r'\D', '', str(row[0] or '').strip())
            sender = str(row[2] or '').strip() or 'MBCS'
            msg_idx = 5 if len(row) >= 7 else 4
            raw_msg = str(row[msg_idx] or '').replace('\n', ' ').strip()
            raw_msg = re.sub(r'<[^>]+>', '', raw_msg).strip()
            if not number or not raw_msg:
                return None
            return _make_sms(number, sender, raw_msg)
        except Exception:
            return None
