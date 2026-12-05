"""Transport-neutral project report logic; explicit injected I/O."""
import requests
from concurrent.futures import ThreadPoolExecutor

def project_report(command, repos, token, *, fetch, snapshot, help_text, strict=False):
    parts = command.lower().split()
    action = parts[0] if parts else "help"
    if action == "help":
        return help_text
    if action == "tasks":
        return snapshot() if len(parts) == 1 else help_text
    if action not in {"status", "builds", "progress", "digest", "alerts", "approvals", "security"} or len(parts) > 2:
        return help_text
    if len(parts) == 2 and parts[1] not in repos:
        return "Unknown project. Available: " + ", ".join(repos)
    selected = {parts[1]: repos[parts[1]]} if len(parts) == 2 else repos
    lines = ["CODEPHREX | COMMAND CENTER"]
    def inspect(item):
        alias, repo = item
        try:
            if action == "status":
                data = fetch(repo, "pulls?state=open&per_page=1", token)
                state = "Open pull requests present" if data else "No open pull requests"
            elif action == "approvals":
                data = fetch(repo, "pulls?state=open&per_page=10", token)
                candidates = []
                for pr in data:
                    if pr.get("draft"):
                        continue
                    number = int(pr["number"])
                    requested = len(pr.get("requested_reviewers", [])) + len(pr.get("requested_teams", []))
                    candidates.append(f"#{number} ({requested} requested reviewers/teams)")
                state = "Open non-draft PRs (first 10; not a mergeability verdict): " + (", ".join(candidates) or "none returned")
            elif action == "alerts":
                data = fetch(repo, "actions/runs?status=completed&per_page=10", token).get("workflow_runs", [])
                failed = [f"{r['id']} ({r['conclusion']})" for r in data if r.get("conclusion") in {"failure", "timed_out", "action_required"}]
                state = "Failed/action-required runs among latest 10 completed: " + (", ".join(failed) or "none returned")
            elif action == "security":
                data = fetch(repo, "dependabot/alerts?state=open&per_page=10", token)
                counts = {}
                for alert in data:
                    severity = alert.get("security_advisory", {}).get("severity", "unknown")
                    if severity not in {"critical", "high", "medium", "low"}:
                        severity = "unknown"
                    counts[severity] = counts.get(severity, 0) + 1
                state = "Open Dependabot alerts returned (max 10): " + str(len(data))
                if counts:
                    state += "; " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
            elif action == "progress":
                data = fetch(repo, "commits?per_page=1", token)
                state = "Latest commit " + data[0]["sha"][:7] if data else "No commits returned"
            else:
                data = fetch(repo, "actions/runs?per_page=1", token).get("workflow_runs", [])
                state = (data[0].get("conclusion") or data[0].get("status") or "Unknown") if data else "No workflow runs returned"
            if action == "digest":
                prs = fetch(repo, "pulls?state=open&per_page=1", token)
                state = "Latest workflow: " + state + ("; open PRs present" if prs else "; no open PRs")
            return f"{alias}: {state} | https://github.com/{repo}"
        except (requests.RequestException, ValueError, KeyError, TypeError):
            if strict: raise
            return f"{alias}: Data unavailable"
    with ThreadPoolExecutor(max_workers=3) as pool:
        lines.extend(pool.map(inspect, selected.items()))
    return "\n".join(lines)
