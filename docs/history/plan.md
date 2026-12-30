# AirPlay to AES67 gateway: specification and implementation plan

Status: investigation and implementation plan, not an implemented feature. No
changes to either host are authorized by this document alone. Values marked
**provisional** are test targets, not measured capabilities or promises of
standards compliance.

## 1. Objective

Extend the existing Raspberry Pi AirPlay receiver into a stereo network-audio
gateway while preserving AirPlay 2 reception. The intended functions are:

1. Publish AirPlay audio as a stereo AES67-compatible network sender.
2. Offer the Pi's stereo analog output as a network-audio receiver.
3. Optionally connect AirPlay audio directly to the analog output on demand,
   without requiring an external network loop.
4. Advertise the sender and receiver through NMOS IS-04, and support IS-05
   connection control where feasible. Provide enough status and control to
   operate and diagnose the device unattended.

AES67 and NMOS are different concerns: audio, clocking and transport must work
before the node advertises them. A device visible in NMOS is not proof of a
working AES67 stream. The local monitoring switch is a local audio route; do not
claim that NMOS itself controls internal mixer links unless a documented
extension actually implements that behavior.

## 2. Current evidence and constraints

These observations were made on 2026-12-03 and must be rechecked before work:

* `rpi-airplay` is a Raspberry Pi 3 Model B with Raspberry Pi OS Lite 64-bit,
  Debian 13, kernel `6.18.60+rpt-rpi-v8`, approximately 904 MiB RAM and no swap.
  The root filesystem is a RAM-backed overlay. The machine was connected by
  Wi-Fi; onboard `eth0` had no carrier. USB `eth1` was
  disconnected. Do not rely on interface names staying fixed after changes.
* Shairport Sync 5.6.3 AirPlay 2 is built with ALSA and soxr. It and `nqptp`
  run as services; Shairport currently sends directly to `hw:0`, the onboard
  bcm2835 headphone output. Preserve its name, AirPlay 2 support, discovery,
  control and working analog playback through the transition.
* `nqptp` binds UDP 319 and 320 on the host. A conventional PTP follower needs
  those ports too. Running two such services in one network namespace conflicts;
  simply choosing another PTP domain does not create separate socket spaces.
* `eth0` reports software transmit/receive timestamping, with no PHC. Wi-Fi
  reports receive software timestamps but no transmit timestamps or PHC. A
  passive Wi-Fi capture saw no PTP packets even after joining the multicast
  group. This is not a diagnosis of the exact multicast failure.
* The gateway needs a PTP grandmaster on its wired network: ideally a dedicated
  clock with hardware timestamps, locked to a stable time source, in a fixed
  domain (the lab uses 127) and with a fixed clock identity. The lab grandmaster
  also serves other work. Do not change, restart or reconfigure it, its network
  port or its clock as part of this project. The explicit constraint is to
  preserve the lab clock.
* That clock has ST 2059-2-style settings, not a proven AES67 media profile.
  Domain 127 is the existing lab choice; do not silently relabel it as default
  AES67 or change it to domain 0. Check each target's actual profile, intervals,
  delay mechanism, transport and domain interoperability.
* Another of the owner's repositories documents a separate Pi 4
  following this grandmaster over wired Ethernet using software timestamps.
  Two 30-minute trials reported approximately 18 microseconds p95 absolute
  offset, 100% follower state. This is evidence for a candidate, not an expected
  Pi 3 result or a Wi-Fi result. Its multicast troubleshooting found IGMP
  snooping could break PTP. That repository is private.
* That project includes an RTP audio **sender**, PTP supervision and an NMOS
  sender integration; it is not already this project's complete AirPlay audio
  input and NMOS-controlled audio receiver. Its existing sender does not perform
  adaptive resampling. Its validation report contains both passes and unresolved
  NMOS/TP-1 findings; reuse code and evidence honestly.
* The USB ASIX AX88179A was observed with hardware revision register 1, no PHC
  or hardware timestamps; its configuration and driver changed during earlier
  inspection. It is not assumed to be a hardware PTP solution. The onboard NIC
  is the preferred initial wired test device.

