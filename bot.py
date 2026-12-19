"""
LZT Market Seller Notifier (Telegram)

Group (Topics ON) me har topic = ek category.
Topic ke andar:  /add <seller_id ya link>  -> us seller ke naye items usi topic me aayenge.
Commands: /add  /remove  /list  /help
"""
import html
import json
import os
import re
import time

import requests

# ---------- config (.env se) ----------
def load_env(path=".env"):
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

load_env()
BOT_TOKEN = os.environ["BOT_TOKEN"]
LZT_TOKEN = os.getenv("LZT_TOKEN", "")
LZT_MODE = os.getenv("LZT_MODE", "web").lower()   # "web" (free, no subscription) ya "api"
LZT_COOKIE = os.getenv("LZT_COOKIE", "")           # optional: browser se cookie (anti-bot bypass)
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
CHECK_EVERY = int(os.getenv("CHECK_EVERY", "30"))          # seconds
LZT_API = os.getenv("LZT_API", "https://api.lzt.market").rstrip("/")
DB_FILE = "data.json"
TG = f"https://api.telegram.org/bot{BOT_TOKEN}"
HEADERS = {"Authorization": f"Bearer {LZT_TOKEN}", "accept": "application/json"}

if not ADMIN_IDS:
    raise SystemExit("ADMIN_IDS .env me daalo (apna Telegram user id).")

# ---------- storage ----------
def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"subs": []}  # sub = {chat_id, thread_id, seller_id, seen:[...]}

def save_db():
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(DB, f)

DB = load_db()

# ---------- telegram helpers ----------
def tg(method, **params):
    for _ in range(3):
        try:
            r = requests.post(f"{TG}/{method}", data=params, timeout=60)
            data = r.json()
            if data.get("ok"):
                return data["result"]
            if data.get("error_code") == 429:
                time.sleep(data.get("parameters", {}).get("retry_after", 5) + 1)
                continue
            print("TG error:", data)
            return None
        except Exception as e:
            print("TG exception:", e)
            time.sleep(2)
    return None

def send(chat_id, thread_id, text):
    params = dict(chat_id=chat_id, text=text, parse_mode="HTML", disable_web_page_preview="false")
    if thread_id:
        params["message_thread_id"] = thread_id
    return tg("sendMessage", **params)

# ---------- LZT ----------
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")

def fetch_items_api(seller_id):
    r = requests.get(f"{LZT_API}/user/{seller_id}/items", headers=HEADERS, timeout=60)
    if r.status_code in (401, 403):
        raise PermissionError(f"LZT API {r.status_code}: token/subscription/scope check karo. {r.text[:200]}")
    r.raise_for_status()
    return r.json().get("items", []) or []

def fetch_items_web(seller_id):
    """Public seller page se item ids nikalta hai (API/subscription nahi chahiye)."""
    h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
         "Accept-Language": "en-US,en;q=0.9"}
    if LZT_COOKIE:
        h["Cookie"] = LZT_COOKIE
    r = requests.get(f"https://lzt.market/user/{seller_id}/items", headers=h, timeout=60)
    head = r.text[:4000].lower()
    if r.status_code in (403, 429, 503) or "ddos-guard" in head or "just a moment" in head \
            or "checking your browser" in head:
        raise PermissionError(f"Site ne bot block kiya (HTTP {r.status_code}). .env me LZT_COOKIE daalo "
                              f"(browser se copy) ya CHECK_EVERY badhao.")
    r.raise_for_status()
    ids = []
    for m in re.finditer(r'href="(?:https?://lzt\.market)?/(\d{6,12})/?[^"]*"', r.text):
        i = int(m.group(1))
        if i not in ids:
            ids.append(i)
    if not ids:
        raise RuntimeError("Page se koi item nahi mila (page layout alag ho sakta hai ya seller ke 0 items).")
    return [{"item_id": i} for i in ids]

def fetch_items(seller_id):
    return fetch_items_api(seller_id) if LZT_MODE == "api" else fetch_items_web(seller_id)

def fmt_item(item, seller_id):
    iid = item.get("item_id")
    title = item.get("title") or item.get("title_en")
    seller = item.get("seller") or {}
    name = html.escape(str(seller.get("username") or f"seller {seller_id}"))
    lines = [f"🆕 <b>New item</b> by <b>{name}</b>"]
    if title:
        lines.append(html.escape(str(title)))
    if item.get("price") is not None:
        lines.append(f"💰 {html.escape(str(item['price']))} {html.escape(str(item.get('currency', '')))}")
    lines.append(f"🔗 https://lzt.market/{iid}/")
    return "\n\n".join(lines)

