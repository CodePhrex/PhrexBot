"""Compact, unsaved production report rendering; no readiness inference."""
import re
from standalone_runtime_diagnostics import FIELDS

def diagnostic_rows(result):
    if result.status != "ok":
        return (("WARNING","│ Production diagnostics: "+result.status),
                ("WARNING",result.text))
    allowed={label:values for _,label,values in FIELDS}
    colors={"responsive":"SUCCESS","available":"SUCCESS","configured":"PHREX",
            "running":"SUCCESS","unknown":"WARNING","degraded":"WARNING",
            "missing":"WARNING","stopped":"WARNING","disabled":"SYSTEM"}
    rows=[("PHREX","RUNTIME INTELLIGENCE")]
    for line in result.text.splitlines():
        label,sep,value=line.partition(": ")
        if sep and label in allowed and value in allowed[label]:
            rows.append((colors.get(value,"SYSTEM"),"│ "+label+": "+value))
        elif label == "Credential remaining at snapshot" and sep:
            match=re.fullmatch(r"([0-9]{1,4})s",value)
            seconds=int(match[1]) if match else None
            if seconds is not None and 0 <= seconds <= 3600:
                rows.append(("WARNING" if seconds <= 300 else "SUCCESS",f"│ Credential remaining at snapshot: {seconds//60}m {seconds%60:02d}s"))
            else:
                rows.append(("WARNING","│ Credential remaining at snapshot: unknown"))
        else:
            rows.append(("SYSTEM",line))
    rows.append(("TELEMETRY","Session only; not saved or sent to the model."))
    return tuple(rows)
