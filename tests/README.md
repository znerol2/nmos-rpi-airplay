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

Timings on an Apple silicon Mac with Docker Desktop, image already built. Terms in the list: a CSRC
is a contributing-source entry in an RTP header, and an SSRC is the number that names one RTP
stream. A *slip* is a receiver step that drops or repeats audio to stay in time. *Holdover* is the
time the sender keeps its clock after PTP is lost. `pmc` is the PTP management client that asks
`ptp4l` for its state. A *macvlan* is a virtual network interface with its own MAC address on top of
a real one. An *xrun* is an audio buffer that ran empty or full. *Settle* means the clock has been
valid for long enough to trust. `rtpgen` and `rtpcap` are the test tools in [Tools](#tools).

- **`format`**, 10 s. The C, C++, Python and shell files match the formatter settings.
  `tests/format.sh` formats them.
- **`tools`**, 6 s. `rtpgen` packets come back out of `rtpcap`: sizes, sequence and timestamp steps
  and wrap, SSRC change, header flags, reordering, payload type, pacing, several sources. The
  verdict functions of the acceptance tools give `INVALID` or `FAIL`, never `PASS`, for collected
  samples with a failed ssh or sudo, a stale lock, a partial, rotated or gapped log, empty samples,
  too few packets in total or in any second, a missing or leftover session, a missing sink counter,
  and load generators that failed, ended or were left on the Pi; and `PASS` for one clean run each.
  `tools/acceptance/sender_log_check.py` judges a sender log: a 60 s block mean of the ratio over
  300 ppm or a FIFO fill outside 30 to 80 ms fails, a single high line does not, and a log with no
  full block after start-up or a malformed line is `INVALID`. Each tool stops with `INVALID` before
  any ssh for a wrong argument or setting. The AirPlay switch retry, the session query and the load
  clean-up run as real processes with a fake ssh. The identity check expects the name with the
  board's generation.
- **`receiver`**, 45 s. The receiver, built without PipeWire, counts 2 s of packets at 125 µs and 1 ms
  with no loss. It plays packets with CSRCs, a header extension or padding, and a restarted sender
  whose sequence number went down. `--source` and `--pt` drop and count other senders and payload
  types. The reorder cases of `tests/receiver/reorder_check.py` still hold. Built with PipeWire and
  fake stream buffers, the callback reads only written frames after a resync, and a second slip in a
  row fades in.
- **`sender`**, 8 s. The sender, fed silence on standard input, sends timestamp steps of 6 (125 µs)
  and 48 (1 ms). Through its control socket: a failed `sendto()` isn't counted as sent, the reported
  source address and port match the wire after a destination change, `start U G` and a plain `start`
  set the RTP epoch, and a malformed `start` or an unusable interface address fails with a clear
  message.
- **`adapter`**, 3.5 min. `nmos/adapter.py`, started with `python3 -I`, answers GET and PATCH with
  shims in place of `pmc`, the PipeWire tools and the receivers, and a fake sender control socket.
  The clock rules of `nmos/ptp_clock.py` step through settle, holdover, recovery and invalid with
  chosen polls and times, and `pmc` replies are read per dataset. The sender starts with `start U G`
  from the published clock and reports its bound source port. The clock modes' rules
  (`nmos/clock_policy.py`) run in virtual time: strict mode stops after holdover and starts again
  once the clock is valid; fallback mode keeps sending, names its own clock in the SDP, relabels or
  restarts on a new grandmaster or UTC offset, and pauses while the clock is pulled in from over 1
  ms. The adapter process follows the clock in both modes with a fake sender. The worker tries again
  while the sender doesn't answer or a start fails. A failed sender change puts the old destination
  back, also when the control socket fails. The C receiver gets `--source`, `--pt` and `--quantum`.
  A replacement receiver that exits or whose `rtp-rx` node belongs to another process brings back
  the old receiver, and an unclear source is refused before anything stops. The real route script on
  a fake `pw-link` that refuses a link exits 1, keeps the previous route and applies it again.
  `/status` answers while a slow route change runs. An adapter that runs as the receivers' user,
  without root, starts its receiver.
- **`node`**, 50 s; 30 s more when the node isn't built yet. The node builds, answers the Node API,
  and fails an IS-05 activation when the mock adapter fails. The transport file is the SDP from the
  adapter's status, also after a new grandmaster. In holdover the source keeps the PTP clock. A
  sender that the clock rules stop keeps its activation and saved state. The source and the sender
  version follow the clock that the SDP names. A route set on the gateway shows in the IS-08 map.
  The sender publishes its bound source port, and the constraint sets name the tested profile. A
  receiver stays active while the adapter replaces it. A saved route stays in the state file while
  the adapter refuses it, and is applied once the adapter accepts it, and an operator's stop ends a
  sender replay that waits for the clock. A restart with no change leaves the saved state as it was,
  and an older state file with a saved source port still replays. A setting that the node can't use,
  such as a receiver packet time that the adapter can't play, stops the node at start. Without
  `seed_id`, the IDs follow the whole CPU serial, so two serials with the same last six digits
  differ, and the instance tag follows the gateway's ID; an explicit `seed_id` comes first; with
  neither, the IDs follow the machine ID, with a log line.
- **`build`**, 5 s. The build scripts, with fake tools and small local repositories in place of the
  network. A reused nmos-cpp clone at another commit or with local changes stops the build, and a
  fresh clone replaces a stale folder. The PipeWire build stops for a rejected patch, a patch that
  applies only with fuzz and a patch that is already applied. The driver build refuses a missing
  patch file and driver sources that differ from their recorded sha256, and a download that
  differs from its sha256 stops the build.
  Each download list names a version and a sha256 for every file. `release/build.sh` stops on
  uncommitted changes and leaves an untracked file out of the release. The release manifest matches
  the schema and lists every file, a link by its target. Two packs of the same files from clean
  folders, with other times, modes, owners and creation order, give the same digest, and gzip stores
  no name or time. The board's release check accepts the tarball unpacked as root and refuses a
  changed or missing file. The SBOM carries the commit time and lists what the release contains and
  what built it. `release/verify.py`, with a fake `gh`, passes the whole attestation policy to `gh`,
  stops when `gh` refuses a file, and refuses a changed file, a file missing from `SHA256SUMS` or
  from the folder, and a tarball file that differs from the manifest or isn't in it. The workflows
  pin every action by its commit hash, run only on GitHub's arm64 runners and give no job more than
  its listed permissions.
- **`runner`**, 3 min. `scripts/aes67-gateway-run.sh` runs as `aes67-gateway.service` would, with
  the four systemd folders in temporary folders and a fake release whose programs and staged
  PipeWire are shims; the route script and the adapter are the real ones. It reports ready once the
  clock settled, `alsa-hw0` is the graph's only driver, the capture and the sender run, the adapter
  and the Node API answer and the route is set. The node gets the identity and the settings, the
  adapter gets the clock mode, the clock is read through the read-only socket, the saved state comes
  back and each change is saved. A setting the gateway can't use, in `settings.json` or refused by
  the node, stops it with status 2. A second graph driver, a capture that doesn't start (the failure
  message names the error of `pw-cat`), an adapter that never answers, a sender that stops and a
  state that can't be saved stop it with status 3. The receiver log stays below its size limit.
  `scripts/aes67-ptp-run.sh up` creates the namespace on a board that has none.
  `scripts/aes67-settings.py` reads compact and pretty JSON alike, refuses a value it can't use,
  identity values that disagree and a serial that doesn't end in the ID, passes the whole serial to
  the node, and takes the sink settings of the driver that the modprobe hook loaded. Repeated storms
  keep the newest five snapshots, each log in them under its byte cap. `systemd-analyze verify`
  accepts every unit.
