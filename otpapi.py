import asyncio

import requests

from helpers import make_sms_id, log_info, log_warn, log_err, log_otp, log_send
from database import Database, is_panel_enabled
from messaging import broadcast_sms

_POLL_INTERVAL = 10
_RATE_LIMIT_WAIT = 15  
_MAX_BACKOFF = 120   


class OtpApiPanel:

    def __init__(self, cfg: dict, bot_app):
        self.panel   = cfg["panel"]
        self.account = cfg["account"]
        self.tag     = f"{cfg['panel']} [{cfg['account']}]"
        self.base    = cfg["base"].rstrip("/")
        self.token   = cfg["api_key"]
        self.bot_app = bot_app
        self.ptype   = cfg["type"]

        self.running  = True
        self.seeded   = False
        self.seen_ids: set = set()


    def _fetch(self) -> list | None:
 
        url     = f"{self.base}/v1/data"
        headers = {"Authorization": f"Bearer {self.token}"}
        params  = {"hours": 1, "limit": 200}
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=15)
            if resp.status_code == 429:
                log_warn(self.tag, f"Rate limited (429) — tunggu {_RATE_LIMIT_WAIT}s")
                return []
            resp.raise_for_status()
            payload = resp.json()
            return payload.get("data", [])
        except requests.Timeout:
            log_warn(self.tag, "Request timeout")
            return None
        except requests.RequestException as exc:
            log_err(self.tag, f"HTTP error: {exc}")
            return None
        except Exception as exc:
            log_err(self.tag, f"Parse error: {exc}")
            return None

    def _to_sms_id(self, rec: dict) -> str:
        return make_sms_id(rec["number"], rec["message"], self.tag)


    async def run(self):
        log_info(self.tag, "OTP API scraper dimulai — polling setiap 10s")
        errors = 0

        while self.running:
            try:
                if not is_panel_enabled(self.panel):
                    if self.seeded:
                        self.seeded = False
                    await asyncio.sleep(5)
                    continue

                records = await asyncio.to_thread(self._fetch)

                if records is None:
                    errors += 1
                    backoff = min(_MAX_BACKOFF, 15 * errors)
                    log_warn(self.tag, f"Fetch gagal ({errors}x) — retry dalam {backoff}s")
                    await asyncio.sleep(backoff)
                    continue

                errors = 0 

                if not self.seeded:
                    count = 0
                    for rec in records:
                        sms_id = self._to_sms_id(rec)
                        if not Database.is_seen(sms_id):
                            Database.mark_seen(sms_id)
                        self.seen_ids.add(sms_id)
                        count += 1
                    await asyncio.to_thread(Database.flush_history)
                    self.seeded = True
                    log_info(self.tag, f"Pre-seed {count} OTP lama — hanya OTP baru yang akan dikirim ke grup")
                    await asyncio.sleep(_POLL_INTERVAL)
                    continue

                new_list = []
                for rec in reversed(records):
                    sms_id = self._to_sms_id(rec)
                    if sms_id in self.seen_ids:
                        continue
                    if Database.is_seen(sms_id):
                        self.seen_ids.add(sms_id)
                        continue
                    new_list.append((sms_id, rec))

                if new_list:
                    log_otp(self.tag, f"OTP BARU ({len(new_list)})")
                    for _, rec in new_list:
                        num    = rec["number"]
                        last4  = num[-4:] if len(num) >= 4 else num
                        svc    = rec.get("service", "")[:14]
                        msg_preview = rec.get("message", "")[:30]
                        log_send(self.tag, f"***{last4}  ←  [{svc}]  {msg_preview}")

                for sms_id, rec in new_list:
                    self.seen_ids.add(sms_id)
                    if len(self.seen_ids) > 1000:
                        self.seen_ids = set(sorted(self.seen_ids)[200:])

                    sent_ok = await broadcast_sms(
                        self.tag, rec["number"], rec["message"], self.bot_app
                    )
                    if sent_ok:
                        Database.mark_seen(sms_id)
                        asyncio.create_task(asyncio.to_thread(Database.flush_history))
                    else:
                        self.seen_ids.discard(sms_id)

                await asyncio.sleep(_POLL_INTERVAL)

            except Exception as exc:
                errors += 1
                log_err(self.tag, f"Run error ({errors}): {exc}")
                await asyncio.sleep(min(60, 10 * errors))

    def stop(self):
        self.running = False
