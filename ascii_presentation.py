"""Shared Slack presentation. Preserve structured content, privacy and controls."""
from command_reference import panel, WIDTH
from ascii_metrics import metric_lines
from circuit_presentation import masthead, footer, spine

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
    if blocks and any(_literal(b).startswith(masthead()) for b in blocks):
        return result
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
        value=result.get("text")
        title = {
            "Not authorized.": "ACCESS DENIED",
            "Administrator access required.": "ACCESS DENIED",
            "Retry unavailable.": "REQUEST UNAVAILABLE",
            "Conversational intelligence is not configured.": "CONFIGURATION REQUIRED",
        }.get(value, "RESPONSE") if isinstance(value,str) else "RESPONSE"
        body=ascii_blocks(value,title)
        if body and len(body)<50:
            result["blocks"]=[brand_block(),*body]
    return result

def wrap_respond(respond):
    def wrapped(*args,**kwargs):
        if args:
            return respond(*args,**kwargs)
        return respond(**connect(kwargs))
    return wrapped

def _literal(block):
    try:
        if block["type"]=="rich_text" and len(block["elements"])==1:
            element=block["elements"][0]
            if element["type"]=="rich_text_preformatted" and len(element["elements"])==1:
                item=element["elements"][0]
                if item["type"]=="text" and isinstance(item["text"],str):
                    return item["text"]
    except (KeyError,TypeError,IndexError):
        pass
    return ""

def connect(payload):
    """Join adjacent literal panels; never move native controls or drop content."""
    result=present(payload)
    blocks=result.get("blocks",[])
    if not blocks or any(_literal(b).startswith(masthead()) for b in blocks):
        return result
    if any(b.get("type")=="section" and "CODEPHREX | PHREX COMMAND CENTER" in b.get("text",{}).get("text","") for b in blocks):
        return result
    if blocks[0]!=brand_block():
        return result
    output=[]
    pending=masthead()
    def flush():
        nonlocal pending
        if pending:
            output.append(literal_block(pending))
            pending=""
    for block in blocks[1:]:
        value=_literal(block)
        if not value:
            flush()
            output.append(block)
            continue
        joined=pending+"\n"+spine()+"\n"+value if pending else spine()+"\n"+value
        if len(joined)>2800:
            flush()
            pending=spine()+"\n"+value
            if len(pending)>2800:
                output.append(block)
                pending=""
        else:
            pending=joined
    tail=spine()+"\n"+footer()
    if pending and len(pending)+len(tail)+1<=2800:
        pending+="\n"+tail
        flush()
    else:
        flush()
        output.append(literal_block(tail))
    if len(output)<=50:
        return dict(result,blocks=output)
    return result

def connect_log(payload):
    """Frame approved operational log records without changing fallback text."""
    from textwrap import wrap
    value=payload.get("text")
    if not isinstance(value,str) or not value.isascii() or not value.strip() or "\t" in value or "\n" in value:
        return connect(payload)
    lines=wrap(value,width=WIDTH-2,break_long_words=True,break_on_hyphens=False,replace_whitespace=False,drop_whitespace=False)
    rendered=connect(dict(payload,text="\n".join(lines)))
    rendered["text"]=value
    return rendered
