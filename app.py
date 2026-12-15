import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from flask import Flask, request

from ladder import ticks_down, ticks_required

load_dotenv()
KEY = os.environ["ODDS_API_KEY"].strip()
BASE = "https://api.odds-api.net/v1"
HEADERS = {
    "X-API-Key": KEY,
    "Accept": "application/json",
    "User-Agent": "SteamersBoardTutorial/1.0",
}
ROOT = Path(__file__).resolve().parent
STORE = ROOT / "prices.json"
SAMPLE_SECONDS = 300
MAX_EVENTS = 6
WINDOW = 600
SLACK = 90
KEEP = 1200
LONDON = ZoneInfo("Europe/London")

app = Flask(__name__)
lock = threading.RLock()
state = {"credits": 0, "rows": {}, "notice": "Starting…", "as_of": None}

def save():
    STORE.write_text(json.dumps(state), encoding="utf-8")

def load():
    global state
    if STORE.exists():
        state = json.loads(STORE.read_text(encoding="utf-8"))
        state.setdefault("credits", 0)
        state.setdefault("rows", {})

def api_get(path, params):
    response = requests.get(BASE + path, params=params, headers=HEADERS, timeout=30)
    with lock:
        state["credits"] = int(state.get("credits") or 0) + 1
    if response.status_code == 401:
        raise RuntimeError("API key was rejected (401). Check .env.")
    if response.status_code == 403:
        raise RuntimeError("This plan cannot make that call (403).")
    response.raise_for_status()
    return response.json()

def event_title(item):
    title = item.get("name") or item.get("title")
    if title:
        return str(title)
    home = item.get("home_team") or item.get("home")
    away = item.get("away_team") or item.get("away")
    if home and away:
        return f"{home} v {away}"
    return "Unnamed event"

def remember(event_id, event, payload, now):
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return
    for market in items:
        if not isinstance(market, dict):
            continue
        market_id = str(market.get("exchange_market_id") or market.get("market_key") or "")
        market_name = str(market.get("market_name") or market.get("market_key") or "")
        if not market_id or not market_name:
            continue
        try:
            matched = float(market.get("total_matched"))
        except (TypeError, ValueError):
            continue
        for sel in market.get("selections") or []:
            if not isinstance(sel, dict):
                continue
            name = str(sel.get("selection_name") or "").strip()
            sel_key = str(sel.get("selection_key") or name)
            try:
                price = float(sel.get("last_traded_price"))
            except (TypeError, ValueError):
                continue
            if not name or price <= 1:
                continue
            key = event_id + "|" + market_id + "|" + sel_key
            row = state["rows"].setdefault(key, {"meta": {}, "points": []})
            meta = row["meta"]
            meta["event"] = event_title(event)
            meta["sport"] = event.get("sport") or ""
            meta["selection"] = name
            meta["market"] = market_name
            meta["in_play"] = bool(market.get("in_play"))
            meta["currency"] = market.get("currency") or ""
            meta["start_time"] = event.get("start_time") or event.get("kickoff")
            row["points"].append({"ts": now, "price": price, "matched": matched})
            row["points"] = [p for p in row["points"] if now - float(p["ts"]) <= KEEP]

def sample():
    now = time.time()
    try:
        listed = api_get("/events", {"bookmakers": "betfair", "limit": MAX_EVENTS})
    except Exception as exc:
        state["notice"] = str(exc)
        save()
        return
    items = list(listed.get("items") or listed.get("events") or [])
    try:
        live = api_get(
            "/events",
            {"bookmakers": "betfair", "limit": min(4, MAX_EVENTS), "event_states": "in_play"},
        )
        live_items = list(live.get("items") or live.get("events") or [])
    except Exception:
        live_items = []
    seen = set()
    events = []
    for item in live_items + items:
        if not isinstance(item, dict):
            continue
        event_id = str(item.get("event_id") or item.get("id") or "")
        if not event_id or event_id in seen:
            continue
        seen.add(event_id)
        events.append(item)
        if len(events) >= MAX_EVENTS:
            break
    for event in events:
        event_id = str(event.get("event_id") or event.get("id"))
        try:
            book = api_get(
                "/events/" + event_id + "/exchange/orderbook/snapshot",
                {"exchanges": "betfair", "depth": 1, "price_view": "standard"},
            )
        except Exception:
            continue
        remember(event_id, event, book, now)
    state["as_of"] = now
    state["notice"] = "Recorded. The list stays empty until a price from about 10 minutes ago is stored."
    save()

