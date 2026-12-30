# Findings

[Review summary](review-summary.md) · [Roadmap](review-roadmap.md) · [Requirements matrix](requirements-matrix.md)

Line links point to the code as it was imported in the first commit, "Import the gateway at the start of the engineering review", so they land on the lines the review cites. Later commits rewrote the comments and reformatted the code.

Major findings can block shared installation through loss of audio, misleading acceptance, unreliable recovery, or a service trust boundary. Minor findings affect a narrower configuration or investigation. Editorial findings concern reviewability. No critical finding met the combination of broad impact and demonstrated likelihood. Confidence reflects the evidence for the stated scope. Small effort is a focused change, medium spans a component or interface, and large requires coordinated changes or a board and firmware matrix.

## Confirmed major findings

### ER-01

**Protect privileged gateway files**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Deployment safety.** Gateway and PTP services. HEAD, both deployment layouts.

The installer consumes a stage prepared without root, boot merges it using an attribute-preserving copy, and root executes the runner, helper files and cleanup from that stage. A writable file or ancestor in this chain crosses the privilege boundary on a service start. Root also writes into some user-owned runtime directories. scripts/phase2-pw-stage.sh:2, 11 (kept in the lab archive) · scripts/phase5-install.sh:9 (`scripts/phase5-install.sh` (kept in the lab archive)), 15 (`scripts/phase5-install.sh` (kept in the lab archive)) · scripts/aes67-boot-stage.sh:4 (`scripts/aes67-boot-stage.sh` (kept in the lab archive)), 10 (`scripts/aes67-boot-stage.sh` (kept in the lab archive)) · scripts/aes67-gateway.service:13 (`scripts/aes67-gateway.service`), 17 (`scripts/aes67-gateway.service`) · scripts/aes67-ptp.service:6 (`scripts/aes67-ptp.service`), 9 (`scripts/aes67-ptp.service`) · scripts/phase5-gateway-run.sh:12 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 72 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 154 (`scripts/phase5-gateway-run.sh` (kept in the lab archive))

**Trigger.** An installation uses the unprivileged staging workflow or retains a writable or stale executable path.

**Consequence.** An untrusted local change can affect root service operations. The supported staging procedure makes the trust gap relevant on each upgrade.

**Recommendation.** Install a validated, root-owned release outside the shared temporary tree. Give each service a separate runtime directory and keep writable configuration and state out of the executable chain.

**Verification.** Inspect ownership, modes, symlinks, digests and ancestors across fresh and upgraded releases. Confirm that a failed stage validation prevents root execution.

**Counterevidence and limits.** The Pi workers drop privileges and a reboot may clear the temporary tree. Those controls cover workers and old runtime state. Boot recreates the executable stage and preserves ownership. Live permissions were unverified.

### ER-02

**Make installation and readiness transactional**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | large | confirmed |

**Deployment reliability.** Gateway installer and supervisor. HEAD, Pi 3 helper and manual Pi 4 path.

The installer updates a populated overlay lower tree in place, enables the gateway and omits the required PTP unit and identity inputs. Boot merges copies and exits zero even after copy errors. The runner checks the graph socket and clock, then declares the adapter up after any number of failed probes and declares the gateway up before proving capture, NMOS or route function. Phase 8 recorded silent output after a missing libsndfile1 prevented the capture process from starting. scripts/phase5-install.sh:2 (`scripts/phase5-install.sh` (kept in the lab archive)), 19 (`scripts/phase5-install.sh` (kept in the lab archive)) · scripts/aes67-boot-stage.sh:4 (`scripts/aes67-boot-stage.sh` (kept in the lab archive)), 11 (`scripts/aes67-boot-stage.sh` (kept in the lab archive)) · scripts/aes67-gateway.service:3 (`scripts/aes67-gateway.service`), 16 (`scripts/aes67-gateway.service`) · scripts/phase5-gateway-run.sh:57 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 102 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 142 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 155 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 188 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 220 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:32, 43, 133, 521 (kept in the lab archive)

**Trigger.** Use a fresh image, interrupt a copy, remove a prior override, or start with an unavailable active dependency.

**Consequence.** A mixed or incomplete release can activate, sound can be absent while the gateway appears healthy, and rollback depends on operator backups.

**Recommendation.** Validate a complete release before switching it into service. Make functional readiness bounded and explicit. Check active dependency closure, the capture process, adapter and Node API, and graph links when their source exists.

**Verification.** Exercise clean installation, a no-change repeat, stale-file removal and rollback on each board. Inject copy, capture, adapter, node and link failures with fixtures first.

**Counterevidence and limits.** Recent code waits up to 60 seconds for the PTP namespace and process and obtains ten offset samples before launch. The documented Pi 4 restart passed with this change. A prepared appliance can satisfy dependencies already.

### ER-06

**Require fresh, complete evidence for a pass**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Test reliability.** Phase 6–8 test harnesses. HEAD harnesses and recorded results, plus working-tree floor rows.

