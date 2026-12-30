"""The route script on a fake pw-link, run by the adapter as the node would ask."""

import os
import shutil
import threading
import time

from helpers import REPO

# The gateway's environment file, reduced to what the route script needs on the test stage.
PW_ENV = """ROOT=$S/root
pw_env() { echo "PATH=$PATH"; }
"""

# pw-link over <stage>/links, one "output input" pair per line. A pair in <stage>/refuse can't be
# linked. -l prints each output port with its links (|->) and each input port with its sources
# (|<-). With <stage>/broken every call fails, and with <stage>/no-rx there is no receiver.
PW_LINK = """#!/bin/sh
stage=$(cd "$(dirname "$0")/../../.." && pwd)
links=$stage/links
touch "$links"
[ ! -f "$stage/broken" ] || exit 1
ap=alsa_playback.shairport-sync
case $1 in
  -o)
    printf '%s\\n' $ap:output_FL $ap:output_FR
    [ -f "$stage/no-rx" ] || printf '%s\\n' rtp-rx:output_FL rtp-rx:output_FR
    ;;
  -l)
    sort "$links" | awk '$1 != port { port = $1; print port } { print "  |-> " $2 }'
    sort -k 2 "$links" | awk '$2 != port { port = $2; print port } { print "  |<- " $1 }'
    ;;
  -d)
    grep -vxF "$2 $3" "$links" >"$links.new"
    mv "$links.new" "$links"
    ;;
  *)
    if grep -qxF "$1 $2" "$stage/refuse" 2>/dev/null; then
      echo "failed to link ports: Invalid argument" >&2
      exit 1
    fi
    grep -qxF "$1 $2" "$links" || echo "$1 $2" >>"$links"
    ;;
esac
"""

AP = "alsa_playback.shairport-sync"


def install_route_script(adapter):
    shutil.copy(os.path.join(REPO, "scripts", "aes67-route.sh"), adapter.stage)
    with open(adapter.path("aes67-pw-env.sh"), "w") as f:
        f.write(PW_ENV)
    with open(adapter.path("root", "usr", "bin", "pw-link"), "w") as f:
        f.write(PW_LINK)
    os.chmod(adapter.path("root", "usr", "bin", "pw-link"), 0o755)


def analog_links(adapter):
    with open(adapter.path("links")) as f:
        return sorted(line for line in f.read().splitlines() if "alsa-hw0:" in line)


def test_a_refused_link_keeps_the_previous_route(adapter):
    install_route_script(adapter)
    status, answer = adapter.patch("/api/v1/route", {"route": "ap"})
    assert status == 200, answer
    with open(adapter.path("refuse"), "w") as f:
        f.write("rtp-rx:output_FR alsa-hw0:playback_FR\n")

    status, answer = adapter.patch("/api/v1/route", {"route": "rx"})
    assert status == 500
    assert "rtp-rx:output_FR -> alsa-hw0:playback_FR" in answer["error"]
    assert open(adapter.path("route")).read().strip() == "ap"
    # The adapter applied the previous route again, and the AirPlay stream still feeds the sender.
    assert analog_links(adapter) == [
        f"{AP}:output_FL alsa-hw0:playback_FL",
        f"{AP}:output_FR alsa-hw0:playback_FR",
    ]
    assert f"{AP}:output_FR sender-input:input_FR" in open(adapter.path("links")).read()
    assert adapter.status()["route"] == {"desired": "ap", "applied": "ap"}


def test_a_refused_roll_back_shows_what_the_output_plays(adapter):
    install_route_script(adapter)
    assert adapter.patch("/api/v1/route", {"route": "ap"})[0] == 200
    with open(adapter.path("refuse"), "w") as f:
        f.write("rtp-rx:output_FR alsa-hw0:playback_FR\n")
        f.write(f"{AP}:output_FL alsa-hw0:playback_FL\n")

    assert adapter.patch("/api/v1/route", {"route": "rx"})[0] == 500
    assert adapter.status()["route"] == {"desired": "ap", "applied": "mixed"}


def test_a_route_check_that_cant_read_the_links_fails(adapter):
    install_route_script(adapter)
    assert adapter.patch("/api/v1/route", {"route": "rx"})[0] == 200
    open(adapter.path("broken"), "w").close()

    status, answer = adapter.patch("/api/v1/route", {"route": "ap"})
    assert status == 500
    assert "can't read the links" in answer["error"]
    assert adapter.status()["route"] == {"desired": "rx", "applied": "unknown"}


def test_a_route_whose_stream_is_missing_counts_as_applied(adapter):
    install_route_script(adapter)
    open(adapter.path("no-rx"), "w").close()

    status, answer = adapter.patch("/api/v1/route", {"route": "rx"})
    assert status == 200, answer
    assert answer == {"desired": "rx", "applied": "rx"}
    assert analog_links(adapter) == []


def test_status_answers_while_a_slow_route_change_runs(adapter):
    with open(adapter.path("aes67-route.sh"), "w") as f:
        f.write('sleep 3\necho "route=$1"\n')
    change = threading.Thread(
        target=adapter.patch, args=("/api/v1/route", {"route": "none"}), daemon=True
    )
    change.start()
    time.sleep(0.5)
    start = time.monotonic()
    adapter.status()
    assert time.monotonic() - start < 1.0
    change.join()
