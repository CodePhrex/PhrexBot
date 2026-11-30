"""Closed vocabulary responses; no inference or external requests."""
_RESPONSES = {
    'hello': 'Hello. Systems online. Ready to assist.',
    'hi': 'Hello. Systems online. Ready to assist.',
    'hey': 'Hello. Systems online. Ready to assist.',
    'thanks': 'You are welcome.',
    'thank you': 'You are welcome.',
}

def instant_response(question, *, user, administrators):
    if not user or user == '*' or user not in administrators:
        return None
    if not isinstance(question, str) or len(question) > 64:
        return None
    return _RESPONSES.get(question.strip().lower().rstrip('!.?'))