Record actual versions, addresses, link topology, loaded drivers, services and
configuration in the implementation report. Never commit passwords, tokens,
private keys, or network credentials. Do not assume the observed IP addresses
or `/dev/ptpN` numbering are permanent.

## 3. Functional contract

### Audio endpoints

* **AirPlay source:** stereo PCM captured from the existing Shairport receiver
  and offered as an AES67 sender. While no AirPlay session is active, specify
  whether the endpoint sends silence or stops and ensure advertised status is
  honest. A controlled silent sender is preferable to a stale audio buffer.
* **Analog receiver:** an AES67 network receiver accepts a compatible incoming
  stereo audio stream and plays it on the Pi's analog output. This is an NMOS
  Receiver/destination, not an NMOS Sender: the Pi has no analog input based on
  the observed hardware. Define behavior for missing input, packet loss,
  disconnected senders and format changes: no stale repeated audio, no crash,
  clear status, and bounded recovery.
* **Local monitor:** independently enable or disable AirPlay-to-analog routing.
  Define how local AirPlay monitoring interacts with an active network receiver:
  exclusive selection with an explicit priority is the safe initial design;
  mixing is an optional later feature. The operator selected exclusive analog
  output: when AirPlay monitoring is selected, AES67 receiver audio does not
  play on the analog outputs. Preserve AirPlay-to-analog as the initial default.
  Do not create a feedback loop or surprise summed output. Route changes must
  not interrupt the network sender.
* An accessible local control mechanism must display endpoint/route state and
  permit the monitor route to be toggled. A CLI and status endpoint suffice for
  an initial version; persistent control state and access protection must be
  specified and tested. An NMOS controller alone is not assumed to manage the
  internal monitor route.

### Media and clock behavior

* AES67 media and timing use wired Ethernet with software timestamping. Wi-Fi
  is not an AES67 transport path. This is a deployment constraint, not proof
  that the wired path, timing performance or any peer is compatible.
* Baseline target: stereo 48 kHz linear PCM, L24 where both ends support it,
  1 ms packets; assess L16 and 44.1 kHz input conversion as needed. Match RTP,
  SDP, channel mapping, multicast/unicast, discovery, destination and receiver
  behavior to the actual peer. Do not hard-code its address or claim that all
  Dante devices accept a given combination.
* AirPlay, the network master and the analog DAC are independent clock domains.
  Implement and verify adaptive rate matching, buffering and appropriate
  resampling at clock boundaries, not only a fixed 44.1-to-48 kHz conversion.
  Monitor xruns, buffer fill and drift over long runs. Avoid making `mediaclk`
  or `ts-refclk` claims that the generated RTP timestamps do not satisfy.
* Start with domain 127 and the existing clock only if the peer accepts that
  profile. Otherwise document the mismatch and offer a separate design. PTP
  multicast must traverse the actual wired path. Follow the master; never let
  the Pi unexpectedly become grandmaster.
* Explicitly define behavior during clock loss, startup and return: lock state,
  reference identity, UTC/TAI and leap handling, stream behavior and safe
  transition. Do not advertise a PTP reference as locked when it is not. Any
  fall back to NTP must have one writer to the shared system clock at a time.
* AirPlay synchronization and the PTP servo can react differently to system
  clock steps. Prefer bounded slewing where possible, document startup steps,
  and test active AirPlay playback through clock acquisition/loss/recovery.
  Measure latency; do not promise transparent multi-room synchronization or
  broadcast-grade timing without an end-to-end measurement.

### Discovery and lifecycle

* Expose stable, persistent NMOS IS-04 Node/Device/Source/Flow/Sender and
  Receiver IDs; publish accurate interfaces, capabilities, formats and clock
  status. IS-05 staged/active transport parameters and activation must control
  the actual sender or receiver, with failure returned if activation fails.
  Include sender SDP and incoming SDP/transport-file handling.
* Support the controller/registry deployment actually available in the lab;
  determine registry versus peer-to-peer discovery and network access. SAP or
  manual SDP may be a separate fallback. Clearly mark features unimplemented
  or partially tested; use existing `nmos-testing` evidence only for the code
  and cases actually tested.
* The Pi must boot without a logged-in user, expose useful diagnostics and
  recover cleanly from an absent cable, absent clock, disconnected streams and
  service restarts. On failures preserve or restore the existing AirPlay path.