S1 ignores restart exit status, can select an existing locked log, accepts a short offset window and prints failure with zero exit status. Floor accepts any nonempty counter window and cannot tie it to the new process or confirm the effective override. It splits underflow, loss and lateness at 15 seconds, but omits steady-state splits for slips and resync and omits sink xruns. S5 and S6 can record clean-looking counters from unchecked AirPlay or load operations. Some Phase 8 S2 tables claimed a pass while explicitly leaving sink xruns unread. scripts/phase8/s1.py:17 (`scripts/phase8/s1.py` (kept in the lab archive)), 38 (`scripts/phase8/s1.py` (kept in the lab archive)), 50 (`scripts/phase8/s1.py` (kept in the lab archive)), 73 (`scripts/phase8/s1.py` (kept in the lab archive)) · scripts/phase7/floor.py:19 (`scripts/phase7/floor.py` (kept in the lab archive)), 39 (`scripts/phase7/floor.py` (kept in the lab archive)), 48 (`scripts/phase7/floor.py` (kept in the lab archive)), 53 (`scripts/phase7/floor.py` (kept in the lab archive)), 60 (`scripts/phase7/floor.py` (kept in the lab archive)) · scripts/phase8/cycles.py:11 (`scripts/phase8/cycles.py` (kept in the lab archive)), 23 (`scripts/phase8/cycles.py` (kept in the lab archive)), 37 (`scripts/phase8/cycles.py` (kept in the lab archive)) · scripts/phase7/stress.py:44 (`scripts/phase7/stress.py` (kept in the lab archive)), 78 (`scripts/phase7/stress.py` (kept in the lab archive)) · scripts/phase8/s6conn.py:16 (`scripts/phase8/s6conn.py` (kept in the lab archive)), 37 (`scripts/phase8/s6conn.py` (kept in the lab archive)) · scripts/phase6-sdp-check.py:77 (`scripts/phase6-sdp-check.py` (kept in the lab archive)), 90 (`scripts/phase6-sdp-check.py` (kept in the lab archive)) · scripts/phase7/floor-results.jsonl:61 (kept in the lab archive), and rows 237 and 245 of the lab's uncommitted copy of that file, which isn't in this repository · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:122, 506, 654, 724, 754, 831 (kept in the lab archive)

**Trigger.** A restart, connection, load generator or sample collection fails, a log resets, or no traffic or session reaches the receiver.

**Consequence.** The shared installer can be accepted with a missing stimulus or required observation. Existing results remain useful within the measurements they recorded.

**Recommendation.** Require successful commands, positive duration and sample count, matching artifact and process generation, verified RTP and AirPlay stimulus, effective scheduling and measured graph and sink gates. Retain raw timestamps and return an invalid or failed verdict with a nonzero exit status.

**Verification.** Use fixtures for failed SSH or sudo, stale lock, partial and rotated logs, empty samples, zero RTP, missing sessions and missing sink counters. Verify genuine clean and failing cases and retain the evidence end to end.

**Counterevidence and limits.** Floor rejects an empty parsed log and applies one restart-output guard. The plan's pre-buffer threshold can detect a never-primed receiver if the reviewer applies it. Recorded S1 data varied and lists 1,440 samples per run. Later S2 tables separately report observed sink xruns. S6 had no formal pass criterion and the report disclosed missing sessions.

### ER-04

**Tie receiver input to the negotiated RTP stream**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Interoperability and reliability.** NMOS receiver, adapter and C receiver. HEAD, C path at 125 µs and 1 ms, adapter source handoff applies to both engines.

The node passes source_ip and the adapter echoes it. Neither engine invocation applies it. The C path joins by group and port, assumes a 12-byte RTP header, and treats a new synchronization source (SSRC) as ordinary sequence traffic. A forward jump of at least 256 can reset reorder state. A restart behind the expected sequence can instead be counted late until catch-up. nmos/src/node_implementation.cpp:586 (`nmos/src/node_implementation.cpp`), 628 (`nmos/src/node_implementation.cpp`) · nmos/adapter.py:319 (`nmos/adapter.py`), 334 (`nmos/adapter.py`), 380 (`nmos/adapter.py`), 407 (`nmos/adapter.py`) · nmos/rtp_rx.c:251 (`nmos/rtp_rx.c` (kept in the lab archive)), 283 (`nmos/rtp_rx.c` (kept in the lab archive)), 331 (`nmos/rtp_rx.c` (kept in the lab archive)) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:265 (kept in the lab archive)

**Trigger.** Select a concrete multicast source on a group shared by senders, receive a valid RTP extension, or restart a peer with a new SSRC and a negative sequence delta.

**Consequence.** The selected group can carry the wrong source or mix sequences. Ordinary extended packets fail the fixed-length check. Depending on the old sequence, restarted audio can be discarded for up to about 4.1 s at 125 µs or 32.8 s at 1 ms.

**Recommendation.** Carry the negotiated source, payload type and expected format into the selected engine. Track SSRC transitions and validate RTP offsets before checking PCM size. Keep the existing batch and reorder bounds.

**Verification.** Use two sources and the same group, then check explicit and null source semantics. Use stream fixtures with valid extension, padding, reordering, wrap and restarts on both sides of the signed sequence boundary.

**Counterevidence and limits.** A null source means any-source multicast. Distinct derived groups mitigate collisions in the two-board setup. The current receive code already handles some forward jumps and fixes the earlier high-water sequence drift.

