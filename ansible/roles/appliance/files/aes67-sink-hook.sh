#!/bin/sh
# Leaves the analog driver out of the initramfs (initramfs-tools hook). MODULES=most copies it in,
# and the kernel would then load it from there, before the root's modprobe hook picks the model's
# build. Hooks run after the modules are copied and before depmod, which then forgets the driver.
PREREQ=""
prereqs() {
  echo "$PREREQ"
}
case $1 in
  prereqs)
    prereqs
    exit 0
    ;;
esac
find "${DESTDIR:?}" -name 'snd-bcm2835.ko*' -exec rm -f {} +
