from __future__ import annotations

import asyncio
import os
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Tuple

from telegram import InputFile, Update
from telegram.ext import ContextTypes

from helpers import is_owner


BACKUP_EMOJI_ID = "6206188632747808299"
PROJECT_ROOT = Path(__file__).resolve().parent
BACKUP_FILE_PREFIX = "LUANYI_ALL_BOT"

# Runtime caches and generated archives should not be copied into a backup.
EXCLUDED_DIR_NAMES = {
    "__pycache__",
    ".git",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "node_modules",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def _should_include(path: Path, archive_path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    if path == archive_path:
        return False
    if any(part in EXCLUDED_DIR_NAMES for part in path.relative_to(PROJECT_ROOT).parts):
        return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    if path.name.startswith(BACKUP_FILE_PREFIX) and path.suffix.lower() == ".zip":
        return False
    return True


def create_backup_archive() -> Tuple[Path, int, int]:
    """Create a temporary ZIP containing the current project source and data."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    archive_path = Path(tempfile.gettempdir()) / f"{BACKUP_FILE_PREFIX}{timestamp}.zip"
    files_added = 0
    bytes_added = 0

    with zipfile.ZipFile(
        archive_path,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for root, dirnames, filenames in os.walk(PROJECT_ROOT):
            dirnames[:] = sorted(
                name for name in dirnames if name not in EXCLUDED_DIR_NAMES
            )
            for filename in sorted(filenames):
                path = Path(root) / filename
                if not _should_include(path, archive_path):
                    continue
                relative_name = path.relative_to(PROJECT_ROOT).as_posix()
                archive.write(path, arcname=relative_name)
                files_added += 1
                bytes_added += path.stat().st_size

    return archive_path, files_added, bytes_added


async def backup_all_files(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner-only callback that builds and sends the project backup."""
    query = update.callback_query
    if query is None:
        return

    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return

    await query.answer("Membuat backup...")
    status_message = query.message
    if status_message is None:
        return

    try:
        await status_message.edit_text("⏳ <b>Backup sedang dibuat...</b>", parse_mode="HTML")
        archive_path, files_added, bytes_added = await asyncio.to_thread(
            create_backup_archive
        )
        size_mb = bytes_added / (1024 * 1024)
        caption = (
            "✅ <b>Backup semua file berhasil</b>\n"
            f"Nama: <code>{archive_path.name}</code>\n"
            f"File: <code>{files_added}</code>\n"
            f"Ukuran sumber: <code>{size_mb:.2f} MB</code>"
        )
        with archive_path.open("rb") as archive_file:
            await status_message.reply_document(
                document=InputFile(archive_file, filename=archive_path.name),
                caption=caption,
                parse_mode="HTML",
            )
        await status_message.edit_text(
            "✅ <b>Backup selesai dan sudah dikirim.</b>",
            parse_mode="HTML",
        )
    except Exception:
        await status_message.edit_text(
            "❌ <b>Backup gagal dibuat.</b>\nCoba lagi beberapa saat kemudian.",
            parse_mode="HTML",
        )
        raise
    finally:
        if "archive_path" in locals():
            archive_path.unlink(missing_ok=True)