# Boots a mounted image's root folder under systemd, as a board would, and checks the boot.
#
#   sh image/boot-check.sh ROOT_FOLDER
#
# Two boots. The first runs until systemd says "running" and lists the units that failed. The second
# starts the way Raspberry Pi Imager's first-run setup does, with systemd.run= and
# systemd.unit=kernel-command-line.target, and must reach that target. The first boot must also
# leave the firewall and SSH disabled: the machine id is "uninitialized" at every boot, so systemd
# runs its preset each time, and under overlayroot that run would succeed. It must keep the journal
# in RAM and make no swap file, which would land in RAM too. Prints "boot ok" when both
# pass, and the problem with exit status 1 when not. Each boot is a systemd-nspawn container with
# a volatile overlay, so the image stays as it was. There is no Raspberry Pi hardware in it: it
# tests the units and the files, not the drivers. Run it in the build container, as the last step
# before the image is unmounted.
set -eu
ROOT=${1:?usage: boot-check.sh ROOT_FOLDER}
WAIT_SECONDS=240
# A container has no device tree for the apply to read. This unit fails here for that reason, and
# on a board it doesn't.
NOT_IN_A_CONTAINER='^aes67-apply\.service '
# What no first boot may enable: the firewall flushes the rules of the board, and SSH has no key.
STAY_DISABLED="nftables.service ssh.service"

# The overlay root of a board has its lower layer at /media/root-ro, a mount point. A bind mount
# of an empty folder there makes the units that skip under the overlay skip here too.
LOWER=$(mktemp -d)
# nspawn SECONDS NAME [ARGUMENT...]: boots the root folder as a container of this name, and stops
# it after the time. A container's folders in /run outlive it for a moment, so each boot has its
# own name. Call it in the background: it replaces the shell that runs it. Each boot has its own
# network namespace, so the firewall unit may load its table, as it does on a board.
nspawn() {
  limit=$1
  name=$2
  shift 2
  exec timeout "$limit" systemd-nspawn --quiet --directory="$ROOT" --machine="$name" \
    --volatile=overlay --register=no --keep-unit --private-network \
    --bind-ro="$LOWER:/media/root-ro" --console=passive --boot -- "$@"
}

# The container's first process is systemd, started with no arguments. Prints its PID here.
find_init() {
  for process in /proc/[0-9]*; do
    command=$(tr '\0' ' ' <"$process/cmdline" 2>/dev/null || true)
    case $command in
      "/usr/lib/systemd/systemd ")
        echo "${process#/proc/}"
        return
        ;;
    esac
  done
}

# in_container PID COMMAND...: runs the command in the container's namespaces.
in_container() {
  pid=$1
  shift
  nsenter -t "$pid" -m -p -u -i -- "$@"
}

wait_for_boot() {
  waited=0
  while [ "$waited" -lt "$WAIT_SECONDS" ]; do
    state=$(in_container "$1" systemctl is-system-running 2>/dev/null || true)
    case $state in
      running | degraded) return 0 ;;
    esac
    sleep 2
    waited=$((waited + 2))
  done
  return 1
}

check_units() {
  nspawn $((WAIT_SECONDS + 60)) units >/dev/null 2>&1 &
  nspawn_pid=$!
  trap 'kill "$nspawn_pid" 2>/dev/null || true' EXIT
  sleep 5
  init_pid=$(find_init)
  if [ -z "$init_pid" ] || ! wait_for_boot "$init_pid"; then
    echo "systemd didn't finish booting within $WAIT_SECONDS s, state: ${state:-unknown}"
    return 1
  fi
  failed=$(in_container "$init_pid" systemctl --failed --no-legend --plain)
  failed=$(echo "$failed" | grep -Ev "$NOT_IN_A_CONTAINER" || true)
  if [ -n "$failed" ]; then
    echo "systemd says $state, and these units failed:"
    echo "$failed"
    for unit in $(echo "$failed" | cut -d' ' -f1); do
      in_container "$init_pid" journalctl -u "$unit" --no-pager -n 20 || true
    done
    return 1
  fi
  for unit in $STAY_DISABLED; do
    if [ "$(in_container "$init_pid" systemctl is-enabled "$unit")" != disabled ]; then
      echo "the first boot enabled $unit"
      return 1
    fi
  done
  check_ram_only "$init_pid" || return 1
  kill "$nspawn_pid"
  wait "$nspawn_pid" 2>/dev/null || true
  trap - EXIT
}

# check_ram_only PID: the journal writes to /run, and there is no swap file.
check_ram_only() {
  if [ -n "$(in_container "$1" find /var/log/journal -name '*.journal' 2>/dev/null)" ]; then
    echo "the journal writes to /var/log/journal, not to RAM in /run"
    return 1
  fi
  if in_container "$1" test -e /var/swap; then
    echo "the boot made the swap file /var/swap"
    return 1
  fi
}

# Imager's first-run line. The run is a command that succeeds, and systemd then exits.
check_imager_line() {
  nspawn 120 imager systemd.run=/bin/true systemd.unit=kernel-command-line.target \
    systemd.run_success_action=exit >"$LOWER.log" 2>&1 &
  if ! wait "$!"; then
    echo "the boot with Imager's systemd.run= line didn't reach kernel-command-line.target"
    cat "$LOWER.log"
    return 1
  fi
}

check_units
check_imager_line
echo "boot ok"
