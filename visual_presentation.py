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

def formatted_sections(value):
    """Recognize headings outside fenced code; never interpret mentions or links."""
    fallback = plain_sections(value)
    import re
    blocks = []
    pending = []
    fenced = False
    def flush():
        body = "\n".join(pending)
        if body.strip():
            blocks.extend(body_sections(body))
        pending.clear()
    for line in value.split("\n"):
        if line.lstrip().startswith((" ```".strip(), "~~~")):
            fenced = not fenced
        match = re.fullmatch(r"#{1,6} +([^\n]{1,150})", line) if not fenced else None
        if match and match.group(1).strip():
            flush()
            blocks.append({"type": "rich_text", "elements": [{"type": "rich_text_section",
                "elements": [{"type": "text", "text": match.group(1), "style": {"bold": True}}]}]})
        else:
            pending.append(line)
        if len(blocks) > 40:
            return fallback
    flush()
    return blocks if len(blocks) <= 40 else fallback

def inline_elements(line):
    """Small non-nesting Markdown subset; only literal text elements."""
    import re
    pattern = re.compile(r"(?<!\\)(\*\*([^*\n]+)\*\*|`([^`\n]+)`)")
    elements = []
    end = 0
    for match in pattern.finditer(line):
        if match.start() > end:
            elements.append({"type": "text", "text": line[end:match.start()]})
        elements.append({"type": "text", "text": match.group(2) or match.group(3),
                         "style": {"bold" if match.group(2) else "code": True}})
        end = match.end()
    if end < len(line):
        elements.append({"type": "text", "text": line[end:]})
    return elements

def body_sections(body):
    """Format short, unfenced paragraphs and simple bullet lists."""
    import re
    if len(body) > 2900 or any(line.lstrip().startswith(("```", "~~~")) for line in body.splitlines()):
        return plain_sections(body)
    lines = body.split("\n")
    if not any(re.fullmatch(r"[-*] +(.+)", line) or any("style" in e for e in inline_elements(line)) for line in lines):
        return plain_sections(body)
    elements = []
    bullets = []
    def flush():
        if bullets:
            elements.append({"type": "rich_text_list", "style": "bullet", "elements": list(bullets)})
            bullets.clear()
    for line in lines:
        match = re.fullmatch(r"[-*] +(.+)", line)
        if match:
            bullets.append({"type": "rich_text_section", "elements": inline_elements(match.group(1))})
        else:
            flush()
            elements.append({"type": "rich_text_section", "elements": inline_elements(line or "\n")})
    flush()
    if len(elements) > 40 or sum(len(inline_elements(line)) for line in lines) > 100:
        return plain_sections(body)
    return [{"type": "rich_text", "elements": elements}]


def native_respond(respond, tone=None):
    """Deliver prepared blocks unchanged; render unstructured replies literally."""
    def wrapped(*args, **kwargs):
        if not args and not kwargs.get("blocks") and isinstance(kwargs.get("text"), str):
            value = kwargs["text"]
            if value.strip() and len(value) <= 12000:
                kwargs["blocks"] = plain_sections(value)
            # Bolt Respond does not accept the Web API mrkdwn keyword.
            # Literal blocks preserve untrusted content without interpreting markup.
            if kwargs.get("blocks"):
                kwargs["text"] = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                kwargs["unfurl_links"] = False
                kwargs["unfurl_media"] = False
        if not args:
            kwargs.pop("mrkdwn", None)
        if not args and tone is not None:
            from chroma import accent
            kwargs = accent(kwargs, tone)
        return respond(*args, **kwargs)
    return wrapped
