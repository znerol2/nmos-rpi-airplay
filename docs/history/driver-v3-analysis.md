# ER-09 analysis: completion accounting in the v3 `snd-bcm2835` patch

[Findings](findings.md#er-09) · [Work order](work-order.md) (WP-K, decision D6)

Status: read-only analysis, 2026-12-12. No board access. An independent review checked it against the PipeWire 1.4.2 and kernel sources and replayed the trace. This version includes that review's additions (the double close after a start, the graph-driver guard and the tighter test criteria) and the external review's points at stop 1: the XRUNs already recorded with v3, the C ≤ S assumption and matched control runs.

Sources: `raspberrypi/linux` `rpi-6.18.y` (`bcm2835-pcm.c`, `bcm2835-vchiq.c`, `bcm2835.h`, `pcm_lib.c`, `pcm_native.c`), `include/sound/pcm-indirect.h` (v6.18), PipeWire 1.4.2 `spa/plugins/alsa/alsa-pcm.c`, plan sections 12.7 to 12.24, and the local trace `docs/phase8-results/p4-hunt3.trace.gz` (kept in the lab archive).

Notation, in bytes since the last `prepare`: P is the period (1,920), S is the total submitted to the firmware, C is the sum of completion counts, R is the position v3 reports, and Q = S − C is the firmware queue as the host sees it.

## Recommendation for D6

- Keep `bcm2835_driver: v3` as the Pi 4 default, marked experimental. With the deployed sink settings, the v3 pointer can't pass the submitted data (section 1), and v3 is the only tested driver that meets the 20 ms target.
- v3 isn't free of XRUNs. Plan section 12.24 records two sink XRUNs in one of three S2 runs, one of them at a route change, and section 12.21 records one in an S6 connect round. The double close after a start fits the route change but isn't proven. ER-09 stays open, and stock with 3 × 480 + 480 stays the fallback.
- Allow v3 only with exactly 2 periods of 480 frames, a headroom of 0, interrupt mode (no `sink-tsched` file) and `alsa-hw0` as the graph driver. The runner checks these at start, and reads the negotiated period and buffer from `/proc/asound/card0/pcm0p/sub0/hw_params` after each start. For any other setting, install stock with 3 × 480 + 480 (40 ms).
- Fix the graph template: its comment and `node.driver` line say the sink isn't the driver, but SPA forces it to be. As a follower, the sink can write partial periods, and v3's guarantee no longer holds.
- Name the v3 patch explicitly at build time, because `scripts/build-snd-bcm2835.sh` still defaults to mask-and-clamp. Record the module `srcversion` in the release manifest.
- Don't build a v4 now. Write it from section 3 before the patch goes upstream or before the project allows other sink settings.
- Close ER-09 for the Pi 4 when the runs in section 4 meet their criteria. If they don't, switch to stock 3 × 480 + 480 and record the latency miss.

## What the evidence covers

- **Source.** `ack` sends every written byte to the firmware at once: the queue limit is the whole buffer, and `snd_bcm2835_pcm_transfer()` discards the return value of `bcm2835_audio_write()`. So S equals the client's `appl_ptr` in bytes. ALSA computes `avail = hw_ptr + buffer − appl_ptr`. PipeWire 1.4.2 leaves `stop_threshold` at the buffer size (its own call sits under `#if 0`), so the kernel raises an XRUN once `hw_ptr` reaches `appl_ptr`. The driver doesn't set `SNDRV_PCM_INFO_DRAIN_TRIGGER`, so `alsa_stream->draining` is never set.
- **Traces.** Hunt 3 has 2,739 writes of 1,920 bytes and one write of 3,840 bytes at the restart. Unflagged completions run from 1,868 to 2,016 bytes, plus one of 152 bytes after the restart. `alsa-hw0` drives the graph: `pw-dump` shows it in plan section 12.19, and each write follows a period close by 0.1 to 0.2 ms.
- **Assumed.** An unflagged count never exceeds the data the firmware received. The firmware handles messages in order. What `STOP` does with queued data is unknown. Bit 30 meaning "starved" comes from FreeBSD. The deployed module matching the repository patch is taken from plan section 12.20.

## 1. Can the v3 pointer pass the queued data?

v3 reports R = max(⌊(C + P/2) / P⌋ · P, C), so R − C ≤ P/2. The bound assumes C ≤ S. A stale completion counted after the reset in `prepare` breaks that: with C = S + 4, v3 reports at least C, past S (parked). With C ≤ S and w = S mod P:

- If w < P/2 (including w = 0), R never passes S. It reaches S only when Q ≤ P/2.
- If w ≥ P/2, R passes S by P − w whenever Q ≤ w − P/2.

ER-09's example is the second case: P = 3,840, S = 2,880 and C = 1,920 give R = 3,840, which is 960 bytes past S. The arithmetic is right. On the deployed setup, though, w is always 0. As graph driver in interrupt mode, PipeWire fills 2 × threshold + headroom (960 frames) before start, and then writes one quantum per cycle, which it pins to the period. So ER-09 holds in general, but its trigger doesn't occur here.

Replaying the hunt 3 completions and writes through the v3 rule gives these numbers:

| Sequence, most likely first | v3 result |
| --- | --- |
| Steady stream with short completions | Safe. v3 closes one period early, at the 1,908-byte completion that stock skips. The lead R − C is 4 bytes, and Q is at least 1,816 bytes at every completion¹. Counts after the restart go as low as 1,840. |
| First completions after `prepare` (start, XRUN recovery) | Safe. S is 3,840 at `START`. The first count of 152 gives R = 152. Over the next 88 completions, Q stays at 1,732 bytes or more (exact). `prepare` resets the counters after the `CONFIG` reply, then the core resets the pointers. |
| Stop with `snd_pcm_drop`, and reconnects | Safe. A late completion calls `snd_pcm_period_elapsed()` on a stopped stream, which the core ignores. With `node.pause-on-idle = false` the sink runs through connects. |
| Ring wrap, every 20 ms | Safe. R only increases. Between closes it advances by at most max(P, b + P/2) for a count b, which stays below the buffer while b < 2,880. The largest count seen is 2,016. |
| Flagged completion | Same as stock. The `bytes >= buffer_size` branch runs first and raises an XRUN. |
| Double close after a start | v3 raises an XRUN that stock doesn't, when one completion crosses two rounding points. Example: counts of 900, 1,920 and 2,016 after `START` close periods 0, 1 and 3, and R lands on S with 924 bytes still queued. Replaying the trace's 13 s of timing jitter behind every possible first count: v3 fails for first counts of 864 to 964 bytes (26 of 480 values), and stock fails for 0 to 4 and 1,824 to 1,916. v3 moves the fragile phase from near 0 to near 960. The first count depends on where `START` falls in the firmware's 10 ms tick. Its distribution isn't measured, so the likely cost is one extra XRUN at some starts. |
| Host misses a cycle (PipeWire about 10 ms late) | R reaches S, because Q is only the deficit below the boundary: 208 bytes or less, given the wander in trace `p4-pe2`. v3 raises the XRUN at that completion. Stock skips the close, the firmware runs empty, and the flagged completion raises the XRUN about 10 ms later. The S6 connect rounds had one such sink XRUN. |

¹ The trace began mid-stream, so this segment is calibrated on the assumption that one period was queued at the flagged completion. A starting carry of 8 bytes is the only multiple of 4 that reproduces the plan's single skipped close and ends with the flagged count.

Even if the firmware keeps up to 208 bytes across `STOP`, C − S stays below P/2 after a restart, so R still can't pass S.

## 2. Consequences

- **No extra space.** R never exceeds S, so `avail` never exceeds the buffer. PipeWire leaves `stop_threshold` at the buffer size, so the kernel raises the XRUN in the same pointer update where R reaches S. The worst case is an XRUN with under half a period queued, not extra space.
- **Missed cycle.** v3 stops the stream while the firmware still holds 208 bytes or less (about 1 ms). PipeWire's `alsa_recover()` drops, prepares, writes 960 frames of silence and starts: the usual gap of about 40 ms. Stock gives the same gap about 10 ms later. The analog result is the same.
- **Delay.** ALSA's delay reads low by the lead, at most P/2 by construction. PipeWire, as graph driver in interrupt mode, times its DLL from wakeups (`update_time()` uses `next_time`), not from the delay. Timestamps follow `hw_ptr`, as with stock.
- **Drain.** PipeWire stops the sink with `snd_pcm_drop` and never drains.

Outside the deployed setup, when w ≥ P/2, `hw_ptr` passes `appl_ptr`. The kernel raises an XRUN or ends a drain while the firmware still holds up to w − P/2 bytes, and `STOP` cuts that audio.

## 3. A v4 rule

No likely sequence is unsafe, so I didn't write a v4 patch. Rule 2 below also removes the double close after a start. If the board runs show first counts near 960 bytes, build v4 sooner. Upstream still needs a general rule. The v3 comment and the upstream draft both claim that the data up to the reported position is already queued, and that holds only for whole-period writes. The draft also still asks about a 128-byte tolerance. This is the smallest rule:

1. Keep S as a u64 total in `bcm2835_audio_write()`. Add the size before sending, take it back on failure, and reset S in `prepare`. Read and write it with `READ_ONCE()` and `WRITE_ONCE()`. VCHIQ can fail after sending part of a write, so define what a failed write leaves in S before relying on it, and reset S and C under the same lock as the completion handler.
2. Close a period early only if the rounded boundary is below S. Otherwise, use ⌊C / P⌋. R then never exceeds S, and it reaches S only after the firmware reports every byte.
3. When C reaches S and no period closed, call `snd_pcm_period_elapsed()` anyway. While running, that's a real underrun. While draining, it ends the drain, where stock waits for the timeout. Don't use `draining`. Check in `pcm_lib.c` that a notification inside a period can't make the core infer a missed wrap from the elapsed time.
4. Keep u64 totals and the flagged-completion branch as they are in v3.

## 4. Board tests for wave 4

These runs use the Pi 4 with the Pi 3 sender at 125 µs and the VCHIQ priority unit as deployed. Each lasts 5 minutes or less.

| Run | Module, sink | Stimulus | Covers |
| --- | --- | --- | --- |
| R1 | stock, 3 × 480 + 480 | Idle receive | Baseline, ordinary completions, wrap |
| R2 | v3, 2 × 480 + 0 | Idle receive | Short completions, early closes, lead. Also confirm that `alsa-hw0` drives the graph. |
| R3 | stock, 2 × 480 + 0 | Idle receive | Matched control for R2: skipped closes, flagged completions |
| R4 | v3, 2 × 480 + 0 | `SIGSTOP` PipeWire for 5, 8, 15 and 30 ms, five times each, 10 s apart. Then five `sink_reset` quantum toggles and five `SIGSTOP`s of `rtp_rx` for 20 ms (a slow follower) | Missed cycles, the XRUN path, re-prepare, first completions, the double close |
| R5 | stock, 2 × 480 + 0 | Same as R4 | Matched control: only the driver differs |
| R6 | v3, 2 × 480 + 0 | S6 load mix, plus an AirPlay connect and disconnect every 60 s | Load, connects |
| R7 | stock, 3 × 480 + 480 | Same as R6 | The release alternative: the driver and the buffer both differ on purpose |
| R8 | v3, then stock, 2 min each, gateway stopped | A small alsa-lib client on `hw:0` with 2 × 480 playing a 1 kHz tone: a start after 360 frames, a drain after 100 periods, and a drain after 100 periods plus 200 frames | Partial start (w ≥ P/2 on purpose), full and partial drains, analog tail. `aplay` pads its last chunk, so it can't test a partial drain. |

Record in every run:

- Kprobes on `bcm2835_playback_fifo` and `bcm2835_audio_write`, as in hunt 3, and a return probe on `bcm2835_audio_write` for its result, and the `snd_pcm:hwptr`, `snd_pcm:applptr` and `snd_pcm:xrun` tracepoints. From these, derive S, C, R and Q at each completion: the minimum of S − R, the maximum lead, early closes, `appl_ptr` mod 480 after each `prepare`, flagged completions, and the completion before each XRUN.
- `/proc/asound/card0/pcm0p/sub0/status` once a second for the pointer and delay, and `hw_params` after each start.
- The first completion count after each `prepare`, and the smallest distance of C mod 1,920 from 960.
- After each XRUN: whether a write still reaches the firmware after `STOP` (both drivers do this), and that C stays at or below S.
- Completion intervals and the time from each completion to the next write.
- Cycle maximum and p99, slips, resyncs, `under`, and the sink XRUNs in `pw.log`.
- In R8 and the R4 stalls, the analog tail: a recording of the jack on the Mac if it has an input, or listening otherwise.
- `uname -r`, the firmware version and the loaded `srcversion`.

Promote v3 if all of these hold:

- R2 and R6 have no sink XRUN. C mod 1,920 stays at least 300 bytes away from 960 at every completion. The earlier criterion, S − R above 0, is too weak, because S − R falls from about 960 to 0 in one step.
- `appl_ptr` mod 480 is 0 after every `prepare`.
- R4 survives the 5 ms and 8 ms stalls.
- R4 has no more XRUNs than R5 at the restarts and quantum toggles.
- R6 has no more XRUNs or resyncs than R7.

The 11 ms cycle maximum stays open for both drivers.

To switch modules without changing what loads at boot:

1. Build v3 into its own folder: `PATCH=scripts/patches/snd-bcm2835-close-short-periods.patch BUILD_DIR=<dir> sh scripts/build-snd-bcm2835.sh build`, with no install step.
2. Decompress the stock module once (`find /lib/modules/$(uname -r)/kernel -name 'snd-bcm2835.ko*'`, then `xz -dc`).
3. For each run, stop the gateway, run `sudo rmmod snd_bcm2835` and `sudo insmod <file>`, and then check `/sys/module/snd_bcm2835/srcversion` and that the headphones are still card 0. Set `sink-periods` and `sink-headroom`, and start the gateway.
4. Group the runs by module: R2, R4, R6 and R8's v3 half, then R1, R3, R5, R7 and R8's stock half. That's nine runs of 5 minutes or less and one module switch, about 1 hour on the board. A reboot brings back the installed module. Reset the sink files to 2 and 0 afterwards.

## Parked

- Partial start by another client: PipeWire always fills whole periods. R8 checks the mechanism.
- A headroom that isn't a multiple of 480 frames: 300 to 479 opens the w ≥ P/2 window, and 240 reaches its edge. The D6 guard excludes these settings.
- `alsa-hw0` as a follower: `graph.conf` says `node.driver = false`, but the sink measured as the driver. A follower resync writes `target − avail` frames of silence or rewinds. A rewind makes the indirect `ack` return `-EPIPE`, which is an XRUN with either driver.
- The force-quantum switch in `sink_reset()`: as driver, PipeWire pins the duration to the period, so writes should stay at 480. Check `appl_ptr` mod 480 after a reset.
- ALSA drain: unused by PipeWire. v3 ends a full drain with up to P/2 still queued. A partial last period waits for the timeout, as with stock.
- A failed vchiq write: both drivers count the bytes as sent. A failed whole period keeps S whole.
- A stale completion after `STOP`: this relies on the firmware handling messages in order, the same as stock.
- An unflagged count of 2,880 bytes or more would move R by a whole buffer between pointer calls. The largest seen is 2,016.
- ALSA boundary wrap: the 64-bit boundary is out of reach.
- ALSA's double-interrupt check: v3 always reports at least the closed boundary, so the check can't fire.
- Pi 3, Pi 3B+ and other firmware: not analyzed, and v3 isn't deployed there.
- A stale completion racing the unlocked counter reset in `prepare`. It can make C exceed S, and then v3 reports past S. v4 rule 1 closes it.
- A client with `node.force-rate` that makes the sink resample.
- The 12.7 ms cycle maximum and residual slips: the accounting doesn't explain them. R2 and R6 measure them.
