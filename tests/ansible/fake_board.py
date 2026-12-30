"""A container that stands in for a board: the folders and programs a board brings before the
playbooks run, the logs that its fake systemctl, hostname and network tools write, and the removal
of what the playbooks installed."""

import glob
import os
import shutil

from release import KERNEL

RESTARTS = "/run/restarts.log"
HOSTNAMES = "/run/hostnames.log"
INITRAMFS = "/run/initramfs.log"
# While this file exists, a stop fails, as a stop that a power cut ends would.
STOP_FAILS = "/run/stop-fails"
AP_CALLS = "/run/access-point.log"
# While this file exists, a try-restart fails as systemd's does for a unit it doesn't know.
NO_UNIT = "/run/no-unit"
NM_STATE = "/var/lib/NetworkManager/NetworkManager.state"
INSTALLED = [
    "/opt/aes67-gateway",
    "/etc/aes67-gateway",
    "/etc/ssh/sshd_config.d",
    "/etc/udev/rules.d/60-ondemand-governor.rules",
    "/etc/udev/rules.d/70-aes67-smsc95xx-turbo-mode.rules",
    "/etc/sysctl.d/60-aes67-arp.conf",
    f"/lib/modules/{KERNEL}",
    "/etc/systemd/system/*aes67*",
    "/etc/systemd/system/*/*aes67*",
    "/etc/systemd/system/*/ssh.service",
    "/etc/systemd/system/ssh.service",
    "/etc/systemd/system/regenerate_ssh_host_keys.service",
    "/etc/systemd/system/sshd-keygen.service",
    "/etc/systemd/system/shairport-sync.service",
    "/etc/systemd/system/rpi-setup-loop@var-swap.service",
    "/etc/systemd/system/systemd-*.service.d",
    "/etc/systemd/system-preset/00-aes67.preset",
    "/etc/cloud/cloud-init.disabled",
    "/etc/ssh/authorized_keys",
    RESTARTS,
    HOSTNAMES,
    INITRAMFS,
    STOP_FAILS,
    NO_UNIT,
    AP_CALLS,
    "/etc/NetworkManager",
    "/etc/modprobe.d/aes67-regdom.conf",
    "/etc/modprobe.d/aes67-sink.conf",
    "/etc/polkit-1/rules.d/50-aes67-setup.rules",
    "/etc/systemd/system/multi-user.target.wants/nftables.service",
    "/var/lib/NetworkManager",
    "/usr/local/sbin/update-initramfs",
    "/run/aes67-gateway",
    "/usr/local/sbin/systemctl",
    "/usr/local/sbin/hostname",
    "/usr/local/sbin/nmcli",
    "/usr/local/sbin/iw",
    "/usr/local/sbin/ssh-keygen",
]
# There is no systemd here. A restart records its command line, and the release, the identity and
# the settings, as the runner does at each start. "enable --now" and "disable --now" record the
# line and do the enabling offline; everything else goes to the real systemctl, which can enable
# units offline.
SYSTEMCTL = f"""#!/bin/sh
line="$*"
[ "$1" != --no-block ] || shift
case $1 in
  daemon-reload) ;;
  start|reboot) echo "$line" >>{RESTARTS} ;;
  stop)
    echo "$line" >>{RESTARTS}
    [ ! -e {STOP_FAILS} ] ;;
  reload-or-restart) echo "systemctl $line" >>{AP_CALLS} ;;
  try-restart)
    echo "systemctl $line" >>{AP_CALLS}
    [ ! -e {NO_UNIT} ] || exit 5 ;;
  enable|disable)
    case " $line " in *" --now "*) echo "$line" >>{RESTARTS} ;; esac
    verb=$1
    shift
    for arg; do
      shift
      [ "$arg" = --now ] || set -- "$@" "$arg"
    done
    exec /usr/bin/systemctl "$verb" "$@" ;;
  restart)
    echo "$line" >>{RESTARTS}
    mkdir -p /run/aes67-gateway
    readlink -f /opt/aes67-gateway/current >/run/aes67-gateway/release
    cp /etc/aes67-gateway/identity.env /etc/aes67-gateway/settings.json /run/aes67-gateway/ ;;
  *) exec /usr/bin/systemctl "$@" ;;
esac
"""


SSH_UNIT = "[Service]\nExecStart=/bin/true\n[Install]\nWantedBy=multi-user.target\n"
INITRAMFS_TOOL = f'#!/bin/sh\necho "$*" >>{INITRAMFS}\n'
# The container's own host name stays. A call with a name is recorded.
HOSTNAME_TOOL = f'#!/bin/sh\n[ $# -eq 0 ] || echo "$*" >>{HOSTNAMES}\n'


# The access point's handlers call these. They record the call and succeed.
AP_TOOL = f'#!/bin/sh\necho "$(basename "$0") $*" >>{AP_CALLS}\n'
# Writes a marker and random bytes as the key named by its last argument, and refuses to replace
# one. -l accepts only a file that starts with the marker, as a key that parses.
SSH_KEYGEN = """#!/bin/sh
for key; do :; done
if [ "$1" = -l ]; then
  head -n 1 "$key" | grep -q -x "fake ed25519 key"
  exit
fi
[ ! -e "$key" ] || exit 1
{ echo "fake ed25519 key"; od -An -tx1 -N32 /dev/urandom; } >"$key"
chmod 600 "$key"
echo "ssh-ed25519 fake" >"$key.pub"
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read_log(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return f.read().splitlines()


def ap_calls():
    return read_log(AP_CALLS)


def restarts():
    return read_log(RESTARTS)


def hostnames():
    return read_log(HOSTNAMES)


def initramfs_runs():
    return read_log(INITRAMFS)


def remove_installed():
    for path in (found for pattern in INSTALLED for found in glob.glob(pattern)):
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        elif os.path.lexists(path):
            os.unlink(path)


def fake_board():
    """What a board brings before the playbooks run: the udev rules and SSH drop-in folders, a
    unit for SSH, the cloud-init folder, and programs that rebuild the initramfs, set the host
    name and make an SSH host key."""
    os.makedirs("/etc/udev/rules.d", exist_ok=True)
    os.makedirs("/etc/cloud", exist_ok=True)
    write("/etc/systemd/system/ssh.service", SSH_UNIT)
    write("/usr/local/sbin/update-initramfs", INITRAMFS_TOOL)
    write("/usr/local/sbin/hostname", HOSTNAME_TOOL)
    for tool in ("nmcli", "iw"):
        write(f"/usr/local/sbin/{tool}", AP_TOOL)
    write("/usr/local/sbin/ssh-keygen", SSH_KEYGEN)
    for tool in ("update-initramfs", "hostname", "nmcli", "iw", "ssh-keygen"):
        os.chmod(f"/usr/local/sbin/{tool}", 0o755)
    # What a board has for the access point: NetworkManager's folders, and the state file
    # of the base image, which switches the Wi-Fi radio off.
    for folder in ("system-connections", "dnsmasq-shared.d"):
        os.makedirs(f"/etc/NetworkManager/{folder}", exist_ok=True)
    os.makedirs("/etc/modprobe.d", exist_ok=True)
    write(NM_STATE, "[main]\nWirelessEnabled=false\n")
    os.makedirs("/etc/sysctl.d", exist_ok=True)
    os.makedirs("/etc/ssh/sshd_config.d", exist_ok=True)
    with open("/usr/local/sbin/systemctl", "w") as f:
        f.write(SYSTEMCTL)
    os.chmod("/usr/local/sbin/systemctl", 0o755)
