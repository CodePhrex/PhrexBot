"""CHROMA: semantic colors from trusted routing, never inferred from answer text."""
from copy import deepcopy
from types import MappingProxyType

COLORS = MappingProxyType({
    "operational": "#006CFF", "success": "#22C55E", "neural": "#8B5CF6",
    "warning": "#EAB308", "transition": "#F97316", "critical": "#EF4444",
    "sentinel": "#00D9FF", "neutral": "#94A3B8",
    "memory": "#8B5CF6", "brilliance": "#38BDF8", "nexus": "#00D9FF",
    "experience": "#14B8A6",
    "system": "#94A3B8", "processing": "#EAB308", "cloud": "#448AFF",
})
LABELS = MappingProxyType({
    "operational": "🔵 Operational Intelligence", "success": "🟢 Success",
    "neural": "🟣 Neural Intelligence", "warning": "🟡 Warning",
    "transition": "🟠 Transition", "critical": "🔴 Critical",
    "sentinel": "🔷 CI Sentinel", "neutral": "⚪ Information",
    "memory": "🟣 Neural Memory", "brilliance": "🔵 Phrex Brilliance",
    "nexus": "🔷 Neural Nexus", "experience": "🟢 Experiential Intelligence",
    "system": "SYSTEM", "processing": "PROCESSING", "cloud": "NEURAL CLOUD",
})

def provider_tone(tier):
    return {"Neural Core":"neural","Neural Cloud":"cloud","Neural Lite":"operational",
            "Operational Intelligence":"operational"}.get(tier)

def lifecycle_tone(event):
    """Presentation only: map an explicit runtime event, not message content."""
    return {"online":"success","offline":"warning","interrupted":"critical",
            "recovered":"success"}.get(event,"system")

def sentinel_delivery_tone(state):
    """Delivery status is not a repair outcome."""
    return {"sent":"success","rate_limited":"warning","uncertain":"warning",
            "idle":"neutral"}.get(state,"sentinel")

def accent(payload, tone):
    """Wrap prepared message blocks, keeping text fallback and delivery scope.
    
    Interactive controls, links, rich text, existing attachments and unsupported
    block types remain in their original top-level layout pending live validation.
    """
    if tone not in COLORS or payload.get("attachments"):
        return payload
    blocks = payload.get("blocks")
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= 45:
        return payload
    if any(not isinstance(b, dict) or b.get("type") not in
           ("header", "section", "context", "divider") or "accessory" in b
           for b in blocks):
        return payload
    if any(b.get("type") == "section" and not isinstance(b.get("text"),dict)
           and not isinstance(b.get("fields"),list) for b in blocks):
        return payload
    # AttributedAnswer is an immutable str subclass with a two-argument constructor.
    # Copy the JSON structure, not that Python object or its routing metadata.
    def clone(value):
        if isinstance(value, str):
            return str(value)
        if isinstance(value, dict):
            return {k: clone(v) for k, v in value.items()}
        if isinstance(value, list):
            return [clone(v) for v in value]
        return deepcopy(value)
    result = clone(payload)
    contents = result.pop("blocks")
    label = {"type":"context","elements":[{"type":"plain_text","text":LABELS[tone]}]}
    result["attachments"] = [{"color":COLORS[tone],"blocks":[label,*contents]}]
    return result

def command_tone(text):
    # Only exact registered command tokens; never inspect the generated answer.
    parts = text.strip().lower().split() if isinstance(text,str) else []
    if not parts or parts[0] == "help":
        return "neutral"
    if parts[0] in ("status","builds","progress","digest","alerts","approvals",
                    "security","tasks","dashboard","health","providers","metrics",
                    "diagnostics","performance","history","queue","executing"):
        return "operational"
    if parts[0] in ("teach","remember","recall","correct","forget","knowledge","memory","ingest","documents","inbox","search"):
        return "memory"
    if parts[0] in ("learn","master","brilliance"):
        return "brilliance"
    if parts[0] == "nexus":
        return "nexus"
    if parts[0] == "experience":
        return "experience"
    if parts[0] == "explain":
        return "neural"
    return None
