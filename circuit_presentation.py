"""Fixed-width ASCII circuit primitives; no telemetry or routing decisions."""
WIDTH=68
WORDMARK=(
    r"  _____  _    _ _____  ________   __",
    r" |  __ \| |  | |  __ \|  ____\ \ / /",
    r" | |__) | |__| | |__) | |__   \ V /",
    r" |  ___/|  __  |  _  /|  __|   > <",
    " | |    | |  | | | \\ \\| |____ / . \\",
    " |_|    |_|  |_|_|  \\_\\______/_/ \\_\\",
)

def border(junction=False, heavy=True):
    char="=" if heavy else "-"
    if junction:
        return "+"+char*(WIDTH//2)+"+"+char*(WIDTH-WIDTH//2-1)+"+"
    return "+"+char*WIDTH+"+"

def row(value):
    if len(value)>WIDTH-2 or not value.isascii() or "\t" in value:
        return value
    return "| "+value.ljust(WIDTH-2)+" |"

def spine():
    return "\n".join(" "*(1+WIDTH//2)+c for c in ("|","V"))

def masthead():
    return "\n".join([border(),*(row(s) for s in WORDMARK),
        row(""),row("C O D E P H R E X  / /  I N T E L L I G E N C E"),
        row("Intelligence. Automation. Command."),
        row("https://codephrex.com"),border(True)])

def module(title, lines):
    return "\n".join([border(True),row(title),border(heavy=False),
        *(row(s) for s in lines),border(True)])

def footer():
    return "\n".join([border(True),row("CODEPHREX // END OF TRANSMISSION"),border()])

def console(panels, max_chars=2800):
    """Combine panels without truncating; keep separate groups if limits require."""
    if not 1000<=max_chars<=2900:
        raise ValueError("invalid console budget")
    pieces=[masthead(),*panels,footer()]
    if any(len(piece)+len(spine())+1>max_chars for piece in pieces):
        raise ValueError("oversized panel")
    result=[]
    pending=""
    for piece in pieces:
        joined=pending+"\n"+spine()+"\n"+piece if pending else piece
        if pending and len(joined)>max_chars:
            result.append(pending)
            pending=spine()+"\n"+piece
        else:
            pending=joined
    if pending:
        result.append(pending)
    return result
