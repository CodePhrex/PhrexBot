"""Reviewed introductory subject routes, not a semantic classifier."""
ROUTES = {
    "linux": "linux-kernel",
    "linux kernel": "linux-kernel",
    "linux manual pages": "linux-man",
    "bash": "linux-bash",
    "gnu bash": "linux-bash",
}

def reviewed_route(subject):
    if not isinstance(subject,str):
        return None
    return ROUTES.get(" ".join(subject.casefold().split()))
