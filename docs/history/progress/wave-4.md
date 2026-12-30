# Wave 4: board acceptance

[Work order](../work-order.md) · [Stop 4](stop-4.md)

Status: wave 4 is done on the fresh cards with release `bcab857d`, except step 4 (ER-09), which waits for Raspberry Pi's stable firmware with issues 19 and 20, and step 7, which moved to [WP-I](../appliance-decisions.md). On 2026-12-16 the lead ran S0 to S6 at 1 ms and 125 µs on a Raspberry Pi 3 and a Pi 4, each receiving the other's stream. On 2026-12-18 the lead put both boards back on the stable firmware and ran the clock-loss and fault tests. On 2026-12-19 the lead installed both fresh cards, repeated S0, S2, the cold reboot and the clock tests, and ran the 2-hour S8 soak on both boards at once. Both pass S8. The limits are the D7 limits the owner set on 2026-12-16. For the review stop, see [Stop 5](stop-5.md).

## First day (2026-12-16)

### Results on the starting release

Release `884ca347` (commit `c493646`). On the board, `settings.json` selected the C receiver (issue 15) and, for the 125 µs runs, both packet times (issue 18).

| Test | Packet time | Pi 3 | Pi 4 |
| --- | --- | --- | --- |
| S0 state | — | Pass | Pass |
| S1 PTP, 5 restarts | 1 ms | Fail with receive batching on (p99 163–170 µs); pass with it off (59–77 µs) | Pass (p99 18–21 µs) |
| S2 idle receiver | 125 µs | Pass | Pass |
| S3 idle receiver | 1 ms | Pass | Pass (lowest fill 0.1 ms) |
| S4 sender | 125 µs | Pass | Fail on the ratio rule (issue 21) |
| S4 sender | 1 ms | Pass | Pass |
| S5 connects, 6 cycles | 125 µs | Pass, 6 of 6 | Fail, 1 of 6 passed (issue 19) |
| S5 connects, 6 cycles | 1 ms | Pass, 6 of 6 | Pass, 6 of 6 |
| S6 connects under load, 6 rounds | 125 µs | Pass, 6 of 6 | Fail, 0 of 6 passed (issue 19) |
| S6 connects under load, 6 rounds | 1 ms | Pass, 6 of 6 | Fail, 5 of 6 passed (issue 19) |

- S0: the strict library check fails on 8 PipeWire plugins that the gateway never loads (issue 14).
- S4: the tone share was 94 to 100 %, with 0 sequence gaps and underflow 0. The sender's FIFO stayed within 39 to 60 ms. After the first 2 minutes the logged ratio stayed within 300 ppm on the Pi 3 and in the 1 ms runs. In the Pi 4's 125 µs run, one 10 s line about 200 s into the session read −718 ppm, so the run fails the rule. Each such line follows a FIFO step of 12 to 18 ms, and the log shows the controller's output at that moment, not an average (issue 21). Whether the signal is exactly 1000 Hz isn't proven, because the decoder measures the tone's share, not its frequency.
- S5 and S6: the Mac's connect script came back only after about 100 s, so a lab command now returns once the gateway shows an AirPlay session. The S6 load's file pulls ran over the Pi 3's Ethernet port, the port that carries the stream.

### Fixes

| Commit | Issue |
| --- | --- |
| Receive with the C receiver by default | 15 |
| Let the acceptance tools run on an installed release | Found while running S1 to S6. |
| Make each interface answer ARP only for its own address | 16 |
| Turn off receive batching on the Pi 3's USB Ethernet chip | 7 |
| Set the release limits of the PTP and load checks | D7 |
| Let the receiver accept 125 us packets by default | 18 |
| Wait out the first clock step after a boot | 17 |
| Report receive batching only where the USB Ethernet chip runs | Found in the tuning report after the install. |

Each fix has a test that fails without it, and `verify_commits.sh` passes at each code commit. The release of commit `25cca79` has sha256 `9ab057517dfe13c711a8fe8c28077744afc3f0c691f88bcb242e10dbb3d68fd9` and 641 manifest entries. Both playbooks installed it on both boards without a failed task. The last fix changes the playbooks only, not the release.

