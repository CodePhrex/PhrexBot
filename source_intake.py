"""Offline research source intake. No network access or automatic publication."""
from dataclasses import dataclass
from hashlib import sha256
from datetime import datetime, timezone
from urllib.parse import urlsplit
import re
from access_policy import require_screened_text

@dataclass(frozen=True)
class SourceCandidate:
    source_id: str
    url: str
    title: str
    content: str
    digest: str
    received_at: str

# Exact operator-reviewed endpoints, not arbitrary user URLs.
APPROVED_SOURCES = {
    "nist-csf": "https://www.nist.gov/cyberframework",
    "python-docs": "https://docs.python.org/3/",
    "sqlite-docs": "https://www.sqlite.org/docs.html",
    "linux-kernel": "https://docs.kernel.org/",
    "linux-man": "https://man7.org/linux/man-pages/index.html",
    "linux-bash": "https://www.gnu.org/software/bash/manual/html_node/What-is-Bash_003f.html",
}

def source_url(source_id):
    if not isinstance(source_id, str) or source_id not in APPROVED_SOURCES:
        raise ValueError("Source not approved")
    return APPROVED_SOURCES[source_id]

def intake(source_id, final_url, title, content):
    """Validate supplied public text; provenance is asserted, not authenticated."""
    expected = source_url(source_id)
    if final_url != expected:
        raise ValueError("Source URL mismatch")
    parsed = urlsplit(final_url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Invalid source URL")
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValueError("Invalid source title")
    if not isinstance(content, str) or not content.strip() or len(content) > 16000:
        raise ValueError("Invalid source content")
    if any(ord(c) < 32 and c not in "\n\r\t" for c in title + content):
        raise ValueError("Invalid source characters")
    title = require_screened_text(title.strip())
    content = require_screened_text(content.strip())
    digest = sha256(content.encode("utf-8")).hexdigest()
    return SourceCandidate(source_id, expected, title, content, digest,
                           datetime.now(timezone.utc).isoformat())
