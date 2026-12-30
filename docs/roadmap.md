# Roadmap

This page lists the work planned after `v0.1.0`, and the known gaps that are left open on purpose,
because they are rare, small or outside what the gateway claims. Each gap says why it waits.

## Next

- **Finish the board tests of the appliance image.** Three remain: the access point's isolation
  from the LAN; repeated stress runs while the access point is busy, with a phone playing through
  it and with routing on; and the reset by file with the 30-minute setup window.
- **Redesign the real-time threads.** The sender's packet thread shares a mutex with its input and
  control threads, checks the stop file, logs and sends SAP on the same thread. The receiver
  drains its socket with no budget per wake-up. A lock-free ring, a separate housekeeping thread and
  a drain budget change the core timing, so they need the full board series again.
- **Run the AMWA NMOS Testing Tool** against the node for IS-04, IS-05 and IS-08, on a board, and
  publish the results with the release.
- **Up to 8 channels** in the sender and the receiver, for ST 2110-30 Levels A and B, with the
  IS-08 channel map and the BCP-004 constraints to match.
- **All AES67 and ST 2110-30 packet times:** 250 µs, 333 µs and 4 ms next to 1 ms and 125 µs, in
  the sender, the receiver and the settings page, each proven on both boards. The sender and the
  Ansible settings already accept 250 µs.
- **Test source-specific multicast on both boards.** Set a 232.x group on the sender through an
  NMOS controller, with an IGMPv3 querier on the network, and check that each receiver joins only
  its sender and that a second sender on the same group doesn't reach it.
- **Run the offline tests on GitHub Actions**, on an arm64 runner, with a job that fails if the
  node suite skips. The node suite needs a cached nmos-cpp build.
- **Report the release** (version, commit and manifest digest) in `/status`, the NMOS node
  description and the diagnostics.
- **A signal indicator per stream** on the settings page: "present, peak −12 dBFS" or "silent".
  The sender and `rtp_rx` would keep the highest sample of each 5-second window. It touches the
  real-time code, so it needs a CPU check on the Pi 3.
- **Split the older files** that are over the size limits in [CONTRIBUTING.md](../CONTRIBUTING.md),
  by job.

## Known gaps

### Media

| Gap | Why it waits |
| --- | --- |
| A sender that restarts with the same SSRC (the number that names one RTP stream) and a lower sequence number has its packets dropped as late until the number passes the old one. | Senders pick a new SSRC at each start. |
| Packets held for reordering when the SSRC changes are dropped. | That loses at most the reorder window, a few milliseconds, at a sender restart. |
| A 5 ms graph cycle with a 10 ms sink buffer would halve the analog output's latency. | It needs the patched driver on both boards, and the latency must be the same on every model. |
| The Ethernet interface name, `eth0`, is fixed in the namespace script and the tuning units. | Both boards name it `eth0`. |
| The status writer doesn't show CPU use, the under-voltage and throttle flags, or the AirPlay sender's device model. | The throttle flags need access to `/dev/vchiq`; the device model needs a metadata build of shairport-sync. |
| The diagnostics leave out the receiver's slip (a step that drops or repeats audio to stay in time), resync, late and ring-fill counters and the sender's overflow and send attempts. | The page shows the counters that a reader can act on. |

### Clock

| Gap | Why it waits |
| --- | --- |
| No start without PTP in fallback mode. | ptp4l's first step would make a running sender burst or pause. It needs step detection in the sender. |
| No rate check on the stream while ptp4l pulls the clock in. | The 1 ms pull limit is the simple safe rule. |
| No IPMX sender: RTCP Sender Reports with the Info Block, the `IPMX` token, `measuredsamplerate` and even destination ports. | Worth building only together with IS-11. |
| A clock change in the 2 s while a sender starts starts it with the older UTC offset and generation. The clock worker corrects it right after. | `/status` shows the sender's own values next to the clock's. |
| The settle limit of 150 µs is set in two places, the adapter and the runner. | Both are 150 µs. |

### Control

