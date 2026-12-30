"""The route of the analog output: its state, the route script and the PATCH that sets it."""

import os
import subprocess

from adapter_state import args, log, stage_path


def read_word(path, missing):
    try:
        with open(path) as f:
            return f.read().strip()
    except FileNotFoundError:
        return missing


def route_state():
    """The route last applied with success, and what the last read-back of the links showed.
    The route script writes both files."""
    return {
        "desired": read_word(stage_path("route"), "ap"),
        "applied": read_word(stage_path("run", "route-applied"), "unknown"),
    }


def route_script(arg):
    """Runs the route script with ap, rx, none or reapply, in the gateway's audio graph."""
    env = dict(os.environ, INST="gateway-audio", S=args.stage)
    script = stage_path("aes67-route.sh")
    return subprocess.run(["sh", script, arg], capture_output=True, text=True, timeout=30, env=env)


def script_failure(p):
    """The exit status of a finished script and what it printed. The script can fail silently."""
    out = (p.stdout + p.stderr).strip()[:200]
    return f"exit {p.returncode}: {out}" if out else f"exit {p.returncode}"


def patch_route(body):
    """Sets the route. When the script fails, it applies the previous route again, so the
    analog output keeps playing what it played."""
    r = body.get("route")
    if r not in ("ap", "rx", "none"):
        return 400, {"error": f"route {r!r} is not one of ap, rx, none"}
    previous = route_state()["desired"]
    p = route_script(r)
    if p.returncode == 0 and f"route={r}" in p.stdout:
        return 200, route_state()
    back = route_script(previous)
    if back.returncode != 0:
        log(f"route: the previous route {previous} failed too: {script_failure(back)}")
    return 500, {"error": f"route script failed: {script_failure(p)}"}