- **`status`**, 10 s. One cycle of the status writer, against a fake adapter on loopback, a fake
  `pmc` and `systemctl`, and temporary run and sysfs folders, writes the keys and values of
  `tests/fixtures/status.json`, mode 0644, with no temporary file left. A source that fails or
  misses the 3 s deadline leaves only its own keys null. Two cycles give the packet rate, a total
  that drops gives none, and the offset history keeps 60 values. A tab in the AirPlay name is
  dropped, the link speed falls back to `eth0` and reads 0 for a link that is down, and a PTP domain
  it can't read stops the writer at start.
- **`units`**, 1.5 min. The gateway's real units run under systemd, in a second, privileged
  container where systemd is PID 1, with fake programs. A ptp4l crash brings the gateway back, a
  stop of the AirPlay receiver starts no other shairport-sync, and the gateway's and the receiver's
  sandbox settings hold, exit status 2 isn't restarted and the namespace unit tries again. Only
  ptp4l's own user may use its read-write socket. The status writer runs as its own user in ptp4l's
  group, reads both unit states, asks a real ptp4l on a veth link, writes a file that the setup
  page's user can read, and stops and starts with the namespace unit. On a data partition that the
  initramfs's script mounted on a loop device, systemd gives the page's and the gateway's folders
  their owners, and the gateway writes its state there; its storm snapshots go to its own logs
  folder. The analog driver's modprobe hook, with fake module tools, loads the patched build after
  its dependencies on a Pi 4, and the stock driver on a Pi 3, when the release has no build or when
  the build fails to load, and names the driver that loaded. The namespace unit starts only after an
  apply that succeeded.
