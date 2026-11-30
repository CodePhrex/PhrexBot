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
