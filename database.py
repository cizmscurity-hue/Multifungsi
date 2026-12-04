import json
import sqlite3
import threading
from pathlib import Path
from typing import List, Optional, Set

_BASE        = Path("database")
_SQLITE_PATH = "numbers.db"
_BASE.mkdir(exist_ok=True)

_sqlite_conn: Optional[sqlite3.Connection] = None
_sqlite_lock = threading.Lock()


_emoji_cache:  Optional[bool] = None   
_panel_cache:  dict           = {}


def _get_db() -> sqlite3.Connection:
    global _sqlite_conn
    if _sqlite_conn is None:
        with _sqlite_lock:
            if _sqlite_conn is None:
                conn = sqlite3.connect(_SQLITE_PATH, check_same_thread=False, timeout=60)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("PRAGMA cache_size=-64000")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.execute("PRAGMA busy_timeout=5000")
                _sqlite_conn = conn
                _init_sqlite()
                _patch_sqlite()
    return _sqlite_conn


def _init_sqlite():
    _sqlite_conn.executescript("""
        -- Emoji setting (mirror referensi: settings table)
        CREATE TABLE IF NOT EXISTS settings
            (id INTEGER PRIMARY KEY, use_premium_emoji INTEGER DEFAULT 1);
        INSERT OR IGNORE INTO settings (id, use_premium_emoji) VALUES (1, 1);

        -- Pool nomor
        CREATE TABLE IF NOT EXISTS pool_numbers
            (number TEXT NOT NULL, country_name TEXT, country_iso TEXT,
             flag TEXT, service TEXT, rate TEXT DEFAULT '0',
             is_assigned INTEGER DEFAULT 0, otp_count INTEGER DEFAULT 0,
             PRIMARY KEY (number, service));

        -- Assignment nomor ke user
        CREATE TABLE IF NOT EXISTS user_assignments
            (user_id TEXT, number TEXT, service TEXT,
             rate TEXT DEFAULT '0', assigned_at DATETIME DEFAULT CURRENT_TIMESTAMP);

        -- State mesin per user (mirror referensi: user_states table)
        CREATE TABLE IF NOT EXISTS user_states
            (user_id TEXT PRIMARY KEY, state_json TEXT,
             updated_at DATETIME DEFAULT CURRENT_TIMESTAMP);

        -- Panel dinonaktifkan (mirror referensi: panel_disabled table)
        CREATE TABLE IF NOT EXISTS panel_disabled
            (panel_key TEXT PRIMARY KEY, disabled_at DATETIME DEFAULT CURRENT_TIMESTAMP);

        -- Indexes
        CREATE INDEX IF NOT EXISTS idx_pool_svc_iso
            ON pool_numbers(service, country_iso);
        CREATE INDEX IF NOT EXISTS idx_pool_assigned
            ON pool_numbers(is_assigned, otp_count);
        CREATE INDEX IF NOT EXISTS idx_ua_user
            ON user_assignments(user_id, service);
    """)
    _sqlite_conn.commit()


def _patch_sqlite():
    patches = [
        "ALTER TABLE pool_numbers ADD COLUMN otp_count INTEGER DEFAULT 0",
        "ALTER TABLE user_assignments ADD COLUMN rate TEXT DEFAULT '0'",
        "ALTER TABLE user_assignments ADD COLUMN assigned_at DATETIME DEFAULT CURRENT_TIMESTAMP",
        "ALTER TABLE settings ADD COLUMN autodelete_seconds INTEGER DEFAULT 0",
    ]
    for sql in patches:
        try:
            _sqlite_conn.execute(sql)
        except sqlite3.OperationalError:
            pass
    _sqlite_conn.commit()


def _execute(query: str, params=()):
    db = _get_db()
    with _sqlite_lock:
        try:
            cur = db.execute(query, params)
            db.commit()
            return cur
        except Exception as exc:
            print(f"[DB] Error: {exc}  SQL: {query[:80]}")
            return None