## 4. Candidate architecture

The recommended first prototype is a dedicated **network namespace for wired
media**, with Wi-Fi and the existing AirPlay services in the initial namespace:

```text
Initial network namespace                  AES67 network namespace
  wlan0: AirPlay control/media              eth0: wired IP + multicast
  Avahi, Shairport Sync, nqptp              PTP follower OR integrated AES67 PTP
  UDP 319/320 for nqptp                     UDP 319/320 for AES67 timing
           |                                AES67 RTP sender and receiver
           | IPC/audio graph                NMOS node and discovery
           +-------------- audio router ---------------+
                                  |                     |
                          local monitor switch      analog ALSA output
```

This is a candidate, not a requirement to use any specific implementation.
Network namespaces isolate sockets, routes, multicast membership and network
devices, but not the system wall clock or automatically isolate audio. `eth0`
can be in only one network namespace. The exact namespace that owns PipeWire,
its ALSA clients and the RTP sockets must be designed, not assumed: a PipeWire
daemon loads network modules in **its own** network namespace, regardless of
which namespace its clients use. Use path-based Unix sockets and appropriate
permissions for cross-namespace audio/control if sharing a daemon; abstract
Unix sockets are network-namespace scoped. Alternatively run a separate media
daemon in the AES67 namespace and connect audio with a tested IPC bridge.

Place NMOS APIs and discovery on the wired network with reachable addresses;
an optional veth link can carry local control. Avoid NAT or multicast relays by
default. Specify how DNS, mDNS/Avahi, NMOS registry reachability, DHCP or static
addressing, service ordering and reconnects work within each namespace. Moving
`eth0` means existing host network managers must not concurrently manage it.
Ensure AirPlay discovery still works from the intended client networks. If
AirPlay must also be advertised through wired `eth0`, design and test a separate
path for it rather than assuming namespace isolation provides that for free.

### Candidate implementations to evaluate

New AES67 and NMOS projects must be open source under permissive licenses;
review their dependencies and build artifacts as well. Existing AirPlay
components are retained. The GPL-licensed AES67 Linux Daemon below is
historical context and is excluded from selection by this requirement.

1. **PipeWire + linuxptp + NMOS adapter.** PipeWire can route the local audio
   graph and has RTP sender/receiver modules; `ptp4l` software timestamps can
   discipline the shared system clock. NMOS control requires a real adapter
   from IS-04/05 to the actual PipeWire stream lifecycle; existing U-TAP NMOS
   code may be reusable, but it does not already provide this receiver. The
   package candidate observed on the Pi was PipeWire 1.4.2; current online
   development documentation can describe newer features. Inspect installed
   package modules and version-specific docs before committing to a design.
2. **AES67 Linux Daemon / RAVENNA ALSA + audio router.** Upstream describes
   sender and receiver support with optional IS-04/05 and its own kernel PTP
   implementation. Establish support for the exact kernel, architecture and
   namespace topology, memory footprint, routing/clock ownership, and whether
   its kernel processing can coexist with nqptp before selecting it. Do not run
   a second independent PTP servo by default. Kernel modules may require
   matching headers and rebuilding after kernel updates.
3. **Adapt the U-TAP gateway.** Reuse its tested PTP supervision, RTP sender and
   NMOS integration, but add an AirPlay audio source, clock-domain adaptation,
   receiver, playout and IS-05 receiver control. Estimate and document the
   missing work. The existing sender, alone, is not a bidirectional gateway.

Pick based on a small proof of concept and real peer interoperability; do not
combine components that each expect to own PTP, the sound device or the system
clock. Candidate descriptions do not assert standard conformance.

## 5. Operational safety and persistence

* Do not change the grandmaster, its domain, the physical switch, Wi-Fi
  infrastructure or existing production clients without separate explicit
  authorization. Passive observation is appropriate. Record existing PTP
  masters and network topology; domain boundaries do not prevent an incorrectly
  configured process affecting a shared clock.
* Back up and document the Pi's original config, service units, network settings
  and overlay state before modification. Work first with reversible changes,
  an accessible Wi-Fi SSH session and a clear rollback path. A separate boot
  medium or verified recovery access is preferred before changing boot/network
  configuration. Do not risk losing the only remote route.
