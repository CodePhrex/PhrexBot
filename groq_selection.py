from groq_registry import DEFAULT_CHAT, require_model

def select_model(canonical, advanced=False):
    # Called only after the existing public-input authorization gate.
    if advanced is True and canonical in (
        "explain quantum computing", "explain relativity", "explain calculus",
        "explain neural networks",
    ):
        return require_model("openai/gpt-oss-120b", "chat")
    return require_model(DEFAULT_CHAT, "chat")