### ER-05

**Keep the old stream and graph route on failed changes**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**State transitions.** NMOS node, adapter and PipeWire route. HEAD, both gateways.

The adapter validates the request, stops the old receiver, then checks the C executable or launches the stock client. A failed replacement leaves no receiver. Activation readiness proves that a node named rtp-rx is visible, without checking its process identity or delivery. The route script writes the requested route after unchecked link operations, so its successful exit and marker can make the adapter and IS-08 report an unapplied route. nmos/adapter.py:247 (`nmos/adapter.py`), 364 (`nmos/adapter.py`), 383 (`nmos/adapter.py`), 397 (`nmos/adapter.py`), 412 (`nmos/adapter.py`), 453 (`nmos/adapter.py`) · scripts/phase3-route-fan.sh:21 (`scripts/phase3-route-fan.sh` (kept in the lab archive)), 28 (`scripts/phase3-route-fan.sh` (kept in the lab archive)), 37 (`scripts/phase3-route-fan.sh` (kept in the lab archive)) · nmos/src/node_implementation.cpp:502 (`nmos/src/node_implementation.cpp`), 531 (`nmos/src/node_implementation.cpp`), 943 (`nmos/src/node_implementation.cpp`)

**Trigger.** A retune has valid SDP but fails during startup, or the graph cannot apply a link while the route request is accepted.

**Consequence.** Audio can stop and the API can temporarily describe stale or desired state. The route can remain incorrect even after polling because status reads the same route marker.

**Recommendation.** Preflight the candidate and keep or restore the old active parameters on failure. Track desired routing separately from applied links. Read back the live links before reporting applied, and preserve the AirPlay-to-network link.

**Verification.** Force replacement startup and link failures with a known healthy stream and live ports. Check receiver process generation, graph, NMOS state and continuous audio. Test a valid idle AirPlay route with no session.

**Counterevidence and limits.** Validation rejects malformed inputs before stopping anything. The HTTP handler serializes mutations. C++ restores a map on adapter error and eventually mirrors a stopped receiver. Those paths cannot restore media the adapter already stopped or detect link errors the shell reports as success.

### ER-03

**Publish sender socket state and count accepted sends**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Control and media.** Gateway RTP sender and NMOS sender. HEAD, active Phase 4 sender at both packet times.

The IPv4 socket has no bind call. The option named --bind selects the multicast interface. The send loop increments packets_sent even when sendto fails, and the adapter uses that counter to confirm activation. It publishes the destination port as the source port. C++ copies that value into the active transport parameters. scripts/phase4-ptp-sender.c:85 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 181 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 209 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 285 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)) · scripts/phase6-ptime-sender.c:224, 305 (kept in the lab archive) · nmos/adapter.py:154 (`nmos/adapter.py`), 170 (`nmos/adapter.py`), 197 (`nmos/adapter.py`), 213 (`nmos/adapter.py`) · nmos/src/node_implementation.cpp:280 (`nmos/src/node_implementation.cpp`), 618 (`nmos/src/node_implementation.cpp`)

**Trigger.** Activate with a locally failing send path or retarget to a different destination port.

**Consequence.** IS-05 can report an active stream after failed sends and publish a source port that differs from the datagrams. A receiver or diagnostic relying on that value can select the wrong traffic.

**Recommendation.** Report the socket's actual local address and port and distinguish attempts, local acceptance and errors. Keep control updates and advertised state consistent across destination changes.

**Verification.** Inject a failed send and verify that the acceptance counter and activation result reflect it. Capture both packet times before and after a destination change and compare the source fields with NMOS.

**Counterevidence and limits.** A healthy socket can accept every datagram. Acceptance establishes local kernel handoff only. The earlier tone sender has a separate socket implementation.

The Linux UDP API documents implicit binding for unbound sockets. [Linux udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html)

### ER-08

**Keep sender timing and clock advertisement consistent**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Real-time behavior.** PTP follower, adapter and RTP sender. HEAD code behavior at both packet times. Live clock-step impact unverified.

The sender derives its RTP epoch once using CLOCK_REALTIME plus a fixed 37 seconds. The adapter gates activation on clock status and changes its SDP clock on unlock or relock, while an active sender continues on its original schedule. A forward clock step can release accumulated deadlines in a burst. A backward step can pause sends. A valid UTC offset of 38 seconds would leave the nominal direct mapping 48,000 ticks low. scripts/phase4-ptp-sender.c:156 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 181 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 227 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 238 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 249 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 281 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)) · scripts/phase5-gateway-run.sh:99 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 115 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)) · nmos/adapter.py:61 (`nmos/adapter.py`), 73 (`nmos/adapter.py`), 126 (`nmos/adapter.py`), 180 (`nmos/adapter.py`) · nmos/src/node_implementation.cpp:898 (`nmos/src/node_implementation.cpp`), 927 (`nmos/src/node_implementation.cpp`) · scripts/phase2-mv-ptp4l.conf:5 (`scripts/phase2-mv-ptp4l.conf` (kept in the lab archive)), 12 (`scripts/phase2-mv-ptp4l.conf` (kept in the lab archive)) · docs/AES67_PHASE2.md:837 (kept in the lab archive)

