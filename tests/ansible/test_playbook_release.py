"""ansible/image.yml and the release switch: a rollback, and a release that is damaged or fails its
check never becomes current."""

import os

from playbook_support import HOME, install, release_of, unit_label


def test_a_rollback_brings_back_the_release_and_its_units(board):
    for label in ("one", "two", "three"):
        assert install(board, label)[0] == 0
    assert release_of("previous") == "two"
    assert len(os.listdir(os.path.join(HOME, "releases"))) == 2
    assert install(board, "two")[0] == 0
    assert release_of("current") == "two"
    assert unit_label() == "# two"


def test_a_release_with_a_changed_or_missing_file_leaves_current_alone(board):
    assert install(board, "one")[0] == 0
    for kind, message in (
        ("corrupt", "bin/rtp_rx: sha256"),
        ("missing", "aes67-ptp-run.sh: missing"),
    ):
        status, output, _ = install(board, kind, **{kind: True})
        assert status != 0
        assert message in output
        assert release_of("current") == "one"
    assert not os.path.lexists(os.path.join(HOME, "previous"))


def test_a_first_release_that_fails_its_check_is_never_current(board):
    status, output, _ = install(board, "bad", corrupt=True)
    assert status != 0
    assert not os.path.lexists(os.path.join(HOME, "current"))
