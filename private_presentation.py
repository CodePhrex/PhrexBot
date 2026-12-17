"""Private Slack response payloads; never publish partial operational content."""
from response_attribution import AttributedAnswer, TIERS
from visual_presentation import BRAND, header, divider, context, plain_sections, formatted_sections

def final_payload(answer, request_id, elapsed):
    blocks = plain_sections(answer)
    tier = answer.tier if isinstance(answer, AttributedAnswer) and answer.tier in TIERS else None
    prefix = f"{tier} | " if tier else ""
    if tier:
        blocks = formatted_sections(answer)
        blocks = [header(f"{BRAND} | {tier}"), divider(), *blocks, divider()]
    blocks.append(context(f"{prefix}Ref {request_id[-4:]} | Elapsed: {elapsed:.1f}s"))
    return {"text": answer, "blocks": blocks, "response_type": "ephemeral"}

def circuit_final_payload(answer, request_id, elapsed):
    """Compatibility entry point for the native Nexus response presentation."""
    payload = final_payload(answer, request_id, elapsed)
    if isinstance(answer, AttributedAnswer) and answer.tier == "Operational Intelligence":
        from operational_navigation import operational_blocks
        payload["blocks"] = operational_blocks(answer) + [payload["blocks"][-1]]
    if isinstance(answer, AttributedAnswer):
        from chroma import accent, provider_tone
        payload = accent(payload, provider_tone(answer.tier))
    return payload

def processing_payload(stage, request_id):
    """Private progress notice, separate from final provider output."""
    from chroma import accent
    ref=request_id[-4:]
    fallback=f"Processing | {stage} | Ref {ref}"
    fallback=fallback.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
    return accent({"text":fallback,"blocks":[header("PHREX | PROCESSING"),
        *plain_sections(stage),context(f"Ref {ref}")],"response_type":"ephemeral",
        "unfurl_links":False,"unfurl_media":False},"processing")