def _fetchone(query: str, params=()):
    db = _get_db()
    with _sqlite_lock:
        try:
            row = db.execute(query, params).fetchone()
            return dict(row) if row else None
        except Exception as exc:
            print(f"[DB] fetchone error: {exc}")
            return None


def _fetchall(query: str, params=()):
    db = _get_db()
    with _sqlite_lock:
        try:
            rows = db.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        except Exception as exc:
            print(f"[DB] fetchall error: {exc}")
            return []


def get_emoji_setting() -> bool:
    global _emoji_cache
    if _emoji_cache is not None:
        return _emoji_cache
    row = _fetchone("SELECT use_premium_emoji FROM settings WHERE id = 1")
    _emoji_cache = bool(row["use_premium_emoji"]) if row else True
    return _emoji_cache


def get_autodelete_seconds() -> int:
    """Return durasi auto-delete pesan OTP di grup (detik). 0 = nonaktif."""
    row = _fetchone("SELECT autodelete_seconds FROM settings WHERE id = 1")
    if not row or row.get("autodelete_seconds") is None:
        return 0
    return max(0, int(row["autodelete_seconds"]))


def set_autodelete_seconds(val: int) -> None:
    """Set durasi auto-delete. Nilai 0 = nonaktif."""
    _execute(
        "UPDATE settings SET autodelete_seconds = ? WHERE id = 1",
        (max(0, int(val)),)
    )


def toggle_emoji_setting() -> bool:
    global _emoji_cache
    cur = get_emoji_setting()
    new_val = 0 if cur else 1
    _execute("UPDATE settings SET use_premium_emoji = ? WHERE id = 1", (new_val,))
    _emoji_cache = bool(new_val)
    return _emoji_cache


def load_user_states() -> dict:
    """Load semua user states dari SQLite saat startup."""
    rows = _fetchall("SELECT user_id, state_json FROM user_states")
    out = {}
    for r in rows:
        try:
            out[int(r["user_id"])] = json.loads(r["state_json"])
        except Exception:
            pass
    return out


def save_user_state(user_id: int, state: dict) -> None:
    _execute(
        "INSERT OR REPLACE INTO user_states (user_id, state_json, updated_at) "
        "VALUES (?, ?, CURRENT_TIMESTAMP)",
        (str(user_id), json.dumps(state))
    )


def delete_user_state(user_id: int) -> None:
    _execute("DELETE FROM user_states WHERE user_id = ?", (str(user_id),))


def is_panel_enabled(key: str) -> bool:
    key = key.lower()
    if key in _panel_cache:
        return _panel_cache[key]
    row = _fetchone("SELECT panel_key FROM panel_disabled WHERE panel_key = ?", (key,))
    _panel_cache[key] = (row is None)
    return _panel_cache[key]


def set_panel_enabled(key: str, enabled: bool) -> None:
    key = key.lower()
    if enabled:
        _execute("DELETE FROM panel_disabled WHERE panel_key = ?", (key,))
    else:
        _execute("INSERT OR IGNORE INTO panel_disabled (panel_key) VALUES (?)", (key,))
    _panel_cache[key] = enabled


def get_disabled_panels() -> List[str]:
    rows = _fetchall("SELECT panel_key FROM panel_disabled")
    return [r["panel_key"] for r in rows]


def pool_insert_numbers(numbers: list, country_name: str, country_iso: str,
                        flag: str, service: str, rate: str = "0"):
    db = _get_db()
    with _sqlite_lock:
        try:
            db.executemany(
                "INSERT OR IGNORE INTO pool_numbers "
                "(number, country_name, country_iso, flag, service, rate) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(n, country_name, country_iso, flag, service.upper(), rate)
                 for n in numbers]
            )
            db.commit()
        except Exception as exc:
            print(f"[DB] pool_insert error: {exc}")


def pool_get_services() -> List[dict]:
    return _fetchall(
        "SELECT UPPER(service) as service, COUNT(*) as count "
        "FROM pool_numbers WHERE is_assigned = 0 AND otp_count < 2 "
        "GROUP BY UPPER(service) ORDER BY service"
    )


