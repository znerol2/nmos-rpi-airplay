"""image/check-appliance.py on the boot partition's config.txt: for the Pi 3 and the Pi 4 each, the
last value of arm_64bit and of auto_initramfs that reaches the board must be 1, and no line that
reaches either board may name another kernel or initramfs or include another file."""

import pytest

from test_check_appliance import CONFIG, check, root, write  # noqa: F401 (root is a fixture)

CONFIGS = {
    "no auto_initramfs": (CONFIG.replace("auto_initramfs=1\n", ""), "auto_initramfs"),
    "auto_initramfs for the Pi 4 only": ("arm_64bit=1\n[pi4]\nauto_initramfs=1\n", "Pi 3"),
    "auto_initramfs turned off for the Pi 4": (CONFIG + "[pi4]\nauto_initramfs=0\n", "Pi 4"),
    "a 32-bit kernel for the Pi 3": (CONFIG + "[pi3]\narm_64bit=0\n[all]\n", "arm_64bit"),
    "another kernel": (CONFIG + "kernel=kernel7l.img\n", "kernel=kernel7l.img"),
    "another initramfs for the Pi 3": (
        CONFIG + "[pi3]\ninitramfs initrd.img followkernel\n",
        "initramfs initrd.img",
    ),
    "an included file": (CONFIG + "include extra.txt\n", "include extra.txt"),
}


@pytest.mark.parametrize("config", CONFIGS)
def test_a_config_that_changes_what_a_pi_3_or_pi_4_boots_is_refused(root, config):
    text, named = CONFIGS[config]
    write(root, "boot/firmware/config.txt", text)
    status, output = check(root)
    assert status == 1
    assert "/boot/firmware/config.txt" in output and named in output


def test_settings_for_another_board_and_a_later_value_of_1_pass(root):
    other = "[pi5]\nkernel=kernel_2712.img\nauto_initramfs=0\n"
    text = CONFIG + other + "[all]\narm_64bit=0\narm_64bit=1\n"
    write(root, "boot/firmware/config.txt", text)
    assert check(root) == (0, "appliance ok\n")
