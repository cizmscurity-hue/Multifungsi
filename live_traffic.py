import time
from collections import deque
from datetime import datetime, timezone

_MAX_ENTRIES = 5000
_traffic: deque = deque(maxlen=_MAX_ENTRIES)

_MEDAL  = [
    '<tg-emoji emoji-id="5440539497383087970">🥇</tg-emoji>',
    '<tg-emoji emoji-id="5447203607294265305">🥈</tg-emoji>',
    '<tg-emoji emoji-id="5453902265922376865">🥉</tg-emoji>',
]
_CHECK  = '✅'
_GREEN  = '🟢'
_YELLOW = '🟡'


def record_sms(phone: str, message: str) -> None:
    """Call this once per dispatched OTP SMS."""
    try:
        from helpers import get_country_info, get_service_info
        import re as _re
        country = get_country_info(phone)
        service = get_service_info(message)
        _traffic.append({
            'ts':       time.time(),
            'phone':    _re.sub(r'\D', '', phone),
            'message':  message,
            'country':  country['code'],
            'flag':     country['flag'],
            'emoji_id': country['emoji_id'],
            'svc_tag':  service['tag'],
            'svc_icon': service['icon'],
        })
    except Exception:
        pass


def get_recent_otp(phone_raw: str, minutes: int = 5) -> list:

    import re as _re
    clean   = _re.sub(r'\D', '', phone_raw)
    cutoff  = time.time() - minutes * 60
    results = [
        e for e in _traffic
        if e.get('phone') == clean and e['ts'] >= cutoff and e.get('message')
    ]
    results.sort(key=lambda x: x['ts'], reverse=True)
    return results


def _window(minutes: int) -> list:
    cutoff = time.time() - minutes * 60
    return [e for e in _traffic if e['ts'] >= cutoff]


def get_stats(minutes: int = 30) -> tuple:

    entries = _window(minutes)
    total   = len(entries)
    if not total:
        return [], 0

    counts: dict = {}
    for e in entries:
        key = (e['country'], e['flag'], e['emoji_id'], e['svc_tag'], e['svc_icon'])
        counts[key] = counts.get(key, 0) + 1

    ranked = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    result = []
    for (country, flag, emoji_id, svc_tag, svc_icon), count in ranked:
        result.append({
            'country':  country,
            'flag':     flag,
            'emoji_id': emoji_id,
            'svc_tag':  svc_tag,
            'svc_icon': svc_icon,
            'count':    count,
            'pct':      count / total * 100,
        })
    return result, total


def _flag_tag(row: dict) -> str:
    eid  = row['emoji_id']
    flag = row['flag']
    if eid and eid != '5436113877181941026':
        return f'<tg-emoji emoji-id="{eid}">{flag}</tg-emoji>'
    return flag


def _bar(pct: float, top_pct: float, width: int = 10) -> str:
    if top_pct <= 0:
        return '░' * width
    filled = max(0, min(width, round(pct / top_pct * width)))
    return '▓' * filled + '░' * (width - filled)


def _dot(pct: float) -> str:
    if pct >= 20:
        return _CHECK
    if pct >= 5:
        return _GREEN
    return _YELLOW


def format_live_traffic(minutes: int = 30, max_rows: int = 12) -> str:
    stats, total = get_stats(minutes)
    now_str = datetime.now(timezone.utc).strftime('%H:%M')

    thunder = '<tg-emoji emoji-id="5224607267797606837">⚡</tg-emoji>'
    header  = f'{thunder} <b>Live Traffic — {minutes} Min</b>'

    if not stats:
        return (
            f'{header}\n\n'
            f'<i>Belum ada SMS dalam {minutes} menit terakhir.</i>\n\n'
            f'<code>{now_str} UTC</code>'
        )

    top_pct = stats[0]['pct']
    lines   = [header, '─' * 26]

    for i, row in enumerate(stats[:max_rows]):
        rank   = _MEDAL[i] if i < 3 else f'<b>{i + 1}.</b>'
        flag   = _flag_tag(row)
        icon   = row['svc_icon']
        bar    = _bar(row['pct'], top_pct)
        pct_s  = f"{row['pct']:5.1f}%"
        dot    = _dot(row['pct'])
        name   = row['country'].title()

        lines.append(
            f"{rank} {flag} {name} {icon}  "
            f"<code>{bar}</code>  {pct_s} {dot}"
        )

    lines.append('')
    lines.append(f'📊 <b>{total}</b> SMS  •  <code>{now_str} UTC</code>')
    return '\n'.join(lines)
