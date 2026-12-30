"""The scheduling configs of the stress tool: which cores the units use and which class the VCHIQ
kernel threads have. Applies a config on the gateway and reads back what took effect."""

import board
from stress_pi import read, sudo

UNITS = (
    "ssh NetworkManager wpa_supplicant avahi-daemon bluetooth cron dbus systemd-journald "
    "systemd-logind systemd-udevd getty@tty1"
)
CONFIGS = ("pinoff", "pinon", "pinaudio", "pinoff+vq", "pinon+vq", "pinaudio+vq")
CONFIGS += ("vanilla", "vanilla+vq", "vanilla-normal")
VCHIQ_THREADS = ("vchiq-slot/0", "vchiq-recy/0", "vchiq-sync/0")
# chrt options for each scheduling class that ps shows for the VCHIQ threads
CHRT = {"FF": "-f -p {prio}", "RR": "-r -p {prio}", "TS": "-o -p 0"}
BOOTED = {}  # what READ_VQ showed before the first config; vanilla puts it back
# What the Pi reports after a config: one "name value" line each. The values are CPU lists, and
# the scheduling class and priority of each VCHIQ thread.
READ_VQ = "; ".join(
    f"echo {thread} $(ps -o cls=,rtprio= -p $(pgrep -x -o {thread}))" for thread in VCHIQ_THREADS
)
IRQ_THREADS = "$(ps -eLo tid,comm | awk '/irq\\/[0-9]+-dwc_otg/ {print $1}')"
READ_PINNING = (
    f"echo irq $(for t in {IRQ_THREADS}; do "
    "grep -h Cpus_allowed_list /proc/$t/status | cut -f2; done | sort -u); "
    "for n in sshd NetworkManager pipewire rtp_rx; do p=$(pgrep -x -o $n); "
    "echo $n $(grep -h Cpus_allowed_list /proc/$p/status | cut -f2); done; "
    "p=$(pgrep -o -u gateway -x systemd); "
    "echo user-systemd $(grep -h Cpus_allowed_list /proc/$p/status | cut -f2); " + READ_VQ
)
# The CPUs that systemd allows each unit pin_command changes. A unit that isn't installed prints
# no line, so it isn't expected. A failed query fails the whole read instead.
PINNED_UNITS = [f"{u}.service" for u in UNITS.split()] + ["user.slice", "aes67-gateway.service"]
READ_UNITS = (
    f"for u in {' '.join(PINNED_UNITS)}; do "
    "state=$(systemctl show -p LoadState --value $u) || exit 1; "
    '[ "$state" = loaded ] && echo unit-$u $(systemctl show -p AllowedCPUs --value $u); '
    "done; true"
)


def cpu_limits_command(base):
    """Limits the units, the USB interrupt threads and the audio service to their cores."""
    on = base in ("pinon", "pinaudio")
    # an empty AllowedCPUs= does not always clear a cpuset, so use the full range
    limit = "0-1" if on else "0-3"
    audio = "2-3" if base == "pinaudio" else "0-3"
    cpus = "0,1" if on else "0-3"
    return (
        f"for u in {UNITS}; do systemctl set-property --runtime $u.service AllowedCPUs={limit}; "
        "done; "
        f"systemctl set-property --runtime user.slice AllowedCPUs={limit}; "
        f"systemctl set-property --runtime aes67-gateway.service AllowedCPUs={audio}; "
        f"for t in {IRQ_THREADS}; do taskset -p -c {cpus} $t > /dev/null; done"
    )


def reset_tasks(pids):
    """Gives every task listed by the shell expression `pids` all four cores again."""
    return f"for p in {pids}; do taskset -a -p -c 0-3 $p > /dev/null 2>&1; done"


def reset_tasks_command(base):
    """Widening a cgroup does not widen tasks that were narrowed before, so this resets them."""
    gateway = "/sys/fs/cgroup/system.slice/aes67-gateway.service/cgroup.procs"
    command = ""
    if base != "pinaudio":
        command += "; " + reset_tasks(f"$(cat {gateway})")
    if base not in ("pinon", "pinaudio"):
        slice_files = "/sys/fs/cgroup/system.slice/$u.service/cgroup.procs"
        files = f"for u in {UNITS}; do echo {slice_files}; done"
        command += (
            f"; for f in $({files}) $(find /sys/fs/cgroup/user.slice -name cgroup.procs); "
            "do " + reset_tasks("$(cat $f 2>/dev/null)") + "; done"
        )
    return command


def pin_command(base, vq_states):
    """The commands that pin the housekeeping units, the USB interrupt threads and the audio
    service to their cores on the Pi 3, and set the class of the VCHIQ threads."""
    command = cpu_limits_command(base) + f"; {vchiq_command(vq_states)}"
    command += "; sleep 2"  # let systemd finish widening the cgroups before the tasks are reset
    return command + reset_tasks_command(base)


def vq_states(name):
    """The class and priority each VCHIQ thread must show after the config, as ps prints them."""
    if name.endswith("+vq"):
        return dict.fromkeys(VCHIQ_THREADS, "FF 90")
    if name == "vanilla":
        return {thread: BOOTED.get(thread) for thread in VCHIQ_THREADS}
    return dict.fromkeys(VCHIQ_THREADS, "TS -")


def vchiq_command(states):
    """Sets each VCHIQ kernel thread to its state, such as "FF 90" or "TS -"."""
    commands = []
    for thread, state in states.items():
        policy, prio = (state or "unknown -").split()
        if policy not in CHRT:
            raise board.EvidenceError(f"{thread} can't be set to {state}")
        chrt = "chrt " + CHRT[policy].format(prio=prio)
        commands.append(f"{chrt} $(pgrep -x -o {thread}) > /dev/null")
    return "; ".join(commands)


def expected(name):
    """What the Pi must report once the config is applied."""
    base = name.replace("+vq", "")
    if base.startswith("vanilla"):
        return vq_states(name)  # Pi 4: no pinning
    house = "0-1" if base in ("pinon", "pinaudio") else "0-3"
    audio = "2-3" if base == "pinaudio" else "0-3"
    want = dict.fromkeys(("irq", "sshd", "NetworkManager", "user-systemd"), house)
    want.update({f"unit-{unit}": house for unit in PINNED_UNITS})
    want.update(vq_states(name))
    want["unit-aes67-gateway.service"] = audio
    return dict(want, pipewire=audio, rtp_rx=audio)


def parse_readback(text):
    pairs = [line.split(None, 1) + [""] for line in text.splitlines() if line.strip()]
    return {pair[0]: pair[1].strip() for pair in pairs}


def config(name):
    """Applies a config and returns what the Pi reports. +vq also gives the VCHIQ kernel threads
    FIFO 90. A setting that didn't take effect stops the run as INVALID."""
    base = name.replace("+vq", "")
    if base.startswith("vanilla"):
        sudo(vchiq_command(vq_states(name)))
        applied = parse_readback(read(READ_VQ))
    else:
        sudo(pin_command(base, vq_states(name)))
        applied = parse_readback(read(READ_PINNING + "; " + READ_UNITS))
    wrong = [
        f"{key} is {applied.get(key)!r}, expected {want!r}"
        for key, want in expected(name).items()
        if applied.get(key) != want and not (key.startswith("unit-") and key not in applied)
    ]
    if wrong:
        raise board.EvidenceError(f"config {name} not applied: " + "; ".join(wrong))
    return applied


def shown(applied):
    return " ".join(f"{key} {value}" for key, value in applied.items())
