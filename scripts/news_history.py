"""Rolling public RSS history; no private watchlist data."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

def merge(current, previous, now):
    rows = {}
    observations = {}
    feed_states = {}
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
        feed = feed_states.setdefault(url, {"baseline": None, "latest": None, "changes": 0, "last_change_at": None, "direction": None, "status": "unknown"})
        if not is_current:
            feed["baseline"] = timestamp(item.get("first_feed_date")) or date
            feed["latest"] = timestamp(item.get("last_feed_date")) or date
            feed["changes"] = item.get("feed_date_changes", 0)
            feed["last_change_at"] = item.get("feed_date_changed_at")
            feed["direction"] = item.get("feed_date_change_direction")
            feed["status"] = item.get("feed_observation_status", "unknown")
        elif t is not None:
            latest = feed["latest"]
            if latest is None:
                feed["baseline"] = date
                feed["status"] = "first_observed"
            elif date != latest:
                feed["changes"] += 1
                feed["last_change_at"] = t.isoformat()
                feed["direction"] = "newer" if date > latest else "older"
                feed["status"] = "date_changed"
            else:
                feed["status"] = "seen_again"
            feed["latest"] = date
        rows[url] = (date, dict(item))
    for url, (_, item) in rows.items():
        state = observations[url]
        item.pop("observed_at", None)
        item["first_seen_at"] = min(state["first"]).isoformat() if state["first"] and not state["unknown"] else None
        item["last_seen_at"] = max(state["last"]).isoformat() if state["last"] else None
        feed = feed_states[url]
        item.update(first_feed_date=feed["baseline"].isoformat() if feed["baseline"] else None,
                    last_feed_date=feed["latest"].isoformat() if feed["latest"] else None,
                    feed_date_changes=feed["changes"], feed_date_changed_at=feed["last_change_at"],
                    feed_date_change_direction=feed["direction"], feed_observation_status=feed["status"])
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
    current["history"]["feed_dates_changed"] = sum(x["feed_date_changes"] > 0 for x in rows)
    current["history"]["feed_dates_changed_latest"] = sum(x["feed_observation_status"] == "date_changed" for x in rows if x["url"] in current_urls)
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
    def unknown(x, prior=False): return dict(x, first_seen_at=None, last_seen_at=None, first_feed_date=x["date"] if prior else None, last_feed_date=x["date"] if prior else None, feed_date_changes=0, feed_date_changed_at=None, feed_date_change_direction=None, feed_observation_status="unknown")
    assert merge([fresh], [old, expired], now) == [unknown(fresh), unknown(old, True)]
    assert merge([fresh], [fresh], now) == [unknown(fresh, True)]
    assert merge([], [row("boundary", 30)], now) == [unknown(row("boundary", 30), True)]
    assert merge([row("future", -1), {"url":"https://example.com/bad","title":"bad","date":"bad"}], [], now) == []
    assert merge([dict(fresh,title="updated")], [fresh], now)[0]["title"] == "updated"
    assert merge([], [old], now) == [unknown(old, True)]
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
    assert first["feed_observation_status"] == "first_observed"
    assert second["feed_observation_status"] == "seen_again"
    changed = merge([dict(observed, date=now.isoformat(), observed_at=later.isoformat())], [second], later)[0]
    assert changed["feed_date_changes"] == 1 and changed["feed_date_change_direction"] == "newer"
    assert changed["first_feed_date"] == fresh["date"] and changed["feed_observation_status"] == "date_changed"
    assert merge([dict(fresh,date=now.isoformat())], [second], later)[0]["feed_date_changes"] == 0
    older = merge([dict(observed, observed_at=later.isoformat())], [changed], later)[0]
    assert older["feed_date_changes"] == 2 and older["feed_date_change_direction"] == "older"
    assert merge([], [changed], later)[0] == changed
    print("News history self-test: 19 checks passed")

if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
