from fastapi import HTTPException

ROLE_MENU = {
    "Admin": {
        "copilot", "workforce", "outlets", "inventory",
        "marketing", "sentiment", "audit", "admin", "profile"
    },
    "Franchise Owner": {
        "copilot", "workforce", "outlets", "inventory",
        "marketing", "sentiment", "audit", "profile"
    },
    "Store Manager": {
        "copilot", "workforce", "outlets", "inventory",
        "sentiment", "audit", "profile"
    },
    "Staff": {"copilot", "profile"},
    "Auditor": {
        "copilot", "workforce", "outlets", "inventory",
        "marketing", "sentiment", "audit", "profile"
    }
}

ROLE_CAPS = {
    "Admin": {
        "run_agents", "users", "activity_log", "resolve",
        "admin", "approve", "quote", "submit_review"
    },
    "Franchise Owner": {
        "run_agents", "submit_review", "quote"
    },
    "Store Manager": {"submit_review"},
    "Staff": set(),
    "Auditor": set()
}

def menu_for(user):
    role = user.get("role") if isinstance(user, dict) else user
    return sorted(ROLE_MENU.get(role, set()))

def need(ctx, capability):
    if capability == "run":
        capability = "run_agents"

    role = ctx.get("role")
    if capability not in ROLE_CAPS.get(role, set()):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to perform this action."
        )