"""Presentation only: authorization and metrics remain in provider_commands."""
from visual_presentation import header, divider, plain_sections, context, TAGLINE

def provider_payload(report):
    payload = {"text": report, "response_type": "ephemeral"}
    if not isinstance(report, str) or not report.startswith("PHREX | "):
        return payload
    if len(report) > 12000:
        return payload
    blocks = []
    pending = []
    def flush():
        body = "\n".join(pending).strip()
        if body:
            blocks.extend(plain_sections(body))
        pending.clear()
    for line in report.splitlines():
        if line.startswith("PHREX | ") and len(line) <= 150:
            flush()
            if blocks:
                blocks.append(divider())
            blocks.append(header(line))
        else:
            pending.append(line)
    flush()
    blocks.append(context("PHREX | " + TAGLINE))
    if len(blocks) <= 45:
        payload["blocks"] = blocks
    return payload

def circuit_provider_payload(report):
    """Render structured provider prose once, preserving original fallback and privacy."""
    from textwrap import wrap
    from circuit_presentation import WIDTH, module, console
    from ascii_presentation import literal_block
    payload = provider_payload(report)
    if "blocks" not in payload:
        return payload
    panels = []
    title = None
    lines = []
    def flush():
        if title is None:
            return
        # Keep every source line, but omit purely decorative blank rows.
        # Bound panels to fit the shared console budget.
        rows = lines or [""]
        for i in range(0, len(rows), 28):
            heading = title if i == 0 else "CONTINUED"
            panels.append(module(heading, rows[i:i+28]))
    for line in report.splitlines():
        # Non-ASCII or control-bearing content stays in the safe native renderer.
        if not line.isascii() or any(ord(c)<32 or ord(c)==127 for c in line):
            return payload
        if line.startswith("PHREX | ") and len(line)<=WIDTH-2:
            flush()
            title = line
            lines = []
        elif line.strip():
            if title is None:
                return payload
            lines.extend(wrap(line,width=WIDTH-2,break_long_words=True,
                              break_on_hyphens=False,drop_whitespace=False,
                              replace_whitespace=False))
    flush()
    try:
        groups = console(panels)
    except ValueError:
        return payload
    if len(groups)+1<=50:
        payload["blocks"] = [literal_block(group) for group in groups] + [context("PHREX | " + TAGLINE)]
    return payload