# ---------- commands ----------
def parse_seller(arg):
    m = re.search(r"user/(\d+)", arg) or re.fullmatch(r"\s*(\d+)\s*", arg)
    return int(m.group(1)) if m else None

def find_sub(chat_id, thread_id, seller_id):
    for s in DB["subs"]:
        if s["chat_id"] == chat_id and s["thread_id"] == thread_id and s["seller_id"] == seller_id:
            return s

def handle_message(msg):
    text = (msg.get("text") or "").strip()
    if not text.startswith("/"):
        return
    chat_id = msg["chat"]["id"]
    thread_id = msg.get("message_thread_id") if msg.get("is_topic_message") else None
    user_id = msg.get("from", {}).get("id")
    parts = text.split(maxsplit=1)
    cmd = parts[0].split("@")[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd in ("/start", "/help"):
        send(chat_id, thread_id, "Commands (sirf admin):\n/add &lt;seller_id ya link&gt;\n/remove &lt;seller_id&gt;\n/list\n\n"
             "Group me topic banao (category), topic ke andar /add karo.")
        return
    if user_id not in ADMIN_IDS:
        return

    if cmd == "/add":
        sid = parse_seller(arg)
        if not sid:
            send(chat_id, thread_id, "Use: /add 8897365  (ya lzt.market/user/8897365/items)")
            return
        if find_sub(chat_id, thread_id, sid):
            send(chat_id, thread_id, "Ye seller is topic me already added hai.")
            return
        try:
            items = fetch_items(sid)
        except Exception as e:
            send(chat_id, thread_id, f"❌ Seller add nahi hua: {html.escape(str(e))}")
            return
        DB["subs"].append({"chat_id": chat_id, "thread_id": thread_id, "seller_id": sid,
                           "seen": [int(i["item_id"]) for i in items]})
        save_db()
        send(chat_id, thread_id, f"✅ Seller {sid} add ho gaya ({len(items)} purane items ignore kiye). Ab naye items yahin aayenge.")
    elif cmd == "/remove":
        sid = parse_seller(arg)
        s = find_sub(chat_id, thread_id, sid) if sid else None
        if not s:
            send(chat_id, thread_id, "Is topic me ye seller nahi mila.")
            return
        DB["subs"].remove(s)
        save_db()
        send(chat_id, thread_id, f"🗑 Seller {sid} remove ho gaya.")
    elif cmd == "/list":
        sellers = [str(s["seller_id"]) for s in DB["subs"] if s["chat_id"] == chat_id and s["thread_id"] == thread_id]
        send(chat_id, thread_id, "Is topic ke sellers:\n" + ("\n".join(sellers) if sellers else "koi nahi"))

# ---------- checker ----------
_last_auth_alert = 0

def check_all():
    global _last_auth_alert
    by_seller = {}
    for s in DB["subs"]:
        by_seller.setdefault(s["seller_id"], []).append(s)
    for sid, subs in by_seller.items():
        try:
            items = fetch_items(sid)
        except PermissionError as e:
            print(e)
            if time.time() - _last_auth_alert > 1800:
                _last_auth_alert = time.time()
                send(next(iter(ADMIN_IDS)), None, f"⚠️ {html.escape(str(e))}")
            return
        except Exception as e:
            print("fetch error", sid, e)
            continue
        for sub in subs:
            seen = set(sub["seen"])
            for item in reversed(items):  # purane pehle
                iid = int(item["item_id"])
                if iid not in seen:
                    send(sub["chat_id"], sub["thread_id"], fmt_item(item, sid))
                    seen.add(iid)
                    time.sleep(0.5)
            sub["seen"] = list(seen)[-3000:]
        save_db()
        time.sleep(3)  # rate limit se bachne ke liye

def main():
    print("Bot started. Sellers tracked:", len(DB["subs"]))
    offset = None
    last_check = 0
    while True:
        params = {"timeout": 20, "allowed_updates": json.dumps(["message"])}
        if offset:
            params["offset"] = offset
        updates = tg("getUpdates", **params) or []
        for u in updates:
            offset = u["update_id"] + 1
            if "message" in u:
                try:
                    handle_message(u["message"])
                except Exception as e:
                    print("handler error:", e)
        if time.time() - last_check >= CHECK_EVERY:
            last_check = time.time()
            try:
                check_all()
            except Exception as e:
                print("check error:", e)

if __name__ == "__main__":
    main()
