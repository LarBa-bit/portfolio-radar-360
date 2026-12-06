"""Rolling public RSS history; no private watchlist data."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

def merge(current, previous, now):
    rows = {}
    observations = {}
    legacy = {x.get("url") for x in previous if isinstance(x, dict) and isinstance(x.get("url"), str) and "first_seen_at" not in x}
    def timestamp(value):
        try:
            t = datetime.fromisoformat(value)
            return t if t.tzinfo is not None and t <= now else None
        except (ValueError, TypeError):
            return None
    cutoff = now - timedelta(days=30)
    for is_current, item in [(False, x) for x in previous] + [(True, x) for x in current]:
        if not isinstance(item, dict):
            continue
        url, title = item.get("url"), item.get("title")
        if not isinstance(url, str) or not url.startswith("https://") or not isinstance(title, str) or not title.strip():
            continue
        try:
            date = datetime.fromisoformat(item["date"])
            if date.tzinfo is None or not cutoff <= date <= now:
                continue
        except (ValueError, TypeError, KeyError):
            continue
        state = observations.setdefault(url, {"first": [], "last": [], "unknown": url in legacy})
        if not is_current:
            state["unknown"] |= item.get("first_seen_at") is None
            for key, field in (("first", "first_seen_at"), ("last", "last_seen_at")):
                t = timestamp(item.get(field))
                if t is not None: state[key].append(t)
        else:
            t = timestamp(item.get("observed_at"))
            if t is not None:
                state["first"].append(t)
                state["last"].append(t)
        rows[url] = (date, dict(item))
    for url, (_, item) in rows.items():
        state = observations[url]
        item.pop("observed_at", None)
        item["first_seen_at"] = min(state["first"]).isoformat() if state["first"] and not state["unknown"] else None
        item["last_seen_at"] = max(state["last"]).isoformat() if state["last"] else None
    return [item for date, item in sorted(rows.values(), key=lambda pair: pair[0], reverse=True)]

def main():
    current = json.loads(Path("news.json").read_text(encoding="utf-8"))
    path = Path("history/news.json")
    previous = []
    if path.exists():
        try:
            previous = json.loads(path.read_text(encoding="utf-8"))["items"]
            if not isinstance(previous, list):
                raise ValueError("Invalid history")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            current.setdefault("errors", []).append("News history unreadable: " + type(exc).__name__)
            previous = []
    else:
        current.setdefault("errors", []).append("News history cache unavailable; starting new history")
    current_urls = {x["url"] for x in current["items"]}
    rows = merge(current["items"], previous, datetime.now(timezone.utc))
    current["history"] = {"window_days": 30, "previous_rows": len(previous), "current_rows": len(current["items"]), "retained_rows": len(rows), "oldest": rows[-1]["date"] if rows else None}
    current["items"] = rows
    current["history"]["known_first_seen"] = sum(x["first_seen_at"] is not None for x in rows)
    current["history"]["known_last_seen"] = sum(x["last_seen_at"] is not None for x in rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    Path("news.json").write_text(json.dumps({**current, "items": [x for x in rows if x["url"] in current_urls]}, ensure_ascii=False), encoding="utf-8")
    print("News history: " + json.dumps(current["history"]))

def self_test():
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    def row(key, age):
        return {"url": "https://example.com/"+key, "title": key, "date": (now-timedelta(days=age)).isoformat()}
    old, fresh, expired = row("old", 29), row("fresh", 1), row("expired", 31)
    def unknown(x): return dict(x, first_seen_at=None, last_seen_at=None)
    assert merge([fresh], [old, expired], now) == [unknown(fresh), unknown(old)]
    assert merge([fresh], [fresh], now) == [unknown(fresh)]
    assert merge([], [row("boundary", 30)], now) == [unknown(row("boundary", 30))]
    assert merge([row("future", -1), {"url":"https://example.com/bad","title":"bad","date":"bad"}], [], now) == []
    assert merge([dict(fresh,title="updated")], [fresh], now)[0]["title"] == "updated"
    assert merge([], [old], now) == [unknown(old)]
    observed = dict(fresh, observed_at=now.isoformat())
    first = merge([observed], [], now)[0]
    assert first["first_seen_at"] == first["last_seen_at"] == now.isoformat()
    later = now + timedelta(hours=2)
    second = merge([dict(observed, observed_at=later.isoformat())], [first], later)[0]
    assert second["first_seen_at"] == now.isoformat() and second["last_seen_at"] == later.isoformat()
    assert merge([fresh], [second], later)[0] == second
    assert merge([observed], [fresh], now)[0]["first_seen_at"] is None
    assert merge([observed], [fresh], now)[0]["last_seen_at"] == now.isoformat()
    assert merge([], [second], later)[0] == second
    print("News history self-test: 12 checks passed")

if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