- **`image`**, 10 s. `image/layout.sh`, `image/disk.sh` and `image/check-rootfs.py` on a fake 64 MiB
  disk image, in the privileged container; the full build with the real base image is no test. The
  boot partition stays byte for byte and the disk identifier stays; the root partition and its
  filesystem grow, and an ext4 partition labelled `aes67-data` follows. A command in the mounted
  image leaves no mount and no loop device, whether it works or fails; a missing loop device node is
  made; a loop device of another image stays attached. The root check refuses a machine id, SSH host
  keys, a password hash, an authorized key and a Wi-Fi client profile, each with the file's name.
  The appliance check refuses, each with the file's name, overlayroot on a device instead of RAM, a
  journal that isn't capped in RAM, a missing modprobe hook or hook script, an image without
  `initramfs8` or `kernel8.img`, the files that the Pi 3 and Pi 4 boot, a `config.txt` whose last
  `arm_64bit` or `auto_initramfs` value for either board isn't 1, or that has a `kernel`,
  `initramfs` or `include` line that reaches either board, and an initramfs without the data partition's scripts or one of the commands
  they run, or with the analog driver, but not one whose module list only names it. The initramfs
  hook removes the analog driver and keeps the other modules. Both data scripts run with only those
  commands, once as busybox applets and once from the host. `scripts/aes67-data-device.sh`, on loop
  disks with a real partition table, finds partition 3 of the root's own disk with the label
  `aes67-data` or with no filesystem signature, although it has a PARTUUID. It leaves the flag for a
  root on a disk without one, another label, two filesystem signatures, a probe that is ambivalent
  or fails, no partition 3 or an unclear root. `scripts/aes67-twin-cards.sh`, on a
  made-up list of partitions, passes one card and leaves the flag for a second card with the root's
  disk ID. `scripts/aes67-data.sh`, on an ext4 file on a loop
  device and a root that is an overlay with its changes in a tmpfs, makes each folder with its owner
  and mode and binds it over its service's path; those files survive a new boot, a write elsewhere
  doesn't, a wrong owner is put back, and a broken or missing partition, or a folder that is a link
  or a file, leaves the flag and no bind. The flag says `unusable:` for a check that finds damage
  or a partition with no filesystem, `unchecked:` for a check that can't open a partition that
  isn't blank, `unmountable:` for a mount that fails after a clean check, and `unbound:` for a step
  before or after the mount. A failure at each folder, owner, mode and bind step leaves nothing
  mounted; with a shim that gives the exit codes of `e2fsck -p`, a test checks how the script reads
  them: it calls e2fsck only with `-p`, checks again after a code with the reboot bit, mounts when
  the last check gives 0 or 1, says `unusable:` from 4 to 7, and says `unchecked:` from 8 up, for
  126 and 127 from the shell, and for a second reboot request.