def pool_get_countries(service: str) -> List[dict]:
    return _fetchall(
        "SELECT country_iso, country_name, COUNT(*) as count "
        "FROM pool_numbers WHERE UPPER(service) = ? "
        "AND is_assigned = 0 AND otp_count < 2 "
        "GROUP BY country_iso, country_name ORDER BY country_name",
        (service.upper(),)
    )


def pool_search_countries(service: str, keyword: str) -> List[dict]:
    return _fetchall(
        "SELECT country_iso, country_name, COUNT(*) as count "
        "FROM pool_numbers WHERE UPPER(service) = ? "
        "AND is_assigned = 0 AND otp_count < 2 "
        "AND LOWER(country_name) LIKE ? "
        "GROUP BY country_iso, country_name ORDER BY country_name",
        (service.upper(), f"%{keyword.lower()}%")
    )


def pool_assign_numbers(user_id: int, country_iso: str, service: str,
                        exclude: list = None, limit: int = 5) -> List[dict]:
    """
    Assign nomor dari pool ke user. Mirror logika referensi JS.
    Exclude: daftar nomor yang sudah pernah ditampilkan ke user ini.
    """
    db = _get_db()
    with _sqlite_lock:
        try:
            svc = service.upper()
            uid = str(user_id)
            ex  = list(set(exclude)) if exclude else []

            if ex:
                ph  = ",".join("?" * len(ex))
                sql = (
                    f"SELECT number, rate FROM pool_numbers "
                    f"WHERE country_iso = ? AND UPPER(service) = ? "
                    f"AND is_assigned = 0 AND otp_count < 2 "
                    f"AND number NOT IN (SELECT number FROM user_assignments "
                    f"  WHERE user_id = ? AND UPPER(service) = ?) "
                    f"AND number NOT IN ({ph}) "
                    f"ORDER BY otp_count ASC, rowid DESC LIMIT ?"
                )
                params = [country_iso, svc, uid, svc] + ex + [limit]
            else:
                sql = (
                    "SELECT number, rate FROM pool_numbers "
                    "WHERE country_iso = ? AND UPPER(service) = ? "
                    "AND is_assigned = 0 AND otp_count < 2 "
                    "AND number NOT IN (SELECT number FROM user_assignments "
                    "  WHERE user_id = ? AND UPPER(service) = ?) "
                    "ORDER BY otp_count ASC, rowid DESC LIMIT ?"
                )
                params = [country_iso, svc, uid, svc, limit]

            rows = db.execute(sql, params).fetchall()
            nums = [dict(r) for r in rows]

            if nums:
                db.executemany(
                    "UPDATE pool_numbers SET is_assigned = 1 "
                    "WHERE number = ? AND UPPER(service) = ?",
                    [(n["number"], svc) for n in nums]
                )
                db.executemany(
                    "INSERT INTO user_assignments (user_id, number, service, rate, assigned_at) "
                    "VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
                    [(uid, n["number"], svc, n.get("rate", "0")) for n in nums]
                )
                db.commit()
            return nums
        except Exception as exc:
            print(f"[DB] pool_assign error: {exc}")
            return []


def pool_release_user_numbers(user_id: int, service: str) -> List[str]:
    db = _get_db()
    with _sqlite_lock:
        try:
            uid = str(user_id)
            svc = service.upper()
            held = db.execute(
                "SELECT number FROM user_assignments WHERE user_id = ? AND UPPER(service) = ?",
                (uid, svc)
            ).fetchall()
            nums = [r["number"] for r in held]
            if nums:
                db.executemany(
                    "UPDATE pool_numbers SET is_assigned = 0 "
                    "WHERE number = ? AND UPPER(service) = ?",
                    [(n, svc) for n in nums]
                )
            db.execute(
                "DELETE FROM user_assignments WHERE user_id = ? AND UPPER(service) = ?",
                (uid, svc)
            )
            db.commit()
            return nums
        except Exception as exc:
            print(f"[DB] pool_release error: {exc}")
            return []


