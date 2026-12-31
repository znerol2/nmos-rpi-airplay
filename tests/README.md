# Offline tests

These tests run on a Mac or any machine with Docker. They need no Raspberry Pi, no PipeWire and no
PTP clock. Every suite runs inside a Debian 13 arm64 container. On an x86 computer, Docker runs that
container by emulation, which is slower.

## Run

From the repository root:

```sh
tests/run-all.sh receiver
NMOS_INSTALL="$PWD/tests/.build/nmos/aes67-nmos/install" tests/run-all.sh node
```

Run one suite per call, as the [README](../README.md#run-the-offline-tests) says. Without a suite
name, the script runs all 13 in one call, which takes about 45 minutes.

The script builds the `aes67-tests` image on every run (Docker reuses its cache, so an unchanged
image takes a moment), mounts the repository read-only and writes build output to `tests/.build/`.
It exits nonzero if any suite fails. `NMOS_INSTALL` is the folder that
`nmos/build/build-nmoscpp-container.sh` installs nmos-cpp into. The `node` suite needs it. The
commands in the [README](../README.md#run-the-offline-tests) build it into `tests/.build/nmos` in
about 8 minutes, and `NMOS_INSTALL` is then `$PWD/tests/.build/nmos/aes67-nmos/install`. The `units`
and `image` suites start a second, privileged container with systemd as its first process, so Docker
must allow privileged containers.

Suites: `format`, `tools`, `receiver`, `sender`, `adapter`, `node`, `build`, `runner`, `ansible`,
`setup`, `status`, `units`, `image`. Without `NMOS_INSTALL`, the summary shows the `node` suite as
skipped.

Timings are from an Apple silicon Mac, with the test image already built. The docstring at the top of
each test file says what it checks.

- **`format`**, 10 s. The code matches the formatter settings, no module defines a name twice, and
  the README's folder table is complete. `tests/format.sh` formats the code.
- **`tools`**, 6 s. The RTP test tools, and the verdicts of the board acceptance tools: bad or
  missing samples never give `PASS`.
- **`receiver`**, 45 s. The receiver's packet handling: loss, reordering, sender restarts, source and
  payload filters, and the audio callback on fake PipeWire buffers.
- **`sender`**, 8 s. The sender's timestamps, its control socket and its error messages.
- **`adapter`**, 3.5 min. `nmos/adapter.py` with fake tools: its API, the clock modes, and how each
  failed change puts the old state back.
- **`node`**, 50 s; 30 s more when the node isn't built yet. The NMOS node against a mock adapter:
  the Node API, IS-05 activations, the IS-08 map, the saved state and the IDs.
- **`build`**, 5 s. The build scripts with fake tools, the release's manifest, SBOM, checks and
  reproducibility, and the rules for the GitHub workflows.
- **`runner`**, 3 min. `scripts/aes67-gateway-run.sh` with fake programs: the start order, the exit
  status of each failure, the settings, the storm snapshots, and `systemd-analyze verify` on each unit.
- **`ansible`**, 33 min. The playbooks against a container that stands in for a board: install,
  update, rollback, file ownership, the appliance roles, and the apply with its reset, which never
  formats a data partition that the board couldn't check.
- **`setup`**, 53 s. The settings page: every view and route, the form, the login, the reset, the
  security headers and the notes about storage.
- **`status`**, 10 s. One cycle of the status writer with fake sources, and what it writes when a
  source fails.
- **`units`**, 1.5 min. The real systemd units with fake programs: restarts, dependencies, sandboxes,
  users and folders, and the hook that picks the analog driver.
- **`image`**, 10 s. The image's partitions and checks on a fake disk image, and the initramfs scripts
  that check for a second card, find the data partition and mount it. The full image build is no test.

The full run takes about 45 minutes with the node already built, the sum of the times above (the
`node` suite takes 30 seconds more when the node isn't built yet).

## Layout

- `tools/` holds `rtpgen.py` (packet generator), `rtpcap.py` (capture) and their tests. It also holds the tests of the acceptance tools in the repository's top-level `tools/acceptance/`; this `tests/tools/` folder is not the top-level `tools/` folder. Both `rtpgen` and `rtpcap` also work as modules.
- `format/`, `receiver/`, `sender/`, `adapter/`, `node/`, `build/`, `runner/`, `ansible/`, `setup/`, `status/`, `units/` and `image/` hold one suite each. Together with `tools/`, that is the 13 suites.
- `fixtures/` holds `status.json`, which the `status` suite compares against.
- `helpers.py` and `conftest.py` hold shared paths, a free-port function, a fake list of partitions and the import path for `tools/`.
- `Dockerfile` and `run-all.sh` build the test image and run the suites in it.

## Tools

`rtpgen.py` sends L24 stereo at 48 kHz, 125 µs (6 frames) or 1 ms (48 frames). The options set the
start sequence number and timestamp (use values near the wrap point to wrap them), a change of the
SSRC (the number that names one stream) in the middle of the stream, a one-byte header extension, CSRC (contributing source) entries, padding, one reordering, the
payload type, the packet rate (`--rate 0` sends a burst) and the source address. On Linux the
loopback interface accepts any `127.0.0.0/8` address as a source, so two `rtpgen` runs with
different `--src` values act as two sources to one group and port. Multicast to `239.x.x.x` goes out
on `127.0.0.1` by default.

`rtpcap.py` records one JSON line per packet: arrival time (`t`), source address and port, sequence
number, timestamp, SSRC, payload type and length.

## Add a test

- `tools`: add a function to `tests/tools/test_rtpgen_rtpcap.py`.
- `receiver`: build with the `rtp_rx` fixture in `tests/receiver/test_smoke.py`, start it with `--seconds`, call `wait_for_join` so the group is joined, send with `rtpgen.send` and read the `SUMMARY` line. The tests use the group `239.1.2.3` on `127.0.0.1`.
- `sender`: use `run_sender` in `tests/sender/test_smoke.py`. It feeds audio on standard input and returns what `rtpcap` saw. For control-socket tests, use `running` and `ctl` in `tests/sender/control_client.py`.
- `adapter`: use the `adapter` fixture in `tests/adapter/conftest.py`. It starts `nmos/adapter.py` on a temporary stage folder. Write the text a shim should print to `<stage>/script/<tool>.out` and read the commands the adapter ran from `adapter.calls()`. To shim another tool, call `write_shim` for it.
- `build`: write the tools a script calls as shell scripts with `fake_tools` in `tests/build/buildfix.py`, and make source repositories with `commit_files`. The scripts that fetch from GitHub run against local folders when you set `GIT_CONFIG_COUNT` and the `url.<folder>/.insteadOf` setting, as `tests/build/airplay_support.py` does.
- `ansible`: use the `board` fixture in `tests/ansible/conftest.py`, which removes what the playbook installed after each test. `make_release` in `tests/ansible/release.py` writes a release tarball, and `run_playbook` returns the exit status, the output and the number of changed tasks.
- `runner`: use the `release` fixture in `tests/runner/conftest.py`. Change a shim with `release.shim`, the graph with `release.graph` and the settings with `release.settings`, then call `release.start()` and `release.wait()`, which returns the runner's exit status, or `None` once it reported ready.
- `node`: use the `node` fixture in `tests/node/test_smoke.py`, one gateway that the tests in that file share. For other settings or a saved state, call the `launch` fixture in `tests/node/conftest.py`, which starts a gateway for one test. Both give a `Gateway` from `tests/node/gateway.py`: `nmos/mock_adapter.py` and the node, with `staged()` and `active()` for IS-05 and `mock()` for the mock's controls `/mock/ptp`, `/mock/fail`, `/mock/route`, `/mock/slow` and `/mock/sender`. `POST /mock/sender` sets `sending`, `clock` and `src_port`.
