# ER-08 clock design note

[Findings](findings.md#er-08) · [Requirements matrix](requirements-matrix.md) · [Work order](work-order.md#wp-m-er-08-clock-design-note) · [Parked items](parked.md)

This note proposes the clock behavior for decision D8. It is based on the code at `HEAD`, earlier project measurements, the linuxptp 4.2 source and public standard texts. Nothing was run for it. An independent review checked it against the linuxptp 4.2 and kernel sources. This version includes that review's corrections to the offset source, holdover and loss detection, and the external review's points at stop 1: fresh Sync, serialized start and stop, and consistent restart times.

## Recommendation for D8

- Keep `CLOCK_REALTIME` as the sender's clock, because ptp4l disciplines it. Replace the fixed 37 s with the UTC offset U that ptp4l applies. The adapter reads U from `pmc 'GET GRANDMASTER_SETTINGS_NP'` and passes it with each `start` command.
- The adapter counts the clock as valid after 10 one-second polls in a row that show `SLAVE`, the PTP timescale and an offset under 150 µs, the runner's settle rule. The clock becomes invalid when the offset exceeds 250 µs for 3 polls, the grandmaster or UTC offset changes, or the sender reports a step. Every restart after an invalid clock follows the same settle rule, so it takes at least 10 s.
- Set `syncReceiptTimeout 3` in the ptp4l config. Today it is 0 (off), so a port that keeps receiving Announce but loses Sync stays in `SLAVE` with a stale offset.
- When the grandmaster disappears or `pmc` fails, the sender keeps sending for up to 60 s with an unchanged SDP. At 60 s, measured on `CLOCK_MONOTONIC`, the adapter stops the sender, keeps the IS-05 activation, and restarts the sender once the clock is valid. After the grandmaster returns, the 250 µs rule waits a recovery window of 15 s, so the servo can pull back the drift of the outage. Both 60 s and 15 s are provisional until test L1 measures the drift and the recovery. Today a running sender continues without limit on the free-running clock while the SDP switches to `localmac`.
- [WP-N](clock-modes-design.md) builds this behavior as the strict clock mode, the default, and adds a fallback mode that keeps sending on the sender's own clock after holdover.
- Step detection in the sender covers only rare causes: a second clock writer, a ptp4l restart under a running gateway, or a leap second. The owner chooses one of these:
  - **(a) Build it.** A step over 1 ms stops sending and reports a fault. The fault makes the clock invalid, so the restart follows the settle rule: a correcting step costs about 10 s of silence, and a wrong step keeps the sender off until ptp4l has pulled the clock back. Tests M2 and L2 apply only to this option.
  - **(b) Park it.** The fix for the deployment problem, the ptp4l restart, removes the likeliest cause (see [WP-F2](work-order.md)). The removal of NTP removes the second clock writer.

  The lead recommends (b), on one condition: wave 4 tests a `ptp4l` crash and its recovery with the `BindsTo=` fix, and the gateway sends nothing during the restart. Build (a) later if a step is ever seen while sending.
- One `/status` response carries the clock state, the sender state and the SDP. The SDP changes only when the reference changes, never because the sender stopped. The adapter publishes a new SDP before it starts the sender, and stops the sender first when the clock becomes invalid.

## Evidence

Measured in earlier phases:

- ptp4l (linuxptp 4.2, software timestamps) steers `CLOCK_REALTIME` in UTC. The lab grandmaster announces a valid 37 s offset on the PTP timescale, `timeTraceable` 0, clock accuracy 0x2C (25 ms), Announce every 250 ms and Sync every 125 ms. The kernel TAI offset on the Pi 3 is 0. Phase 2 (kept in the lab archive) · Tone node (kept in the lab archive) · Grandmaster (kept in the lab archive)
- The one step per boot comes before the sender starts. Through a grandmaster restart, the follower kept servo state `s2` with no step and offsets up to 143 µs. Boot (kept in the lab archive) · Restart (kept in the lab archive)
- About 0.2% of sender wake-ups are over 2 ms late, the worst 95.5 ms, so lateness alone can't signal a step. Soak (kept in the lab archive)

What the code shows:

- The sender fixes its epoch once and sleeps on `CLOCK_REALTIME`. Each RTP timestamp equals (deadline + 37) × 48,000, so the mapping survives a step; the damage is a burst after a forward step or a pause after a backward one. The runner never passes `--utc`. Epoch (`scripts/phase4-ptp-sender.c` (kept in the lab archive)) · Pacing (`scripts/phase4-ptp-sender.c` (kept in the lab archive)) · Runner (`scripts/phase5-gateway-run.sh` (kept in the lab archive))
- linuxptp 4.2 subtracts its own `utc_offset` from PTP time. That value starts at the configured 37 and takes the grandmaster's value when it is larger, or when it is valid and traceable. Once taken, it stays. `TIME_PROPERTIES_DATA_SET` shows the announced value. `GRANDMASTER_SETTINGS_NP` shows the applied one (`clock_manage()`, readable on the read-only socket). ptp4l sets the kernel TAI offset only for a valid, traceable offset, hence the measured 0. [clock.c](https://github.com/richardcochran/linuxptp/blob/v4.2/clock.c)
- With `step_threshold` at its default of 0, ptp4l steps once per process and then only slews, up to 10% on `CLOCK_REALTIME`. After a grandmaster change with a large time difference, the sender paces up to 10% off until something stops it. [pi.c](https://github.com/richardcochran/linuxptp/blob/v4.2/pi.c) · [clockadj.c](https://github.com/richardcochran/linuxptp/blob/v4.2/clockadj.c)
- The adapter refuses to start an unlocked sender but never stops a running one when the clock changes. The node reads `/status`, then the SDP in a second request, so a change in between publishes an SDP that doesn't match the published clocks. The node copies `active` into IS-05 `master_enable`. Adapter (`nmos/adapter.py`) · Node (`nmos/src/node_implementation.cpp`) · IS-05 (`nmos/src/node_implementation.cpp`)

Assumed, not measured:

- Holdover drift. ptp4l keeps the last servo output, not the averaged frequency, during an outage. An earlier log (`docs/phase3-results/p3s3-func/ptp4l.log`, 4,959 locked samples) shows the frequency deviating from its median by 2.3 ppm (median) and 24 ppm (95th percentile). A 30 to 60 s outage can therefore return with an offset over 250 µs. That is why the recovery window exists. Test L1 logs the frozen frequency and sets the window.
- The lab grandmaster's offset-valid flag is clear briefly after each of its restarts, because a drop-in sets it afterwards.
- `clock_gettime` runs in the vDSO on both boards, so three reads per packet are cheap.

ER-08 holds, with three corrections. A grandmaster announcing 38 s causes the 48,000-tick error even if the offset isn't marked valid, because ptp4l adopts any larger value. After a step only the burst or pause is wrong, not the mapping. In this configuration a step while sending needs a second clock writer, a ptp4l restart under a running gateway or a leap second, so it's rare. ER-08 doesn't name the likelier 10% slew after a grandmaster change.

## Design

### Time source

`CLOCK_TAI` isn't usable: its kernel offset is 0 here, and setting it adds a privileged clock writer that still needs `pmc`. ptp4l disciplines no PHC with software timestamps. Use `CLOCK_REALTIME` plus U.

- U is `currentUtcOffset` from `GRANDMASTER_SETTINGS_NP`, the value ptp4l applies. Take only the offset from that dataset. Its flags are the local clock's.
- The timescale comes from `ptpTimescale` in `TIME_PROPERTIES_DATA_SET`. A value of 0 means invalid (parked).
- Several datasets in one `pmc` call repeat field names. Parse each dataset separately. A reply that misses a dataset or a field counts as a failed poll.
- Write `utc_offset 37` into the ptp4l config, so the starting value is visible.

On `start U`, the sender sets ts0 = (start + U) × 48,000 and reports U in `status`. A plain `start` keeps the `--utc` value for test tools.

### Validity and holdover

The adapter keeps its one-second `pmc` poll and reads the offset fields from the dataset it already fetches.

- Invalid to valid: the settle rule above. Publish the SDP, then send `start U` if the activation wants the sender on.
- Valid to holdover: the port leaves `SLAVE`, or a poll fails. With `syncReceiptTimeout` set, a loss of Sync alone also takes the port out of `SLAVE`. Use `portState` only: after a loss, a client-only port goes to `LISTENING` while `gmPresent` stays true with the old identity and a stale offset. No command.
- Holdover to valid: the same grandmaster returns in `SLAVE`. The 250 µs rule starts after a recovery window of 15 s. No command, no SDP change.
- To invalid: 30 s of holdover, 3 polls over 250 µs, a new grandmaster, a new U, or a sender fault. Send `stop` and keep the activation.

An activation while the clock is invalid or in holdover returns 409. During holdover a running sender keeps running, but nothing new starts. The snapshot carries the domain, so domain 0 or a gateway that leads the clock only adds rules to this state machine.

### Steps in the sender

- Track d = `CLOCK_REALTIME` − `CLOCK_MONOTONIC`. Both run at the rate ptp4l sets, so d changes only on a step.
- Sleep on `CLOCK_MONOTONIC` until (deadline − d). Without a step it wakes at the same instant as today. With one, no sleep outlasts a packet time.
- After each wake-up, read `MONOTONIC`, `REALTIME`, `MONOTONIC`. Skip the check if the monotonic reads are over 20 µs apart (preemption). If d moved by 1 ms or less, re-sleep to the corrected deadline when it's still ahead. If it moved more, set `sending` to 0, record the fault and its size, and run the start-up anchor again.
- No new system calls beyond vDSO clock reads, no allocations, no new locks. The fault flag is an atomic. U sits under the existing mutex. Check on the Pi 3 that its clock source supports vDSO reads.

### Start and stop

- One worker in the adapter sends every `start` and `stop`: those from IS-05 activations and those from clock changes. Each command and its check of the packet counter finish before the next begins.
- `start` carries U and the snapshot generation G. The sender's reply and `status` report the U and G it applied. If they don't match the current snapshot when the reply arrives, the worker sends `stop` and starts again with the current values.
- "Publish before start" means that `/status` shows the new generation before the first packet. The node publishes it in IS-05 at its next poll, within 1 s. Waiting for the node would tie the adapter to it, so that's parked.

### One snapshot

- The adapter owns the snapshot: state, grandmaster, domain, U, and a generation that rises when any of the last three change. `/status` returns it with the sender's `active`, `sending`, U and fault, and the SDP text, all built under one lock hold. Don't hold that lock across the sender's control socket call, which can take up to 2 s.
- The SDP keeps the last valid PTP form while the sender is stopped, as ST 2110-10 §7.3 Note 2 expects for restarts with a zero offset. `localmac` appears only before the first valid snapshot.
- The SDP version rises whenever the text changes, as today, including a new destination.
- The node takes the SDP from `/status` and drops the second request, in both places that fetch it today: the poller and the transport-file setter for activations. It keeps `master_enable` on `active`. The source refers to `clk1` while a PTP snapshot exists, and `clk1.locked` is true only when valid.

### Ownership

| Change | Files | Package |
| --- | --- | --- |
| `start U`, status fields, monotonic sleep, step check, re-anchor | `scripts/phase4-ptp-sender.c` (kept in the lab archive) | WP-H. WP-C owns the file in wave 1: fold these in if D8 is decided first, otherwise WP-H follows WP-C. |
| U rule, clock states, holdover, stop and restart, snapshot and SDP in `/status` | `nmos/adapter.py`, `nmos/mock_adapter.py` | WP-D |
| SDP from `/status`, source clock, `master_enable` from `active` | `nmos/src/node_implementation.cpp` | WP-E |
| `utc_offset 37` and `syncReceiptTimeout 3` written out | `scripts/phase2-mv-ptp4l.conf` (kept in the lab archive) | WP-F2 |
| No change; the settle stays as the start gate | `scripts/phase5-gateway-run.sh` (kept in the lab archive), `scripts/aes67-ptp-run.sh` | WP-F2 |
| `LD_PRELOAD` clock shim over `clock_gettime`, `clock_nanosleep` and `sendto`; scripted `pmc` | `tests/` | WP-H and WP-D, on the WP-01 test bed |

## Tests

Mock tests run 10 s of virtual time at 125 µs (6 ticks, 80,000 packets) and 1 ms (48 ticks, 10,000 packets). The residual r is the RTP timestamp minus (deadline + U) × 48,000, modulo 2^32. Live tests run in wave 4, by the lead only, 5 minutes or less each. They don't check r against the sender's own clock. They compare the capture on the other board, which has its own PTP lock, and the onset of a test tone.

| ID | Case | Expected RTP spacing and packets | SDP version |
| --- | --- | --- | --- |
| M1 | Steady with ±500 ppm slew; `start 37`, then `start 38` | Spacing 6 or 48 ticks, 80,000 or 10,000 packets ±1, r = 0 for the U given, no fault | Unchanged |
| M2 | Option (a) only. One step per run at t = 5 s: +0.5, −0.5, +5 and −5 ms | ±0.5 ms: no fault, spacing unchanged; +0.5 ms sends 5 packets at once (125 µs) or one 0.5 ms late (1 ms); −0.5 ms leaves one gap of a packet time plus 0.5 ms. ±5 ms: fault within a packet time, 40,000 or 5,000 packets ±1, then none until `start`; afterwards r = 0, no repeated timestamp | Unchanged |
| M3 | Grandmaster gone 30 s, later 70 s; `portState` `LISTENING` with `gmPresent` still true. An IS-05 activation during the outage | 30 s: no `stop`, no gap. 70 s: `stop` at 60 s ±1 poll, `start 37` after the tenth good poll, `master_enable` stays true. The activation gets 409 | Unchanged |
| M4 | New grandmaster, same U, offset 80 µs | `stop` at the first poll that shows it, `start 37` after 10 good polls, r = 0 | +1, in `/status` before the first packet of the restart |
| M5 | U from 37 to 38, new and same grandmaster, offset slewing down from 1 s | `stop` at the first poll, no start while the offset is 150 µs or more, then `start 38`; r = 0 for U = 38 | +1 for a new grandmaster, else unchanged |
| M6 | Offset not valid (37, then 0); `ptpTimescale` 0 | Not valid: no stop, U = 37, one warning. Timescale 0: `stop` and a clear log line | Unchanged |
| M7 | Node against a mock adapter that changes clock state every poll | Every published transport file, clock list and source clock match one `/status` generation; `master_enable` stays true while `sending` is false | Matches the adapter |
| M8 | A clock change arrives while an activation's `start` is in flight | The worker stops and starts again with the new U and G. The sender never runs with a U or G that `/status` doesn't show | +1 if the grandmaster changed |
| L1 | Block PTP (UDP 319, 320) in the gateway namespace 45 s, then 90 s; both boards, both packet times; log the frozen `freq`. Then block only incoming UDP 319 (Sync) for 10 s | 45 s: no gap, offset back under 250 µs within the recovery window, which sets the window. 90 s: stop at 60 s, resume 10 to 25 s after the return (the settle rule plus the drift). Sync only: the port leaves `SLAVE` within 1 s | Unchanged |
| L2 | Option (a) only. Step `CLOCK_REALTIME` +5 ms, then −5 ms, with linuxptp's `phc_ctl CLOCK_REALTIME adj`; both boards, 125 µs | Fault in `status`, no burst over 1 packet in the capture, resume after the settle | Unchanged |
| L3 | Restart the lab grandmaster's ptp4l | Holdover only: no stop, U stays 37 while the offset-valid flag is clear | Unchanged |

The live tests take 8 runs with option (b): L1 four, L3 one, and three `ptp4l` crashes (one with `kill -9` per board, then a second on the Pi 3) that check the gateway stops and comes back. Option (a) adds L2's two runs. Each changes a board or the grandmaster, so each needs the owner's approval.

## Standards checked

- RFC 7273 §5.2: the `direct` offset is the RTP value at the reference clock's epoch, and offset-based streams should use a TAI reference. §4.3: a grandmaster election can change clock parameters, and the sender re-signals its SDP. [RFC 7273](https://www.rfc-editor.org/rfc/rfc7273.html)
- ST 2110-10:2022 §7.3 and its Note 2, §7.7.1, §8.2 and §8.3. [ST 2110-10:2022](https://pub.smpte.org/doc/st2110-10/20220328-pub/st2110-10-2022.pdf#page=10) · linuxptp 4.2 source and [`ptp4l(8)`](https://github.com/richardcochran/linuxptp/blob/v4.2/ptp4l.8)
- Not verified: the operative AES67-2023 clauses (preview only), ST 2059-2 on holdover and timescale, IEEE 1588 itself, and how receivers treat the timestamp jump at a restart.

## Parked

- Leap second: the U check stops and restarts the sender. The last one was at the end of 2016. In 2022 the General Conference on Weights and Measures decided to stop adding leap seconds to UTC by 2035, so TAI − UTC is expected to stay at 37 s.
- Arbitrary-timescale grandmaster, such as a ptp4l leader with software timestamps: invalid for now. The appliance leader mode needs U = 0 there.
- Traceable SDP form (ST 2110-10 §8.2): not built; the lab grandmaster fails two of its three conditions.
- Bursts after scheduling stalls (up to 95.5 ms) are pacing work, not ER-08.
- A fast slew runs up to 3 polls before the stop. The likeliest cause is the same grandmaster moving its time, because it follows NTP. A sender rate check against `CLOCK_MONOTONIC_RAW` would close it. One config line, `step_threshold 0.1`, would cap any slew at about 1.9%, at the cost of a 37 s unlock after a single outlier sample.
- A backward step longer than the 10 s settle can repeat RTP timestamps. If a receiver rejects that, give the re-anchored stream a new SSRC.