* Root is an overlay: installing packages or unit files in its upper layer is
  temporary. For a permanent deployment, explicitly plan backing up, disabling
  the overlay and boot protection, rebooting, applying and validating changes,
  then restoring protections and checking persistence after reboot. These
  reboots are implementation actions; this document does not perform them.
  Keep logs, buffers, PipeWire runtime sockets and transient media in RAM, with
  bounded use. Preserve existing disk-write-minimization behavior.
* Services need explicit identities, permissions and minimal capabilities for
  socket binding, namespace access, real-time scheduling and clock adjustment.
  Monitor memory pressure, underruns, CPU and throttling. Document all runtime
  directories and network/socket lifecycle cleanup. Do not put credentials in
  the repository or service arguments.

## 6. Implementation phases and gates

Work in order. Each phase should leave a reproducible record, exact versions,
test results, failures, cleanup and current state. Stop at a failed gate and
report it; do not present partial work as a functional AES67/NMOS gateway.

### Phase 0 — establish requirements and baseline

1. Identify the actual AES67/Dante sender and receiver, supported PTP domains,
   clock profile and packet formats, NMOS controller/registry, switch path,
   VLAN/multicast policy and expected AirPlay client connectivity.
2. Record current services, network routes, Shairport build/options, output,
   overlay state, audio playback behavior and time synchronization. Verify
   analog playback and AirPlay discovery before changing anything.
3. Determine whether Wi-Fi should remain the permanent AirPlay path. Confirm
   availability of wired Ethernet and recovery access. Agree how analog output
   behaves when local monitor and a network receiver are both requested.

Gate: reproducible baseline and known peer test plan, plus a verified rollback
procedure. It is acceptable to prototype without a peer, but interoperability
cannot then be declared complete.

### Phase 1 — wired PTP feasibility

1. Connect onboard Ethernet to the intended switch. Observe multicast on the
   intended wired interface and confirm the grandmaster identity, domain 127,
   sync/announce intervals and Delay_Req/Delay_Resp in both directions. Check
   switch snooping/querier behavior without changing switch configuration.
2. In a reversible namespace test, run a **client-only** software PTP follower
   on the wired interface while preserving Wi-Fi SSH and the running nqptp.
   Isolate UDP sockets and use unique management sockets. Plan explicitly for
   global `CLOCK_REALTIME`: `ptp4l` software follower normally adjusts it.
   First consider a `free_running` observation test that does not adjust the
   shared clock; it can test packet exchange/offset, but cannot demonstrate
   closed-loop clock lock. For a steering test, stop competing system clock
   writers under a supervised rollback and verify exactly one remains active.
3. Measure lock, offsets, path delay, sync gaps and behavior under representative
   CPU/network load and during cable/master loss and recovery. Confirm AirPlay
   remains discoverable and audible before/during/after. Validate TAI offset
   and status rather than assuming 37 seconds will never change.

Gate: stable wired PTP for a 30-minute baseline with recorded p50/p95/p99/max
offset, loss and recovery, no competing clock servos and preserved AirPlay.
Use the other Pi's ~18 µs p95 as context only, not as this Pi's acceptance
threshold. Set the target against peer requirements and actual measurements.

Status (2026-12-04): passed under operator waiver; see
`docs/AES67_PHASE1.md` (kept in the lab archive) for results, waived items and
carried-forward risks.

### Phase 2 — standalone network audio

1. Evaluate the candidate audio engines and select one after checking Pi 3
   package versions, kernel compatibility, namespace behavior and resource use.
2. Send a known stereo tone over wired RTP and receive a known peer stream;
   verify RTP timing, SDP, sample format, PTP reference, multichannel ordering,
   packet loss and actual audible output. Exercise absence/reappearance of the
   clock, packet loss, malformed SDP and a stopped sender.
3. Establish an audio graph that can deliver network receive to analog and
   route an internal source to the network. Test service startup without login.

Status (2026-12-04): run; gate partly met. See `docs/AES67_PHASE2.md` (kept in the lab archive).

Gate: real bidirectional audio with a PTP-synchronized peer; software-generated
tone or local WAV alone does not demonstrate AirPlay routing or NMOS control.