def pool_increment_otp(number: str, service: str):
    db = _get_db()
    with _sqlite_lock:
        try:
            svc = service.upper()
            db.execute(
                "UPDATE pool_numbers SET otp_count = otp_count + 1, is_assigned = 0 "
                "WHERE number = ? AND UPPER(service) = ?",
                (number, svc)
            )
            db.execute(
                "DELETE FROM user_assignments WHERE number = ? AND UPPER(service) = ?",
                (number, svc)
            )
            db.commit()
        except Exception as exc:
            print(f"[DB] pool_increment error: {exc}")


def pool_delete_service(service: str):
    _execute("DELETE FROM pool_numbers WHERE UPPER(service) = ?", (service.upper(),))


def pool_delete_country(service: str, country_iso: str):
    _execute(
        "DELETE FROM pool_numbers WHERE UPPER(service) = ? AND country_iso = ?",
        (service.upper(), country_iso)
    )


def pool_delete_all():
    _execute("DELETE FROM pool_numbers")
    _execute("DELETE FROM user_assignments")



class Database:
    BASE_DIR = Path("database")

    _history_cache: set  = set()
    _history_dirty: bool = False
    _cache_loaded:  bool = False
    _cache_lock = threading.Lock()

    @classmethod
    def init_db(cls):
        cls.BASE_DIR.mkdir(exist_ok=True)
        defaults = {
            "groups.json":      {"groups": []},
            "sms_history.json": [],
        }
        for fname, content in defaults.items():
            p = cls.BASE_DIR / fname
            if not p.exists():
                p.write_text(json.dumps(content, indent=2, ensure_ascii=False))
        cls._load_history_cache()
        # Inisialisasi SQLite
        _get_db()

    @classmethod
    def _load_history_cache(cls):
        p = cls.BASE_DIR / "sms_history.json"
        try:
            data = json.loads(p.read_text())
            with cls._cache_lock:
                cls._history_cache = set(data) if isinstance(data, list) else set()
                cls._cache_loaded  = True
        except Exception:
            with cls._cache_lock:
                cls._history_cache = set()
                cls._cache_loaded  = True

    @classmethod
    def flush_history(cls):
        with cls._cache_lock:
            if not cls._history_dirty:
                return
            history_list = list(cls._history_cache)
            if len(history_list) > 2000:
                history_list = history_list[-2000:]
                cls._history_cache = set(history_list)
            cls._history_dirty = False
        p = cls.BASE_DIR / "sms_history.json"
        p.write_text(json.dumps(history_list, indent=2, ensure_ascii=False))

    @classmethod
    def is_seen(cls, sms_id: str) -> bool:
        with cls._cache_lock:
            return sms_id in cls._history_cache

    @classmethod
    def mark_seen(cls, sms_id: str):
        with cls._cache_lock:
            cls._history_cache.add(sms_id)
            cls._history_dirty = True

    @classmethod
    def check_and_mark(cls, sms_id: str) -> bool:
        with cls._cache_lock:
            if sms_id in cls._history_cache:
                return True
            cls._history_cache.add(sms_id)
            cls._history_dirty = True
        return False

    @classmethod
    def load_groups(cls) -> List[str]:
        p = cls.BASE_DIR / "groups.json"
        try:
            return json.loads(p.read_text()).get("groups", [])
        except Exception:
            return []

    @classmethod
    def save_groups(cls, groups: List[str]):
        p = cls.BASE_DIR / "groups.json"
        p.write_text(json.dumps({"groups": groups}, indent=2, ensure_ascii=False))

    @classmethod
    def add_group(cls, gid: str) -> bool:
        groups = cls.load_groups()
        if gid not in groups:
            groups.append(gid)
            cls.save_groups(groups)
            return True
        return False

    @classmethod
    def remove_group(cls, gid: str) -> bool:
        groups = cls.load_groups()
        if gid in groups:
            groups.remove(gid)
            cls.save_groups(groups)
            return True
        return False
