import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from helpers import log_err, log_info, log_ok, log_warn
from panel.base import BasePanelScraper
from panel.utils import TIMEOUT_DATA, TIMEOUT_LOGIN, _make_sms


API_URL = "https://api.iprn-elite.com/v1.0"


class IprnAuthError(RuntimeError):
    """Raised when IPRN rejects the configured API key."""


class IprnPanel(BasePanelScraper):
    """IPRN Elite JSON-RPC scraper."""

    INTERVAL = 10
    LOGIN_METHOD = "account:get_join"
    METHOD = "sms.mdr_full:get_list"

    def __init__(self, cfg: dict, bot_app):
        super().__init__(cfg, bot_app)
        self._api_key = (cfg.get("api_key") or "").strip()
        configured_url = (cfg.get("api_url") or self.base or "").strip()
        parsed = urlsplit(configured_url)
        if (
            parsed.netloc.lower() == "client.iprn-elite.com"
            or parsed.path.rstrip("/") == "/api"
        ):
            configured_url = API_URL
        self._endpoint = configured_url.rstrip("/")
        self._api_url = self._with_api_key(self._endpoint, self._api_key)

    @staticmethod
    def _with_api_key(base: str, api_key: str) -> str:
        parts = urlsplit((base or "").strip())
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        query["api_key"] = api_key
        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
        )

    @staticmethod
    def _api_error_message(payload: object, status: int) -> str:
        error = payload.get("error") if isinstance(payload, dict) else None
        if not isinstance(error, dict):
            return f"API IPRN mengembalikan HTTP {status}"

        message = str(error.get("message") or "").strip()
        data = error.get("data")
        data_text = " ".join(str(v) for v in data.values()) if isinstance(data, dict) else str(data or "")
        combined = f"{message} {data_text}".lower()

        if "char_length" in combined or "*_key" in combined:
            return "API key IPRN tidak valid: panjang API key harus 22 karakter"
        if "api_key" in combined or "session-key" in combined or "key" in combined:
            return "API key IPRN ditolak atau sudah tidak aktif"
        if message:
            return f"API IPRN error HTTP {status}: {message[:160]}"
        return f"API IPRN mengembalikan HTTP {status}"

    def _rpc(self, method: str, params: dict, timeout: int) -> dict:
        if not self._api_key:
            raise IprnAuthError("API key IPRN kosong")

        try:
            response = self.ns.post(
                self._api_url,
                json={
                    "jsonrpc": "2.0",
                    "method": method,
                    "params": params,
                    "id": None,
                },
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=timeout,
            )
        except Exception as exc:
            raise RuntimeError(
                f"Request API IPRN gagal ({type(exc).__name__})"
            ) from exc
        if response.status_code in (401, 403):
            raise IprnAuthError(f"API IPRN menolak akses ({response.status_code})")
        if response.status_code >= 400:
            try:
                error_payload = response.json()
            except Exception:
                error_payload = None
            raise IprnAuthError(
                self._api_error_message(error_payload, response.status_code)
            )

        try:
            payload = response.json()
        except Exception as exc:
            raise RuntimeError("Respons API IPRN bukan JSON valid") from exc
        if not isinstance(payload, dict):
            raise RuntimeError("Respons API IPRN bukan object JSON")
        if payload.get("error"):
            raise IprnAuthError(self._api_error_message(payload, response.status_code))
        return payload

    @staticmethod
    def _query_params(per_page: int) -> dict:
        now = datetime.now(timezone.utc)
        return {
            "filter": {
                "start_date": (now - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "end_date": now.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            },
            "page": 1,
            "per_page": max(1, min(per_page, 10000)),
        }

    async def _do_login(self):
        log_info(
            self.tag,
            f"Memeriksa akses API IPRN Elite ({self._endpoint}), "
            f"key {len(self._api_key)} karakter...",
        )
        if not self._api_key:
            raise IprnAuthError(
                "API key IPRN belum diatur; isi dari menu akun panel"
            )

        await asyncio.to_thread(
            self._rpc,
            self.LOGIN_METHOD,
            {},
            TIMEOUT_LOGIN,
        )
        log_ok(self.tag, "Akses API IPRN Elite berhasil")

    def _fetch_sms(self):
        try:
            payload = self._rpc(
                self.METHOD,
                self._query_params(100),
                TIMEOUT_DATA,
            )
            result = payload.get("result") or {}
            if not isinstance(result, dict):
                return []
            rows = result.get("mdr_full_list") or []
            return rows if isinstance(rows, list) else []
        except IprnAuthError as exc:
            log_warn(self.tag, str(exc))
            return None
        except Exception as exc:
            log_err(self.tag, f"Fetch API IPRN gagal: {exc}")
            return []

    @staticmethod
    def _first_value(row: dict, *keys: str) -> str:
        for key in keys:
            value = row.get(key)
            if value is not None and str(value).strip():
                return str(value).strip()
        return ""

    def _parse_row(self, row) -> Optional[dict]:
        if not isinstance(row, dict):
            return None

        phone = self._first_value(
            row,
            "b_number",
            "destination_number",
            "destinationNumber",
            "number",
            "phone",
            "msisdn",
            "a_number",
        )
        sender = self._first_value(
            row,
            "a_number",
            "source_number",
            "sourceAddress",
            "senderid",
            "sender",
            "cli",
        )
        message = self._first_value(
            row,
            "message",
            "message_body",
            "messageBody",
            "sms",
            "sms_text",
            "text",
            "content",
        )

        if not message:
            code = self._first_value(row, "otp", "otp_code", "verification_code", "code")
            if code:
                message = f"OTP: {code}"

        if not phone or not message:
            return None
        return _make_sms(phone, sender, message)
