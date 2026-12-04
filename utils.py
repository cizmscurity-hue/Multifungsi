import re
import json
import requests
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
from bs4 import BeautifulSoup

TIMEOUT_LOGIN = 25
TIMEOUT_DATA  = 10
BASE_UA       = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
_DEFAULT_SESSKEY = 'Q05RR0FQUUZCUg=='


def _date_str(offset: int = 0) -> str:
    d = datetime.now(timezone.utc) + timedelta(days=offset)
    return d.strftime('%Y-%m-%d')

def _ts() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def url_origin(url: str) -> str:
    try:
        u = urlparse(url)
        return f"{u.scheme}://{u.netloc}"
    except Exception:
        return url


def is_login_url(loc: str) -> bool:
    if not loc:
        return True
    stripped = loc.lstrip('./')
    if not stripped:
        return True
    if loc.startswith('../') or loc == '..':
        return True
    if re.match(r'^(agent|client|test|reseller|dialer)(/|$)', stripped, re.I):
        return False
    l = re.sub(r'https?://[^/]+', '', loc).lower()
    return not l or l == '/' or bool(re.search(r'/(login|sign-?in|signin)\b', l))


def detect_type(location: str, default: str = 'client') -> str:
    loc = (location or '').lstrip('./').lower()
    if 'agent' in loc:    return 'agent'
    if 'client' in loc:   return 'client'
    if 'reseller' in loc: return 'reseller'
    if 'dialer' in loc:   return 'dialer'
    if 'test' in loc:     return 'test'
    return default


def payload7(d1: int = -2, d2: int = 1) -> str:
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    p  = (f"fdate1={f1}&fdate2={f2}&frange=&fnum=&fcli=&fgdate=&fgmonth=&fgrange=&fgnumber=&fgcli=&fg=0"
          f"&sEcho=1&iColumns=7&sColumns=%2C%2C%2C%2C%2C%2C"
          f"&iDisplayStart=0&iDisplayLength=100")
    for i in range(7):
        p += f"&mDataProp_{i}={i}&sSearch_{i}=&bRegex_{i}=false&bSearchable_{i}=true&bSortable_{i}={'false' if i==6 else 'true'}"
    return p + f"&sSearch=&bRegex=false&iSortCol_0=0&sSortDir_0=desc&iSortingCols=1&_={t}"


def payload9(d1: int = -2, d2: int = 1) -> str:
    """9-col DataTable payload for agent panels — matches JS _payload9."""
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    p  = (f"fdate1={f1}&fdate2={f2}&frange=&fclient=&fnum=&fcli=&fgdate=&fgmonth=&fgrange=&fgclient=&fgnumber=&fgcli=&fg=0"
          f"&sEcho=1&iColumns=9&sColumns=%2C%2C%2C%2C%2C%2C%2C%2C"
          f"&iDisplayStart=0&iDisplayLength=100")
    for i in range(9):
        p += f"&mDataProp_{i}={i}&sSearch_{i}=&bRegex_{i}=false&bSearchable_{i}=true&bSortable_{i}={'false' if i==8 else 'true'}"
    return p + f"&sSearch=&bRegex=false&iSortCol_0=0&sSortDir_0=desc&iSortingCols=1&_={t}"


def payload_with_sesskey(sesskey: str, cols: int = 7, d1: int = -2, d2: int = 1) -> str:
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    if cols == 9:
        p = (f"fdate1={f1}&fdate2={f2}&frange=&fclient=&fnum=&fcli=&fgdate=&fgmonth=&fgrange=&fgclient=&fgnumber=&fgcli=&fg=0"
             f"&sesskey={sesskey}&sEcho=1&iColumns=9&sColumns=%2C%2C%2C%2C%2C%2C%2C%2C"
             f"&iDisplayStart=0&iDisplayLength=100")
        for i in range(9):
            p += f"&mDataProp_{i}={i}&sSearch_{i}=&bRegex_{i}=false&bSearchable_{i}=true&bSortable_{i}={'false' if i==8 else 'true'}"
    else:
        p = (f"fdate1={f1}&fdate2={f2}&frange=&fnum=&fcli=&fgdate=&fgmonth=&fgrange=&fgnumber=&fgcli=&fg=0"
             f"&sesskey={sesskey}&sEcho=1&iColumns=7&sColumns=%2C%2C%2C%2C%2C%2C"
             f"&iDisplayStart=0&iDisplayLength=100")
        for i in range(7):
            p += f"&mDataProp_{i}={i}&sSearch_{i}=&bRegex_{i}=false&bSearchable_{i}=true&bSortable_{i}=true"
    return p + f"&sSearch=&bRegex=false&iSortCol_0=0&sSortDir_0=desc&iSortingCols=1&_={t}"


