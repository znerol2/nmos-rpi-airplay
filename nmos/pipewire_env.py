"""The environment and the command prefix that run PipeWire programs as the gateway's user."""

import os

from adapter_state import args, pw_account, stage_path


def pw_env():
    stage = args.stage
    root, libdir = stage_path("root"), stage_path("root/usr/lib/aarch64-linux-gnu")
    return {
        "PATH": f"{root}/usr/bin:/usr/bin:/bin",
        "LD_LIBRARY_PATH": libdir,
        "PIPEWIRE_MODULE_DIR": f"{libdir}/pipewire-0.3",
        "SPA_PLUGIN_DIR": f"{libdir}/spa-0.2",
        "PIPEWIRE_RUNTIME_DIR": f"{stage}/run/{args.pw_instance}",
        "PIPEWIRE_REMOTE": args.pw_instance,
        "PIPEWIRE_CONFIG_DIR": f"{root}/usr/share/pipewire",
        "XDG_STATE_HOME": f"{stage}/home",
        "XDG_CACHE_HOME": f"{stage}/home",
        "XDG_CONFIG_HOME": f"{stage}/home",
        "HOME": f"{stage}/home",
        "PIPEWIRE_DEBUG": "2",
    }


def as_pw(cmd, extra_env=None):
    """Command prefix that runs as the unprivileged user with the staged PipeWire environment.
    This process is already in the namespace. When it already runs as that user, it needs no
    setpriv, which can't set the supplementary groups without root."""
    env = [f"{k}={v}" for k, v in {**pw_env(), **(extra_env or {})}.items()]
    user = pw_account()
    if os.geteuid() == user.pw_uid:
        return ["env", "-i", *env, *cmd]
    setpriv = ["setpriv", f"--reuid={user.pw_uid}", f"--regid={user.pw_gid}", "--init-groups"]
    return [*setpriv, "env", "-i", *env, *cmd]
