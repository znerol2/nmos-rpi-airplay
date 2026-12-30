"""scripts/aes67-data.sh when a step fails: a failure after the mount takes every bind and the
mount away again and leaves the reason in the flag. A shim stands in for e2fsck and gives its exit
codes, so the tests check how the script reads them: it calls only e2fsck -p, checks again after
the reboot bit, and mounts only on a clean result. The flag's first word tells the failures apart:
a filesystem that fails its check, and one that passes it but doesn't mount, may be formatted; one
that e2fsck couldn't check, and one that mounts, stay. Runs in the privileged container."""

import pytest

from data_board import Board, mounts_under


@pytest.fixture(params=["busybox", "host"])
def board(tmp_path, request):
    board = Board(tmp_path, request.param)
    yield board
    board.detach()


# Each step that can fail after the mount: the tool and a word of its command line.
STEPS = {
    "make a folder": ("mkdir", "aes67-data/gateway"),
    "set an owner": ("chown", "aes67-data/setup"),
    "set a mode": ("chmod", "aes67-data/timesync"),
    "bind the first folder": ("mount", "var/lib/aes67-setup"),
    "bind the last folder": ("mount", "var/lib/systemd/timesync"),
}


@pytest.mark.parametrize("step", STEPS)
def test_a_failure_after_the_mount_leaves_nothing_mounted_and_the_reason(board, step):
    tool, word = STEPS[step]
    board.shim(tool, f'case " $* " in *"{word}"*) exit 1 ;; esac')
    result = board.boot()
    assert result.returncode == 1
    assert board.holds_nothing(), mounts_under(board.root)
    assert word.split("/")[-1] in board.flag.read_text()
    assert board.flag.read_text().startswith("unbound: ")


E2FSCK = """echo "$*" >>"$0.calls"
n=$(($(cat "$0.n" 2>/dev/null || echo 0) + 1))
echo $n >"$0.n"
set -- {codes}
shift $((n - 1))
exit $1"""


# e2fsck -p's exit codes and the flag's first word, or None for a mount. Only 4, errors left
# uncorrected, says the filesystem is damaged. 8 and up, or a shell that can't run e2fsck, say
# nothing about it, and neither does a filesystem that asks for a reboot twice.
@pytest.mark.parametrize(
    "codes, word",
    [
        ("0", None),
        ("1", None),
        ("2 0", None),
        ("3 1", None),
        ("2 4", "unusable"),
        ("4", "unusable"),
        ("6", "unusable"),
        ("7", "unusable"),
        ("3 3", "unchecked"),
        ("8", "unchecked"),
        ("12", "unchecked"),
        ("16", "unchecked"),
        ("32", "unchecked"),
        ("128", "unchecked"),
        ("126", "unchecked"),
        ("127", "unchecked"),
        ("2 8", "unchecked"),
    ],
)
def test_the_script_reads_the_exit_codes_of_e2fsck(board, codes, word):
    board.shim("e2fsck", E2FSCK.format(codes=codes))
    result = board.boot()
    assert (result.returncode == 0) is (word is None), result.stderr
    calls = (board.shims / "e2fsck.calls").read_text().splitlines()
    assert calls == [f"-p {board.device}"] * len(codes.split())
    assert board.flag.exists() is (word is not None)
    if word:
        assert board.holds_nothing()
        assert board.flag.read_text().startswith(f"{word}: "), board.flag.read_text()


# The mount of the partition itself, and not a bind.
MOUNT_FAILS = 'case " $* " in *" -t ext4 "*) exit 32 ;; esac'


@pytest.mark.parametrize("codes", ["0", "1", "2 0", "3 1"])
def test_a_mount_that_fails_after_a_clean_check_says_unmountable(board, codes):
    board.shim("e2fsck", E2FSCK.format(codes=codes))
    board.shim("mount", MOUNT_FAILS)
    result = board.boot()
    assert result.returncode == 1
    assert board.holds_nothing()
    assert board.flag.read_text().startswith("unmountable: "), board.flag.read_text()
