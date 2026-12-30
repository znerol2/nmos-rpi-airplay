# Puts back the base image's "uninitialized" machine id in a root folder. Installing packages in a
# chroot fills in an id, and each board must make its own. systemd counts a boot as the first one
# only when the file says "uninitialized" or is missing; an empty file skips every first-boot unit,
# such as the ones that make the SSH host keys.
#
#   sh image/reset-machine-id.sh ROOT_FOLDER
set -eu
ROOT=${1:?usage: reset-machine-id.sh ROOT_FOLDER}
DBUS_ID=$ROOT/var/lib/dbus/machine-id

# Writing into the file keeps its mode.
echo uninitialized >"$ROOT/etc/machine-id"
# On Debian this is a link to the file above, which is fine; only a separate copy goes.
if [ -f "$DBUS_ID" ] && [ ! -L "$DBUS_ID" ]; then
  rm "$DBUS_ID"
fi
