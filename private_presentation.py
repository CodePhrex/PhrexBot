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
    """Preserve the full native answer and private metadata inside a Circuit envelope."""
    from circuit_presentation import masthead, module, spine, footer
    from ascii_presentation import literal_block
    payload = final_payload(answer, request_id, elapsed)
    if isinstance(answer, AttributedAnswer) and answer.tier == "Operational Intelligence":
        from operational_navigation import operational_blocks
        payload["blocks"] = operational_blocks(answer) + [payload["blocks"][-1]]
        return payload
    native = payload["blocks"]
    if len(native) + 2 <= 50:
        payload["blocks"] = [
            literal_block(masthead()+"\n"+spine()+"\n"+module("INTELLIGENCE RESPONSE",[
                "Response content follows.",
            ])),
            *native[:-1],
            literal_block(spine()+"\n"+footer()),
            native[-1],
        ]
    return payload