**Trigger.** A running sender encounters a discontinuity, a grandmaster with a different validated offset, or a stale poll near a clock transition.

**Consequence.** Incorrect timing or mismatched SDP can interrupt receivers. The likelihood of a live step is limited by the current startup and servo design and is unknown across intended profiles.

**Recommendation.** Define valid clock properties, freshness, holdover and discontinuity handling. Tie SDP and media state to the same clock snapshot. Preserve the 6- and 48-tick steps and bounded real-time behavior.

**Verification.** Use a mock clock for steps in both directions and live captures for same-grandmaster slew, loss and change. Compare TAI, sample markers, RTP spacing, packet acceptance and SDP versions for both packet times.

**Counterevidence and limits.** The current grandmaster was recorded at +37 seconds. Startup settling excludes the recorded first step, and normal slew preserves the nominal mapping. Local MAC signaling can be appropriate if the indicated reference is valid. No live step or permanent RTP offset was observed.

### ER-11

**Keep saved intent and clean up only owned resources**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Recovery.** Gateway state, PTP cleanup and disk overlay. HEAD, overlay and plain-root layouts.

The runner emits 'state saved to the SD card' after a failed copy or rename within the mounted branch. The C++ replay stops guarding saves after retries expire, so inactive current endpoints can overwrite a desired activation. The clock stamp writes to the overlay-visible path only. Legacy cleanup can explicitly start timesyncd when the persistent PTP unit is inactive. PTP teardown uses a host-wide process name match. scripts/phase5-gateway-run.sh:220 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 224 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)) · nmos/src/node_implementation.cpp:414 (`nmos/src/node_implementation.cpp`), 448 (`nmos/src/node_implementation.cpp`), 462 (`nmos/src/node_implementation.cpp`), 488 (`nmos/src/node_implementation.cpp`), 964 (`nmos/src/node_implementation.cpp`) · scripts/aes67-clock-stamp.sh:4 (`scripts/aes67-clock-stamp.sh`), 10 (`scripts/aes67-clock-stamp.sh`) · scripts/phase3-s3-cleanup.sh:12, 23 (kept in the lab archive) · scripts/aes67-ptp-run.sh:9 (`scripts/aes67-ptp-run.sh`), 13 (`scripts/aes67-ptp-run.sh`) · docs/AES67_PHASE5_PERSISTENCE.md:82, 92 (kept in the lab archive) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:718, 841, 863 (kept in the lab archive)

**Trigger.** A state write or replay fails, overlay state is lost on reboot, or the gateway is stopped while PTP is inactive.

**Consequence.** An intended connection or clock stamp can be lost. Troubleshooting can start from misleading success. An unrelated PTP process can be stopped, or an unwanted clock writer can be requested.

**Recommendation.** Keep requested state until replay succeeds or an operator changes it. Verify the durable rename and remount outcome. Separate persistent-appliance cleanup from lab cleanup and use service-owned process and namespace identities.

**Verification.** Inject save and replay failures with temporary fixtures. On each supported layout verify power cycle, recovery state, single clock writer, static AirPlay fallback and successful rollback.

**Counterevidence and limits.** Atomic rename and retry are useful. The runner normally retries when the persistent file still differs. Earlier overlay reboots restored state, and ordinary gateway-only cleanup keeps the live PTP unit. Current two-writer state was unverified.

### ER-10

**Reproduce the tested artifact set**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | medium | confirmed |

**Build provenance.** AirPlay, PipeWire, NMOS and kernel builders. HEAD build helpers and recorded cross-board install.

AirPlay moves to upstream branch tips and removes the packaged installation before the replacement is ready. The helper does not apply the volume patch used in the gateway deployment. PipeWire verifies source archives but trusts a reused tree and prints 'patch already applied' for other patch failures. Later PipeWire patches and the ALSA output build are described in comments. Reused NMOS clones bypass the pin. The kernel helper fetches a moving series branch and defaults to the earlier mask-and-clamp patch, while the v3 result used an explicit patch. scripts/build-airplay2.sh:15 (`scripts/build-airplay2.sh` (kept in the lab archive)), 38 (`scripts/build-airplay2.sh` (kept in the lab archive)), 50 (`scripts/build-airplay2.sh` (kept in the lab archive)) · scripts/phase2-pw-stage.sh:10 (kept in the lab archive) · scripts/patches/build-libpipewire-patched.sh:11 (`scripts/patches/build-libpipewire-patched.sh`), 18 (`scripts/patches/build-libpipewire-patched.sh`), 31 (`scripts/patches/build-libpipewire-patched.sh`) · nmos/build/build-nmoscpp-container.sh:4 (`nmos/build/build-nmoscpp-container.sh`), 8 (`nmos/build/build-nmoscpp-container.sh`) · nmos/build/Dockerfile:1 (`nmos/build/Dockerfile`), 3 (`nmos/build/Dockerfile`) · scripts/build-snd-bcm2835.sh:14 (`scripts/build-snd-bcm2835.sh`), 35 (`scripts/build-snd-bcm2835.sh`), 39 (`scripts/build-snd-bcm2835.sh`) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:32, 605, 624 (kept in the lab archive)