def payload_with_csstr(csstr: str, d1: int = -2, d2: int = 1) -> str:
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    p  = (f"fdate1={f1}&fdate2={f2}&frange=&fclient=&fnum=&fcli=&fgdate=&fgmonth=&fgrange=&fgclient=&fgnumber=&fgcli=&fg=0"
          f"&csstr={csstr}&sEcho=1&iColumns=9&sColumns=%2C%2C%2C%2C%2C%2C%2C%2C"
          f"&iDisplayStart=0&iDisplayLength=100")
    for i in range(9):
        p += f"&mDataProp_{i}={i}&sSearch_{i}=&bRegex_{i}=false&bSearchable_{i}=true&bSortable_{i}={'false' if i==8 else 'true'}"
    return p + f"&sSearch=&bRegex=false&iSortCol_0=0&sSortDir_0=desc&iSortingCols=1&_={t}"


def payload_marko(d1: int = -2, d2: int = 1) -> str:
    """MARKO: adds date1/date2 alongside fdate1/fdate2."""
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    p  = (f"date1={f1}&date2={f2}&fdate1={f1}&fdate2={f2}"
          f"&frange=&fcli=&fgdate=&fgmonth=&fgrange=&fgnumber=&fgcli=&fg=0"
          f"&sEcho=1&iColumns=7&sColumns=%2C%2C%2C%2C%2C%2C"
          f"&iDisplayStart=0&iDisplayLength=50")
    for i in range(7):
        p += f"&mDataProp_{i}={i}&sSearch_{i}=&bRegex_{i}=false&bSearchable_{i}=true&bSortable_{i}=true"
    return p + f"&sSearch=&bRegex=false&iSortCol_0=0&sSortDir_0=desc&iSortingCols=1&_={t}"


def payload_purple(d1: int = -1, d2: int = 0) -> str:
    f1 = requests.utils.quote(f"{_date_str(d1)} 00:00:00")
    f2 = requests.utils.quote(f"{_date_str(d2)} 23:59:59")
    t  = _ts()
    return (f"fdate1={f1}&fdate2={f2}&frange=&fclient=&fnum=&fcli=&fg=0"
            f"&sEcho=1&iDisplayStart=0&iDisplayLength=1000"
            f"&iSortCol_0=0&sSortDir_0=desc&_={t}")


def payload_basha() -> str:
    cols = ['country_iso_name','destination_number','source_number','message_text',
            'message_count','client_revenue','payment_term','timeStamp']
    parts = []
    for i, c in enumerate(cols):
        parts.append(f"columns%5B{i}%5D%5Bdata%5D={c}&columns%5B{i}%5D%5Bname%5D={c}")
    return f"draw=1&{'&'.join(parts)}&order%5B0%5D%5Bcolumn%5D=7&order%5B0%5D%5Bdir%5D=desc&start=0&length=100&search%5Bvalue%5D=&_={_ts()}"


def payload_npanel(sesskey: str, d1: int = -2, d2: int = 1) -> str:
    return payload_with_sesskey(sesskey, cols=7, d1=d1, d2=d2)

def payload_konekta(sesskey: str, d1: int = -2, d2: int = 1) -> str:
    return payload_with_sesskey(sesskey, cols=9, d1=d1, d2=d2)

def build_dt_payload(cols: int, token_key: str = "", token_val: str = "", date_offset: int = 2) -> str:
    if token_key and token_val:
        if cols == 9:
            return payload_with_sesskey(token_val, cols=9)
        return payload_with_sesskey(token_val, cols=7)
    return payload9() if cols == 9 else payload7()

