"""Slack-native presentation primitives; untrusted content remains plain text."""
BRAND = "PHREX"
TAGLINE = "Intelligence. Automation. Command."
PALETTE = ("#03060D", "#081525", "#006CFF", "#00D9FF", "#8B35FF", "#E8F2FF")

def plain_sections(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 12000:
        raise ValueError("Invalid presentation content")
    return [{"type": "section", "text": {"type": "plain_text", "text": value[i:i+2900]}}
            for i in range(0, len(value), 2900)]

def header(title):
    if not isinstance(title, str) or not title.strip() or len(title) > 150:
        raise ValueError("Invalid header")
    return {"type": "header", "text": {"type": "plain_text", "text": title}}

def divider():
    return {"type": "divider"}

def context(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 2900:
        raise ValueError("Invalid context")
    return {"type": "context", "elements": [{"type": "plain_text", "text": value}]}