**Trigger.** Rebuild from a clean image or reused workspace after an upstream change or patch error.

**Consequence.** A build can succeed with different behavior from the tested payload. An AirPlay build failure can leave an existing installation down.

**Recommendation.** Manifest the exact source revisions, package checksums, patch order, ABI input, selected output binaries and libraries. Validate results before removing the old release. Preserve the package checksum checks.

**Verification.** Rebuild in clean and deliberately stale directories. Verify patch failures abort and digests, dependencies, scheduler support and the driver artifact match the intended release.

**Counterevidence and limits.** Some sources are pinned or hash-checked. The kernel override explicitly selected v3 in the record and files were backed up, so the default helper difference establishes a reproduction gap rather than a historical deployment error.

### ER-07

**Scope the ST 2110 receiver claim to stereo**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | high | small | confirmed |

**Standards and documentation.** Gateway receiver and NMOS labels. HEAD claims and implementation, Pi 3 and Pi 4.

ST 2110-30 Level A and B receiver requirements cover one through eight channels at 48 kHz. Level B also covers 125 µs. The adapter requires two-channel L24 and multicast, while labels and phase documents use Level A and B terminology. ST 2110-10:2022 also requires IPv4 unicast and tolerance of extended RTP headers. docs/AES67_PHASE6_LEVEL_B_IMPLEMENTATION.md:7 (kept in the lab archive) · docs/AES67_PHASE8_HANDOFF.md:9 (kept in the lab archive) · nmos/src/node_implementation.cpp:219 (`nmos/src/node_implementation.cpp`), 830 (`nmos/src/node_implementation.cpp`) · nmos/adapter.py:264 (`nmos/adapter.py`), 274 (`nmos/adapter.py`) · nmos/rtp_rx.c:251 (`nmos/rtp_rx.c` (kept in the lab archive))

**Trigger.** A maintainer reads the advertised level or handoff as a general interoperability promise.

**Consequence.** A conforming peer can offer ordinary audio formats the gateway will reject. The release claim affects endpoint selection and acceptance testing.

**Recommendation.** Label the tested profile as stereo L24 at 48 kHz and list 125 µs and 1 ms independently. Put any broader claim behind explicit role-, edition- and requirement-specific tests.

**Verification.** Compare the labels and capabilities with the actual receiver. For a full claim, exercise mono through eight channels at both rates, unicast and extensions with independent peer equipment.

**Counterevidence and limits.** The code already advertises the exact channel count. The original sender goal focused on stereo stream interoperability with Level B receivers. The recorded two-channel exchanges are valid observations.

## Unresolved major risk

### ER-09

**Keep BCM2835 v3 outside the shared release gate**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| major | medium | large | unresolved |

**Kernel and real-time.** Pi 4 analog sink and bcm2835 patch. HEAD patch and historical Pi 4 v3 deployment. Current driver and firmware unverified.

The patch reports max(rounded period boundary, completed bytes), with a lead of up to half a period relative to the completion total. It has no comparison with successfully queued data. At a hypothetical 20 ms period, 720 frames queued and an unflagged 480-frame normal completion, it reports 960 frames. That passes the queued boundary by 240 frames. The firmware's behavior with these parameters is unverified. scripts/patches/snd-bcm2835-close-short-periods.patch:23 (`scripts/patches/snd-bcm2835-close-short-periods.patch` (kept in the lab archive)), 37 (`scripts/patches/snd-bcm2835-close-short-periods.patch` (kept in the lab archive)), 46 (`scripts/patches/snd-bcm2835-close-short-periods.patch` (kept in the lab archive)), 58 (`scripts/patches/snd-bcm2835-close-short-periods.patch` (kept in the lab archive)), 67 (`scripts/patches/snd-bcm2835-close-short-periods.patch` (kept in the lab archive)) · scripts/build-snd-bcm2835.sh:14 (`scripts/build-snd-bcm2835.sh`), 39 (`scripts/build-snd-bcm2835.sh`) · docs/AES67_PHASE8_UPSTREAM_BCM2835_DRAFT.md:90, 104 (kept in the lab archive) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:478, 593, 605, 617, 626, 636, 654 (kept in the lab archive) · docs/phase8-results/p4-hunt3.info:1, 3 (kept in the lab archive)

**Trigger.** Partial start, drain or another non-steady configuration allows a completion for which half-period rounding reaches the queue or passes it.

**Consequence.** ALSA may see extra available space, an early XRUN or an early drain. This is a risk for default installation across boards or firmware, with no established regression on the measured small-buffer setup.

**Recommendation.** Keep the v3 experiment and stock deeper-buffer option explicit. Require a queue bound tied to successful submissions, wrap-safe accounting, explicit draining behavior and a reversible module choice before making v3 the default.

**Verification.** Test partial starts, ordinary and flagged completions, full and partial drains, failed writes, wrap and re-prepare. Verify pointers, delay, timestamps and analog tail. Compare stock and v3 at measured settings on both boards and a second firmware build, including soak and load.

**Counterevidence and limits.** In the measured 10 ms setup a 1908-byte completion with 3840 bytes queued rounds to 1920 and stays within the queue. The original flag stop branch remains. Phase 8 reports short improvements, including two clean S5 rounds by its stated counters, with a cycle maximum miss and residual slips or load sensitivity.