- **`setup`**, 53 s. The settings page (`setup/`) runs against a fake gateway folder. It checks
  every view and route, the setup form and its field errors, the 30-minute setup window, the login,
  the page password and its lock, the reset, the security headers, the status areas and the
  readiness sentence, the note of a data partition that failed, with the reset advice only for an
  unusable or unmountable filesystem and a note for a reset that waits only while the partition is
  unbound or unchecked, the reset that the page refuses while storage failed, and the files the page writes.
- **`ansible`**, 33 min. `ansible/image.yml` and `ansible/device.yml` run one after the other
  against the test container, which stands in for a board with a device tree, a boot command line,
  the AirPlay programs and a `systemctl` whose restarts record what the runner would. The playbooks
  install fake release tarballs whose manifests list every file. The release becomes current only
  after its check, and a release with a changed or missing file leaves `current` as it was, or
  absent on a first install. The release it replaces stays as `previous` and older ones go, and a
  rollback brings back the release and its units. Every file root runs or reads belongs to root and
  only root can write it, although the tarball's files belong to another user and are writable by
  everyone; the check itself refuses a file root doesn't own alone and a link out of the release. A
  run after a failed one, or with a new identity, restarts the gateway, and a second run changes
  nothing. A gateway the operator turned off stays off. The analog driver follows the model data,
  the settings file overrides it, and an unknown model needs the setting. The appliance build keeps
  the root's changes in RAM, adds the data partition's initramfs scripts, caps the journal in RAM,
  masks the swap file and writes the analog driver's table and modprobe hook. It masks the base
  image's SSH host key units, and the namespace unit requires the apply. Its apply copies no driver
  and never reboots for one, writes the sink settings of both drivers, makes the SSH host key once
  on the data partition and again when it is empty, deletes the page's files and the NMOS saved
  state at a reset but keeps the host key, and runs a reset that stopped halfway again. It formats a
  broken data partition and reboots only with a reset file and a flag that says the filesystem is
  unusable or unmountable, never after a check that e2fsck couldn't finish or a failure that
  followed a good mount; without the partition the initramfs found, or while it is mounted, or
  when the format fails, it keeps the flag and the reset file and still writes the access point. While the flag is set and no format runs, a reset keeps its file and
  every file it would delete, and runs at the next boot without the flag. It puts the whole serial in the identity, and a board without a serial
  keeps one made once on the data partition. The stamp hashes the page's file only through the copy
  helper, so a pipe never blocks it and a link or a large file is never read.

The full run takes about 45 minutes with the node already built, the sum of the times above (the
`node` suite takes 30 seconds more when the node isn't built yet).

## Layout

- `tools/` holds `rtpgen.py` (packet generator), `rtpcap.py` (capture) and their tests. It also holds the tests of the acceptance tools in the repository's top-level `tools/acceptance/`; this `tests/tools/` folder is not the top-level `tools/` folder. Both `rtpgen` and `rtpcap` also work as modules.
- `format/`, `receiver/`, `sender/`, `adapter/`, `node/`, `build/`, `runner/`, `ansible/`, `setup/`, `status/`, `units/` and `image/` hold one suite each. Together with `tools/`, that is the 13 suites.
- `fixtures/` holds `status.json`, which the `status` suite compares against.
- `helpers.py` and `conftest.py` hold shared paths, a free-port function and the import path for `tools/`.
- `Dockerfile` and `run-all.sh` build the test image and run the suites in it.

## Tools

`rtpgen.py` sends L24 stereo at 48 kHz, 125 µs (6 frames) or 1 ms (48 frames). The options set the
start sequence number and timestamp (use values near the wrap point to wrap them), an SSRC change in
the middle of the stream, a one-byte header extension, CSRC entries, padding, one reordering, the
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
