"""Presentation primitives; caller supplies observed values and topology."""
import math

def gauge(value, cells=20):
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=100:
        raise ValueError("invalid percentage")
    if type(cells) is not int or not 1<=cells<=30:
        raise ValueError("invalid gauge width")
    filled=int(value*cells/100)
    return "["+"#"*filled+"."*(cells-filled)+"]"

def distribution(items, cells=20):
    if type(cells) is not int or not 1<=cells<=30:
        raise ValueError("invalid chart width")
    if not isinstance(items,(list,tuple)) or len(items)>20:
        raise ValueError("invalid observations")
    for label,count in items:
        if not isinstance(label,str) or not label.isascii() or not 1<=len(label)<=16 or not label.isprintable():
            raise ValueError("invalid label")
        if type(count) is not int or not 0<=count<=10**12:
            raise ValueError("invalid count")
    peak=max((count for _,count in items),default=0)
    return [f"{label:<16} | "+("#"*(count*cells//peak) if peak else "")+f" {count}" for label,count in items]

def intelligence_diagram():
    """Conceptual topology, not evidence of connectivity or availability."""
    return [
        "               CONCEPTUAL ARCHITECTURE",
        "                     +-------+",
        "                     | PHREX |",
        "                     +---+---+",
        "                         |",
        "           +-------------+-------------+",
        "           |                           |",
        "      +----+----+                 +----+----+",
        "      |  CORE   |                 |  CLOUD  |",
        "      +---------+                 +---------+",
        "          Availability reported separately.",
    ]

def execution_timeline(stage, reference):
    """Only claim stages actually observed; later stages are not confirmed."""
    import re
    if not isinstance(reference,str) or not re.fullmatch(r"[a-f0-9]{4}",reference):
        raise ValueError("invalid reference")
    if not isinstance(stage,str) or not stage.strip():
        raise ValueError("invalid stage")
    return ["[+] REQUEST RECEIVED",
            " |",
            "[>] PROCESSING",
            "     "+stage,
            " |",
            "[ ] RESPONSE DELIVERY (not yet confirmed)",
            "",
            "REF: "+reference.upper()+" | DELIVERY: PRIVATE"]