### Results on the new release

The board overrides for the receiver were removed, so the release's defaults ran. Both senders ran at 125 µs.

| Test | Pi 3 | Pi 4 |
| --- | --- | --- |
| S0 state | Pass. The C receiver runs and takes the 125 µs stream. | Pass, the same. |
| S1 PTP, 5 restarts | Pass (lock 37.7–39.1 s, p99 65–76 µs) | Pass (lock 37.7–39.2 s, p99 26.0–27.2 µs) |
| S2 idle receiver, 125 µs | Pass | Fail, twice (8 and 6 resyncs; issue 19) |

- After a reboot, the Pi 3 came up with receive batching off and the gateway started on its first try: the clock settled after 45 s, and ptp4l spent 39 s before its first step, against 134 s with receive batching on.
- S1 on the Pi 3 ran with it sending at 125 µs, a condition the starting release wasn't measured in.

## Second day (2026-12-18)

The raw results aren't in the repository.

### Boards back on the stable firmware

Another session had left a test build of the firmware on both boards. On the Pi 3 the gateway then failed: the sink storms on that build, and the storm guard restarted the gateway until the service manager's start limit stopped it. The owner's rule is that the release must work on firmware users can get, so the test build is evidence and not a target. Both boards went back to the stable firmware and the release's drivers, and every tuning in the report reads `active` or `not needed`. The cause of the storms on the test build isn't isolated.

### ER-08 L1 on the Pi 3 at 125 µs

One 290 s run blocked PTP in the gateway's network namespace three times, in a separate nftables table that the script and a safety timer both remove. The Pi 4 watched the stream for gaps of 1 ms or more and for sequence jumps.

| Case | What happened | Verdict |
| --- | --- | --- |
| PTP blocked 45 s | The clock went to holdover after 2 s and was valid 4 s after the return, with a first offset of −242 µs. No gap in the stream. | Pass |
| PTP blocked 90 s | The clock went invalid at 60 s of holdover, but the sender kept sending: no gap, no sequence jump. It was valid 12.5 s after the return. | Not proven. The stop on a lost clock isn't built. |
| Only Sync blocked 10 s | No offsets for 10 s, yet the port stayed `SLAVE` and the adapter stayed `valid`. | Fail (issue 22) |

- The clock-driven stop wasn't built, because stop 3 deferred it. [WP-N](../clock-modes-design.md) now designs it.
- Issue 22: the PTP configuration lacked `syncReceiptTimeout 3` (D8). Commit `f205a5c` adds it, with `utc_offset 37`, each with a test that fails without it. No installed release carries it yet, so issue 22 stays open until the Sync-only case passes on a release that does.
- ptp4l with `clientOnly 1` logs that it selected the local clock as best master but stays in `LISTENING`. This is harmless.

### Step 3: failed release check and rollback

| Test | Pi 3 | Pi 4 |
| --- | --- | --- |
| (A) A release copy with one changed file: `image.yml` refuses it at the check; `current`, `previous` and the running processes stay unchanged | Pass | Pass |
| (B) Rollback to `884ca347` with both playbooks: gateway up in about 60 s, 0 restarts | Pass | Pass |
| (C) Back to `9ab05751`: saved state brings the senders and receivers back | Pass | Pass |

After (C), switching each sender off and on in the NMOS controller stored its manifest again.

### Step 3: cold reboot, missing capture library and state write

Each test ran on one board at a time, Pi 3 first, with both senders at 125 µs and each Pi's receiver on the other Pi's sender. Every connection, sender switch and route went through the NMOS controller.

