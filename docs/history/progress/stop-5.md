# Review stop 5: wave 4

[Work order](../work-order.md) · [Wave 4 results](wave-4.md) · [WP-N clock modes](../clock-modes-design.md) · [WP-I appliance image](../appliance-decisions.md) · [Stop 4](stop-4.md)

Status: wave 4 ran on 2026-12-16, 2026-12-18 and 2026-12-19, on a Raspberry Pi 3 and a Pi 4 that each receive the other's stream. The last day reinstalled both boards from fresh cards with the playbooks and release `bcab857d`. Steps 1, 2, 3, 5 and 6 are done. Step 4 (ER-09) waits for Raspberry Pi's next stable firmware, and step 7 moved to the appliance image. The exit gate isn't met: the Pi 4 fails the connect tests at 125 µs (issue 19), which waits for the same firmware. Every commit below is on the owner's Forgejo preview, and nothing goes to GitHub before the owner says so.

## Commits

| Commits | What they do |
| --- | --- |
| `c493646`, `185ab07`, `671f0bf`, `463d5d7`, `3d515c0` | Settings the boards were tested with: the sink settings per driver, the performance governor through a udev rule, the C receiver by default, 125 µs packets accepted by default. |
| `d9e3e20`, `cea0eb4`, `c0b1f6c` | The acceptance tools on an installed release, the release limits of the PTP and load checks, and the S4 ratio judged as 60 s averages (issue 21). |
| `d920d3e`, `4c9b92f`, `514f3eb` | The network: ARP answers only for an interface's own address, and receive batching off on the Pi 3's USB Ethernet chip. |
| `25cca79`, `f205a5c`, `d2535a3` | The clock at start: wait out the first clock step after a boot, leave the slave state when Sync stops, write the UTC offset, and mask `systemd-timesyncd`. |
| `b16033f`, `60a6c6d`, `dbb2f96`, `a96d4da`, `b0d3016`, `4a17d8d` | WP-N: the sender follows the clock in a `strict` or a `fallback` mode, with 30 s of holdover. |
| `4f03710` | The sender and pw-cat run at SCHED_FIFO 10 at 1 ms too (issue 26). |
| `27af071`, `f94116f` | Fixes from the fault tests: the saved state leaves out the sender's source port, and a capture that doesn't start names the cause. |
| `8466bd6`, `17c3440`, `8b27f59`, `89e7981` | The device role names the host after the gateway, with the board's generation (`rpi3-airplay-<id>`), and leaves cloud-init's loopback line alone. The identity check reads the AirPlay name only from a setting (issue 31). |
| `ff10627`, `9a28871`, `4e86bfa`, `ebe487d`, `69905e9`, `a8a191b`, `725f974`, `f8cf5d9`, `123c227`, `b5355c5`, and this note | The owner's stop 4 decisions, the results of each day, the clock mode design and docs, and the decisions for the appliance image. |

## Results against the exit gate

| Gate | State |
| --- | --- |
| Every major finding is fixed with a test, or has a written decision | Met for the wave 4 bugs that the code can fix: issues 12, 13, 15 to 18, 22 to 28 and 31 are closed, each with a test. Open: 19 and 20 wait for Raspberry Pi's firmware (owner, 2026-12-18), and 14, 29 and 30 have the owner's decisions of 2026-12-20 (below). |
| The wave 4 checks pass on both boards | Not met. The Pi 4 fails S5 and S6 at 125 µs and S6 at 1 ms, and S2 now and then (issue 19). L1's gap rule at 1 ms passes on the Pi 3 after the fix for issue 26; the Pi 4 gets it with the next release. Everything else passes, as the table below shows. |
| The release manifest matches what runs on each board | Met. The release check accepted `bcab857d` on both fresh cards, and `current` points at it. |

| Step | Pi 3 | Pi 4 |
| --- | --- | --- |
| 1. Fresh card, playbooks twice | Pass on `bcab857d`, after the fixes for issues 27 and 28 | Pass, the same |
| 2. S0 to S6, both packet times | Pass at both packet times (2026-12-16), S1 after receive batching went off; S0 and S2 again on the fresh card | Fail: S5 and S6 at 125 µs, S6 at 1 ms, and S2 twice on the first new release (issue 19). S0, S1, S3 and S4 pass; S2 passed on the starting release and again on the fresh card, with S0 |
| 3. Fault tests | Pass on 2026-12-18 after issues 23 and 24; the cold reboot again on the fresh card | Pass, the same |
| 4. ER-09 driver trials | Not for the Pi 3 | Waits for the stable firmware (issues 19 and 20) |
| 5. ER-08 clock tests | Pass: L1 in both modes and packet times, the 1 ms gap rule after the fix for issue 26; L1 strict at 125 µs on the fresh card; L3; two ptp4l crashes | Pass: the same, with L3 and one ptp4l crash; the 1 ms gap rule waits for the next release |
| 6. S8 soak, 2 hours at 125 µs | Pass: 0 lost, 0 xruns, 0 restarts, 62.8 °C; 2 slips | Pass: 0 lost, 0 xruns, 0 restarts, 51.1 °C; 13 slips and 11 resyncs (issue 19) |
| 7. D3 layout | Moved to WP-I | Moved to WP-I |

