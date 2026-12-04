import re
import json
from pathlib import Path

from config import PANELS

CONFIG_PY_PATH   = Path(__file__).resolve().parent.parent / "config.py"
CONFIG_JSON_PATH = Path(__file__).resolve().parent.parent / "config.json"

_CRED_PH = {"ISI_USERNAME", "ISI_PASSWORD", "ISI_EMAIL", "ISI_API_KEY", ""}

_extra: dict = {}

def panel_auth_type(key: str) -> str:
    panel = PANELS.get(key, {})
    if "apiKey" in panel:
        return "api_key"
    if "email" in panel:
        return "email_pass"
    return "user_pass"


def is_filled(panel: dict) -> bool:
    if "apiKey" in panel:
        return bool(panel.get("apiKey")) and panel.get("apiKey") not in _CRED_PH
    if "email" in panel:
        return bool(panel.get("email")) and panel.get("email") not in _CRED_PH
    return bool(panel.get("user")) and panel.get("user") not in _CRED_PH


def mask_cred(panel: dict) -> str:
    if panel.get("apiKey"):
        k = panel["apiKey"]
        return f"Key: {k[:6]}..."
    if panel.get("email"):
        return panel["email"]
    if panel.get("user"):
        return panel["user"]
    return "-"


def _load() -> None:
    global _extra
    try:
        if CONFIG_JSON_PATH.exists():
            data   = json.loads(CONFIG_JSON_PATH.read_text(encoding="utf-8"))
            _extra = data.get("PANEL_EXTRA_ACCOUNTS", {})
    except Exception:
        _extra = {}


def _save() -> None:
    try:
        existing = json.loads(CONFIG_JSON_PATH.read_text(encoding="utf-8")) if CONFIG_JSON_PATH.exists() else {}
    except Exception:
        existing = {}
    existing["PANEL_EXTRA_ACCOUNTS"] = _extra
    CONFIG_JSON_PATH.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_extra_accounts() -> None:
    _load()
    for key, accts in _extra.items():
        if key not in PANELS or not accts:
            continue
        if "accounts" not in PANELS[key]:
            PANELS[key]["accounts"] = []
        for a in accts:
            dup = any(
                (a.get("user")   and x.get("user")   == a["user"])   or
                (a.get("email")  and x.get("email")  == a["email"])  or
                (a.get("apiKey") and x.get("apiKey") == a["apiKey"])
                for x in PANELS[key]["accounts"]
            )
            if not dup:
                PANELS[key]["accounts"].append(a)


def get_accounts(panel_key: str) -> list:
    return list(_extra.get(panel_key, []))


def add_account(panel_key: str, acct: dict) -> bool:
    if panel_key not in _extra:
        _extra[panel_key] = []
    dup = any(
        (acct.get("user")   and a.get("user")   == acct["user"])   or
        (acct.get("email")  and a.get("email")  == acct["email"])  or
        (acct.get("apiKey") and a.get("apiKey") == acct["apiKey"])
        for a in _extra[panel_key]
    )
    if dup:
        return False
    _extra[panel_key].append(acct)
    _save()
    if panel_key in PANELS:
        if "accounts" not in PANELS[panel_key]:
            PANELS[panel_key]["accounts"] = []
        PANELS[panel_key]["accounts"].append(acct)
    return True


def remove_account(panel_key: str, idx: int) -> bool:
    if panel_key not in _extra or idx < 0 or idx >= len(_extra[panel_key]):
        return False
    removed = _extra[panel_key].pop(idx)
    if not _extra[panel_key]:
        del _extra[panel_key]
    _save()
    if panel_key in PANELS and "accounts" in PANELS[panel_key]:
        accts = PANELS[panel_key]["accounts"]
        li = next(
            (i for i, a in enumerate(accts) if
             (removed.get("user")   and a.get("user")   == removed["user"])   or
             (removed.get("email")  and a.get("email")  == removed["email"])  or
             (removed.get("apiKey") and a.get("apiKey") == removed["apiKey"])),
            -1,
        )
        if li != -1:
            accts.pop(li)
    return True


def edit_account(panel_key: str, idx: int, new_acct: dict) -> bool:
    if panel_key not in _extra or idx < 0 or idx >= len(_extra[panel_key]):
        return False
    _extra[panel_key][idx] = new_acct
    _save()
    if panel_key in PANELS:
        PANELS[panel_key]["accounts"] = list(_extra[panel_key])
    return True


def list_all() -> dict:
    return _extra


def set_primary_account(panel_key: str, acct: dict) -> bool:
    if panel_key not in PANELS:
        return False
    panel = PANELS[panel_key]
    if "user"   in acct: panel["user"]   = acct["user"]
    if "pass"   in acct: panel["pass"]   = acct["pass"]
    if "email"  in acct: panel["email"]  = acct["email"]
    if "apiKey" in acct: panel["apiKey"] = acct["apiKey"]
    _save_primary_to_file(panel_key, acct)
    return True


def _save_primary_to_file(panel_key: str, acct: dict) -> None:

    ALLOWED_FIELDS = {"user", "pass", "email", "apiKey"}
    safe_acct = {k: v for k, v in acct.items() if k in ALLOWED_FIELDS}
    if not safe_acct:
        return

    try:
        src   = CONFIG_PY_PATH.read_text(encoding="utf-8")
        lines = src.split("\n")

        in_panel = False
        depth    = 0

        for i, line in enumerate(lines):
            if not in_panel:
                if re.search(r'["\']' + re.escape(panel_key) + r'["\']', line) and "{" in line:
                    in_panel = True
                    depth    = line.count("{") - line.count("}")
                continue

            depth += line.count("{") - line.count("}")
            if depth <= 0:
                in_panel = False
                continue

            for field, val in safe_acct.items():
                escaped_field = re.escape(field)
                m = re.match(
                    r'^(\s*["\']?' + escaped_field + r'["\']?\s*:\s*)["\'][^"\']*["\'](.*)$',
                    line
                )
                if m:
                    escaped_val = str(val).replace("\\", "\\\\").replace("'", "\\'")
                    trailing    = m.group(2)
                    stripped_trail = trailing.strip()
                    if stripped_trail == "" or (
                        not stripped_trail.startswith(",") and
                        not stripped_trail.startswith("}")
                    ):
                        trailing = "," + trailing
                    lines[i] = m.group(1) + "'" + escaped_val + "'" + trailing
                    break

        CONFIG_PY_PATH.write_text("\n".join(lines), encoding="utf-8")
    except Exception as ex:
        try:
            from helpers import log_warn
            log_warn("CONFIG_WRITER", f"Gagal update config.py: {ex}")
        except Exception:
            pass


def clear_primary_account(panel_key: str) -> bool:
    if panel_key not in PANELS:
        return False
    panel     = PANELS[panel_key]
    auth_type = panel_auth_type(panel_key)

    if auth_type == "api_key":
        panel["apiKey"] = ""
        _save_primary_to_file(panel_key, {"apiKey": ""})
    elif auth_type == "email_pass":
        panel["email"] = ""
        panel["pass"]  = ""
        _save_primary_to_file(panel_key, {"email": "", "pass": ""})
    else:
        panel["user"] = ""
        panel["pass"] = ""
        _save_primary_to_file(panel_key, {"user": "", "pass": ""})
    return True


def is_panel_enabled(key: str) -> bool:
    from database import is_panel_enabled as _db_check
    return _db_check(key)


def set_panel_enabled(key: str, enabled: bool) -> None:
    from database import set_panel_enabled as _db_set
    _db_set(key, enabled)
