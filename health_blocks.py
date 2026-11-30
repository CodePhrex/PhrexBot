"""Bounded, plain-text Slack health sections."""

GROUPS = (
    ("System status", ("Overall health:", "Command handler:", "Runtime PID:", "Runtime uptime:", "Windows service", "Recovery configuration:")),
    ("Resources", ("CPU:", "Memory:", "Storage:", "Resource warning:")),
    ("Intelligence engine", ("AI ",)),
    ("Connectivity and inventory", ("GitHub ", "Slack ", "Repository inventory:")),
)


def health_blocks(report):
    lines = report.splitlines()[1:]
    blocks = [{"type": "header", "text": {"type": "plain_text", "text": "PHREX | SYSTEM HEALTH"}}]
    for title, prefixes in GROUPS:
        selected = [line for line in lines if line.startswith(prefixes)]
        if selected:
            blocks.append({"type": "divider"})
            blocks.append({"type": "section", "text": {"type": "plain_text", "text": (title + "\n" + "\n".join(selected))[:3000]}})
    blocks.append({"type": "context", "elements": [{"type": "plain_text", "text": "Intelligence. Automation. Command."}]})
    return blocks