The Pi driver advances indirect PCM hardware accounting through its pointer callback. ALSA uses the pointer and application position to calculate availability. The patch also resets counters in prepare and preserves the earlier large or flagged completion path. An early pointer can affect availability and drain even when interpolation only changes delay. [Pi PCM driver](https://raw.githubusercontent.com/raspberrypi/linux/rpi-6.18.y/drivers/staging/vc04_services/bcm2835-audio/bcm2835-pcm.c) · [Linux 6.18 indirect PCM](https://raw.githubusercontent.com/torvalds/linux/v6.18/include/sound/pcm-indirect.h) · [ALSA PCM core](https://raw.githubusercontent.com/raspberrypi/linux/rpi-6.18.y/sound/core/pcm_lib.c)

## Other confirmed findings

### ER-12

**Use one validated packet-time and identity configuration**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| minor | high | medium | confirmed |

**Maintainability.** Runner, adapter and NMOS configuration. HEAD, configuration changes beyond recorded values.

The runner extracts sender packet time with a line-oriented regex while C++ parses JSON. The runner passes its own value to the sender and adapter. The receiver caps accept 250 µs when listed, while the adapter accepts 125 µs and 1 ms only. Transport-only fallback uses the first configured receiver value. The runtime injects identity labels but keeps LAN host address in staged settings and separately configures the OS hostname and static AirPlay fallback. Saved IS-05 state can also restore an old multicast group over the new default. The plan records this during the group migration. scripts/phase5-gateway-run.sh:15 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 20 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 31 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 37 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 148 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 154 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 157 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)) · nmos/src/node_implementation.cpp:597 (`nmos/src/node_implementation.cpp`), 702 (`nmos/src/node_implementation.cpp`), 833 (`nmos/src/node_implementation.cpp`), 991 (`nmos/src/node_implementation.cpp`) · nmos/adapter.py:264 (`nmos/adapter.py`), 291 (`nmos/adapter.py`) · scripts/aes67-identity-check.py:30 (`scripts/aes67-identity-check.py` (kept in the lab archive)), 48 (`scripts/aes67-identity-check.py` (kept in the lab archive)) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:298, 843, 863 (kept in the lab archive)

**Trigger.** Reformat valid JSON, enable 250 µs for RX, reorder receiver times, rename a gateway, or update only one persistent stage.

**Consequence.** Advertised and effective settings can diverge. Operators have to reconcile independent sources and may lose a connection after restart.

**Recommendation.** Parse and validate the release settings once. Derive wire settings and advertising inputs from them and publish the effective manifest. Make the transport-only default explicit. Check all identity fields before applying them. Handle address changes through an explicit state migration that preserves unrelated connections.

**Verification.** Test pretty and compact JSON, invalid settings, stable machine IDs, identity mismatches and both packet times. Compare launch, API, SDP, companion config and peer audio. Include an address change with a prior saved group and a populated runtime stage.

**Counterevidence and limits.** The known staged values 125 and 1000 and derived names were exercised. The identity checker already catches several mismatches. Live effective settings remain unverified.

### ER-13

**Keep receiver callback bounds and sender ring ownership explicit**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| minor | high | medium | confirmed |

**Real-time maintainability.** C receiver and both C sender variants. HEAD, C paths, especially non-default quantum and back-to-back shortages.

The C receiver producer and consumer publish ring offsets using acquire and release. The callback assumes the target is at least the graph block when it resyncs. The adapter never passes the configurable graph quantum to the C guard. A callback larger than target can consume beyond the fill after resync. A second slip skips the pending fade-in. Sender buffer copies and interpolation share a mutex, while periodic logging reads wpos and eof_seen outside the guard with volatile declarations, which provide no C thread synchronization. nmos/rtp_rx.c:99 (`nmos/rtp_rx.c` (kept in the lab archive)), 111 (`nmos/rtp_rx.c` (kept in the lab archive)), 137 (`nmos/rtp_rx.c` (kept in the lab archive)), 155 (`nmos/rtp_rx.c` (kept in the lab archive)), 171 (`nmos/rtp_rx.c` (kept in the lab archive)), 295 (`nmos/rtp_rx.c` (kept in the lab archive)), 343 (`nmos/rtp_rx.c` (kept in the lab archive)) · scripts/phase5-gateway-run.sh:31 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)), 147 (`scripts/phase5-gateway-run.sh` (kept in the lab archive)) · nmos/adapter.py:319 (`nmos/adapter.py`) · scripts/phase4-ptp-sender.c:64 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 130 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 253 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)), 287 (`scripts/phase4-ptp-sender.c` (kept in the lab archive)) · scripts/phase6-ptime-sender.c:67, 138, 272, 307 (kept in the lab archive)

**Trigger.** Change graph quantum or callback block size independently of target, hit consecutive shortages, or sample sender logging while the input thread updates state.

**Consequence.** The receiver can read stale ring slots and skew accounting after a resync, or play a discontinuity. Sender diagnostics can race, and mutex hold time is a deadline concern. These outcomes lack current hardware measurements.

