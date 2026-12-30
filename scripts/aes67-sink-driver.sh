# Loads the analog output's driver for the board's model, in place of snd_bcm2835 (a modprobe
# install hook, which runs it as root):
#
#   install snd_bcm2835 /bin/sh .../aes67-sink-driver.sh $CMDLINE_OPTS
#
# The table names the driver of each model, one "model=driver" line each. "patched" loads the
# release's build for the running kernel; any other model, or a release without that build, gets
# the stock driver, as does a build that fails to load. The root is in RAM, so nothing is copied:
# the choice is made at each load. LOADED names the driver that loaded, and the gateway takes the
# sink settings tested with that driver.
TABLE=${AES67_SINK_TABLE:-/etc/aes67-gateway/sink-driver}
MODEL=${AES67_MODEL:-/proc/device-tree/model}
MODULES=${AES67_MODULES:-/opt/aes67-gateway/current/modules}
LOADED=${AES67_SINK_LOADED:-/run/aes67-sink-driver}

# The model string without its NUL and its " Rev x.y" suffix, as the device role names it.
board_model() {
  tr -d '\0' <"$MODEL" | sed 's/ Rev [0-9.]*$//'
}

wants_patched() {
  grep -F -x -q "$(board_model)=patched" "$TABLE" 2>/dev/null
}

# insmod loads no dependencies, so modprobe loads those first.
load_patched() {
  dependencies=$(modinfo -F depends "$1" | tr ',' ' ')
  [ -z "$dependencies" ] || modprobe -a $dependencies || return 1
  insmod "$@"
}

patched=$MODULES/$(uname -r)/snd-bcm2835.ko
if wants_patched && [ -f "$patched" ] && load_patched "$patched" "$@"; then
  echo patched >"$LOADED"
  exit 0
fi
modprobe --ignore-install snd_bcm2835 "$@" || exit
echo stock >"$LOADED"
