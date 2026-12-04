import asyncio
import re
import time
from datetime import datetime, timezone
from typing import Optional

import requests

from helpers import make_sms_id, log_info, log_warn, log_err, log_otp, log_send
from database import Database, is_panel_enabled
from messaging import broadcast_sms


class BasePanelScraper:
    INTERVAL = 3

    def __init__(self, cfg: dict, bot_app):
        self.panel = cfg["panel"]
        self.account = cfg["account"]
        self.tag = f"{cfg['panel']} [{cfg['account']}]"
        self.base = cfg["base"]
        self.prefix = cfg["prefix"]
        self.user = cfg["user"]
        self.password = cfg["password"]
        self.api_key = cfg.get("api_key") or cfg.get("apiKey") or ""
        self.atype = cfg["atype"]
        self.ptype = cfg["type"]
        self.bot_app = bot_app

        self.ns = requests.Session()
        self.sesskey = ""
        self.csstr = ""
        self.running = True
        self.seen_ids = set()
        self.seeded = False
        self.last_login_time = 0.0
        self.logged_in = False
        self.tz = timezone.utc

        self._notify_chat_id = 0
        self._notify_msg_id = 0

    def _reset_session(self):
        self.sesskey = ""
        self.csstr = ""
        self.ns = requests.Session()

    async def _login(self):
        now = time.time()
        elapsed = now - self.last_login_time
        if self.last_login_time > 0 and elapsed < 20:
            await asyncio.sleep(20 - elapsed)
        self.last_login_time = time.time()
        self._reset_session()
        try:
            await self._do_login()
            self.logged_in = True
        except Exception as e:
            self.logged_in = False
            log_warn(self.tag, f"Login error: {e}")

    async def _do_login(self):
        raise NotImplementedError

    def _fetch_sms(self):
        raise NotImplementedError

    def _parse_row(self, row) -> Optional[dict]:
        raise NotImplementedError

    async def _post_login_setup(self):
        pass

    async def _do_relogin(self):
        await self._login()
        await self._post_login_setup()

    async def _send_login_notify(self):
        if not (self._notify_chat_id and self._notify_msg_id):
            return
        chat_id = self._notify_chat_id
        msg_id = self._notify_msg_id
        self._notify_chat_id = 0
        self._notify_msg_id = 0
        try:
            await self.bot_app.bot.delete_message(chat_id=chat_id, message_id=msg_id)
        except Exception:
            pass
        text = (
            f'✅ <b>Login berhasil!</b>\n\n'
            f'<blockquote>Panel: <b>{self.panel}</b>\n{self.account}</blockquote>'
        )
        try:
            await self.bot_app.bot.send_message(chat_id=chat_id, text=text, parse_mode='HTML')
        except Exception:
            pass

    def _parse_datetime(self, value):
        if value is None:
            return None
        if isinstance(value, datetime):
            dt = value
        else:
            text = str(value).strip()
            if not text:
                return None
            try:
                dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except Exception:
                try:
                    dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
                except Exception:
                    try:
                        dt = datetime.strptime(text, "%Y-%m-%d")
                    except Exception:
                        return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=self.tz)
        else:
            dt = dt.astimezone(self.tz)
        return dt

    def _is_today_in_pan_tz(self, value):
        dt = self._parse_datetime(value)
        if dt is None:
            return True

        now = datetime.now(self.tz)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        return start <= dt <= end

    async def run(self):
        try:
            await self._do_relogin()
            await self._send_login_notify()

            login_fail_count = 0
            errors = 0

            while self.running:
                try:
                    if not is_panel_enabled(self.panel):
                        if self.seeded:
                            self.seeded = False
                        await asyncio.sleep(5)
                        continue

                    rows = await asyncio.to_thread(self._fetch_sms)

                    if rows is None:
                        login_fail_count += 1
                        backoff = min(300, 30 * login_fail_count)
                        if login_fail_count > 1:
                            log_warn(self.tag, f"Session expired ({login_fail_count}x), tunggu {backoff}s sebelum relogin...")
                            await asyncio.sleep(backoff)
                        else:
                            log_warn(self.tag, "Sesi habis, relogin...")
                        await self._do_relogin()
                        errors = 0
                        await asyncio.sleep(self.INTERVAL)
                        continue

                    login_fail_count = 0

                    if rows:
                        if not self.seeded:
                            startup_history = []
                            for row in reversed(rows):
                                if not isinstance(row, dict):
                                    continue

                                if not self._is_today_in_pan_tz(
                                    row.get("time") or row.get("date") or row.get("receivedAt")
                                ):
                                    continue

                                sms = self._parse_row(row)
                                if not sms:
                                    continue

                                sms_id = make_sms_id(sms["phone"], sms["message"], self.tag)
                                if Database.is_seen(sms_id):
                                    continue

                                startup_history.append((sms_id, sms))

                            if startup_history:
                                for sms_id, sms in startup_history:
                                    sent_ok = await broadcast_sms(self.tag, sms["phone"], sms["message"], self.bot_app)
                                    if sent_ok:
                                        Database.mark_seen(sms_id)
                                        self.seen_ids.add(sms_id)
                                        log_otp(self.tag, f"Startup history SMS NEW ({self.tag})")
                                        log_send(self.tag, f"{sms['phone']}  ←  {sms.get('sender') or 'WhatsApp'}  {sms.get('otp') or sms['message'][:40]}")
                                    else:
                                        self.seen_ids.discard(sms_id)

                                await asyncio.to_thread(Database.flush_history)

                            self.seeded = True
                            log_info(self.tag, f"Startup history dikirim: {len(startup_history)} SMS")
                            await asyncio.sleep(self.INTERVAL)
                            continue

                        new_sms_list = []
                        for row in reversed(rows):
                            sms = self._parse_row(row)
                            if not sms:
                                continue

                            sms_id = make_sms_id(sms["phone"], sms["message"], self.tag)
                            if sms_id in self.seen_ids:
                                continue
                            if Database.is_seen(sms_id):
                                self.seen_ids.add(sms_id)
                                continue

                            new_sms_list.append((sms_id, sms))

                        if new_sms_list:
                            log_otp(self.tag, f"SMS NEW ({self.tag}) OTP BARU ({len(new_sms_list)})")
                            for _, sms in new_sms_list:
                                num = re.sub(r'\\D', '', str(sms.get("phone") or ""))
                                masked = f"***{num[-4:]}" if len(num) >= 4 else num
                                otp = str(sms.get("otp") or sms.get("message") or "")[:30]
                                raw = str(sms.get("sender") or "")
                                sender = raw[:14]
                                log_send(self.tag, f"{masked}  ←  [{sender}]  {otp}")

                        for sms_id, sms in new_sms_list:
                            self.seen_ids.add(sms_id)
                            if len(self.seen_ids) > 1000:
                                self.seen_ids = set(sorted(self.seen_ids)[200:])

                            sent_ok = await broadcast_sms(self.tag, sms["phone"], sms["message"], self.bot_app)
                            if sent_ok:
                                Database.mark_seen(sms_id)
                                asyncio.create_task(asyncio.to_thread(Database.flush_history))
                            else:
                                self.seen_ids.discard(sms_id)

                    errors = 0
                    await asyncio.sleep(self.INTERVAL)

                except Exception as e:
                    errors += 1
                    print(f"\n===== SCRAPER ERROR: {self.tag} ({errors}) =====")
                    import traceback
                    traceback.print_exc()
                    print(f"===== END SCRAPER ERROR: {self.tag} =====")
                    log_err(self.tag, f"Run error ({errors}): {e}")
                    await asyncio.sleep(min(60, 10 * errors))
                    if errors >= 5:
                        log_warn(self.tag, "Terlalu banyak error, relogin...")
                        await self._do_relogin()
                        errors = 0

        except asyncio.CancelledError:
            print(f"ℹ️ Scraper task cancelled: {self.tag}")
            raise
        except Exception:
            print(f"\n===== FATAL SCRAPER CRASH: {self.tag} =====")
            import traceback
            traceback.print_exc()
            print(f"===== END FATAL SCRAPER CRASH: {self.tag} =====")
            raise

    def stop(self):
        self.running = False
        try:
            self.ns.close()
        except Exception:
            pass