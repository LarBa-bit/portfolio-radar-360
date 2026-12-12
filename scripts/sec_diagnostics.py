"""Summarize existing SEC collection results without additional network requests."""
import json
import os
import re
from pathlib import Path

def summarize(data, agent):
    codes = sorted({int(code) for error in data.get("errors", [])
                    for code in re.findall(r"HTTP (\d{3})", str(error))})
    return {
        "agent_configured": bool(agent.strip()),
        "agent_contact_present": bool(re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", agent)),
        "retrieval_status": data.get("retrieval_status", "unknown"),
        "http_codes": codes,
        "access_blocked": bool(data.get("access_blocked")),
        "successful_indexes": data.get("successful_indexes", 0),
        "fallback_indexes": data.get("fallback_indexes", 0),
        "cached_count": data.get("cached_count", 0),
        "last_success": data.get("last_success"),
    }

def main():
    try:
        data = json.loads(Path("filings.json").read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Invalid data")
    except (OSError, ValueError):
        data = {}
    report = summarize(data, os.environ.get("SEC_USER_AGENT", ""))
    print("SEC diagnostics: " + json.dumps(report))
    if report["access_blocked"]:
        print("Access denied or rate limited; no additional diagnostic requests.")
    print("Endpoint-specific versus network-wide restriction cannot be established from this report alone.")

if __name__ == "__main__":
    main()
