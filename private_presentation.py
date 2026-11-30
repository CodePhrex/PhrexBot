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
