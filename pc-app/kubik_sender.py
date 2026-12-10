# =============================================================
#  КУБИК ЛИМИТОВ — программа для компа (Windows)
#  Раз в минуту берёт лимиты Claude и шлёт их на кубик по USB.
#  - сама находит кубик, когда его воткнули
#  - сама обновляет токен входа
#  - работает в фоне (pythonw), пишет лог в kubik_log.txt
# =============================================================

import json, os, sys, time, socket, shutil, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone

import serial
import serial.tools.list_ports

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(HERE, "kubik_log.txt")
CRED_FILE = os.path.join(os.path.expanduser("~"), ".claude", ".credentials.json")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
TOKEN_URLS = ["https://platform.claude.com/v1/oauth/token",
              "https://console.anthropic.com/v1/oauth/token"]
CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"   # публичный ID Claude Code
INTERVAL = 120  # секунд между обновлениями (чаще — сервер ругается 429)


def log(msg):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        print(line)
    except Exception:
        pass  # в фоне (pythonw) консоли нет
    try:
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 500_000:
            os.replace(LOG_FILE, LOG_FILE + ".old")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def single_instance():
    """Не даём запустить вторую копию (иначе порт будет занят)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 47321))
        return s
    except OSError:
        return None


def find_port():
    if len(sys.argv) > 1:
        return sys.argv[1]
    for p in serial.tools.list_ports.comports():
        if p.vid == 0x303A:   # Espressif USB
            return p.device
    return None


# ---------- токен ----------
def load_creds():
    with open(CRED_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_creds(data):
    backup = CRED_FILE + ".kubik-backup"
    if not os.path.exists(backup):
        shutil.copy2(CRED_FILE, backup)
    tmp = CRED_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, CRED_FILE)


def refresh_token(data):
    oauth = data["claudeAiOauth"]
    rt = oauth.get("refreshToken") or ""
    exp = oauth.get("expiresAt", 0) / 1000
    log(f"Диагностика: refreshToken={'есть' if rt else 'НЕТ'}, "
        f"токен истёк {time.strftime('%Y-%m-%d %H:%M', time.localtime(exp))}, "
        f"поля: {list(oauth.keys())}")
    fields = {"grant_type": "refresh_token", "refresh_token": rt, "client_id": CLIENT_ID}
    if oauth.get("scopes"):
        fields["scope"] = " ".join(oauth["scopes"])
    res, last_err = None, None
    for url in TOKEN_URLS:
        for fmt in ("json", "form"):   # пробуем JSON и обычную форму
            if fmt == "json":
                body, ctype = json.dumps(fields).encode(), "application/json"
            else:
                body, ctype = urllib.parse.urlencode(fields).encode(), "application/x-www-form-urlencoded"
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": ctype,
                                                  "User-Agent": "kubik-limitov/1.3"})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    res = json.load(r)
                log(f"Токен обновлён через {url} ({fmt})")
                break
            except urllib.error.HTTPError as e:
                last_err = e
                log(f"Обновление {url} ({fmt}): {e.code} {e.read()[:150]!r}")
        if res is not None:
            break
    if res is None:
        raise last_err
    oauth["accessToken"] = res["access_token"]
    if res.get("refresh_token"):
        oauth["refreshToken"] = res["refresh_token"]
    oauth["expiresAt"] = int((time.time() + res.get("expires_in", 3600)) * 1000)
    save_creds(data)
    return oauth["accessToken"]


def get_token(force=False):
    data = load_creds()
    oauth = data["claudeAiOauth"]
    expires = oauth.get("expiresAt", 0) / 1000
    if not oauth.get("refreshToken"):
        return oauth["accessToken"]          # долгий токен без обновления
    if force or expires - time.time() < -120:  # истёк 2+ мин назад — Claude Code не обновил, обновляем сами
        return refresh_token(data)
    return oauth["accessToken"]


# ---------- лимиты ----------
def get_usage(token):
    req = urllib.request.Request(USAGE_URL, headers={
        "Authorization": f"Bearer {token}",
        "anthropic-beta": "oauth-2025-04-20",
        "Content-Type": "application/json",
        "User-Agent": "kubik-limitov/1.1",
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


MODELS = ["claude-haiku-5-5", "claude-haiku-4-5"]
use_headers = False   # True = берём лимиты из заголовков ответа модели


def usage_from_headers(token):
    """Запрос на 1 токен, лимиты читаем из заголовков ответа."""
    last = None
    for model in MODELS:
        body = json.dumps({
            "model": model, "max_tokens": 1,
            "system": "You are Claude Code, Anthropic's official CLI for Claude.",
            "messages": [{"role": "user", "content": "."}],
        }).encode()
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST", headers={
            "Authorization": f"Bearer {token}",
            "anthropic-version": "2023-06-01",
            "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json",
            "User-Agent": "kubik-limitov/1.4",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                h = r.headers
        except urllib.error.HTTPError as e:
            h = e.headers
            if not h.get("anthropic-ratelimit-unified-5h-utilization"):
                last = e
                log(f"Модель {model}: {e.code} {e.read()[:150]!r}")
                continue
        def util(k):
            v = h.get(f"anthropic-ratelimit-unified-{k}-utilization")
            return float(v) * 100 if v else 0.0
        def reset(k):
            v = h.get(f"anthropic-ratelimit-unified-{k}-reset")
            return datetime.fromtimestamp(int(v), timezone.utc).isoformat() if v else None
        if h.get("anthropic-ratelimit-unified-5h-utilization") is None:
            log("В ответе нет заголовков лимитов: " + ", ".join(k for k in h.keys() if "ratelimit" in k.lower()))
        return {"five_hour": {"utilization": util("5h"), "resets_at": reset("5h")},
                "seven_day": {"utilization": util("7d"), "resets_at": reset("7d")}}
    raise last


def fetch_usage():
    global use_headers, INTERVAL
    token = get_token()
    if not use_headers:
        try:
            return get_usage(token)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                data = load_creds()["claudeAiOauth"]
                if data.get("refreshToken"):
                    fresh = data.get("accessToken")
                    if fresh and fresh != token:      # Claude Code уже положил новый ключ
                        return get_usage(fresh)
                    return get_usage(get_token(force=True))
                log(f"Обычный способ не пускает ({e.code}), scopes={data.get('scopes')}. "
                    f"Переключаюсь на заголовки, обновление раз в 5 минут.")
                use_headers = True
                INTERVAL = 300
            elif e.code == 429:
                log("Счётчик просит подождать (429) — в этот раз беру лимиты из заголовков")
                return usage_from_headers(token)
            else:
                raise
    return usage_from_headers(token)


def minutes_until(iso):
    if not iso:
        return 0
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return max(0, int((t - datetime.now(timezone.utc)).total_seconds() // 60))


HISTORY_FILE = os.path.join(HERE, "history.json")


def model_limit(u):
    """Ищем отдельный недельный лимит топ-модели (Fable / Mythos / Opus)."""
    # Новый формат: список limits[], модель в scope.model.display_name
    for word in ("fable", "mythos", "opus"):
        for lim in (u.get("limits") or []):
            scope = (lim or {}).get("scope") or {}
            name = ((scope.get("model") or {}).get("display_name") or "").lower()
            if word in name and lim.get("percent") is not None:
                return float(lim.get("percent_precise", lim["percent"]))
    # Старый формат: ключи вида seven_day_opus
    for word in ("fable", "mythos", "opus"):
        for k, v in u.items():
            if word in k.lower() and isinstance(v, dict) and v.get("utilization") is not None:
                return float(v["utilization"])
    return -1.0


def load_history():
    try:
        with open(HISTORY_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_history(h):
    cutoff = time.time() - 8 * 86400            # храним 8 дней
    h = [x for x in h if x[0] >= cutoff]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(h, f)
    except Exception:
        pass
    return h


def session_graph(h, reset_iso, n=20):
    """20 точек расхода сессии за последние 5 часов (-1 = нет данных)."""
    now = time.time()
    start_win = now - 5 * 3600
    if reset_iso:
        start_win = datetime.fromisoformat(reset_iso.replace("Z", "+00:00")).timestamp() - 5 * 3600
    pts = []
    for i in range(n):
        t_end = now - 5 * 3600 + (i + 1) * (5 * 3600 / n)
        if t_end < start_win:
            pts.append(0)
            continue
        vals = [x for x in h if start_win <= x[0] <= t_end]
        pts.append(round(vals[-1][1]) if vals else (-1 if not h or h[0][0] > t_end else 0))
    return pts


def week_days(h):
    """Прирост недельного % по дням за последние 7 дней."""
    today = datetime.now().date()
    days = [0.0] * 7
    for a, b in zip(h, h[1:]):
        d = b[2] - a[2]
        if d <= 0:
            continue
        idx = 6 - (today - datetime.fromtimestamp(b[0]).date()).days
        if 0 <= idx < 7:
            days[idx] += d
    first_wd = (today.weekday() - 6) % 7          # 0 = понедельник
    return [round(x) for x in days], first_wd


def weekday_of(iso):
    if not iso:
        return -1
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().weekday()


# ---------- уведомления Claude (задача готова / ждёт тебя) ----------
import sqlite3, tempfile, ctypes
from ctypes import wintypes

WPN_DIR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Notifications")
WPN_DB = os.path.join(WPN_DIR, "wpndatabase.db")
TMP_DB = os.path.join(tempfile.gettempdir(), "kubik_wpn.db")
NEED_WORDS = ("відповід", "ответ", "answer", "reply", "дозвіл", "разреш", "permission", "approve", "input")


def claude_toasts(after_id):
    """Новые уведомления Claude из базы Windows: [(id, текст)]."""
    try:
        for ext in ("", "-wal"):
            src = WPN_DB + ext
            if os.path.exists(src):
                shutil.copyfile(src, TMP_DB + ext)
            elif os.path.exists(TMP_DB + ext):
                os.remove(TMP_DB + ext)
        c = sqlite3.connect(TMP_DB)
        rows = c.execute(
            "SELECT n.Id, n.Payload FROM Notification n JOIN NotificationHandler h ON h.RecordId = n.HandlerId "
            "WHERE h.PrimaryId LIKE 'Claude%!Claude' AND n.Type = 'toast' AND n.Id > ? ORDER BY n.Id", (after_id,)).fetchall()
        c.close()
        out = []
        for i, pl in rows:
            if isinstance(pl, bytes):
                pl = pl.decode("utf-8", "ignore")
            out.append((i, pl or ""))
        return out
    except Exception as e:
        log(f"Уведомления: не прочитать базу ({e})")
        return []


def toast_kind(payload):
    """1 = готово, 2 = Claude ждёт тебя (ответ / разрешение)."""
    low = payload.lower()
    return 2 if any(w in low for w in NEED_WORDS) else 1


_user32 = ctypes.windll.user32 if os.name == "nt" else None
_kernel32 = ctypes.windll.kernel32 if os.name == "nt" else None


def claude_in_front():
    """Окно Claude сейчас активное?"""
    if not _user32:
        return False
    try:
        hwnd = _user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = _kernel32.OpenProcess(0x1000, False, pid.value)   # QUERY_LIMITED_INFORMATION
        if not h:
            return False
        buf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        ok = _kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        _kernel32.CloseHandle(h)
        return bool(ok) and os.path.basename(buf.value).lower() == "claude.exe"
    except Exception:
        return False


def main():
    global INTERVAL
    lock = single_instance()
    if not lock:
        log("Уже запущено, вторая копия не нужна")
        return
    log("Старт")

    ser = None
    last_fetch = 0
    last_msg = None
    last_resend = 0
    got_ok = False
    last_ok = 0
    seen = claude_toasts(0)
    last_toast = seen[-1][0] if seen else 0     # старые уведомления не считаем
    notify_kind, notify_count = 0, 0
    notify_msg = "T:0;C:0\n"
    last_notify_check = 0
    front_since = 0

    while True:
        # --- кубик: ищем / переподключаем ---
        if ser is None:
            port = find_port()
            if not port:
                time.sleep(3)
                continue
            try:
                ser = serial.Serial(port, 115200, timeout=1, write_timeout=2)
                log(f"Кубик подключён: {port}")
                time.sleep(2)
                if last_msg:
                    ser.write(last_msg.encode())   # сразу показать последние цифры
                ser.write(notify_msg.encode())
            except Exception as e:
                log(f"Не открыть {port}: {e}")
                ser = None
                time.sleep(5)
                continue

        # --- лимиты раз в минуту ---
        if time.time() - last_fetch >= INTERVAL:
            last_fetch = time.time()
            try:
                if not os.path.exists(CRED_FILE):
                    log(f"Нет файла {CRED_FILE} — залогинься в Claude Code (команда claude)")
                else:
                    u = fetch_usage()
                    try:   # сохраняем сырой ответ сервера — посмотреть, какие там есть цифры
                        with open(os.path.join(HERE, "last_usage.json"), "w", encoding="utf-8") as f:
                            json.dump(u, f, indent=2, ensure_ascii=False)
                    except Exception:
                        pass
                    five = u.get("five_hour") or {}
                    week = u.get("seven_day") or {}
                    s = float(five.get("utilization") or 0)
                    w = float(week.get("utilization") or 0)
                    r = minutes_until(five.get("resets_at"))
                    fab = model_limit(u)
                    wr = weekday_of(week.get("resets_at"))

                    hist = load_history()
                    hist.append([time.time(), s, w])
                    hist = save_history(hist)
                    graph = session_graph(hist, five.get("resets_at"))
                    days, first_wd = week_days(hist)

                    last_msg = (f"S:{s:.1f};W:{w:.1f};F:{fab:.1f};R:{r};WR:{wr}\n"
                                f"H:{','.join(str(x) for x in graph)}\n"
                                f"D:{','.join(str(x) for x in days)};N:{first_wd}\n")
                    ser.write(last_msg.encode())
                    last_ok = time.time()
                    log(f"сессия {s:.0f}%  неделя {w:.0f}%  fable {fab:.0f}%  сброс через {r//60}ч {r%60:02d}м")
            except serial.SerialException:
                log("Кубик отключился")
                ser = None
                continue
            except urllib.error.HTTPError as e:
                log(f"Сервер ответил {e.code}: {e.read()[:200]!r}")
            except Exception as e:
                log(f"Ошибка: {e}")

        # --- уведомления Claude: каждые 2 сек ---
        if time.time() - last_notify_check >= 2:
            last_notify_check = time.time()
            changed = False
            for tid, payload in claude_toasts(last_toast):
                last_toast = tid
                k = toast_kind(payload)
                notify_kind = max(notify_kind, k) if notify_kind else k
                notify_count += 1
                changed = True
                log(f"Уведомление Claude ({'ждёт тебя' if k == 2 else 'готово'})")
            # ты открыл окно Claude (держишь его активным 1,5 сек) — гасим
            if notify_kind and claude_in_front():
                if not front_since:
                    front_since = time.time()
                elif time.time() - front_since >= 1.5:
                    notify_kind, notify_count, front_since = 0, 0, 0
                    changed = True
                    log("Окно Claude открыто — уведомление снято")
            else:
                front_since = 0
            if changed:
                notify_msg = f"T:{notify_kind};C:{notify_count}\n"
                try:
                    ser.write(notify_msg.encode())
                except Exception:
                    log("Кубик отключился")
                    ser = None
                    continue

        # --- каждые 10 сек повторяем последние цифры (кубик мог перезагрузиться) ---
        try:
            if last_msg and time.time() - last_ok > 600:
                last_msg = None   # 10 мин без свежих данных — кубик покажет «waiting for PC»
                log("10 минут нет свежих лимитов — перестал показывать старые цифры. "
                    "Если ключ сломан: открой терминал, запусти claude и сделай /login")
            if last_msg and time.time() - last_resend >= 10:
                last_resend = time.time()
                ser.write(last_msg.encode())
                ser.write(notify_msg.encode())
            if ser.in_waiting:
                reply = ser.read(ser.in_waiting).decode(errors="ignore")
                if "OK" in reply and not got_ok:
                    got_ok = True
                    log("Кубик принял цифры (OK)")
        except Exception:
            log("Кубик отключился")
            ser = None
            continue
        time.sleep(2)


if __name__ == "__main__":
    main()