| Gap | Why it waits |
| --- | --- |
| A failed receiver change can take longer than 15 s when `pw-dump` hangs. | A normal failure answers in about 7 s. |
| A client of the adapter's HTTP server that sends one byte every few seconds keeps a handler thread, and the handlers have no limit. | The adapter listens only on the loopback address, so only the node and local tools reach it. Each read times out after 5 s of silence. |
| A route script that runs past its 30 s timeout leaves the node without an answer. | Each PipeWire call in the script has its own 10 s timeout. |
| An AirPlay session that starts during a route change's read-back fails the change, and the previous route comes back. | The window is well under a second, and the session hook links the new stream right after. |
| The saved-state replay can, in two short windows after a start, apply a saved value after an operator's activation. | Each needs an operator's change in that moment. |
| A saved item that is refused for good is tried again every 5 s until an operator changes it. | The log says why each try fails. |
| A saved receiver or sender brings back an old multicast group after the gateway's address changes. | The node can't tell an old default group from one an operator chose. |
| A sender that doesn't answer when the node starts shows source port 5004 until it reports its bound port. | The sender counts as inactive then, so no stream carries the wrong port. |
| Any error at the node's start, not only a refused setting, stops the gateway until a manual restart. | A gateway that stays down with a clear journal line is the safer failure. |

### Install and release

| Gap | Why it waits |
| --- | --- |
| With the Ansible install, the account that runs the playbook keeps `sudo`. | The playbook needs it to become root. The appliance image has no `sudo`. |
| With the Ansible install, the analog driver is chosen when the playbook runs, not at boot. | The appliance image chooses it by model each time the kernel loads it. |
| A kernel update leaves the patched driver behind until a release has a build for the new kernel. | A DKMS package would rebuild it on the board. |
| The firewall unit of the access point runs as a root one-shot at boot. | It runs once, before NetworkManager starts, and ends. A unit with only the network capability would do. |
| A dry run (`--check`) can't get past the steps that read an unpacked release on a board without one. | A dry run on an installed board works and is tested. |
| The settings helper reads `identity.env` strictly and doesn't refuse a misspelled `aes67_` key. | The playbook writes the file. A misspelled key leaves the default. |
| Nothing prunes the snapshots of xrun storms (an xrun is an audio buffer that ran empty or full) in `/var/log/aes67-gateway/diag`. | They are rare. On the appliance image they live in RAM, within the root's 64 MiB, and a reboot clears them. |
| The release ships the documentation and manual pages of its staged packages. | They are root-owned files that nothing runs. |
| The bundled libraries of the node get security updates only through a new release. | A library check on the board would show a missing one. |
| `release/verify.py` checks the provenance attestation of each file, not the SBOM attestation. The SBOM comes from the manifest, not from a scan. | The manifest is the one record of the inputs. |
| The image workflow doesn't attest the build images it publishes, and the image itself isn't reproducible bit for bit. | The release names its build image by digest, and the provenance shows which source built the image. |
| The image build installs its packages from the live Raspberry Pi OS archive, at whatever version it serves that day. | Raspberry Pi has no dated snapshot archive to pin to. The release tarball, with the gateway's own code, stays pinned and checksummed. |
| An old tag can't be built again once `archive.raspberrypi.com` drops its packages. | Raspberry Pi has no snapshot archive. The build stops with a clear message. |

### Appliance

| Gap | Why it waits |
| --- | --- |
| No HTTPS on the settings page. | A self-signed certificate shows a warning on every phone, the captive portal sheet refuses it, and it proves nothing about which device answered. A Wi-Fi password encrypts the link with WPA2. |
| The band and channel are fixed at 2.4 GHz channel 6, also on the Pi 4. | Both boards work on it before a country is set. |
| No AirPlay password, and no Wi-Fi Enhanced Open (OWE). | OWE depends on the boards' radio firmware as an access point. |
| The page isn't served on Ethernet. | It keeps the page off the media network. |
| The maintenance user can't restart services, so the restart test can't run on the image. | No root rights on the appliance. |

### Tests

| Gap | Why it waits |
| --- | --- |
| Multicast tests use only loopback sources. | Loopback accepts any `127.0.0.0/8` source, which is enough for the two-source tests. |
| `free_port()` in `tests/helpers.py` closes its socket before the test binds the port. | It hasn't caused a failure. |
| The receiver and the sender don't run under ThreadSanitizer. | Their shared state was reviewed by hand. |
| The test image doesn't pin its Debian package versions. | The base image is pinned by digest, and the format check pins the formatters. |
