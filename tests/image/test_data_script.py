"""scripts/aes67-data.sh, which the initramfs runs on the root that overlayroot put in RAM: on an
ext4 partition it makes each folder with its owner and mode and binds it over its service's path,
so those files survive a boot and every other write doesn't. A partition it can't check or mount,
or a folder that is a link, leaves the flag and no bind. Runs in the privileged container, which
can attach loop devices and mount."""

import os

import pytest

from data_board import BINDS, DATA, MODES, UIDS, Board, mount_table, mounts_under


@pytest.fixture(params=["busybox", "host"])
def board(tmp_path, request):
    board = Board(tmp_path, request.param)
    yield board
    board.detach()


def test_the_folders_get_their_owners_and_modes_and_bind_over_their_services_paths(board):
    result = board.boot()
    assert result.returncode == 0, result.stderr
    for name, mode in MODES.items():
        info = os.stat(board.path(f"{DATA}/{name}"))
        assert (info.st_uid, info.st_gid, info.st_mode & 0o7777) == (UIDS[name], UIDS[name], mode)
    for name, target in BINDS.items():
        assert str(board.path(target)) in mounts_under(board.root), target
    options = {point: opts for _, point, opts in mount_table()}[str(board.path(DATA))]
    assert {"rw", "nodev", "nosuid", "noexec", "noatime"} <= options
    assert not board.flag.exists()


def test_the_folders_survive_a_boot_and_every_other_write_is_gone(board):
    assert board.boot().returncode == 0
    (board.path(BINDS["setup"]) / "settings.json").write_text('{"country": "GB"}\n')
    (board.path(BINDS["gateway"]) / "gateway-state.json").write_text("{}\n")
    board.path("etc/stray").write_text("written outside the data folder\n")
    os.chmod(board.path(f"{DATA}/setup"), 0o755)
    os.chown(board.path(f"{DATA}/gateway"), 1234, 1234)
    assert board.boot().returncode == 0
    assert (board.path(BINDS["setup"]) / "settings.json").read_text() == '{"country": "GB"}\n'
    assert (board.path(BINDS["gateway"]) / "gateway-state.json").exists()
    assert not board.path("etc/stray").exists()
    # Each boot puts the owners and the modes back.
    assert os.stat(board.path(f"{DATA}/setup")).st_mode & 0o7777 == 0o700
    assert os.stat(board.path(f"{DATA}/gateway")).st_uid == UIDS["gateway"]


# e2fsck can't open either one. A partition with no filesystem may be formatted; one that can't be
# read may be healthy.
@pytest.mark.parametrize("device, word", [("blank", "unusable"), ("missing", "unchecked")])
def test_a_partition_that_fails_leaves_the_flag_and_no_bind(board, device, word):
    blank = board.base / "blank.img"
    blank.write_bytes(b"not a filesystem" * 4096)
    path = str(blank) if device == "blank" else "/dev/aes67-no-such-partition"
    result = board.boot(path)
    assert result.returncode == 1
    assert path in board.flag.read_text()
    assert board.flag.read_text().startswith(f"{word}: ")
    assert mounts_under(board.root) == [str(board.root)]


@pytest.mark.parametrize("kind", ["link", "file"])
def test_a_folder_that_isnt_one_leaves_the_flag_and_nothing_mounted(board, kind):
    staging = board.base / "staging"
    (staging / "setup").mkdir(parents=True)
    outside = board.base / "outside"
    outside.mkdir()
    if kind == "link":
        os.symlink(str(outside), staging / "gateway")
    else:
        (staging / "gateway").write_text("")
    board.fill(staging)
    result = board.boot()
    assert result.returncode == 1
    assert board.flag.read_text().startswith("unbound: ")
    assert "gateway isn't a folder" in board.flag.read_text()
    assert board.holds_nothing()
    assert os.stat(outside).st_uid == 0
