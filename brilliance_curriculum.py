"""Deterministic curriculum previews; no network, queue or publication effects."""
LINUX = (
    ("Kernel and architecture", ("Linux kernel", "Linux processes", "Linux memory management", "Linux drivers")),
    ("System administration", ("Linux users and groups", "Linux systemd", "Linux package management", "Linux service diagnostics")),
    ("Networking", ("Linux TCP IP", "Linux DNS", "Linux routing", "Linux network diagnostics")),
    ("Security", ("Linux permissions", "Linux firewall", "Linux security updates", "Linux access control")),
    ("Shell and automation", ("Bash scripting", "Linux shell pipelines", "Linux cron", "Linux shell error handling")),
    ("Storage", ("Linux filesystems", "Linux mounts", "Linux LVM", "Linux storage diagnostics")),
)

def preview(subject):
    if not isinstance(subject,str) or subject.strip().casefold() != "linux":
        return "No reviewed curriculum available for this subject."
    count=sum(len(items) for _,items in LINUX)
    return ("Linux curriculum | "+str(len(LINUX))+" domains | "+str(count)+" objectives\n"+
            "\n".join(name+": "+", ".join(items) for name,items in LINUX)+
            "\nPreview only. No objectives queued. Use /phrex learn enroll Linux to inspect reviewed source availability.")
