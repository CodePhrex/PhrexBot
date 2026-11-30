"""Bounded, numeric-only diagnostic timing from the local engine."""

def timing_summary(payload):
    if not isinstance(payload, dict):
        return "timing unavailable"
    fields = {}
    for key in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration", "eval_count"):
        value = payload.get(key)
        if type(value) is int and 0 <= value <= 10**15:
            fields[key] = value
    if "load_duration" not in fields:
        return "timing unavailable"
    load = fields["load_duration"] // 1000000
    parts = [f"load {load}ms", "loading overhead high" if load >= 1000 else "loading overhead low"]
    for key, label in (("prompt_eval_duration", "prompt"), ("eval_duration", "generation")):
        if key in fields:
            parts.append(f"{label} {fields[key] // 1000000}ms")
    if fields.get("eval_duration", 0) >= 1000000 and "eval_count" in fields:
        rate = fields["eval_count"] * 1000000000 / fields["eval_duration"]
        if rate <= 100000:
            parts.append(f"{rate:.1f} tokens/s")
    return "; ".join(parts)
