"""Content-free provider-reported token observations, independent of reservations."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone, timedelta
from runtime_paths import data_root

PROVIDERS = ("Groq", "Gemini", "OpenRouter", "Cerebras")

def record(provider, payload):
    if provider not in PROVIDERS or not isinstance(payload, dict):
        return
    usage = payload.get("usageMetadata" if provider == "Gemini" else "usage")
    if not isinstance(usage, dict):
        return
    total = usage.get("totalTokenCount" if provider == "Gemini" else "total_tokens")
    if type(total) is not int or not 0 <= total <= 10000000:
        return
    try:
        with closing(sqlite3.connect(data_root()/"token-usage.db", timeout=1)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS usage(day TEXT, provider TEXT, samples INTEGER, tokens INTEGER, PRIMARY KEY(day,provider))")
            today = datetime.now(timezone.utc).date()
            day = today.isoformat()
            db.execute("DELETE FROM usage WHERE day < ?", ((today-timedelta(days=29)).isoformat(),))
            db.execute("INSERT INTO usage VALUES(?,?,1,?) ON CONFLICT(day,provider) DO UPDATE SET samples=samples+1,tokens=tokens+excluded.tokens", (day,provider,total))
    except (sqlite3.Error, OSError, ValueError, KeyError):
        pass
