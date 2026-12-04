import asyncio
import re
import random
from io import BytesIO
from typing import Optional

import requests

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import (
    new_session, TIMEOUT_LOGIN, TIMEOUT_DATA,
    BASE_UA, _date_str, _ts, is_login_url,
)


def _ocr_captcha(img_bytes: bytes) -> str:
    try:
        from PIL import Image, ImageEnhance
        import pytesseract
    except ImportError:
        return ''
    try:
        img = Image.open(BytesIO(img_bytes)).convert('L')
        img = img.resize((img.width * 4, img.height * 4), Image.LANCZOS)
        img = ImageEnhance.Contrast(img).enhance(3)
        img = img.point(lambda x: 0 if x < 110 else 255)
        for psm in (8, 7, 6):
            t = pytesseract.image_to_string(
                img,
                config=f'--psm {psm} -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
            )
            t = ''.join(c for c in t if c.isalnum())
            if 3 <= len(t) <= 8:
                return t
        return ''
    except Exception:
        return ''


def _xisora_payload(d1: int = -2, d2: int = 1) -> str:
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    return (
        f"fdate1={f1}&fdate2={f2}"
        f"&ftermination=&fnum=&fcli=&fgdate=0&fgtermination=0&fgnumber=0&fgcli=0&fg=0"
        f"&sEcho=1&iDisplayStart=0&iDisplayLength=200"
        f"&iSortCol_0=0&sSortDir_0=desc&_={t}"
    )


class XisoraPanel(BasePanelScraper):

    INTERVAL = 5

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._atype = "" 

    async def _do_login(self):
        log_info(self.tag, "Login...")

        def _do():
            base = self.base.rstrip('/')
            sms_base = f"{base}/sms"

            for _attempt in range(8):
                ns = new_session()

                try:
                    ns.get(
                        f"{sms_base}/SignIn",
                        timeout=TIMEOUT_LOGIN,
                        headers={'User-Agent': BASE_UA, 'Accept': 'text/html,*/*;q=0.8'},
                    )
                except Exception:
                    continue

           
                try:
                    r_cap = ns.get(
                        f"{sms_base}/captcha.php?rand={random.random() * 9999:.0f}",
                        timeout=TIMEOUT_LOGIN,
                        headers={'User-Agent': BASE_UA},
                    )
                    capt = _ocr_captcha(r_cap.content)
                except Exception:
                    capt = ''

                if not capt:
                    continue

       
                try:
                    r = ns.post(
                        f"{sms_base}/signmein",
                        data={'username': self.user, 'password': self.password, 'capt': capt},
                        headers={
                            'Content-Type': 'application/x-www-form-urlencoded',
                            'User-Agent':   BASE_UA,
                            'Origin':       base,
                            'Referer':      f"{sms_base}/SignIn",
                        },
                        allow_redirects=False,
                        timeout=TIMEOUT_LOGIN,
                    )
                except Exception:
                    continue

                loc = r.headers.get('Location', '')
     
                if r.status_code not in (301, 302, 303, 307, 308):
                    continue
                if loc in ('./', './SignIn', '/sms/SignIn', ''):
         
                    continue
                if is_login_url(loc):
                    continue

             
                atype = loc.strip('./ ')
                if '/' in atype:
                    atype = atype.split('/')[0]
                self._atype = atype or 'subclient'
                self.ns = ns
                return True

            return False

        ok = await asyncio.to_thread(_do)
        if ok:
            log_ok(self.tag, f"Login berhasil ({self._atype})")
        else:
            log_fail(self.tag, "Login gagal (captcha/user/pass?)")

    def _fetch_sms(self):
        atype = self._atype or 'subclient'
        base  = self.base.rstrip('/')
        pl    = _xisora_payload()
        url   = f"{base}/sms/{atype}/ajax/dt_reports.php?{pl}"
        ref   = f"{base}/sms/{atype}/Reports"
        hdrs  = {
            'User-Agent':       BASE_UA,
            'Accept':           'application/json, text/javascript, */*; q=0.01',
            'X-Requested-With': 'XMLHttpRequest',
            'Referer':          ref,
        }
        try:
            r = self.ns.get(url, headers=hdrs, timeout=TIMEOUT_DATA, allow_redirects=False)

            if r.status_code in (301, 302, 303):
                loc = r.headers.get('Location', '')
                if is_login_url(loc):
                    return None   
                return []

            if r.status_code != 200:
                return []

            text = r.text or ''
           
            if re.search(r'<html', text, re.I):
                if re.search(r"type=[\"']password[\"']|name=[\"']password[\"']", text, re.I):
                    return None
                return []

            try:
                data = r.json()
            except Exception:
                return []

            rows = data.get('aaData') or data.get('data') or []
            if not rows:
                return []

         
            valid = [row for row in rows if isinstance(row, list) and len(row) >= 8
                     and not (isinstance(row[0], str) and ',' in row[0] and not re.search(r'\d{4}-\d{2}-\d{2}', row[0]))]
            return valid

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
            return []
        except Exception as e:
            log_err(self.tag, f"fetch error: {e}")
            return []

    def _parse_row(self, row) -> Optional[dict]:
 
        try:
            if not isinstance(row, list) or len(row) < 8:
                return None
            number  = str(row[2] or '').strip()
            sender  = str(row[1] or '').strip()
            raw_msg = re.sub(r'<[^>]+>', '', str(row[7] or '')).strip()
            if not number or not raw_msg:
                return None
            from panel.utils import _make_sms
            return _make_sms(number, sender, raw_msg)
        except Exception:
            return None