| Test | Pi 3 | Pi 4 |
| --- | --- | --- |
| Cold reboot: node, device, sender, receiver, flow and source IDs and labels, the media MAC, the IS-08 map, the IS-05 parameters, the SDP, the mDNS names, the release, the settings files and the saved state, before and after (`sudo reboot`, not a power cut) | Pass: identical apart from the sender's source port | Pass: the same; the patched analog driver loaded again |
| Exactly one clock writer: ptp4l, with timesyncd off, before and after the reboot | Pass | Pass |
| Gateway after the reboot | Up 110 s after the reboot command, 0 restarts | Up 104 s after it, 0 restarts |
| Missing capture library: `libsndfile` hidden by a bind mount, then put back | Pass: status 3 and `capture (pw-cat): not ready after 10 s` at each start, back 23 s after the library returned, saved state unchanged. Issue 23. | Pass: the same, back after 10 s. Issue 23. |
| State write failure: state folder made immutable, then one sender change | Pass: status 3 and `can't save the state`, saved file unchanged. Issue 24. | Pass: the same, the ABORT 4 s after the change, no `.tmp` file left |

- The node replays the saved connections about 10 s after systemd reports the gateway as started, once the clock settles. A check right after the start sees the sender and receiver inactive.
- Issue 23: the journal doesn't name the missing library. `pw-cat` writes `error while loading shared libraries: ... libsndfile.so.1` to the run's `rec.log`, which the next start empties.
- Issue 24: every gateway start saves the state once, with no change, because the saved sender parameters hold the source port that the system picks at each start. With the state folder unwritable, each restart failed again about 20 s after it began, until the folder was writable (4 restarts on the Pi 3; the start limit is 8).
- A read-only bind mount of the state folder on the host didn't reach the gateway, which runs in its own mount namespace; the immutable flag did.
- After each test, switching the sender off and on in the NMOS controller stored its manifest again, and each Pi received the other's stream.

### WP-N: clock modes

The owner decided the design in [WP-N](../clock-modes-design.md) on 2026-12-18, each point as recommended. The default mode is `strict`, which stops the sender after holdover.

The lead updated the [adapter contract](../../adapter-contract.md) first. Two builders then built the adapter side (N1) and the node side (N2) in parallel, each test shown failing before its change. Two read-only challenger passes found no error in the rule tables or the locking, and these changes followed from them:

- The clock worker tries again once a second while the sender doesn't answer or a command fails, and logs a fault when it changes and when it clears. Before, it gave up until the next clock change.
- The fallback pull limit applies only while the clock is invalid, as the design table says.
- A sender that isn't enabled but still sends, as after a start whose reply was lost, gets a stop.
- A failed sender change puts the old destination back also when the control socket fails (issue 25).
- Offline only: the modes aren't proven on the boards. L1 in both modes on both boards waits for a release with these changes.

### Release of `f8cf5d9` on both boards

A local build of `f8cf5d9` (`34a5b55a…`, 642 files in the manifest) went onto both boards with `image.yml` and then `device.yml`. Neither had a failed task. Both gateways came up with 0 restarts, and the Pi 4 loaded the patched analog driver again. ptp4l runs with `syncReceiptTimeout 3` and `utc_offset 37`. The saved state brought back each sender and receiver. After the sender off and on in the NMOS controller, each Pi received the other's stream at 125 µs.

### L1: clock modes on both boards

