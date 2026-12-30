# Review stop 3: wave 2

[Work order](../work-order.md) · [Parked items](../parked.md) · [Adapter contract](../../adapter-contract.md) · [Stop 2](stop-2.md)

Status: wave 2 is complete. The adapter, the node and the build scripts follow the written contract, and every suite passes. The owner's decisions are at the end of this note. Nothing touched a Pi. Every commit below is on the owner's Forgejo preview, and nothing goes to GitHub before the owner says so.

## Commits

| Commit | What it does |
| --- | --- |
| Write down the adapter contract for wave 2 | `docs/review/adapter-contract.md`, the contract the owner approved at stop 2. |
| Build every artifact from pinned sources and record its checksums | WP-F1. |
| Make the adapter follow the written contract | WP-D, with the challenger's points. |
| Make the node follow the contract and keep its saved setup | WP-E, with the challenger's points. |
| Record review stop 3 | This note, the work order's status, the P-14 row that the parked list was missing, and P-36, which the owner parked. |

## Packages

| Package | Agent | Result | Independent review | Production lines against budget |
| --- | --- | --- | --- | --- |
| WP-D adapter and route | Opus 5.5, High | The clock rules live in `nmos/ptp_clock.py`: valid after ten good polls from one grandmaster, holdover when the port leaves SLAVE, invalid after 60 s of holdover, three polls over the limit, or another grandmaster or UTC offset. The status is one snapshot with the SDP inside it. A sender start needs a valid clock and sends `start U G`, and a start that fails puts the old destination back. The status reports the sender's own source port. A receiver change checks everything first, passes the source, payload type and graph cycle to `rtp_rx`, and counts as ready only when its own process owns the `rtp-rx` node and the route script linked it. Otherwise the old receiver starts again. The route script reads the links back, records the desired and the applied route apart, and fails when it can't list the links. A status request never waits for a change. | Challenger (Fable 5.2, High): 1 blocking, 6 should fix, 6 nits. See [Independent review](#independent-review). | +733, −301 against about 400, of which the review's points are +39, −4. See below. |
| WP-E node | Opus 5.5, High | The node takes the SDP from the status, so the transport file and the clocks come from one snapshot, and the source keeps the PTP clock in holdover. It publishes the sender's bound source port. The IS-08 map and the saved route follow `route.desired`. Each saved item stays pending until an activation of that endpoint succeeds, from the replay or from an operator, and the replay tries it every 5 s with no deadline. Meanwhile the state file keeps the saved value. The `aes67_*` settings are read once, and a packet time or poll time that the node can't use stops it with an error that names the setting. The constraint sets name the tested profile. | Challenger (Fable 5.2, High): 0 blocking, 2 should fix, 9 nits. See [Independent review](#independent-review). | +532, −467 against about 400. About 310 of those lines move code without changing it. See below. |
| WP-F1 reproducible builds | Sonnet 5.5, High | shairport-sync, `nqptp` and nmos-cpp are pinned by full commit hash in `scripts/build-common.sh`. Every build starts from a fresh checkout or a checked one, and stops on a rejected patch, fuzz or a patch that is already applied. The AirPlay build applies the volume patch and replaces the installed AirPlay only after both programs built. The PipeWire build runs both of its parts. The driver build takes the kernel commit and the patch as required arguments and records their checksums. `release/build.sh` builds `rtp_rx`, the sender and the node in the build image and writes `manifest.json`. | No challenger in the plan. The lead read every line and cut two helpers. | +456, −121 against about 400. See below. |

**WP-D is over budget.** It covers the adapter parts of six findings. Most of the churn in `adapter.py` comes from splitting the long receiver, sender and status functions, so whole functions show as replaced. The file grew by about 140 lines. The new clock module adds 132, the route read-back 67 and the mock 51. The lead found nothing to cut that the contract doesn't ask for.

**WP-E is over budget.** It covers the node parts of seven findings and the node side of the WP-D review's blocking point. About 310 of its changed lines move code without changing it: the poller, the start and the replay are split into functions, so whole blocks show as removed and added. The rest, about +370 and −320, is mostly the replay with its pending items, the settings struct and its checks, and the status, clock and label changes. The two longest functions stay as they are (P-34), because splitting them would move about 300 more lines.

**WP-F1 is over budget.** About 160 of its lines rewrite the PipeWire builder: its second part existed only as comments, and it becomes real steps, in functions, with the long lines wrapped. The rest is the shared helper (39), the release build (91 after the lead's trim) and its schema (39).

## Independent review

A challenger (Fable 5.2, High, read-only) reviewed the WP-D and WP-E commits. It saw the code, the findings, the contract and the commit messages, whose claims it was asked to check, and not the lead's view.

**WP-D: 1 blocking, 6 should fix, 6 nits.**

| Point | What the lead did |
| --- | --- |
| Blocking: a status request no longer waits for a change, so during a receiver replacement it shows no receiver. The node mirrors a stop when the adapter shows the receiver inactive, and its generation check lets through a status read inside its own change. After a failed replacement, the old stream played again while IS-05 showed the receiver as off. | The contract now says that a status taken during a change shows that moment, and that the node skips a status it read while one of its own changes ran. The mock got a control that shows no receiver for a while during the next activation. On the node side, the point turned out much narrower than it looked. nmos-cpp runs every activation with the model's write lock held, and the poller waits for that lock before it reads the next status and before it applies one. So a status read in the middle of a change came from a poll that had read the generation before the change raised it, and the poller skipped it. One window was left: an activation that took the lock between the poller's release of the lock and its read of the generation. WP-E closes it by reading the generation before the release. A node test replaces a receiver with the mock's control, and the receiver stays active in IS-05. That test passes on the node before WP-E too, so it guards the behavior and doesn't prove the fix. No test reaches the window. |
| The route check passed when PipeWire didn't answer, because every list was empty. | Fixed: the check fails and records `unknown`. A test fails without the fix. |
| The runner checks only for `adapter.py`, not for the new `ptp_clock.py`, and goes on when the adapter never answers. | Not changed here. The runner belongs to the installer work in wave 3, which installs both files and owns the readiness check (ER-02). |
| Five changes to the clock rules passed every clock test. | Five cases added. Each one fails on the rules with its rule removed. |
| No test for a route whose stream is missing, for a refused roll-back, for a receiver the route can't link, or for a sender that sends nothing. | Tests added for each. The last one also showed that a failed start left the sender on the new destination, while the status named the old one. Fixed: the old destination goes back. |
| Nits: the mock accepted a start with another UTC offset while it sent; P-26 gave the wrong reason; `adapter.py` is over 500 lines; small points in the route script and the tests. | The mock refuses that start, as the sender does. P-26 is corrected. The receiver code's move to its own file is parked (P-28), and so is a session that starts between a route change and its check (P-29). The rest is fixed. |

**WP-E: 0 blocking, 2 should fix, 9 nits.** The challenger checked the lock and handler claims against the nmos-cpp source and found them to hold, along with the kept behavior, the contract and the test count.

| Point | What the lead did |
| --- | --- |
| Should fix: the replay reads its pending flag without the model lock, so a replay try could queue behind an operator's change of a few seconds and then win. P-31 called the window a few milliseconds. | Partly right. The sequence it gives can't happen: the replay's wait between tries takes the model lock again before it returns, so the replay never checks while an activation runs. Two windows are left: right after the node's API first answers, and within one round of tries while the replay's request for an earlier item runs. P-31 now names both. |
| Should fix: an item that is refused for good costs more than a log line. A route try runs the route script twice and raises the IS-08 device version, which sends the registry an update, and a receiver that fails its readiness check holds the node's APIs for up to 5 s. | P-32 now lists these costs. Only the clock's 409 is a normal refusal after a start, so the lead recommends leaving the rest parked. |
| Nits: the code and the commit message said that every change goes through one helper, though the start-up stop of a stale stream doesn't; the saved-route test waited 65 s, though the node before the change fails it within a second; the README's total time was stale. | Fixed. The test now waits for two refused tries, 5 s apart, and still fails on the node before the change. |
| Nits: the poller, the node thread and the IS-08 callback are 47 to 51 lines; a sender that doesn't answer when the node starts shows source port 5004. | Parked: P-34 now names the three functions, and P-35 is the port. |
| Nits: a setting of the wrong JSON type stops the node with an error that doesn't name the setting; a board may still list 250 µs in `aes67_receiver_ptimes_us`, as the old comment's example did; the sender's description names ST 2110-30 and AES67; a long string in `insert_default_settings`. | Not changed. A wrong type still stops the node, the clear failure that the scope guard asks for. The boards' settings are on the list under [Not proven](#not-proven). The sender's description names the format it sends, and ER-07 is about the receiver claim. WP-E doesn't change the long string; it comes from the formatting commit. |

## Tests

At stop 2, `tests/run-all.sh` ran 167 tests in six suites, and 172 when wave 2 started, after the board fixes that followed stop 2. It now runs 238 tests in seven suites, and all pass: `format` 9, `tools` 115, `rtp_rx` 24, `sender` 14, `adapter` 47, `node` 16 and the new `build` 13. The full run takes about 4 minutes.

Each fix sits next to a test that fails without it:

| Tests | Run against | Result there |
| --- | --- | --- |
| Build suite | The scripts before wave 2 | All 13 fail: a reused nmos-cpp clone at another commit or with local changes builds; the PipeWire build goes on after a rejected patch, a patch that needs fuzz and one that is already applied; a failed AirPlay build has already removed the apt package; the driver build takes no patch argument and fetches a branch; there is no release build or manifest. |
| Clock rules | The adapter before wave 2 | The module doesn't exist. Its cases step through settle, holdover, recovery and the three ways to become invalid. Five of them also fail on a version of the rules with one rule removed: the settle and over-limit counts must come in a row, among others. |
| Receiver tests | The adapter before wave 2 | The C receiver got no `--source`; a source that conflicts with the source filter and a filter with two senders were accepted; a replacement that exited at once and one whose `rtp-rx` node belonged to another process counted as ready, so the old stream was gone and the answer was 200; when the old receiver couldn't start again, nothing said so. |
| Route tests | The route script before wave 2 | With one link refused, it printed `route=rx`, wrote `rx` to the route file, and only one channel was linked. With no answer from PipeWire, the first version of the read-back passed. |
| Lock test | The adapter before wave 2 | A status request waited 2.5 s for a slow route change. |
| Sender tests | The adapter before wave 2 | The SDP published the destination port 5006 as the source port, where the sender's socket was bound to 40000. In the first version of the change, a start that failed its packet check left the sender on the new destination. |
| Node tests | The node before WP-E, against the wave 2 mock | 10 of the 12 new tests fail. The transport file stays empty, also after a new grandmaster, because the node asks for the SDP request that the adapter dropped. In holdover the source names `clk0`. A route set on the gateway doesn't reach the IS-08 map. Within a second, the state file holds the adapter's route instead of the saved one, because the IS-08 answer of 200 counts as success. An operator's stop doesn't end the sender replay, which starts the sender once the clock is valid. The node keeps running with a receiver packet time of 250 µs, a sender packet time of 500 µs or a poll time of 0. The constraint sets name ST 2110-30 Level A. |
| Node tests that pass there too | The same | The bound source port, because the node already copied it. A receiver that stays active while the adapter replaces it, because the poller already waits for the model lock while an activation runs. The window that WP-E closes in the poller is a few instructions wide, and no test reaches it. |

## Findings

The code parts of these findings are done offline. None counts as closed until the board checks in wave 4 pass.

| Finding | Done in wave 2 | Still open |
| --- | --- | --- |
| ER-03 sender socket state | The adapter and the node publish the port of the sender's own socket. | A board check of the source port on the wire. |
| ER-04 receiver input | The adapter passes the source and payload type from the SDP to `rtp_rx`. | The stock engine has no such filters. Two cases are parked from wave 1. |
| ER-05 failed changes | A failed receiver change brings back the old one, and a failed route change applies the previous route. Both answer 500, and the node leaves IS-05 as it was. | A real receiver replacement and the timing of `pw-link -l` on a board. |
| ER-07 receiver claim | The node's constraint sets name the tested profile, stereo L24 at 48 kHz, 1 ms or 125 µs, multicast, and no ST 2110-30 level. | The documents (WP-G). |
| ER-08 clock | The adapter's clock states and generations, and the SDP in the status. The node takes the SDP from that one snapshot, and its source keeps the PTP clock in holdover. | The clock-driven stop and restart of a running sender (see decision 2). The 60 s and 15 s times are provisional until a board run measures them. |
| ER-10 build artifacts | Pinned sources, failing patches, the manifest. | A real build on each board. Eight build cases are parked, P-15 to P-22. |
| ER-11 saved state | The node keeps each saved item until it's applied, and replays it with no deadline. | The runner's state save, the clock stamp and the PTP clean-up (WP-F2). |
| ER-12 settings | The node reads its settings once and stops on a value it can't use. Its receiver packet times are the two that the adapter plays. | The runner's settings file, the identity values, and a saved group after an address change (P-33). |
| ER-13 callback bounds | The adapter passes the graph cycle to `rtp_rx`. | None in code. |
| ER-15 lifecycle code | The adapter's and the node's long functions are split where the packages changed them. | Five node functions still over about 40 lines (P-34). |

## Parked items

Added in wave 2, all in the [parked list](../parked.md):
- P-15 to P-22 from the builds: the `sed` step in the PipeWire build, `meson` without a version, a second copy of the nmos-cpp pin, unpinned packages in the container scripts, the PipeWire version `rtp_rx` links against, what the manifest leaves out, patches that apply with an offset, and no default kernel commit.
- P-23 to P-27 from the adapter: the clock values read once per sender start, a hanging `pw-dump`, the settle limit as a constant, a route script past its timeout, and the receiver log that nothing rotates.
- P-28 and P-29 from the adapter review: the receiver code's own file, and an AirPlay session that starts during a route check.
- P-30 to P-34 from the node: an SDP change outside an activation that doesn't raise the sender's version, a replay that races an operator's request, an item that is refused for good, a saved group after an address change, and the long functions.
- P-35 from the node review: a sender that doesn't answer when the node starts shows the default source port.
- P-36, which the owner parked during the wave: a 5 ms graph cycle with a 10 ms sink buffer, on both boards or neither.

P-32 now also says what a try that is refused for good costs. The owner may want the replay to slow down for refusals other than the clock's 409.

This note also adds the row for P-14, pinned Debian packages in the test image. Stop 2 listed it, and the Codex prompts of that stop record the choice, but the row was never written.

## Not proven

These need a board, which wave 2 didn't touch:
- That `pw-dump` shows the receiver's process ID as the `pipewire.sec.pid` of the client that owns the `rtp-rx` node, for both receiver engines.
- That `pw-link -l` shows a new link as soon as `pw-link` returns, and that the gateway user can replace `run/route-applied` after root wrote it.
- The real `pmc` output with all five datasets, on both boards, and the holdover and recovery times. `pmc` waits only about 100 ms after its last request, so under load one late reply makes a failed poll: a second of holdover, during which a sender start gets 409.
- A real receiver replacement: the gap, the old stream coming back, and the node's IS-05 state while its poller runs.
- The node's transport file after a real sender start, in holdover and after a grandmaster change.
- The sender replay after a reboot: 409 until the clock is valid, then a start within the 5 s retry.
- `route.desired` from the real route script, and a route that the session hook applies showing in IS-08.
- What the runner or systemd does when the node exits with status 1 on a bad setting. A restart in a loop is possible; the installer work (WP-F2) owns the unit.
- NMOS Crosspoint with the new constraint set labels, and with the PTP clock in holdover.
- The node's 20 s wait for a change against real failure times.
- The `aes67_receiver_ptimes_us` value on both boards. The old comment gave `1000,250,125` as its example, and the node now stops on a list with 250 in it.
- Every build on a real Pi: the PipeWire patches against the real 1.4.2 source, the `sed` step, the driver build, the pinned `apt` download and the node image.

## Decisions for the owner

The owner already decided one point during the wave: a 5 ms graph cycle with a 10 ms sink buffer, which would bring the analog output below 20 ms, is parked as P-36 (2026-12-14). It applies to both boards or neither.

The owner took the decisions below on 2026-12-14, each as the lead recommended.

1. **Package sizes.** WP-D, WP-E and WP-F1 are over their budgets, for the reasons under [Packages](#packages). The lead recommends keeping all three as they are: nothing is left to cut that the findings or the contract don't ask for. **Owner, 2026-12-14:** keep all three as they are.
2. **The clock-driven stop and restart of a running sender.** The clock note stops a running sender when the clock turns invalid, and starts it again once a clock is valid. Wave 2 doesn't build it: a running sender keeps the UTC offset and generation it started with, and status shows both next to `ptp.generation` (P-23). The lead recommends deciding after the `ptp4l` crash test in wave 4, which shows how the clock behaves when PTP fails under a running gateway. **Owner, 2026-12-14:** decide after that test.
3. **Receiver readiness without packets.** The work order asks WP-D to confirm readiness by process identity and arriving audio. The adapter waits for the process and its `rtp-rx` node, not for packets, because IS-05 lets a controller connect a receiver before its sender starts, and a wait for packets would refuse that connection. `receiver.packets` in the status shows whether audio arrives. The lead recommends keeping it so. **Owner, 2026-12-14:** keep it so.
4. **One command in the run script.** WP-D changed the adapter's command line in `scripts/phase5-gateway-run.sh` (kept in the lab archive), a file of WP-F2, to pass `--quantum`. Without it, the C receiver would get the adapter's default graph cycle instead of the runner's. The lead made this call during the wave and asks the owner to confirm it. **Owner, 2026-12-14:** confirmed.
5. **The kernel commit for the Pi 4 driver (P-22).** The driver build takes the raspberrypi/linux commit as a required argument, because nobody recorded which commit the lab built from. The owner decides which commit the Pi 4 release uses. **Owner, 2026-12-14:** the commit of `6.18.65+rpt-rpi-v8`, the Pi 4's kernel, on which the patched driver was tested. The changelog of that kernel package names raspberrypi/linux commit `5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb`. A kernel update on the board means a rebuild.
6. **The retired tone node.** `nmos/tone_adapter.py` (kept in the lab archive) and `nmos/pi4/` (kept in the lab archive) hold the test-tone node of the Pi 4 trials. It follows the contract only for the SDP and the route, and its build script repeats the nmos-cpp pin (P-17). The roadmap asks to keep it available for historical comparisons, and the lab archive already keeps it. The lead recommends removing it from this repository in wave 3. The other choice is to keep it here, marked as historical. **Owner, 2026-12-14:** remove it in wave 3; the lab archive keeps a copy. `nmos/tone_sender.c` (kept in the lab archive) goes with it, because only `tone_adapter.py` starts it.
7. **The start of the installer work.** Wave 3 runs WP-F2 (Ansible and the runner), WP-R1 (the release build) and WP-G (documentation). The lead recommends starting it. WP-F2 must also copy `nmos/ptp_clock.py` next to `nmos/adapter.py`, because the adapter imports it, and its node unit must not restart the node in a loop when the node stops on a setting it can't use. **Owner, 2026-12-14:** start wave 3, with both points.

## Next: wave 3

The installer work (WP-F2), the release build (WP-R1) and the documentation (WP-G) follow, with the points in decision 7. WP-R1 also removes the tone node (decision 6), and the driver build takes the kernel commit of decision 5.
