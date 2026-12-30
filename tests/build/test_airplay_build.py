"""The AirPlay programs, nqptp and shairport-sync, are built from the pinned sources and their
patches."""

from airplay_support import run_build_script


def test_the_build_makes_both_programs_and_applies_both_patches(tmp_path):
    result, build = run_build_script(tmp_path)
    assert result.returncode == 0, result.stderr
    assert (build / "nqptp" / "nqptp").exists()
    assert (build / "shairport-sync" / "shairport-sync").exists()
    player = (build / "shairport-sync" / "player.c").read_text()
    assert "ignore_sender_volume_until_ns" in player
    assert "SPS_CLIENT_NAME" in player


def test_a_volume_patch_that_does_not_apply_stops_the_build(tmp_path):
    result, build = run_build_script(tmp_path, broken="suggested_volume(conn);")
    assert result.returncode != 0
    assert "does not apply cleanly" in result.stderr
    assert not (build / "shairport-sync" / "shairport-sync").exists()


def test_a_client_name_patch_that_does_not_apply_stops_the_build(tmp_path):
    result, build = run_build_script(tmp_path, broken="command_start(); // before startup")
    assert result.returncode != 0
    assert "client-name.patch does not apply cleanly" in result.stderr
    assert not (build / "shairport-sync" / "shairport-sync").exists()
