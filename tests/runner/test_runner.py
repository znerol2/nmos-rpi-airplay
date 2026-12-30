"""The runner stops with a clear status when a part doesn't work: 2 for a setting it can't use,
which systemd doesn't restart, and 3 for everything else."""

import os
import shutil
import subprocess
import time

from release import DRIVER


def test_a_setting_it_cant_use_stops_it_for_good(release):
    release.settings({"aes67_sink_periods": 7})
    release.start()
    assert release.wait() == 2
    assert "aes67_sink_periods is 7" in release.journal()
    assert not release.ready()


def test_a_node_that_refuses_its_settings_stops_it_for_good(release):
    release.settings({"aes67_poll_ms": 0})
    release.start()
    assert release.wait() == 2
    assert "the node refused a setting" in release.journal()
    assert not release.ready()


def test_a_second_driver_in_the_graph_fails_the_start(release):
    tap = {
        "type": "PipeWire:Interface:Node",
        "info": {"props": {"node.name": "ap-tap", "node.driver": "true"}},
    }
    release.graph([DRIVER, tap])
    release.start()
    assert release.wait() == 3
    assert "alsa-hw0 as the only driver of the graph: not ready" in release.journal()
    assert not release.ready()


def test_a_capture_that_doesnt_start_fails_the_start(release):
    # As when pw-cat can't load a library.
    cause = "pw-cat: error while loading shared libraries: libsndfile.so.1: file too short"
    release.shim("root/usr/bin/pw-cat", f"echo '{cause}' >&2\nexit 127\n")
    release.start()
    assert release.wait() == 3
    assert f"capture (pw-cat): not ready after 10 s: {cause}" in release.journal()
    assert not release.ready()


def test_an_adapter_that_never_answers_fails_the_start(release):
    nmos = os.path.join(release.path, "nmos")
    os.unlink(nmos)
    os.makedirs(nmos)
    with open(os.path.join(nmos, "adapter.py"), "w") as f:
        f.write("import time\ntime.sleep(600)\n")
    release.start()
    assert release.wait(60) == 3
    assert "adapter: not ready after 20 s" in release.journal()
    assert not release.ready()


def test_a_state_that_cant_be_saved_stops_the_gateway(release):
    release.start()
    assert release.wait() is None and release.ready()
    # As when the data partition is gone.
    shutil.rmtree(release.state)
    with open(os.path.join(release.run, "state", "gateway-state.json"), "w") as f:
        f.write('{"route": "rx"}')
    assert release.proc.wait(timeout=15) == 3
    assert "can't save the state" in release.journal()


def test_a_sender_that_stops_stops_the_gateway(release):
    release.start()
    assert release.wait() is None and release.ready()
    control = os.path.join(release.run, "run", "sender.ctl")
    subprocess.run(["pkill", "-f", f"[-]-control {control}"], check=True)
    assert release.proc.wait(timeout=15) == 3
    assert "sender stopped" in release.journal()


def test_the_ptp_domain_setting_reaches_the_clock_checks(release):
    # A pmc that answers only on domain 0, as ptp4l does on its own domain.
    answer = 'case " $* " in *" -d 0 "*) cat "$(dirname "$0")/../../../pmc.out" ;; esac\n'
    release.shim("root/usr/sbin/pmc", answer)
    release.settings({"aes67_ptp_domain": 0})
    release.start()
    assert release.wait() is None and release.ready()
    calls = release.calls("pmc")
    assert calls and all(" -d 0 " in call for call in calls)


def test_the_airplay_interface_setting_reaches_shairport_conf(release):
    release.settings({"aes67_airplay_interface": "wlan0"})
    release.start()
    assert release.wait() is None and release.ready()
    with open(os.path.join(release.run, "work", "gateway", "shairport.conf")) as f:
        assert 'interface = "wlan0";' in f.read()


def test_without_the_airplay_interface_setting_shairport_conf_names_none(release):
    release.start()
    assert release.wait() is None and release.ready()
    with open(os.path.join(release.run, "work", "gateway", "shairport.conf")) as f:
        assert "interface" not in f.read()


def test_a_gateway_with_a_lease_runs_on_its_address(release):
    release.dhcp()
    release.lease()
    release.start()
    assert release.wait() is None and release.ready()
    sender = release.calls("aes67-sender")[0].split()
    assert sender[sender.index("--bind") + 1] == "192.0.2.21"


def test_the_gateway_waits_for_the_lease(release):
    release.dhcp()
    release.start()
    time.sleep(3)
    assert release.proc.poll() is None
    release.lease()
    assert release.wait() is None and release.ready()


def test_a_lease_with_another_address_stops_the_gateway_for_a_restart(release):
    release.dhcp()
    release.lease()
    release.start()
    assert release.wait() is None and release.ready()
    release.lease("192.0.2.22")
    assert release.proc.wait(timeout=15) == 3
    assert "the lease now gives 192.0.2.22, not 192.0.2.21" in release.journal()


def test_a_lost_lease_leaves_the_gateway_running(release):
    release.dhcp()
    release.lease()
    release.start()
    assert release.wait() is None and release.ready()
    os.unlink(release.lease_file)
    time.sleep(12)
    assert release.proc.poll() is None
