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

def register_home(app, team, users, administrators):
    """Publish only the static Home template to an authorized opening user."""
    def handle(body, client, logger):
        event = body.get("event")
        if not isinstance(event, dict) or body.get("team_id") != team or not team:
            return
        user = event.get("user")
        if (event.get("type") != "app_home_opened" or event.get("tab") != "home"
                or not isinstance(user, str) or not user or user == "*"
                or user not in users or event.get("bot_id") or event.get("subtype")):
            return
        try:
            view = build_home(team=body["team_id"], expected_team=team,
                              user=user, administrators=administrators)
            result = client.views_publish(user_id=user, view=view)
            if not result.get("ok"):
                logger.warning("Phrex Home publication unavailable")
        except Exception:
            logger.warning("Phrex Home publication unavailable")
    app.event("app_home_opened")(handle)

    def acknowledge_link(ack):
        ack()
    app.action("home_github")(acknowledge_link)
    app.action("home_slack_help")(acknowledge_link)
