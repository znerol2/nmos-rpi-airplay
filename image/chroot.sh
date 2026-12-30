# Installs the gateway into a mounted image's root folder with the project's Ansible playbook, run
# inside a chroot.
#
#   sh image/chroot.sh ROOT_FOLDER RELEASE_TARBALL
#
# ROOT_FOLDER is the image as disk.sh mounts it. The playbook is the ansible/ folder inside the
# release tarball, so the image runs the code that it installs. Ansible comes from the image's own
# apt sources, so the build and the board see the same Ansible. Everything the run leaves behind
# that isn't part of the gateway is removed: the copies of the playbook and the release, Ansible's
# working files, apt's lists and downloads, and the machine id.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=${1:?usage: chroot.sh ROOT_FOLDER RELEASE_TARBALL}
RELEASE=${2:?usage: chroot.sh ROOT_FOLDER RELEASE_TARBALL}
WORK=/var/tmp/aes67-image

# The image's resolv.conf points at a file that only exists on a running board.
use_build_dns() {
  mv "$ROOT/etc/resolv.conf" "$ROOT/etc/resolv.conf.image"
  cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
}

restore_dns() {
  rm "$ROOT/etc/resolv.conf"
  mv "$ROOT/etc/resolv.conf.image" "$ROOT/etc/resolv.conf"
}

in_chroot() {
  chroot "$ROOT" env DEBIAN_FRONTEND=noninteractive HOME="$WORK" "$@"
}

install_ansible() {
  in_chroot apt-get update -qq
  in_chroot apt-get install -y -qq --no-install-recommends ansible-core
}

run_playbook() {
  mkdir -p "$ROOT$WORK"
  cp "$RELEASE" "$ROOT$WORK/release.tar.gz"
  tar -xzf "$RELEASE" -C "$ROOT$WORK" --no-same-owner --no-same-permissions ./ansible
  # The board's own runs leave no bytecode in the release either; this run follows the same rule.
  in_chroot sh -c "cd $WORK/ansible && PYTHONDONTWRITEBYTECODE=1 ansible-playbook \
    -i inventory.local.yml appliance.yml -e gateway_release=$WORK/release.tar.gz"
}

clean_up() {
  in_chroot apt-get clean
  find "$ROOT/var/lib/apt/lists" -mindepth 1 -delete
  find "$ROOT$WORK" -delete
  sh "$HERE/reset-machine-id.sh" "$ROOT"
}

use_build_dns
install_ansible
run_playbook
clean_up
restore_dns
