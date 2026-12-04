import asyncio
import hashlib
import json
import re
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, List

import requests as _requests
from bs4 import BeautifulSoup

from helpers import log_info, log_ok, log_warn, log_fail, extract_otp
from panel.base import BasePanelScraper
from panel.utils import BASE_UA, TIMEOUT_DATA, TIMEOUT_LOGIN

_BASE         = "https://nexor-iprn.com"
_PORTAL_LOGIN = f"{_BASE}/portal/login"
_AGENT_STATS  = f"{_BASE}/agent/stats"
_PER_PAGE     = 100   # baris per halaman Livewire


def _solve_pow(challenge: str, zeros: int, max_iter: int = 50_000_000) -> str:
    if not zeros or zeros <= 0:
        return ''
    target = '0' * zeros
    for n in range(max_iter):
        if hashlib.sha256(f"{challenge}:{n}".encode()).hexdigest().startswith(target):
            return str(n)
    return ''


def _new_sess() -> _requests.Session:
    s = _requests.Session()
    s.headers.update({
        "User-Agent":      BASE_UA,
        "Accept-Language": "en-US,en;q=0.9",
    })
    return s



class NexorPanel(BasePanelScraper):

    INTERVAL = 10   # detik antar polling

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._user:       str = (cfg.get("user")     or "").strip()
        self._pass:       str = (cfg.get("password") or "").strip()
        self._web_sess:   Optional[_requests.Session] = None
        self._lw_uri:     str = ""    
        self._lw_csrf:    str = ""
        self._stats_snap: str = ""


    async def _do_login(self):
        log_info(self.tag, f"Login Portal Nexor sebagai '{self._user}'...")

        def _do():
            sess = _new_sess()
            try:
                r0 = sess.get(_PORTAL_LOGIN, timeout=TIMEOUT_LOGIN)
                if r0.status_code != 200:
                    log_warn(self.tag, f"GET /portal/login status {r0.status_code}")
                    return 'transient', None, None, None

                soup = BeautifulSoup(r0.text, 'html.parser')

                lw_sc = soup.find('script', {'src': re.compile(r'livewire')})
                if not lw_sc:
                    log_warn(self.tag, "Livewire script tidak ditemukan di /portal/login")
                    return 'fail', None, None, None

                csrf_lw    = lw_sc.get('data-csrf', '')
                update_uri = lw_sc.get('data-update-uri', '')

                lw_el = soup.find(attrs={'wire:snapshot': True})
                if not lw_el:
                    log_warn(self.tag, "wire:snapshot tidak ditemukan")
                    return 'fail', None, None, None

                snap_raw = lw_el['wire:snapshot']
                snap_d   = json.loads(snap_raw)['data']
                challenge = snap_d.get('captchaChallenge', '')
                zeros     = int(snap_d.get('captchaZeros', 4))

                if not challenge:
                    log_warn(self.tag, "Captcha challenge kosong")
                    return 'fail', None, None, None

                log_info(self.tag, f"Solving PoW captcha (zeros={zeros})â€¦")
                nonce = _solve_pow(challenge, zeros)
                if not nonce:
                    log_warn(self.tag, "PoW tidak bisa diselesaikan dalam batas iterasi")
                    return 'fail', None, None, None

                time.sleep(3.5)

                r1 = sess.post(
                    update_uri,
                    json={"components": [{
                        "snapshot": snap_raw,
                        "effects":  {},
                        "updates":  {
                            "username":        self._user,
                            "password":        self._pass,
                            "captchaNonce":    nonce,
                            "captchaHoneypot": "",
                        },
                        "calls": [{"path": "", "method": "login", "params": []}],
                    }]},
                    headers={
                        "Accept":       "application/json",
                        "Content-Type": "application/json",
                        "X-Livewire":   "true",
                        "X-CSRF-TOKEN": csrf_lw,
                        "Referer":      _PORTAL_LOGIN,
                        "Origin":       _BASE,
                    },
                    timeout=TIMEOUT_LOGIN,
                )
                if r1.status_code != 200:
                    log_warn(self.tag, f"Livewire login POST status {r1.status_code}")
                    return 'transient', None, None, None

                comps    = r1.json().get('components', [])
                effects  = comps[0].get('effects', {}) if comps else {}
                redirect = effects.get('redirect', '')

                if not redirect or '/portal/login' in redirect:
                    try:
                        snap2 = json.loads(comps[0].get('snapshot', '{}')) if comps else {}
                        errs  = snap2.get('memo', {}).get('errors', [])
                    except Exception:
                        errs = []
                    log_fail(self.tag, f"Login Portal gagal: {errs or 'credentials/captcha error'}")
                    return 'fail', None, None, None

                # Follow redirect â†’ simpan session cookie
                sess.get(redirect, timeout=TIMEOUT_LOGIN)
                return 'ok', sess, csrf_lw, update_uri

            except Exception as e:
                log_warn(self.tag, f"Login Portal exception: {e}")
                return 'transient', None, None, None

        result, sess_obj, csrf_lw, update_uri = await asyncio.to_thread(_do)

        if result == 'ok':
            self._web_sess   = sess_obj
            self._lw_csrf    = csrf_lw
            self._lw_uri     = update_uri
            self._stats_snap = ''   # reset â†’ di-fetch saat _fetch_sms pertama
            log_ok(self.tag, "Login Portal berhasil âœ“")
        elif result == 'transient':
            log_warn(self.tag, "Network error saat login Portal Nexor")


    def _load_stats_snapshot(self) -> bool:
        try:
            r = self._web_sess.get(_AGENT_STATS, timeout=TIMEOUT_DATA)
            if r.status_code != 200:
                log_warn(self.tag, f"GET /agent/stats status {r.status_code}")
                return False

            soup  = BeautifulSoup(r.text, 'html.parser')
            lw_sc = soup.find('script', {'src': re.compile(r'livewire')})
            if lw_sc:
                self._lw_csrf = lw_sc.get('data-csrf', self._lw_csrf)
                self._lw_uri  = lw_sc.get('data-update-uri', self._lw_uri)

            for el in soup.find_all(attrs={'wire:snapshot': True}):
                snap = json.loads(el['wire:snapshot'])
                if snap.get('memo', {}).get('name', '') == 'agent::stats':
                    self._stats_snap = el['wire:snapshot']
                    return True

            log_warn(self.tag, "agent::stats component tidak ditemukan di halaman")
            return False

        except Exception as e:
            log_warn(self.tag, f"_load_stats_snapshot error: {e}")
            return False


    def _fetch_sms(self) -> Optional[List[dict]]:
        if not self._web_sess:
            return None

        if not self._stats_snap:
            if not self._load_stats_snapshot():
                return None   

        today     = datetime.now(timezone.utc).strftime('%Y-%m-%d')
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime('%Y-%m-%d')

        try:
            r = self._web_sess.post(
                self._lw_uri,
                json={"components": [{
                    "snapshot": self._stats_snap,
                    "effects":  {},
                    "updates":  {
                        "fromDate":      yesterday,
                        "toDate":        today,
                        "perPage":       _PER_PAGE,
                        "sortBy":        "created_at",
                        "sortDirection": "desc",
                    },
                    "calls": [],
                }]},
                headers={
                    "Accept":       "application/json",
                    "Content-Type": "application/json",
                    "X-Livewire":   "true",
                    "X-CSRF-TOKEN": self._lw_csrf,
                    "Referer":      _AGENT_STATS,
                    "Origin":       _BASE,
                },
                timeout=TIMEOUT_DATA,
            )
        except Exception as e:
            log_warn(self.tag, f"_fetch_sms request error: {e}")
            return []

        if r.status_code in (401, 419):
            log_warn(self.tag, f"Session habis (HTTP {r.status_code}), reloginâ€¦")
            self._stats_snap = ''
            return None   # trigger relogin

        if r.status_code != 200:
            log_warn(self.tag, f"Livewire /agent/stats status {r.status_code}")
            return []

        try:
            comps = r.json().get('components', [])
        except Exception:
            log_warn(self.tag, "Response Livewire bukan JSON valid")
            return []

        if not comps:
            return []

        new_snap = comps[0].get('snapshot', '')
        if new_snap:
            self._stats_snap = new_snap

        html_frag = comps[0].get('effects', {}).get('html', '')
        if not html_frag:
            return []

        return self._parse_table_html(html_frag)
        

    def _parse_table_html(self, html: str) -> List[dict]:

        soup    = BeautifulSoup(html, 'html.parser')
        results = []

        for row in soup.find_all('tr'):
            cells = row.find_all('td')
            if len(cells) < 6:
                continue

            number  = re.sub(r'\D', '', cells[2].get_text(strip=True))
            cli     = cells[4].get_text(strip=True)
            message = cells[5].get_text(strip=True)

            if not number or not message:
                continue

            results.append({
                "number":  number,
                "cli":     cli,
                "message": message,
            })

        return results


    def _parse_row(self, row) -> Optional[dict]:
        if not isinstance(row, dict):
            return None

        phone   = re.sub(r'\D', '', str(row.get('number') or ''))
        sender  = str(row.get('cli') or '').strip()
        message = str(row.get('message') or '').strip()

        if not phone or not message:
            return None

        return {
            "phone":   phone,
            "sender":  sender,
            "message": message,
            "otp":     extract_otp(message),
        }

    def stop(self):
        self.running = False
        try:
            if self._web_sess:
                self._web_sess.close()
        except Exception:
            pass