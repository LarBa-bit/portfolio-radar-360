"""Rolling public RSS history; no private watchlist data."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

def merge(current, previous, now):
    rows = {}
    cutoff = now - timedelta(days=30)
    for item in previous + current:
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
        rows[url] = (date, item)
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
    rows = merge(current["items"], previous, datetime.now(timezone.utc))
    current["history"] = {"window_days": 30, "previous_rows": len(previous), "current_rows": len(current["items"]), "retained_rows": len(rows), "oldest": rows[-1]["date"] if rows else None}
    current["items"] = rows
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    print("News history: " + json.dumps(current["history"]))

def self_test():
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    def row(key, age):
        return {"url": "https://example.com/"+key, "title": key, "date": (now-timedelta(days=age)).isoformat()}
    old, fresh, expired = row("old", 29), row("fresh", 1), row("expired", 31)
    assert merge([fresh], [old, expired], now) == [fresh, old]
    assert merge([fresh], [fresh], now) == [fresh]
    assert merge([], [row("boundary", 30)], now) == [row("boundary", 30)]
    assert merge([row("future", -1), {"url":"https://example.com/bad","title":"bad","date":"bad"}], [], now) == []
    assert merge([dict(fresh,title="updated")], [fresh], now)[0]["title"] == "updated"
    assert merge([], [old], now) == [old]
    print("News history self-test: 6 checks passed")

if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