### Phase 3 — AirPlay and routing

1. Replace direct exclusive `hw:0` use with the selected audio graph while
   retaining AirPlay 2 behavior and a clear rollback to the original config.
2. Implement AirPlay-to-network, receiver-to-analog and opt-in local monitor.
   Specify and enforce exclusivity/mixing policy, mute/silence behavior and
   route persistence. Provide controllable local status and route selection.
3. Verify sample-rate conversion and adaptive drift management for independent
   clocks with a long-running stream; record buffers, drops, underruns and
   discontinuities. Test stream start/stop, peer restart and service restart.

Gate: all three paths verified by listening and recording, isolated left/right
channel tests, no feedback, no unexpected local playback, and no cumulative
drift during a provisional one-hour test. Record measured end-to-end latency.

### Phase 4 — NMOS integration

1. Expose one stereo Sender and one stereo Receiver with correct capabilities,
   clock identities, stable IDs and reachable APIs. Implement actual IS-05
   activation/deactivation and transport-file behavior; report failed requests
   instead of advertising a connection that did not take effect.
2. Test registration/discovery with the actual controller, sender and receiver.
   Verify routes and audio in both directions, controller disconnect/reconnect,
   inactive source, reboot identity and service restart. Exercise the local
   monitor separately from NMOS network connections.
3. Run applicable NMOS tests and document pass/fail/skipped; include real
   device tests, SDP and RTP packet evidence. Carry forward known upstream or
   reused-code limitations and do not claim certification without testing.

Gate: controller can discover both endpoints and make and break real audio
connections, and observed clock status agrees with the published metadata.

### Phase 5 — resilience, persistence and handoff

1. Soak under real audio and representative system/network load; capture CPU,
   memory, thermal throttling, latency, PTP stats, packet drops, audio xruns and
   clock drift. The provisional initial target is one hour; a longer unattended
   soak is required before calling the design reliable.
2. Test cold boot, unplug/replug, grandmaster loss/return, no registry, no
   AirPlay source, full or pressured RAM overlay, service failures and rollback.
   Ensure persistent settings and stable IDs survive a reboot with overlay on.
3. Write an operator guide: topology, dependencies, install/build versions,
   configuration, PTP domains, services, control commands, status, failure
   modes, security boundaries, measured performance and full rollback.

Final acceptance requires all prior gates, user-visible audio behavior, measured
results, known limitations and restored/persistent system state. If peer
hardware is unavailable, state exactly which acceptance tests remain open.

## 7. Open decisions and risks

* Which exact AES67/Dante devices, NMOS controller and PTP profile/domain must
  interoperate? Can the devices use domain 127 with the current grandmaster?
* Which network carries AirPlay clients, media and NMOS discovery? Does the
  wired path have working multicast/IGMP across the real switch topology?
* What is the desired default for local monitoring, and should selecting a
  network receiver override, replace, or mix with it?
* How much latency and interruption on clock loss are acceptable? What actual
  interoperability and timing thresholds are required?
* Does the selected audio engine handle independent input and output clock
  domains and maintain honest RTP/SDP clock semantics on the installed version?
* Can the selected receiver, NMOS integration and software PTP run reliably on
  a Pi 3 with this kernel and RAM-backed overlay? No such end-to-end test has
  been performed. An external DAC or newer Pi remains an option if performance
  or analog output quality is inadequate.

## 8. Source references

* [Network namespaces](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)
  and [time namespaces](https://man7.org/linux/man-pages/man7/time_namespaces.7.html).
* [Shairport Sync with PipeWire/PulseAudio](https://github.com/mikebrady/shairport-sync/blob/master/ADVANCED%20TOPICS/PulseAudioAndPipeWire.md).
* [PipeWire RTP sink](https://docs.pipewire.org/devel/page_module_rtp_sink.html)
  (development documentation; verify against the deployed version).
* [AES67 Linux Daemon and NMOS](https://github.com/bondagit/aes67-linux-daemon).
* [nqptp](https://github.com/mikebrady/nqptp) and
  [linuxptp phc2sys documentation](https://www.linuxptp.org/documentation/phc2sys/).
* The PTP, audio and NMOS notes of the owner's other
  repository, which is private.