**Recommendation.** Pass and check the effective block size at the C boundary and keep resync fill at least a callback block. Apply fade state consistently. Snapshot counters under existing ownership and keep blocking I/O outside real-time critical sections.

**Verification.** Exercise callback sizes below, equal to and above target, back-to-back slips and ring wrap. Compare audio and CPU at both packet times. Check sender logging with a host race detector in future validation.

**Counterevidence and limits.** The default 480-frame graph and observed 15 ms receiver target provide nominal headroom. The receive path already bounds occupancy and uses an efficient single-producer/single-consumer design. Preserve those limits and pacing.

### ER-14

**Make the handoff executable from one stated location**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| minor | high | small | confirmed |

**Developer documentation.** README, Phase 8 handoff and operator help. HEAD operator text and command examples.

The handoff opens with old names, states and open work, and later appends corrections. It gives relative tool names from different directories and directly invokes rtpan.py, which lacks an executable bit and shebang. The README moves from appliance identity to fresh Pi setup without marking that the procedure is for the standalone speaker. The identity checker can obscure SSH failures with downstream parse errors. README.md:39 (`README.md?plain=1`), 68 (`README.md?plain=1`), 79 (`README.md?plain=1`), 132 (`README.md?plain=1`), 200 (`README.md?plain=1`) · docs/AES67_PHASE8_HANDOFF.md:11, 71, 79, 120, 132 (kept in the lab archive) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:3, 111, 859 (kept in the lab archive) · scripts/phase8/rtpan.py:1 (`scripts/phase8/rtpan.py` (kept in the lab archive)) · scripts/aes67-identity-check.py:13 (`scripts/aes67-identity-check.py` (kept in the lab archive)), 45 (`scripts/aes67-identity-check.py` (kept in the lab archive))

**Trigger.** A maintainer starts from the first status table or copies setup and diagnostic examples from the checkout root.

**Consequence.** They can use an old source, miss a prerequisite or fail to start a measurement. Someone preparing the gateway can stop at an AirPlay-only installation.

**Recommendation.** Add a dated current status block and link to historical snapshots. State host, working directory, inputs, privileges and expected output before each procedure. Propagate actionable command failures.

**Verification.** Walk through the examples from a clean checkout using offline fixtures, including an SSH error and an unavailable tool. Match current labels and scope to the latest traceable record.

**Counterevidence and limits.** The dated updates preserve a valuable deployment history. The README already gives the standalone build marker and explains overlay effects. Retain those concrete checks.

## Other unresolved evidence

### ER-16

**Resolve the evidence for audio drops before tuning**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| minor | medium | medium | unresolved |

**Evidence gap.** Network arrival, audio graph and analog output. Historical Phase 7 and Phase 8 captures, HEAD counters and working-tree samples.

Timer wake lateness and drain gaps measure scheduling and service, while the floor percentile uses per-report maxima. Slip can insert silence without counting as an underrun. Historical Phase 7 event totals disagree and the full source window was not identified in this review. Phase 8 confirms one selected host-side completion sequence, with remaining causes and long-run rates uncertain. nmos/rtp_rx.c:155 (`nmos/rtp_rx.c` (kept in the lab archive)), 169 (`nmos/rtp_rx.c` (kept in the lab archive)), 383 (`nmos/rtp_rx.c` (kept in the lab archive)), 395 (`nmos/rtp_rx.c` (kept in the lab archive)), 416 (`nmos/rtp_rx.c` (kept in the lab archive)), 426 (`nmos/rtp_rx.c` (kept in the lab archive)) · scripts/phase7/floor.py:62 (`scripts/phase7/floor.py` (kept in the lab archive)), 68 (`scripts/phase7/floor.py` (kept in the lab archive)) · docs/AES67_PHASE7_ADVERSARIAL_REVIEW.md:9, 25, 31, 68 (kept in the lab archive) · docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md:353, 593 (kept in the lab archive) · docs/phase8-results/p4-hunt3.info:1, 3 (kept in the lab archive)

**Trigger.** Use short clean runs or these counters to infer uninterrupted audio or to rule out the network path.

**Consequence.** A smaller target or an extra tuning lever can appear safe without comparable end-to-end evidence. The immediate release gates already cover the highest impact failure modes.

**Recommendation.** Record a shared time base for arrival, drain, graph callback, sink events and analog output. Count injected silence, skipped frames and source changes separately. Keep the audio and counter ledger with exact artifact and settings.

**Verification.** Use matched alternating configurations and a known audio signal with a timestamped analog capture. Reconcile run inclusion, clock steps, slips, resyncs and xruns before assigning causality.

**Counterevidence and limits.** Current logs and targeted captures are diagnostic and identify real events. The Phase 7 response accepted the timing-metric correction. Keep later corrected evidence and earlier results as historical context.

## Editorial findings

### ER-15

**Make lifecycle code easier to review**

| Severity | Confidence | Effort | Review status |
| --- | --- | --- | --- |
| editorial | high | medium | confirmed |

**Code style.** NMOS node, adapter and lab tools. HEAD, maintainability assessment.