## Owner rules during the wave

- Streams, senders and IS-08 routes on the Pis go only through the NMOS controller (2026-12-14).
- The Pi 4 must reach the same lowest latency as the Pi 3 (2026-12-14).
- The release and wave 4 run on the stable firmware only. The firmware test build is evidence, not a target (2026-12-18).
- WP-N: the owner settled N-D1 to N-D10 as recommended, then set the holdover to 30 s and the Sync-only limit to 5 s (2026-12-18).
- S4 judges the rate ratio as 60 s averages (2026-12-18).
- The appliance image gets an always-on Wi-Fi access point with a setup page and no root login (2026-12-19, [WP-I](../appliance-decisions.md)).
- S8 runs 2 hours on both boards at once at 125 µs (2026-12-19).
- For the initial release, occasional small drops pass the gate: receiver slips and resyncs are reported, not failures. S8 fails on packet loss, sink xruns, restarts, a throttle flag or 80 °C. A later release is judged again (2026-12-19).
- Wave 4 runs on `bcab857d`, which is `4dc17eef` with the fixes for issues 27 and 28, in place of `4dc17eef` (2026-12-19).
- The gateway name holds the board's generation, such as `rpi3-airplay-<id>` (2026-12-19).

## Not proven

- ER-09 and the Pi 4's 125 µs connects, until a stable firmware has Raspberry Pi's fix.
- Settings and identity across reboots on the D3 layout, which WP-I builds.
- The release workflow and its signed provenance on GitHub; the releases so far are local builds.
- Why the Pi 3 waits for its first PTP delay response after a boot (issue 29), and what stalls its Ethernet on the fresh card (issue 30).

## Decisions for the owner

The owner decided on 2026-12-19: points 1, 2, 3 and 5 as the lead recommends. For point 4, the lead
cleans up the stale devices; the controller offers no delete for NMOS devices, so the lead hid the
four stale entries, the old cards' devices and the same boards under their old names.

1. **Release or rework.** The open failures wait for the firmware, not for code. The lead recommends keeping the release tag until the stable firmware fixes issues 19 and 20, then running ER-09 and S5 and S6 on the Pi 4 again. WP-I can start meanwhile, because the appliance image is the release that people install.
2. **Issue 30 and the always-on access point.** The Pi 3's Ethernet stalls grew from 1 to 29 per run between the old and the fresh card, and the Pi 3's Wi-Fi is now connected. WP-I keeps Wi-Fi on at all times. The lead recommends one 5-minute capture with the Pi 3's Wi-Fi off before WP-I, to see whether the radio causes the stalls. That changes a network interface, so it needs the owner's go.
3. **Issue 29.** It delays only the first lock after a boot. The lead recommends one capture at boot on the Pi 3 and the grandmaster, to see whether the first delay requests leave the Pi 3.
4. **Stale devices in the NMOS controller.** The old cards' devices stay listed next to the new ones. The lead recommends that the owner remove those two devices in the controller; the lead doesn't touch the controller's devices.
5. **GitHub.** The lead recommends no GitHub push until the owner has read this preview.

## Decisions on issues 14, 29 and 30

The owner decided on 2026-12-20, each as the lead recommended:

- **Issue 14** (PipeWire plugins whose libraries a board doesn't have): accepted as known. The
  gateway loads none of the eight plugins, and every library of what it loads resolves. No code
  change for the first release.
- **Issue 29** (the Pi 3's first PTP delay response after a boot): a boot capture on the Pi 3 and
  the grandmaster didn't reproduce it. The grandmaster answered every delay request, and the first
  response came 0.07 s after ptp4l chose the grandmaster. The 37 s to SLAVE is ptp4l measuring the
  clock's frequency, and the gateway was ready 87 s after kernel start. The Pi 4 was off the network
  during that boot. A second boot, with the Pi 4 sending, got its first response 0.55 s after that,
  so the issue closed as not reproduced.
- **Issue 30** (the Pi 3's Ethernet stalls): no more tests with the Pi 3's Wi-Fi as a client. The
  appliance runs Wi-Fi as an access point (I-3), so the issue stays open, and the WP-I board tests
  (I-7) measure the stalls with the access point on.

## Next

WP-I, the appliance image. The release tag waits for the stable firmware.
