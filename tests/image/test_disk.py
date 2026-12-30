"""image/disk.sh: the image's partitions are mounted as a root folder for one command, and
nothing stays mounted or attached afterwards, whether the command works or not."""

import os

from conftest import ROOT_START, SECTOR, run, script


def in_image(image, root, *command):
    """Runs a command in the mounted image, through the function that image/build.sh uses."""
    shell = '. "$1" && shift && run_in_image "$@"'
    return run("sh", "-ec", shell, "sh", script("disk.sh"), str(image), str(root), *command)


def mounted(path):
    with open("/proc/mounts") as f:
        return any(line.split()[1].startswith(str(path)) for line in f)


def attached(image):
    return run("losetup", "-j", str(image)).stdout.strip()


def test_a_command_sees_both_partitions_and_the_binds(base_image, tmp_path):
    root = tmp_path / "root"
    probe = '[ -f "$0/etc/marker" ] && mountpoint -q "$0/boot/firmware" && [ -e "$0/proc/self" ]'
    result = in_image(base_image, root, "sh", "-c", probe, str(root))
    assert result.returncode == 0, result.stderr
    assert not mounted(root)
    assert attached(base_image) == ""


def test_a_failing_command_leaves_no_mount_and_no_loop_device(base_image, tmp_path):
    root = tmp_path / "root"
    result = in_image(base_image, root, "sh", "-c", "exit 3")
    assert result.returncode == 3
    assert not mounted(root)
    assert attached(base_image) == ""


def test_a_failing_step_stops_the_command_and_leaves_nothing_behind(base_image, tmp_path):
    # Like install_and_check in image/build.sh: a function of the calling shell, run with set -e.
    root = tmp_path / "root"
    marker = tmp_path / "marker"
    shell = f'steps() {{ false; touch {marker}; }}; . "$1" && shift && run_in_image "$@"'
    result = run("sh", "-ec", shell, "sh", script("disk.sh"), str(base_image), str(root), "steps")
    assert result.returncode != 0
    assert not marker.exists()
    assert not mounted(root)
    assert attached(base_image) == ""


def test_no_package_may_start_a_daemon_while_the_image_is_mounted(base_image, tmp_path):
    root = tmp_path / "root"
    policy = root / "usr/sbin/policy-rc.d"
    probe = f"{policy}; test $? -eq 101"
    assert in_image(base_image, root, "sh", "-c", probe).returncode == 0
    folder = run("debugfs", "-R", "ls /usr/sbin", f"{base_image}?offset={ROOT_START * SECTOR}")
    assert "policy-rc.d" not in folder.stdout


def test_a_loop_device_of_another_image_stays_attached(base_image, tmp_path):
    other = tmp_path / "other.img"
    other.write_bytes(b"\0" * 4096)
    kept = run("losetup", "--find", "--show", str(other))
    assert kept.returncode == 0, kept.stderr
    device = kept.stdout.strip()
    try:
        assert in_image(base_image, tmp_path / "root", "true").returncode == 0
        assert attached(other).startswith(device)
    finally:
        run("losetup", "-d", device)


def test_a_loop_device_whose_node_is_missing_gets_one(base_image, tmp_path):
    # The container's /dev lists only the loop devices that existed when it started.
    spare = tmp_path / "spare.img"
    spare.write_bytes(b"\0" * 4096)
    held = []
    try:
        while os.path.exists(run("losetup", "--find").stdout.strip()):
            held.append(run("losetup", "--find", "--show", str(spare)).stdout.strip())
        result = in_image(base_image, tmp_path / "root", "true")
    finally:
        for device in held:
            run("losetup", "-d", device)
    assert result.returncode == 0, result.stderr
    assert attached(base_image) == ""
