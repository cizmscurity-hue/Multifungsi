import asyncio
import re
from html import unescape
from typing import Optional

from helpers import log_info, log_ok, log_warn
from panel.generic import GenericPanel


class RouteCorePanel(GenericPanel):
    panel = "ROUTE_CORE"
    kind = "route_core"

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self.cols = 9
        self._seen = set()

    async def _do_login(self):
        log_info(self.tag, "Login...")
        base = self.base.rstrip("/")
        origin = base.split("/ints")[0] if "/ints" in base else base

        def _do():
            from panel.utils import login_captcha, detect_type

            res = login_captcha(
                self.ns,
                base,
                self.login_path,
                self.signin_path,
                self.user,
                self.password,
                origin,
            )

            if not res["ok"]:
                return res.get("transient", False)

            self._auto_type = detect_type(res["location"], self.atype or "client")
            return None

        result = await asyncio.to_thread(_do)

        if result is None:
            log_ok(self.tag, "Login berhasil")
        elif result:
            log_warn(self.tag, "network timeout")
        else:
            log_warn(self.tag, "Login gagal")

    def _extract_otp_from_message(self, text: str):
        if not text:
            return None

        clean = unescape(text)
        clean = clean.replace("&lt;", "<").replace("&gt;", ">")
        clean = re.sub(r"\\/", "/", clean)
        clean = clean.replace("\r", " ").replace("\n", " ")
        clean = re.sub(r"\s+", " ", clean).strip()

        m = re.search(r"\b\d{3}-\d{3}\b", clean)
        if m:
            return m.group(0)

        matches = re.findall(r"(?<!\d)\d{4,8}(?!\d)", clean)
        if not matches:
            return None

        filtered = []
        for x in matches:
            if len(x) in (4, 5, 6, 7, 8):
                if x.startswith("20") and len(x) == 6:
                    continue
                filtered.append(x)

        if not filtered:
            return None

        return filtered[-1]

    def _normalize_phone(self, value):
        if not value:
            return ""
        digits = re.sub(r"\D", "", str(value))
        return digits if len(digits) >= 8 else ""

    def _fetch_sms(self):
        base = self.base.rstrip("/")
        atype = self._auto_type or self.atype or "client"
        try:
            from panel.utils import payload9, fetch_cdr

            pl = payload9()
            url = f"{base}{self.data_prefix}/{atype}/res/data_smscdr.php?{pl}"
            ref = f"{base}{self.data_prefix}/{atype}/SMSCDRStats"

            rows, expired = fetch_cdr(self.ns, url, ref)
            if expired:
                self._auto_type = ""
                return None
            return rows or []
        except Exception as e:
            log_warn(self.tag, f"fetch_sms error: {e}")
            return []

    def _parse_row(self, row) -> Optional[dict]:
        if not isinstance(row, list) or len(row) < 6:
            return None

        ts = row[0] if row[0] else ""
        phone = row[2] if len(row) > 2 else ""
        msg = row[5] if len(row) > 5 else ""
        if msg is None:
            msg = ""

        phone = self._normalize_phone(phone)
        if not phone:
            return None

        otp = self._extract_otp_from_message(str(msg))
        if not otp:
            return None

        key = f"{phone}|{otp}|{ts}"
        if key in self._seen:
            return None

        self._seen.add(key)
        return {
            "timestamp": ts,
            "phone": phone,
            "message": msg,
            "otp": otp,
        }

    async def _on_otp_row(self, parsed: dict):
        phone = parsed["phone"]
        message = parsed["message"]
        otp = parsed["otp"]

        try:
            from helpers import broadcast_sms, _bot_app

            bot_app = (
                getattr(self, "app", None)
                or getattr(self, "bot_app", None)
                or _bot_app
            )

            if bot_app is None:
                log_warn(self.tag, f"bot_app None -> skip {phone} {otp}")
                return

            await broadcast_sms(self.panel, phone, message, bot_app)
            log_ok(self.tag, f"OTP dikirim -> {phone} {otp}")

        except Exception as e:
            log_warn(self.tag, f"send error -> {phone} {otp}: {e}")