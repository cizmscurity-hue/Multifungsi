import asyncio
import re
from typing import Optional

from helpers import log_info, log_ok, log_err, log_warn, log_fail
from panel.base import BasePanelScraper
from panel.utils import _make_sms, BASE_UA, TIMEOUT_DATA


def _parse_ims_api_item(item: dict) -> Optional[dict]:
    if not isinstance(item, dict):
        return None

    try:
        number = str(item.get('number') or '').strip()
        sender = str(item.get('cli') or 'UN').strip()
        raw_msg = str(item.get('content') or '')

        # Remove HTML tags and clean up whitespace
        raw_msg = re.sub(r'<[^>]+>', '', raw_msg).replace('\n', ' ').strip()

        # 1. Validate if there is a digit pattern (4 to 8 digits or 3-3 format)
        if not re.search(r'\d{3}[-\s]?\d{3}|\d{4,8}', raw_msg):
            return None

        sender_lower = sender.lower()
        msg_lower = raw_msg.lower()

        # 2. Multi-language detection logic for WhatsApp:
        # Detects 'whatsapp' or 'wa.me' in sender/body OR standard 3+3 digit OTP format (e.g., 123-456 or 123 456)
        is_whatsapp = (
            'whatsapp' in sender_lower or 
            'whatsapp' in msg_lower or 
            'wa.me' in msg_lower or 
            bool(re.search(r'\b\d{3}[-\s]\d{3}\b', raw_msg))
        )

        # 3. Multi-language detection logic for Telegram:
        # Detects 'telegram', 't.me', or 'telegram.org' in sender/body
        is_telegram = (
            'telegram' in sender_lower or 
            'telegram' in msg_lower or 
            't.me' in msg_lower or 
            'telegram.org' in msg_lower
        )

        # Forward only if the message matches WhatsApp or Telegram criteria
        if not (is_whatsapp or is_telegram):
            return None

        return _make_sms(number, sender, raw_msg)

    except Exception:
        return None


class ImsPanel(BasePanelScraper):

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        
        # Parse token if user submits direct token or username|token format
        raw_token = cfg.get('token') or cfg.get('password') or cfg.get('user') or ''
        
        if '|' in raw_token:
            parts = raw_token.split('|')
            self.api_token = parts[-1].strip()
        else:
            self.api_token = raw_token.strip()

        base = self.base.rstrip('/') if hasattr(self, 'base') and self.base else 'https://imssms.org'
        self.api_url = f"{base}/api/v1/messages"

    async def _do_login(self):
        log_info(self.tag, "Validating API Token...")

        def _check():
            try:
                headers = {
                    'User-Agent': BASE_UA,
                    'Authorization': f'Bearer {self.api_token}',
                    'Accept': 'application/json'
                }
                r = self.ns.get(self.api_url, params={'limit': 1}, headers=headers, timeout=TIMEOUT_DATA)
                
                if r.status_code == 200:
                    return "OK"
                
                try:
                    res_json = r.json()
                    return res_json.get('error') or f"HTTP {r.status_code}"
                except Exception:
                    return f"HTTP {r.status_code}"
            except Exception as e:
                return str(e)

        result = await asyncio.to_thread(_check)
        
        if result == "OK":
            log_ok(self.tag, "API Token connected successfully!")
        elif result in ["invalid_token", "missing_token"]:
            log_fail(self.tag, f"Invalid API Token ({result})")
        else:
            log_warn(self.tag, f"API Connection Status: {result}")

    def _fetch_sms(self):
        try:
            headers = {
                'User-Agent': BASE_UA,
                'Authorization': f'Bearer {self.api_token}',
                'Accept': 'application/json',
            }

            params = {
                'limit': 50 
            }

            r = self.ns.get(
                self.api_url, 
                params=params, 
                headers=headers, 
                timeout=TIMEOUT_DATA
            )

            if r.status_code == 429:
                log_warn(self.tag, "Rate limit reached! Waiting for retry...")
                return []

            if r.status_code != 200:
                log_warn(self.tag, f"API Error: HTTP {r.status_code}")
                return []

            data = r.json()

            if isinstance(data, dict):
                return data.get('records', [])
            elif isinstance(data, list):
                return data

            return []

        except Exception as e:
            log_err(self.tag, f"API Fetch Error: {str(e)}")
            return []

    def _parse_row(self, row) -> Optional[dict]:
        return _parse_ims_api_item(row)