def build_dt_payload_konekta(cols: int, sesskey: str) -> str:
    return payload_with_sesskey(sesskey, cols=9)


def login_captcha(session: requests.Session, base: str, login_path: str, signin_path: str,
                  user: str, pwd: str, origin: str = None) -> dict:
    base   = base.rstrip('/')
    origin = origin or url_origin(base)
    try:
        r = session.get(f"{base}{login_path}", timeout=TIMEOUT_LOGIN, allow_redirects=True,
                        headers={'User-Agent': BASE_UA, 'Accept': 'text/html,*/*;q=0.8'})
                        
        plain = re.sub(r'<[^>]+>', '', r.text or '')
        cm = (re.search(r'(?:What is)?\s*(\d+)\s*\+\s*(\d+)\s*=?\s*\?', plain, re.I)
              or re.search(r'(\d+)\s*\+\s*(\d+)', plain))
        captcha = str(int(cm.group(1)) + int(cm.group(2))) if cm else '0'

        soup    = BeautifulSoup(r.text, 'html.parser')
        payload = {}
        for inp in soup.find_all('input', type='hidden'):
            name = inp.get('name', '')
            if name:
                payload[name] = inp.get('value', '') or ''
        payload['username'] = user
        payload['password'] = pwd
        payload['capt']     = captcha

        r2 = session.post(
            f"{base}{signin_path}", data=payload,
            headers={
                'Content-Type': 'application/x-www-form-urlencoded',
                'User-Agent':   BASE_UA,
                'Origin':       origin,
                'Referer':      f"{base}{login_path}",
            },
            allow_redirects=False, timeout=TIMEOUT_LOGIN,
        )

        loc = r2.headers.get('Location', '')
        has_session = any(k in session.cookies for k in ('session', 'PHPSESSID', 'rez_sms_session'))
        ok = (r2.status_code in (301, 302, 303, 307, 308)) or has_session

        if ok:
            if r2.status_code in (301, 302, 303, 307, 308) and is_login_url(loc):
                return {'ok': False, 'location': ''}
            return {'ok': True, 'location': loc}
        return {'ok': False, 'location': ''}

    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
        return {'ok': False, 'transient': True, 'location': ''}


def fetch_cdr(session: requests.Session, url: str, referer: str,
              timeout: int = TIMEOUT_DATA) -> tuple:
    headers = {
        'User-Agent':       BASE_UA,
        'Accept':           'application/json, text/javascript, */*; q=0.01',
        'X-Requested-With': 'XMLHttpRequest',
        'Referer':          referer,
    }
    try:
        r = session.get(url, headers=headers, timeout=timeout, allow_redirects=False)

        if r.status_code == 302:
            return (None, is_login_url(r.headers.get('Location', '')))

        if r.status_code != 200:
            return (None, False)

        text = r.text or ''
        if re.search(r'<html', text, re.I):
            expired = bool(re.search(r"type=[\"']password[\"']|name=[\"']password[\"']", text, re.I))
            return (None, expired)

        if 'Refresh must be done' in text:
            return (None, True)

        try:
            data = r.json()
        except Exception:
            return (None, False)

        if isinstance(data, dict) and 'Refresh must be done' in str(data):
            return (None, True)

        rows = None
        if isinstance(data, dict):
            rows = data.get('aaData') or data.get('data')
        elif isinstance(data, list):
            rows = data

        return (rows, False)

    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
        return (None, False)


def fetch_sesskey(session: requests.Session, url: str,
                  default: str = _DEFAULT_SESSKEY) -> tuple:
    try:
        r = session.get(url, timeout=TIMEOUT_DATA, allow_redirects=False,
                        headers={'User-Agent': BASE_UA})
        if r.status_code == 302:
            return default, is_login_url(r.headers.get('Location', ''))
        if r.status_code != 200:
            return default, False
        m = re.search(r"sesskey=['\"]?([^&'\">\s]+)", r.text or '')
        return (m.group(1) if m else default), False
    except Exception:
        return default, False


def warmup(session: requests.Session, *urls):
    for url in urls:
        try:
            session.get(url, timeout=TIMEOUT_DATA, allow_redirects=False,
                        headers={'User-Agent': BASE_UA})
        except Exception:
            pass


