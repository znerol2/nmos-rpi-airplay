"""The fake release that the unit tests install, and the helpers that steer and read it.

tests/run-all.sh starts a privileged container, where systemd is PID 1, for this suite only. The
release holds the repository's AirPlay start script and fakes for everything else: a namespace script that only creates the
namespace (and, for a DHCP server to answer, the other end of a veth pair), a ptp4l, an nqptp
and a shairport-sync that wait, and a runner that a test steers through files in /etc/fakes. Each
fake writes a line to /var/log/fakes.log.
"""

import os
import shutil
import subprocess
import time

from helpers import REPO

RELEASE = "/opt/aes67-gateway/releases/test"
STEER = "/etc/fakes"
LOG = "/var/log/fakes.log"
UNITS = (
    "aes67-netns",
    "aes67-dhcp",
    "aes67-ptp",
    "aes67-gateway",
    "aes67-nqptp",
    "aes67-airplay",
    "aes67-status",
)
CONFIG = "/etc/aes67-gateway"
IDENTITY = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.254\n"
# The host end of the link to a DHCP server, up when the file /etc/fakes/server exists.
SERVER_LINK = "srv0"
LOG_LINE = 'echo "$(date +%s.%N) $*" >> /var/log/fakes.log'

FAKES = {
    "scripts/aes67-ptp-run.sh": f"""log() {{ {LOG_LINE}; }}
case "$1" in
  up)
    if [ -e {STEER}/netns-fails ]; then log netns failed; exit 1; fi
    mkdir -p /run/netns
    touch /run/netns/aes67-mv
    unshare --net=/run/netns/aes67-mv true
    if [ -e {STEER}/server ]; then
      ip link add ptpmv0 type veth peer name {SERVER_LINK}
      ip link set ptpmv0 netns aes67-mv
      ip -n aes67-mv link set ptpmv0 up
      ip -n aes67-mv addr add 169.254.77.1/16 dev ptpmv0 scope link
      ip addr add 192.0.2.1/24 dev {SERVER_LINK}
      ip link set {SERVER_LINK} up
    fi
    log netns up ;;
  down)
    umount /run/netns/aes67-mv
    rm -f /run/netns/aes67-mv ;;
esac
""",
    "root/usr/sbin/ptp4l": f"""{LOG_LINE.replace("$*", "ptp4l")}
exec sleep infinity
""",
    # mode: ok (ready, then exit 3 once /etc/fakes/die exists), exit2 or exit3 at once.
    "scripts/aes67-gateway-run.sh": f"""log() {{ {LOG_LINE}; }}
mode=$(cat {STEER}/mode 2>/dev/null || echo ok)
log runner start
mkdir -p "$RUNTIME_DIRECTORY/work/gateway"
touch "$STATE_DIRECTORY/runner-state"
echo "AIRPLAY_TEST=1" > "$RUNTIME_DIRECTORY/airplay.env"
sleep 1
case $mode in exit2) exit 2 ;; exit3) exit 3 ;; esac
systemd-notify --ready
while [ ! -e {STEER}/die ]; do sleep 0.2; done
log runner dies
exit 3
""",
}
SHAIRPORT = f"""#!/bin/sh
{LOG_LINE.replace("$*", "gateway shairport-sync $AIRPLAY_TEST")}
exec sleep infinity
"""
NQPTP = f"""#!/bin/sh
{LOG_LINE.replace("$*", "nqptp")}
exec sleep infinity
"""
# What the units run from the release's scripts folder.
SCRIPTS = (
    "aes67-airplay-run.sh",
    "aes67-dhcp-event.sh",
    "aes67-ptp-start.sh",
    "aes67-settings.py",
    "aes67_identity.py",
    "aes67-ptp4l.conf",
)
LIVE = f"""#!/bin/sh
{LOG_LINE.replace("$*", "live shairport-sync")}
exec sleep infinity
"""


def write(path, text, mode=0o755):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def write_identity(text):
    write(f"{CONFIG}/identity.env", text, 0o644)


def systemctl(*args, check=True):
    return subprocess.run(["systemctl", *args], capture_output=True, text=True, check=check)


def show(unit, prop):
    return systemctl("show", "-p", prop, "--value", unit).stdout.strip()


def wait_until(condition, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.2)
    return condition()


def fake_lines(text):
    """The times of the fake log lines that end with text."""
    with open(LOG) as f:
        return [float(line.split()[0]) for line in f if line.rstrip().endswith(text)]


def install():
    subprocess.run(["systemctl", "is-system-running", "--wait"], capture_output=True)
    users = (
        ("aes67-ptp", ""),
        ("aes67-gateway", "aes67-ptp,audio,video"),
        ("aes67-status", "aes67-ptp"),
        ("aes67-setup", ""),
    )
    for user, groups in users:
        subprocess.run(["groupadd", "-f", user], check=True)
        if subprocess.run(["id", user], capture_output=True).returncode:
            extra = ["-G", groups] if groups else []
            subprocess.run(["useradd", "-r", "-g", user, *extra, user], check=True)
    for name, body in FAKES.items():
        write(f"{RELEASE}/{name}", "#!/bin/sh\n" + body)
    for script in SCRIPTS:
        shutil.copy(f"{REPO}/scripts/{script}", f"{RELEASE}/scripts/")
        os.chmod(f"{RELEASE}/scripts/{script}", 0o755)
    shutil.copytree(f"{REPO}/status", f"{RELEASE}/status", dirs_exist_ok=True)
    write_identity(IDENTITY)
    write(f"{CONFIG}/settings.json", "{}\n", 0o644)
    if not os.path.lexists("/opt/aes67-gateway/current"):
        os.symlink(RELEASE, "/opt/aes67-gateway/current")
    write("/opt/aes67-gateway/enabled", "", 0o644)
    write(f"{RELEASE}/bin/shairport-sync", SHAIRPORT)
    write(f"{RELEASE}/bin/nqptp", NQPTP)
    write("/usr/local/bin/live-shairport-sync", LIVE)
    unit = "[Service]\nExecStart=/usr/local/bin/live-shairport-sync\n"
    write("/etc/systemd/system/shairport-sync.service", unit, 0o644)
    write("/etc/systemd/system/nqptp.service", "[Service]\nExecStart=/bin/sleep infinity\n", 0o644)
    for unit in UNITS:
        shutil.copy(f"{REPO}/scripts/{unit}.service", "/etc/systemd/system/")
    os.makedirs(STEER, exist_ok=True)
    write(LOG, "", 0o666)
    systemctl("daemon-reload")
