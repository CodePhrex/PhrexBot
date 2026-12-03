"""Presentation-only metrics; never infer health or modify source values."""
import re

RESOURCE=re.compile(r"^(CPU|Memory|Storage): ([0-9]+(?:\.[0-9]+)?)%$")
FIELD=re.compile(r"^([A-Za-z][A-Za-z0-9 /_-]{0,29}): (.+)$")
STATES={"running":"+","stopped":"-","responsive":"+","unknown":"?","unavailable":"?","disabled":"-","available":"+","missing":"!","critical":"X","configured":"+","processing":">","failed":"X","warning":"!"}

def metric_lines(value):
    lines=value.split("\n")
    result=[]
    for line in lines:
        match=RESOURCE.fullmatch(line)
        if match and 0<=float(match[2])<=100:
            filled=int(float(match[2])*20/100)
            result.append(f"{match[1]:<30}: [{ '#' * filled + '-' * (20-filled)}] {match[2]}%")
            continue
        match=FIELD.fullmatch(line)
        if match and line.isascii():
            label, raw=match.groups()
            shown=f"[{STATES[raw]}] {raw.upper()}" if raw in STATES else raw
            aligned=f"{label:<30}: {shown}"
            if len(aligned)<=66:
                result.append(aligned)
                continue
        result.append(line)
    return "\n".join(result)