The activation resolver interleaves translation, side effects and cache updates. The adapter uses two HTTP clients on the C++ side but holds a Python lock across subprocess calls and packet-count sleeps. Phase 8 tools place multi-step sampling on single lines. Some comments still describe 1 ms only or a replaced two-second reapply loop. nmos/src/node_implementation.cpp:238 (`nmos/src/node_implementation.cpp`), 533 (`nmos/src/node_implementation.cpp`), 612 (`nmos/src/node_implementation.cpp`), 898 (`nmos/src/node_implementation.cpp`) · nmos/src/adapter_client.cpp:8 (`nmos/src/adapter_client.cpp`), 91 (`nmos/src/adapter_client.cpp`) · nmos/adapter.py:170 (`nmos/adapter.py`), 437 (`nmos/adapter.py`), 453 (`nmos/adapter.py`) · scripts/phase8/cycles.py:21 (`scripts/phase8/cycles.py` (kept in the lab archive)), 45 (`scripts/phase8/cycles.py` (kept in the lab archive)) · scripts/phase8/rtpan.py:12 (`scripts/phase8/rtpan.py` (kept in the lab archive)), 21 (`scripts/phase8/rtpan.py` (kept in the lab archive)) · scripts/phase3-route-fan.sh:11 (`scripts/phase3-route-fan.sh` (kept in the lab archive)) · scripts/phase6-session-hook.sh:2 (`scripts/phase6-session-hook.sh` (kept in the lab archive))

**Trigger.** Review a change to activation timing, accepted packet time, graph routing or counter calculations.

**Consequence.** Reviewers must reconstruct ownership and timeout behavior across languages. Stale comments slow diagnosis. This editorial entry covers clarity rather than an observed timeout.

**Recommendation.** Extract small pure translations around the existing activation boundary. Name units in data fields and write down which thread and lock own state. Split compact sampling statements where a test already exercises them. Update comments with the current behavior.

**Verification.** Use before-and-after activation and output transcript fixtures. Compare 125 µs scheduling, 1 ms compatibility, lock duration, volume behavior, and restart semantics before expanding the refactor.

**Counterevidence and limits.** Shared base behavior, capability constructors and the generation check reduce duplication. Preserve the project shell target and C++ conventions. Keep Linux kernel review under upstream coding style.

## Representative language changes

| Passage | Suggested rewrite |
| --- | --- |
| The handoff sends you to S5 still in progress before later sections record two completed Pi 4 runs. Handoff (kept in the lab archive) · S5 repeat (kept in the lab archive) | “The first Pi 4 comparison is a historical snapshot. For the latest recorded board configuration and completed tests, see sections 12.20–12.27. Section 11 step 6 remains open.” |
| S4 invokes the RTP utility as an executable. Handoff (kept in the lab archive) · Utility (`scripts/phase8/rtpan.py` (kept in the lab archive)) | “From the repository root on the Mac, run `python3 -I scripts/phase8/rtpan.py GROUP PORT MAC_IP SECONDS`. Replace `GROUP` with the gateway sender's multicast group and `MAC_IP` with the Mac's listening interface address.” |
| The README puts setup immediately after gateway identity. README (`README.md?plain=1`) | “Use these steps to install the standalone AirPlay speaker on a freshly imaged Pi. You need SSH access and a user with sudo privileges. Save a copy of the active configuration before the builder replaces a packaged installation.” |
| S1 uses both a five-minute window and a three-minute run label. Plan (kept in the lab archive) · Measured window (kept in the lab archive) | “Restart the PTP service five times. For each restart, record time to servo state s2 and the median and 99th percentile of absolute offset over 180 seconds after lock.” Confirm the intended duration before adopting the gate. |
| The identity check needs more setup information. Command help (`scripts/aes67-identity-check.py` (kept in the lab archive)) · Required tools (`scripts/aes67-identity-check.py` (kept in the lab archive)) | “On the Mac, use SSH key access for the configured Pi user and make sure Python 3, dns-sd and timeout are available. Set PI_HOST to the Pi management address. Look for RESULT ok, all places agree. If the SSH read fails, include the host and the failed check in the error.” |
| The route helper says the runner reapplies the route every two seconds. Route helper (`scripts/phase3-route-fan.sh` (kept in the lab archive)) · Session hook (`scripts/phase6-session-hook.sh` (kept in the lab archive)) | “When the AirPlay session starts, the hook waits for both output ports and reapplies the current route. It reapplies the route once more one second later unless disabled.” |

Use *packet time* for the audio duration in one network packet, *graph cycle interval* for time between callbacks, *receiver buffer target* for chosen occupancy, and *end-to-end latency* for measured input-to-output delay. Use *interarrival variation* when the measurement captures packets at a defined arrival point. Mark project thresholds separately from protocol requirements.

References for wording and review criteria. [Google developer documentation style](https://developers.google.com/style) · [Highlights](https://developers.google.com/style/highlights) · [Code review guidance](https://google.github.io/eng-practices/review/reviewer/looking-for.html) · [C++](https://google.github.io/styleguide/cppguide.html) · [Python](https://google.github.io/styleguide/pyguide.html) · [Shell](https://google.github.io/styleguide/shellguide.html) · [Markdown](https://google.github.io/styleguide/docguide/style.html) · [Linux kernel coding style](https://docs.kernel.org/process/coding-style.html)
