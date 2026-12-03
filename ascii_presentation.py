"""Shared Slack presentation. Preserve structured content, privacy and controls."""
from command_reference import panel

def brand_block(title="PHREX | INTELLIGENCE SYSTEMS"):
    # Native preformatted literal text prevents markup/mention injection.
    return {"type":"rich_text","elements":[{"type":"rich_text_preformatted",
        "elements":[{"type":"text","text":panel(title,["https://codephrex.com"])}]}]}

def ascii_blocks(value):
    # Keep arbitrary content verbatim: do not wrap or reinterpret code, URLs or mentions.
    if not isinstance(value,str) or not value.strip():
        return []
    return [{"type":"rich_text","elements":[{"type":"rich_text_preformatted",
        "elements":[{"type":"text","text":value[i:i+2900]}]}]}
        for i in range(0,len(value),2900)]

def present(payload):
    result=dict(payload)
    blocks=result.get("blocks")
    if blocks:
        # Preserve buttons, charts, links, attribution and all existing block elements.
        # The help menu already uses its own ASCII branding.
        if any(b.get("type")=="section" and "CODEPHREX | PHREX COMMAND CENTER" in b.get("text",{}).get("text","") for b in blocks):
            return result
        if len(blocks)<50:
            result["blocks"]=[brand_block(),*blocks]
    else:
        body=ascii_blocks(result.get("text"))
        if body and len(body)<50:
            result["blocks"]=[brand_block(),*body]
    return result

def wrap_respond(respond):
    def wrapped(*args,**kwargs):
        if args:
            return respond(*args,**kwargs)
        return respond(**present(kwargs))
    return wrapped
