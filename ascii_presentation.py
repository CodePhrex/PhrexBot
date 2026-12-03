"""Shared Slack presentation. Preserve structured content, privacy and controls."""
from command_reference import panel, WIDTH
from ascii_metrics import metric_lines

def literal_block(value):
    return {"type":"rich_text","elements":[{"type":"rich_text_preformatted",
        "elements":[{"type":"text","text":value}]}]}

def brand_block(title="PHREX | INTELLIGENCE SYSTEMS"):
    return literal_block(panel(title,["https://codephrex.com"]))

def ascii_blocks(value, title="RESPONSE"):
    # Preserve code, whitespace, Unicode, and long URLs rather than reflowing them.
    if not isinstance(value,str) or not value.strip():
        return []
    border="+"+"-"*WIDTH+"+"
    heading=panel(title,[]).splitlines()[:2]
    prefix="\n".join([*heading,border])+"\n"
    result=[]
    pending=[]
    size=len(prefix)+len(border)
    for line in value.split("\n"):
        # Long or non-ASCII lines remain literal, with no misleading right border.
        if len(line)<=WIDTH-2 and line.isascii() and "\t" not in line:
            row="| "+line.ljust(WIDTH-2)+" |"
        else:
            row=line
        if len(row)>2600:
            if pending:
                result.append(literal_block(prefix+"\n".join(pending)+"\n"+border))
                pending=[]
                size=len(prefix)+len(border)
            result.extend(literal_block(row[i:i+2600]) for i in range(0,len(row),2600))
            continue
        if pending and size+len(row)+1>2800:
            result.append(literal_block(prefix+"\n".join(pending)+"\n"+border))
            pending=[]
            size=len(prefix)+len(border)
        pending.append(row)
        size+=len(row)+1
    if pending:
        result.append(literal_block(prefix+"\n".join(pending)+"\n"+border))
    return result

def present(payload):
    result=dict(payload)
    blocks=result.get("blocks")
    if blocks:
        if any(b.get("type")=="section" and "CODEPHREX | PHREX COMMAND CENTER" in b.get("text",{}).get("text","") for b in blocks):
            return result
        if blocks[0]==brand_block():
            return result
        converted=[brand_block()]
        title="RESPONSE"
        for block in blocks:
            t=block.get("text",{})
            if block.get("type")=="header" and t.get("type")=="plain_text":
                title=t["text"]
                converted.append(literal_block(panel(title,[])))
            elif block.get("type")=="section" and t.get("type")=="plain_text" and set(block)<= {"type","text"}:
                value=t["text"]
                if title.startswith(("PHREX | SYSTEM HEALTH","PHREX | Execution Intelligence","PHREX | Provider","PHREX | provider")):
                    value=metric_lines(value)
                converted.extend(ascii_blocks(value,title) or [block])
            else:
                converted.append(block)
        if len(converted)<=50:
            result["blocks"]=converted
        elif len(blocks)<50:
            result["blocks"]=[brand_block(),*blocks]
    else:
        body=ascii_blocks(result.get("text"))
        if body and len(body)<50:
            result["blocks"]=[brand_block(),*body]
    return result

def wrap_respond(respond):
    def wrapped(*args,**kwargs):
        if args:
            return respond(*args,**kwargs)
        return respond(**present(kwargs))
    return wrapped
