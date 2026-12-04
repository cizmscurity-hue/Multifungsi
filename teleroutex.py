import asyncio
import json

from panel.generic import GenericPanel


class TeleroutexPanel(GenericPanel):
    panel = "TELEROUTEX"
    kind = "teleroutex"

    async def login(self):
        if not self.api_key:
            self.status = "empty"
            return False

        payload = await self.fetch_stats()
        if payload.get("success") is True:
            self.status = "ok"
            self._last_payload = payload
            return True

        self.status = "error"
        self._last_error = payload
        return False

    async def fetch_stats(self):
        url = f"{self.base}/api/message-data-record/viewstats"
        params = {"apiKey": self.api_key}

        try:
            async with self._session.get(url, params=params, timeout=30) as resp:
                text = await resp.text()
                try:
                    return json.loads(text)
                except Exception:
                    return {
                        "status": "error",
                        "success": False,
                        "message": text,
                    }
        except Exception as e:
            return {
                "status": "error",
                "success": False,
                "message": str(e),
            }

    async def run(self):
        try:
            ok = await self.login()
            if not ok:
                return

            while not self._stop_event.is_set():
                try:
                    payload = await self.fetch_stats()
                    if payload.get("success") is True:
                        self._last_payload = payload
                        self.status = "ok"
                    else:
                        self.status = "error"
                except Exception:
                    self.status = "error"

                await asyncio.sleep(60)

        except asyncio.CancelledError:
            pass
        finally:
            self.stop()