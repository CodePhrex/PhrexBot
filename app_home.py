"""Read-only App Home template; no private operational data."""
from circuit_presentation import masthead, module, footer, spine

def build_home(*, team, expected_team, user, administrators):
    if not team or team != expected_team or not user or user == "*":
        raise PermissionError("Workspace identity required")
    admin = user in administrators
    def literal_block(text):
        # App Home supports native sections; fixed strings contain no user input.
        return {"type":"section","text":{"type":"mrkdwn","text":"```"+text+"```","verbatim":True}}
    def link(label,url):
        return {"type":"button","text":{"type":"plain_text","text":label},"url":url,"action_id":"home_"+label.lower().replace(" ","_")}
    blocks=[
        literal_block(masthead()+"\n"+spine()+"\n"+module("01 // PROJECT INTELLIGENCE",[
            "/phrex status  - project status",
            "/phrex builds  - workflow results",
            "/phrex alerts  - recent workflow failures",
        ])),
        literal_block(spine()+"\n"+module("02 // OPERATIONAL RESOURCES",[
            "/phrex help    - available commands",
            "/phrex digest  - repository summary",
        ])),
        {"type":"actions","elements":[link("GitHub","https://github.com/CodePhrex"),link("Slack Help","https://slack.com/help")]},
    ]
    if admin:
        blocks.append(literal_block(spine()+"\n"+module("03 // ADMINISTRATOR RESOURCES",[
            "/phrex dashboard - authorized operational dashboard",
        ])))
    blocks.append(literal_block(spine()+"\n"+module("ACCESS CONTROL",[
        "Command availability depends on configuration and permissions.",
        "No live metrics displayed.",
    ])+"\n"+spine()+"\n"+footer()))
    return {"type":"home","blocks":blocks}