Eight runs of 290 s, as the [WP-N live table](../clock-modes-design.md#live-l1-per-mode-lead-only-after-n0-n1-and-n2) sets out: both modes, each board as sender, at 125 µs and 1 ms, with the other board capturing. Each mode or packet time change was a gateway restart followed by the sender off and on in the NMOS controller.

| Part | Strict (4 runs) | Fallback (4 runs) |
| --- | --- | --- |
| 45 s block | Pass: `holdover` 1.1 to 2.1 s after the block, `valid` 2.1 to 4.1 s after the return, offset under 250 µs from then on, SDP version unchanged | Pass: the same |
| 90 s block | Pass: `invalid` 60 to 61 s into holdover, the last packet in the same second; `enabled` and `master_enable` stayed true; packets again 11.7 to 16.8 s after the return, with the same SSRC and the next sequence number; SDP version unchanged | Pass: no stop and no SSRC change. `localmac` and a higher SDP version in the same second as `invalid`, source `clk0` at the next 5 s read; `ptp`, a higher version and `clk1` 11 to 15 s after the return |
| Sync only, 10 s | ptp4l left `SLAVE` about 3.5 s after the block and the clock went to `holdover` 3.9 to 4.1 s after it, then `valid` again; no stop. Slower than the 2 s in the table | The same, 3.9 to 4.7 s |
| Whole run | Pass: ptp4l stayed in servo state `s2`, with no step | Pass: the same |
| Gap rule at 125 µs | One gap of 1.1 ms (Pi 3 sending, in holdover) | Pass: no gap |
| Gap rule at 1 ms | Fail: gaps of 3.3 to 4.2 ms, 3 on the Pi 3 and none on the Pi 4 (issue 26) | Fail: gaps of 3.1 to 5.0 ms, 9 on the Pi 3 and 1 on the Pi 4 (issue 26) |

- Drift: the first offset after the 90 s block was at most 345 µs on the Pi 3 and 148 µs on the Pi 4, about 3.8 and 1.6 µs/s. A 60 s holdover therefore ends with an offset of about 0.23 ms at most, and a 30 s one at about 0.12 ms. None of the runs came near the 1 ms pull limit, so it didn't trigger, as expected.
- Pull-in: ptp4l's frequency moved at most 73 ppm from its value before the blocks on the Pi 3, and 29 ppm on the Pi 4.
- The 1 ms gaps fall in every clock state, so the clock modes don't cause them. A 120 s capture at the Pi 3's own output showed one 3.0 ms gap there, so at least that one began on the sending board.
- The captures on the Pi 3 saw 40 to 76 pairs of the Pi 4's packets swapped at 125 µs. A 20 s capture at the Pi 4's output had none of 159,078 packets out of order, while the Pi 3 saw 1, so the swaps happen on the Pi 3's receive path.
- Issue 22: ptp4l now notices a loss of Sync alone. It takes about 3.5 s, not three of the grandmaster's 125 ms intervals. This fits ptp4l timing the 3 missed Syncs in its own configured sync interval, 1 s by default; that reading isn't checked in its source. Holdover goes on sending in both modes, so the delay only freezes the offset for those seconds.
- Crosspoint's stored SDP after the fallback switch wasn't recorded.
- Afterwards both boards went back to their settings from before the release: `strict` (the default) and 125 µs.

## Third day (2026-12-19): fresh cards

Both boards got a fresh card with the Raspberry Pi OS Lite 64-bit reference image of 2026-12-18, set up with Raspberry Pi Imager. Both run kernel 6.18.65+rpt-rpi-v8 and the stable firmware `a8698392`.

### Step 1: install from the README and the playbooks

- The AirPlay build of the README (standalone steps 1 to 3) passed on both boards.
- Release `4dc17eef` (commit `4a17d8d`) failed on the fresh cards. The gateway stopped at its start check because `systemd-timesyncd` ran, and it reached the start limit (issue 27). The image starts `systemd-timesyncd`; the old cards had it turned off by hand. The base role now masks it (`d2535a3`), which takes effect at the boot that a first install needs anyway.
- Both cards were written with the same host name in Imager, so Avahi reported a name conflict and the node published the same host on both (issue 28). The device role now names the host `rpi-airplay-<suffix>` (`8466bd6`). Where Imager set the card up, cloud-init rewrites `/etc/hosts` at each boot in its own form, so the role leaves a loopback line that already names the host alone (`17c3440`). The name now also holds the board's generation, `rpi3-airplay-<suffix>` or `rpi4-airplay-<suffix>` (`8b27f59`). On both boards the device playbook renamed the host, and after a reboot both playbooks changed nothing on a second pass. The identity check then passed all 19 checks on both boards, after a fix to the check itself (issue 31, `89e7981`). Both streams came back through the same controller connections.
- Release `bcab857d` (commit `d2535a3`) went onto both boards with the playbooks of `17c3440`. The later commits change only the playbooks. Both gateways came up with 0 restarts, and the Pi 4 loaded the patched analog driver.
- `image.yml` and `device.yml` ran a second time with no change on either board, also after a reboot.
- The node's IDs come from `/etc/machine-id`, so the fresh cards have new ones. The NMOS controller listed each board as a new device and kept the old devices as stale entries. Each sender went on, and each receiver was connected to the other board's sender, in the controller. Both senders were then set to 125 µs.

### S0, S2 and the cold reboot

| Test | Pi 3 | Pi 4 |
| --- | --- | --- |
| S0 state | Pass: throttle `0x0`, governor `performance`, tracer `nop`, the four units active, no failed unit, 1200 MHz, 59.1 °C | Pass: the same, 1800 MHz, 49.6 °C |
| S2 idle receiver, 125 µs | Pass: no lost, late, underrun, slip or resync after the first 15 s; graph cycle at most 10.73 ms; pre-buffer at least 11.8 ms; no sink xrun | Pass: the same; graph cycle at most 10.22 ms; pre-buffer at least 11.0 ms |
| Cold reboot | Pass: node, device, sender, receiver, flow, IS-08 and mDNS records the same before and after; gateway active 162 s after the reboot command, 0 restarts | Pass: the same. Active at the first check, which came after the Pi 3's, 163 s after the command; after earlier boots of this card the gateway was up about 76 s after boot |

- S0: with the release's library folders on the path, `ldd` finds every library except those of 9 PipeWire plugin files that the gateway never loads: the 8 of issue 14, and `client-node`, which needs another module from the module folder.
- After a boot the Pi 3 reaches PTP lock 114 to 162 s in, because ptp4l gets its first delay response only 50 to 98 s after it picks the grandmaster (issue 29). The Pi 4 gets it within 2 s. After a ptp4l restart without a boot, the Pi 3 got it within 1.5 s.
- At boot each receiver refused the stored connection with 400 until its own clock was valid, because the SDP names a PTP clock. The node's next try succeeded. This is the designed behavior.

### ER-08 on the release

| Test | Result |
| --- | --- |
| L1 strict, 125 µs, Pi 3 sending | Pass. Both 90 s blocks stopped the sender after 31.0 s and 30.1 s of holdover, the 30 s that `4a17d8d` set. Packets came again 11.9 and 11.6 s after each return, with the same SDP version. The Sync-only block went to holdover 3.9 s in and back to valid after the return, with no stop |
| L3, grandmaster ptp4l restart | Pass on both boards. The restart took 0.6 s. Neither board changed its clock state or ptp4l port state, and neither sender stopped. The SDP version stayed, and the offset stayed within 108 µs on the Pi 3 and 29 µs on the Pi 4 |
| Second ptp4l crash on the Pi 3 (`kill -9`) | Pass. The gateway stopped with ptp4l. systemd started ptp4l again 7 s later, and it reached `SLAVE` 37 s after that. The gateway started 23 s later, and packets came again 79.8 s after the kill. The first crash took 66 s |

- The receiving Pi 4 saw 29 gaps of 1.1 to 4.1 ms in the L1 run; on 2026-12-18 the same run had 1. A capture on all four ends showed the Pi 3's Ethernet traffic stalling for 1 to 3.5 ms in both directions at once, every few seconds, while neither sender's own capture had a gap (issue 30). No packet was lost, and S2 passed.

### S8 soak

Both boards ran 2 hours at once at 125 µs, each receiving the other's stream, with 7 counter checks and a 5-minute capture every 20 minutes. Both pass: no packet lost, no sink xrun, no restart, no throttle flag. The owner accepts occasional small drops for the initial release, so slips and resyncs are reported, not failures.

| | Pi 3 | Pi 4 |
|---|---|---|
| Packets received | 57.6 million, 0 lost, 0 late | 57.6 million, 0 lost, 0 late |
| Packets later than 500 µs | 1 | 1 |
| Reorders | 2,030 | 0 |
| Underruns, slips, resyncs added | 0, 2, 0 | 0, 13, 11 |
| Largest slip | 51 frames | 225 frames |
| Largest cycle, smallest pre-buffer | 10.58 ms, 11.8 ms | 10.24 ms, 11.1 ms |
| Sink xruns, restarts | 0, 0 | 0, 0 |
| Highest temperature, lowest clock | 62.8 °C, 1200 MHz | 51.1 °C, 1800 MHz |

- The Pi 4's slips and resyncs stayed flat for the first 20 minutes, then rose by about 3 resyncs every 20 minutes. This matches the Pi 4 graph stall of issue 19, which waits for Raspberry Pi's stable firmware.
- The six captures show 0 to 11 gaps of 1 ms or more on the Pi 3, the largest 3.59 ms, and 0 to 19 on the Pi 4, the largest 4.16 ms. The last two captures had no gaps on either board. Both boards saw one burst of about 820 packets at the same moment, so it came from the network or the grandmaster, not from a board.
- The Pi 3's reorders match issue 30. The Pi 4 saw almost none.

### Issue 26: the sender's priority at 1 ms

At 1 ms the runner started the send loop and pw-cat in the normal scheduling class; only shorter
packet times got SCHED_FIFO 10. The sender's own log showed wake-ups up to 9.2 ms late at 1 ms on
the Pi 3, against 0.3 ms at 125 µs on the Pi 4. A late wake-up sends the missed packets back to
back, which is the 3 to 5 ms gap. Both now run at FIFO 10 at every packet time (`4f03710`), with a
runner test that failed before the change.

Release `00a328f1` (commit `4f03710`) went onto the Pi 3 with both playbooks; the Pi 4 stays on
`bcab857d`, whose sender ran at 125 µs. One 290 s run with the Pi 3 sending at 1 ms, captured on
both boards at once:

| | Pi 3 output | Pi 4 input |
| --- | --- | --- |
| Packets | 289,900 | 289,891 |
| Gaps of 1.5 ms or more | 0 | 0 |
| Sender wake-ups more than 2 ms late, largest lateness | 0, 0.40 ms | |

The gap rule passes at 1 ms on the Pi 3. The Pi 4 gets the change with the next release on both
boards. During the run the Pi 4's receiver, set up for 125 µs, refused the 1 ms packets as
designed, with no loss. Both boards were then back at 125 µs, each receiving the other.

### Steps that wait

- Step 4, ER-09: the stock and patched driver trials on the Pi 4 wait for Raspberry Pi's next stable firmware, with issues 19 and 20. The owner keeps the release and wave 4 on stable firmware only (2026-12-18), so the firmware test build stays evidence.
- Step 7, the D3 layout: moved to the appliance image ([WP-I](../appliance-decisions.md)), which makes that layout.

## Open

- Issue 19: on the Pi 4, one graph cycle of about 19.5 ms every 31 to 60 s, each time with a resync. It shows on an idle receiver at 125 µs, so the S5 and S6 failures are probably the same stall and not caused by the connect. It wasn't present in every run: S2 passed on the starting release and on the fresh card. It waits for Raspberry Pi's next stable firmware.
- Issue 20: a Raspberry Pi engineer thinks the driver's short and flagged completions come from the firmware, and sent a test build. It waits for that fix in a stable firmware, as does ER-09.
- Issue 21: closed. The S4 tool (`c0b1f6c`) judges the ratio as 60 s averages; all four logs of 2026-12-16 pass, and the Pi 4's 125 µs run has a largest single line of 718 ppm.
- Issue 22: fixed on the boards. The owner accepted the detection time on 2026-12-18: the WP-N table now allows 5 s, and ptp4l's own 1 s sync interval is confirmed in linuxptp's source as the cause.
- Issue 26: closed. The sender and pw-cat run at SCHED_FIFO 10 at 1 ms too (`4f03710`); the 1 ms gap rule passes on the Pi 3.
- Issue 29: after a boot the Pi 3 waits 50 to 98 s for its first PTP delay response.
- Issue 30: the Pi 3's Ethernet traffic stalls for 1 to 3.5 ms every few seconds on the fresh card.
- Issue 14: unused plugins in the release.
