"""image/reset-machine-id.sh: an install in the image leaves the machine id as "uninitialized", so
that systemd counts each board's first boot as one and the board makes its own id."""

import os
import stat

import pytest

from conftest import run, script

ID = "0123456789abcdef0123456789abcdef\n"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "etc").mkdir()
    (tmp_path / "etc/machine-id").write_text(ID)
    (tmp_path / "etc/machine-id").chmod(0o444)
    (tmp_path / "var/lib/dbus").mkdir(parents=True)
    return tmp_path


def reset(root):
    result = run("sh", script("reset-machine-id.sh"), str(root))
    assert result.returncode == 0, result.stderr


def test_the_machine_id_says_uninitialized_and_keeps_its_mode(root):
    reset(root)
    assert (root / "etc/machine-id").read_text() == "uninitialized\n"
    assert stat.S_IMODE(os.stat(root / "etc/machine-id").st_mode) == 0o444


def test_a_copy_of_the_id_for_dbus_is_removed(root):
    (root / "var/lib/dbus/machine-id").write_text(ID)
    reset(root)
    assert not (root / "var/lib/dbus/machine-id").exists()


def test_a_link_to_the_id_for_dbus_stays(root):
    (root / "var/lib/dbus/machine-id").symlink_to("/etc/machine-id")
    reset(root)
    assert os.readlink(root / "var/lib/dbus/machine-id") == "/etc/machine-id"