_YEAR_NOW  = str(datetime.now().year)
_YEAR_PREV = str(datetime.now().year - 1)
_JUNK      = {'SMS', '0', '$', '#', '-', '.', 'N/A', 'null', 'None', '', ' '}


def parse_row7(row: list) -> dict | None:
    try:
        number = str(row[2] if len(row) > 2 else '').strip()
        sender = str(row[3] if len(row) > 3 else '').strip()
        rawMsg = re.sub(r'<[^>]+>', '', str(row[4] if len(row) > 4 else '')).strip()
        return _make_sms(number, sender, rawMsg)
    except Exception:
        return None


def parse_row9(row: list) -> dict | None:
    try:
        number = str(row[2] if len(row) > 2 else '').strip()
        sender = str(row[3] if len(row) > 3 else '').strip().upper() or 'UN'
        rawMsg = re.sub(r'<[^>]+>', '', str(row[5] if len(row) > 5 else '')).strip()
        if not rawMsg or rawMsg in _JUNK:
            fb = next(
                (x for x in row if isinstance(x, str) and len(x) > 10
                 and re.search(r'\d', x)
                 and _YEAR_NOW + '-' not in x and _YEAR_PREV + '-' not in x),
                ''
            )
            if fb:
                rawMsg = re.sub(r'<[^>]+>', '', fb).strip()
        return _make_sms(number, sender, rawMsg)
    except Exception:
        return None


def parse_purple(row: list) -> dict | None:
    try:
        if not isinstance(row, list) or len(row) < 4:
            return None
        number = str(row[2] or '').strip()
        sender = str(row[3] or '').strip()
        rawMsg = re.sub(r'<[^>]+>', '', str(row[7] if len(row) > 7 else '').strip())
        if not rawMsg and len(row) > 10:
            rawMsg = re.sub(r'<[^>]+>', '', str(row[10] or '').strip())
        if not rawMsg:
            rawMsg = next(
                (re.sub(r'<[^>]+>', '', x).strip()
                 for x in row if isinstance(x, str) and len(x) > 5
                 and re.search(r'\d{3,}', x) and '-20' not in x and '/20' not in x),
                ''
            )
        if not rawMsg or not number or number == '0' or len(number) < 5:
            return None
        return _make_sms(number, sender, rawMsg)
    except Exception:
        return None


def _make_sms(number: str, sender: str, raw_msg: str) -> dict | None:
    from helpers import extract_otp
    if not number or not raw_msg or number == '0':
        return None
    clean = raw_msg.replace('\n', ' ').strip()
    if clean in _JUNK:
        return None
    if len([c for c in clean if c.isalnum()]) < 3:
        return None
    otp = extract_otp(clean)
    return {'phone': number, 'sender': sender, 'message': clean, 'otp': otp}


def new_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({'User-Agent': BASE_UA})
    return s

def solve_math_captcha(html: str) -> str:
    m = re.search(r'(\d+)\s*\+\s*(\d+)', re.sub(r'<[^>]+>', '', html or ''))
    return str(int(m.group(1)) + int(m.group(2))) if m else '0'

def extract_hidden_inputs(html: str) -> dict:
    soup = BeautifulSoup(html or '', 'html.parser')
    return {t.get('name', ''): t.get('value', '') or ''
            for t in soup.find_all('input', type='hidden') if t.get('name')}

def ns_get(session, url, referer=None):
    hdrs = {'Accept': 'application/json, text/javascript, */*; q=0.01',
            'X-Requested-With': 'XMLHttpRequest'}
    if referer:
        hdrs['Referer'] = referer
    return session.get(url, headers=hdrs, timeout=TIMEOUT_DATA, allow_redirects=False)

def is_session_expired(r) -> bool:
    if r.status_code in (301, 302, 303):
        return True
    text = (r.text or '')
    if 'Refresh must be done' in text:
        return True
    if re.search(r'<html', text, re.I):
        return bool(re.search(r"type=[\"']password[\"']|name=[\"']password[\"']", text, re.I))
    return False

def parse_rows(r):
    try:
        data = r.json()
        return data.get('aaData') or data.get('data') or []
    except Exception:
        return []
