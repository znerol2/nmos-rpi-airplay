"""The mock's route PATCH and its test controls for the clock, failures and delays."""

from mock_state import state

ROUTES = ("ap", "rx", "none")


def patch_route(body):
    if state["fail"]["route"]:
        return 500, {"error": state["fail"]["route"]}
    r = body.get("route")
    if r not in ROUTES:
        return 400, {"error": f"route {r!r} is not one of ap, rx, none"}
    state["route"] = {"desired": r, "applied": r}
    return 200, state["route"]


def set_ptp(body):
    """Applies a /mock/ptp change. The generation rises when the published clock changes."""
    ptp = state["ptp"]
    settable = ("state", "gmid", "domain", "utc_offset", "traceable")
    new = dict(ptp, **{k: body[k] for k in settable if k in body})
    if any(new[k] != ptp[k] for k in ("gmid", "domain", "utc_offset")):
        new["generation"] += 1
    new["locked"] = new["state"] == "valid"
    state["ptp"] = new
    return 200, new


def set_fail(body):
    state["fail"].update({k: v for k, v in body.items() if k in ("sender", "receiver", "route")})
    return 200, state["fail"]


def set_route(body):
    if body.get("route") not in ROUTES:
        return 400, {"error": "bad route"}
    state["route"] = {"desired": body["route"], "applied": body["route"]}
    return 200, state["route"]


def set_slow(body):
    state["slow"].update({k: v for k, v in body.items() if k == "receiver"})
    return 200, state["slow"]