def runners(min_matched):
    found = []
    saw_any = False
    saw_pair = False
    now = time.time()
    for row in state["rows"].values():
        points = row.get("points") or []
        if not points:
            continue
        saw_any = True
        latest = max(points, key=lambda p: float(p["ts"]))
        if now - float(latest["ts"]) > SAMPLE_SECONDS + SLACK:
            continue
        latest_ts = float(latest["ts"])
        older = [
            p for p in points
            if latest_ts - WINDOW - SLACK <= float(p["ts"]) <= latest_ts - WINDOW
        ]
        if not older:
            continue
        saw_pair = True
        old = max(older, key=lambda p: float(p["ts"]))
        required = ticks_required(float(old["price"]))
        taken = ticks_down(float(old["price"]), float(latest["price"]))
        matched = float(latest["matched"])
        if required is None or taken is None or taken < required or matched < min_matched:
            continue
        meta = row["meta"]
        found.append({
            "selection": meta.get("selection") or "",
            "event": meta.get("event") or "",
            "sport": meta.get("sport") or "",
            "market": meta.get("market") or "",
            "in_play": bool(meta.get("in_play")),
            "currency": meta.get("currency") or "",
            "start_time": meta.get("start_time"),
            "from_price": float(old["price"]),
            "to_price": float(latest["price"]),
            "ticks": taken,
            "ticks_required": required,
            "matched": matched,
        })
    if found:
        return found, None
    if not saw_any:
        return [], "No prices have been recorded yet."
    if not saw_pair:
        return [], "No price from 10 minutes ago is on record yet."
    return [], "No runner has shortened by the required number of ladder steps in the last 10 minutes."

def money(amount, currency):
    digits = 0 if abs(amount) >= 100 else 2
    text = f"{amount:,.{digits}f}"
    cur = (currency or "").upper()
    if cur == "GBP":
        return "£" + text
    if cur == "EUR":
        return "€" + text
    if cur == "USD":
        return "$" + text
    if cur == "AUD":
        return "A$" + text
    if cur:
        return text + " " + cur
    return text

def when(value):
    if value is None or value == "":
        return ""
    text = str(value).strip()
    if text.isdigit():
        stamp = int(text)
        if stamp < 10**12:
            stamp *= 1000
        moment = datetime.fromtimestamp(stamp / 1000, LONDON)
    else:
        return text
    return moment.strftime("%a %d %b, %H:%M")

def page(rows, notice, min_matched):
    cards = []
    for row in rows:
        flag = " · In play" if row["in_play"] else ""
        cards.append(
            "<article><p>" + row["sport"] + flag + "</p><h2>"
            + row["selection"] + "</h2><p>" + row["event"] + "</p><p>"
            + f"{row['from_price']:.2f} → {row['to_price']:.2f}"
            + "</p><p>" + str(row["ticks"]) + " ladder steps · minimum "
            + str(row["ticks_required"]) + "</p><p>Matched "
            + money(row["matched"], row["currency"]) + " · " + row["market"]
            + " · " + when(row["start_time"]) + "</p></article>"
        )
    body = "".join(cards) if cards else ("<p>" + (notice or "") + "</p>")
    as_of = ""
    if state.get("as_of"):
        as_of = datetime.fromtimestamp(state["as_of"], LONDON).strftime("%a %d %b, %H:%M")
    return (
        "<!doctype html><meta charset='utf-8'><title>Steamers</title>"
        "<meta http-equiv='refresh' content='30'>"
        "<h1>Steamers on this PC</h1>"
        "<p>Latest recorded price " + as_of + " UK. Credits used: "
        + str(state.get("credits") or 0) + ". This refresh did not call the API.</p>"
        "<form><label>Minimum matched <input name='min' value='"
        + ("" if min_matched <= 0 else str(int(min_matched)))
        + "'></label> <button>Apply</button></form>"
        "<p>Blank means no floor. Educational only. Not a Betfair feed. 18+.</p>"
        + body
    )

def loop():
    while True:
        with lock:
            try:
                sample()
            except RuntimeError as exc:
                state["notice"] = str(exc)
                save()
                # A rejected key must not keep spending credits on the timer.
                if "401" in str(exc):
                    return
            except Exception as exc:
                state["notice"] = str(exc)
                save()
        time.sleep(SAMPLE_SECONDS)

@app.route("/")
def home():
    raw = (request.args.get("min") or "").strip()
    try:
        min_matched = float(raw) if raw else 0
    except ValueError:
        min_matched = 0
    with lock:
        rows, notice = runners(min_matched)
    return page(rows, notice, min_matched)

if __name__ == "__main__":
    load()
    threading.Thread(target=loop, daemon=True).start()
    app.run(host="127.0.0.1", port=5056)
