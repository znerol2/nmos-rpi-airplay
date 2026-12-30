# Review stop 2: wave 1

[Work order](../work-order.md) · [Parked items](../parked.md) · [Stop 1](stop-1.md)

Status: wave 1 is complete, the public repository is ready, and the external review is done. The owner's decisions are at the end of this note. Nothing touched a Pi, and nothing was pushed.

Wave 1 fixes the C receiver, the C sender and the acceptance tools. Before it, the public history was rebuilt from the lab archive, so this repository starts at the review.

## What the repository holds

The owner decided on 2026-12-12 to keep the public repository as small as possible. It holds:
- the gateway code, with its build and install scripts
- the offline tests in `tests/` and the scripts they load
- the release checks that run against the boards (`scripts/phase7` (kept in the lab archive), `scripts/phase8` (kept in the lab archive))
- `README.md`, `LICENSE`, `NOTICE` and `AES67_GATEWAY_PLAN.md` (kept in the lab archive)
- this review in `docs/review/` (kept in the lab archive)

The phase notes, raw results, session handoffs, registry plans, the drafts for upstream projects, and the lab's own test tools and AppleScripts stay in the private lab archive. The owner keeps using them there. Contributors bring their own lab tools: for example, `scripts/phase8/cycles.py` (kept in the lab archive) takes the commands that start and end AirPlay playback from `AIRPLAY_CONNECT` and `AIRPLAY_DISCONNECT`. A link to a file in the archive names the file and ends with "(kept in the lab archive)".

With this note, the tree holds 130 files and about 15,800 lines. The lab holds 859 files.

## Commits

| Commit | What it does |
| --- | --- |
| Import the gateway at the start of the engineering review | The reviewed tree, cut to the scope above, with private values replaced by placeholders. |
| Rename the project and make the README its entry point | README and NOTICE for the public name, and review links that point to the lines of the import commit. |
| Rewrite the code comments in plain language | Comments only, apart from a few user-visible strings. |
| Format the code with clang-format, black and shfmt | Layout only. The three C programs compile to identical object files. |
| Plan automated release builds with provenance | WP-R in the work order. |
| Report the sender's real source address and failed sends | WP-C. |
| Play only the configured stream in the receiver, and fix resync and slip | WP-B. |
| Give the acceptance tools a PASS, FAIL or INVALID verdict | WP-A. |
| Stop relying on lab values that the export replaced | A code default that became a placeholder in the export. |
| Point the README and comments at what the repository holds | Pointers to lab files that the scope cut left behind. |
| Set the sink options in the gateway script through one helper | Four repeated `sed` lines become one helper. The output is unchanged. |
| Record review stop 2 | This note, the work order's status, and the owner's decision on where the repository is published. |

## Packages

| Package | Agent | Result | Independent review | Production lines against budget |
| --- | --- | --- | --- | --- |
| WP-C sender | Opus 5.5, High | The RTP socket is bound to one interface address, and status reports `src_ip`, `src_port`, `send_attempts`, `packets_sent` and `send_errors`. `start U G` sets the UTC offset for the RTP epoch and records the adapter's clock generation. A running stream keeps its offset, and a start with another offset after a stop picks a new SSRC. The control commands live in `phase4-ptp-sender-control.h`. | Challenger (Opus 5.5): the C code is sound. Its 12 points, mostly about tests that depended on timing, were applied. | +255, −110 against about 250. Most removed lines moved into the header. |
| WP-B receiver | Opus 5.5, High | `rtp_packet.h` reads CSRCs, header extensions and padding. A new SSRC starts a fresh sequence history. `--source` joins for one sender and checks every packet, and `--pt` plays one payload type. Wrong values for either stop the receiver. A resync keeps at least one callback block, and a slip right after a slip fades in. | Challenger (Opus 5.5). Eight points, all applied: among them a real callback test and no fallback to a full group join. | +300, −119 against about 300. About 95 of the removed and added lines are moves into small functions. |
| WP-A acceptance tools | Sonnet 5.5, High | Each tool ends with `RESULT PASS`, `FAIL` or `INVALID`, and only `PASS` exits 0. A wrong argument or a missing setting gives `INVALID` before the tool touches a board. The tools check command results, the process generation of all restarted processes, the full window, packets accepted from the expected stream, the load generators and the sink counter. `acceptance.py` holds the shared verdict and one table of limits. | No challenger in the plan. The lead asked for a trim: three tools that no finding names went back to the base version, and 97 test functions became 35. Then the lead read every line. Codex rounds 3 to 5 found more ways to pass without evidence: the bugs are fixed, and the rest of round 5 is parked. | +1,528, −501 against about 450. See below. |

**WP-A is over budget.** Most of the added lines turn module-level scripts into small functions, so that a fixture can call each verdict without a board: `floor.py` went from one block to about 20 functions. The Codex round 3 fixes added about 185 lines and removed about 60: argument checks, the accepted packet count, the three-process check, process groups for the load generators, and a restore that always runs. The round 4 fixes added about 175 more: the gap and steady-window checks, the wait for a new process, the session baseline, a marker for each load run, the unit readback and the checks on settings before board access. The round 5 fixes added about 30 more. The next cut would be the identity checker's split into functions (about 120 lines). The lead recommends keeping it, because it carries a check that ER-06 names.

## Tests

At stop 1, `tests/run-all.sh` ran 22 tests in five suites. It now runs 167 tests in six suites, and all pass: `format` 9, `tools` 115, `rtp_rx` 23, `sender` 14, `adapter` 3 and `node` 3. Each of the 11 commits before this note was checked out by itself and passes all of its suites. Every commit message gives the counts for its commit, apart from the import and the two that change only documents: the rename and the release plan. Without `NMOS_INSTALL`, the summary shows the node suite as skipped instead of passed.

Each fix sits next to a test that fails without it:

| Tests | Run against | Result there |
| --- | --- | --- |
| Receiver stream and callback tests | The code before wave 1 | 14 of 17 fail: packets with CSRCs, an extension or padding count as bad; a restarted sender with a lower sequence number is dropped as late; `--source` and `--pt` don't exist; at a 480-frame block, a resync reads 240 frames past the written frames; a second slip starts at full gain. The three that pass guard behavior that must not change. |
| Sender control tests | The code before wave 1 | All 7 fail: a failed `sendto()` counts as sent, status has no source address, `start U G` doesn't exist, and an unusable interface address doesn't stop the sender. |
| Receiver tests from Codex round 3 | Wave 1 before the fix | All 4 fail: a padding count of 0 is played, `--source 0.0.0.0` means any sender, and `--pt 97x` and an empty `--pt` are read as numbers. |
| Sender tests from Codex round 3 | Wave 1 before the fix | Both fail: a bind to 0.0.0.0 is accepted, and `start 38 2` changes the offset of a running stream. |
| Acceptance tool fixtures | Wave 1 with one fix undone at a time | Undoing the accepted packet count, the three-process check, the check for zero trials or the load generator check each makes a named fixture fail. |
| Acceptance tool tests from Codex round 4 | Wave 1 with one fix undone at a time | Each of the 16 round 4 fixes, undone by itself, makes a named test fail: the limits and settings checks, the wait for a new process, the gap, steady-window and per-second packet checks, the S1 coverage, the session baseline and the failed session query, the missing log size, the load work, busy-loop and clean-up checks, the unit readback, the vanilla restore and the child's verdict line. |
| Sender tests from Codex round 4 | Wave 1 with the fix undone | The SSRC test fails when an offset change keeps the SSRC, and the SAP test fails when the clock line comes back without `--gm`. |
| Tests from Codex round 5 | Wave 1 with one fix undone at a time | Each of the 8 fixes, undone by itself, makes a named test fail: the load round's JSON row, the verdict on standard error, a marker for each load run, the busy-loop count, the failed unit query, the VCHIQ restore for each thread, a limit that isn't finite, and a fourth version number in the format check. |

Two round 5 fixes have no test. `cycles.py` now lists the sessions right before the connect, and a test of that would only check the order of calls to fakes. The sender logs its first SSRC from a local copy; the race this removes needs a control command in the microseconds between the thread start and the log line, which only ThreadSanitizer (P-10) would catch.

The behavior each package had to keep:
- **Receiver:** batched receive, the single-producer, single-consumer ring with acquire and release, the reorder bounds and the stale high-water fix. The reorder script still passes against the new binary. The 15 ms target behavior needs a board.
- **Sender:** the 6- and 48-tick timestamp steps (the sender smoke tests), absolute deadlines, FIFO priming and the resampler, whose code didn't change. `sendto()` runs outside the mutex; only the counters are updated under it.

## Findings

The code parts of these findings are done offline. None counts as closed until the board checks in wave 4 pass.

| Finding | Done in wave 1 | Still open |
| --- | --- | --- |
| ER-03 sender socket state | The sender part: bound socket, reported source, counted sends. | The adapter still publishes the destination port as the source port. It must build the SDP from the sender's report (WP-D). |
| ER-04 receiver input | The C part: source, payload type, header lengths, SSRC changes. | The adapter must pass `--source` and `--pt` (WP-D). Two cases are parked. |
| ER-06 evidence for a pass | All tools the finding names. | Runs on the boards. Three gaps are parked. |
| ER-13 callback bounds and ring ownership | Receiver callback and sender shared state. | The adapter part (WP-D). |
| ER-14 executable handoff | The tool part: `rtpan.py` runs as a program. | The documents (WP-J). |
| ER-15 reviewable lifecycle code | The tool part: the restructured tools. | The adapter and node (WP-D, WP-E). |

## Parked items

Added in wave 1, all in the [parked list](../parked.md):
- P-07: a sender that restarts with the same SSRC and a lower sequence number.
- P-08: packets held for reordering when the SSRC changes.
- P-09: build scripts that copy the new headers.
- P-10: a ThreadSanitizer run of the receiver and sender tests.
- P-11: verdicts for the lab's measurement tools.
- P-12: acceptance rules in `rtpan.py`.
- P-13: smaller acceptance gaps that need a board run.
- P-14: pinned Debian packages in the test image.

At this stop, P-13 also takes the Codex round 5 points that the owner parked: the floor's evidence for each second, the count of sessions after a connect, stricter checks of the stream settings, and command-line tests for the switch retry and the load clean-up.

## Not proven

These need a board, which wave 1 didn't touch:
- The receiver's 15 ms target with the new code, and its CPU use at 125 µs now that it reads each packet's sender address.
- The sender's bound socket inside the gateway's network namespace, and the source it reports there.
- Every acceptance tool against a real board. They ran only against fake command runners, and against real processes with a fake `ssh` for the switch retry, the session query and the load clean-up. The CPU lists and priorities that `stress.py` expects for each configuration come from the lab notes and need one run per board to confirm.
- The sender's SAP clock line on a real network. A test reads it on the loopback interface, and the gateway turns SAP off.

## External review

Codex (`gpt-6.2-sol`, high effort, read-only) reviewed the public history six times: three times before the folder switch and three times after.

| Round | Found | Change |
| --- | --- | --- |
| 1 | Lab identifiers in the import (host names, MAC addresses and the clock identities made from them, NetworkManager UUIDs, NTP servers, SSH key fingerprints, upstream author metadata), two damaged captures, a format check that could pass when git failed, comments and README claims that didn't match the code, and a release plan that overstated what checksums and attestations prove. | The export gained placeholder rules, and the history was rebuilt from it. `tests/format.py` replaced the shell check. The comments, README and release plan were corrected. |
| 2 | More identifiers (an IPv6 prefix, NMOS IDs and the registry seed, a machine ID prefix, the second Pi 4's name, a device serial, an installer ID), temporary branches that made the old history reachable, two ways the format check could still pass after an error, shell commands in comments that the wrapping had split, five line links past the end of a file, and a code default that became a placeholder. | The export rules cover every form of these values and were applied to every commit with `git filter-branch`. The fixes went into the commits they belong to. |
| 3 | Blocking: the acceptance tools could pass with no usable evidence. `cycles.py` passed failed commands, a changed process in the middle reading, a shrinking log and one packet per segment. `floor.py` passed a sample in which every packet came from another sender, and failed on a partial counter row. Four tools passed with zero trials. `stress.py` hid failed settings, accepted missing load generators and passed after a failed restore. Should fix: the sender accepted a bind to 0.0.0.0 and an offset change while sending; the receiver read `--source 0.0.0.0` as any sender, `--pt` text as 0 and a padding count of 0 as valid; raw results went to a folder in the repository; a fetch left a private path in the git metadata; two commit messages claimed more than their diffs; and several lab files had small privacy and link problems. | Each blocking point and each code point has a fix and a test that fails without it. Raw results go to `~/aes67-results` unless `AES67_OUT` says otherwise. The folder switch used a fresh clone, so no fetch metadata came along. The commit messages now say what the diffs do. The scope cut removed the lab files the remaining points named: the Python sender, the Phase 2 examples, `phase5-check.sh` (kept in the lab archive), `findings.json` and the phase notes. |
| 4 | Blocking: two profiles for the lab's own grandmaster in every commit; pointers to lab files without the archive label in the plan, the work order, NOTICE and the README; review links that landed on lines that later commits had rewritten; and more ways for the tools to pass without evidence: a session already open before the connect, a failed session query, a floor run with no steady window or a 10 s gap in its log, PTP samples squeezed into half the window, SSH load loops that always failed, settings that were only partly applied, and a Pi 4 restore that left the FIFO priority on. Should fix: settings and limits checked only after the tool had touched the board, a child's verdict line that nobody read, raw files that each round overwrote, an SSRC kept after an offset change, test claims wider than the fixtures, and no tests for the switch retry, the load clean-up and the SAP change. Nit: an unstated rule behind the long-line count. | The export drops the two profiles and labels every pointer to a lab file in every commit, and the review links point to the lines of the import from commit 2 on. Each tool point has a fix and a test. The sender picks a new SSRC after an offset change. The test claims now say what the fixtures do. The formatter check compares whole version numbers, the sink options use one helper, and the format commit states how it counts long lines. |
| 5 | Blocking: `s6conn.py` crashed before its verdict. `stress.py` kept one load marker for every round, could count the shell that starts the busy loops as a loop, read a failed unit query as a missing unit, and put every VCHIQ thread back to one thread's state. `cycles.py` read the session baseline 10 s before the connect and accepted more than one session after it, and `floor.py` could miss a silent second. The plan named a private repository in every commit, and older commits named a lab tool and a planned history folder. Should fix: limits that accepted NaN or infinity, stream settings checked only for presence, a verdict line read from standard error, an SSRC logged without the mutex, and retry and clean-up tests that call helpers instead of the command lines. Nits: a fourth version number in the format check, and this note's claim about test counts. | The owner chose to fix the bugs and park the rest. The export removes the repository's name, the lab tool and the planned folder from every commit, and its check now finds a script named without `scripts/`. Each bug fix went into the commit it belongs to. The floor evidence, the session count, the stricter setting checks and the command-line tests joined P-13. |
| 6 | Only the round 5 fixes. Blocking: this note named the planned folder, and a failed `AllowedCPUs` query exited 0. Should fix: a saved VCHIQ class that `chrt` can't set, a limit too large for a float, letter suffixes on formatter versions, one more verdict-line test, and the WP-A message's session and packet claims. Nit: the test-count sentence. | Fixed: the folder name, the suffixes, the message and the sentence. Not applied: a failed `AllowedCPUs` query leaves an empty value, which the readback already rejects. These boards start the VCHIQ threads in TS or FIFO, and a restore that can't be done already ends INVALID. A limit beyond the float range isn't a realistic setting, and the tool still stops before it touches a board. The extra test checks mechanics that the owner asked to stop on. |

Not applied, with the reason:
- Codex asked `cycles.py` to check the exit status of the AppleScript that switches the Mac's output. That script can report "Output device not found" and still switch the output, so its exit status proves nothing. The tool checks the AirPlay session on the gateway instead, and a command that times out twice makes the run `INVALID`. The commands now come from each lab's own `AIRPLAY_CONNECT` and `AIRPLAY_DISCONNECT`.
- The format check accepts any patch release of the pinned formatter versions, on purpose. Since round 4, it compares whole version numbers, so 13.8.1 doesn't pass for 3.8.
- Codex suggested removing the archive's commit and file hashes from `docs/review/scope.md` (kept in the lab archive), if they are to stay private. They stay: a hash names a version without showing its content, and these hashes are the record of which lab state the review read. The owner decided at this stop that they stay.
- Codex noted that the local pre-push hook holds a private path and calls into the lab archive. The hook isn't part of the repository and never leaves the owner's computer.
- Codex noted that `nmos/adapter.py` doesn't use the new sender status or receiver filters yet. That is wave 2, as the WP-C and WP-B commit messages say.

## The folder switch

The lab repository moved to a folder named `rpi-airplay-lab`, and a fresh clone of the public history took its old place. A pre-push hook runs the export checks over every commit before anything leaves the machine. No remote is set.

## Decisions for the owner

1. **The adapter contract for wave 2.** Before WP-D and WP-E start, the lead writes this contract into a new public note, `docs/review/adapter-contract.md`, because the phase note that held the old contract stays in the lab archive. The lead recommends it as written:
   - **Sender.** The adapter starts the sender with `start U G`, where `U` is the UTC offset that `ptp4l` reports and `G` the adapter's clock generation. It builds the SDP's origin and source filter from `src_ip` and `src_port`, and reports `packets_sent` and `send_errors` in its own status. A new offset needs a stop first, and the stream after it has a new SSRC, which status reports.
   - **Receiver.** The adapter starts `rtp_rx` with `--source`, taken from the SDP's source filter, and `--pt`, taken from its `rtpmap`. It reports `src_drop`, `pt_drop` and `ssrc_change`.
   - **Route.** Status shows `desired` and `applied` for the analog output, so a failed change is visible.
   - **Clock.** One snapshot per poll, as the [clock note](../clock-design-note.md#recommendation-for-d8) describes.

   **Owner, 2026-12-13:** approved as written.
2. **WP-A's size.** Keep the package as it is (recommended), or split the identity checker less finely, which saves about 120 lines. The package is now about three times its budget. **Owner, 2026-12-13:** keep it as it is.
3. **D7 limits.** Still open before wave 4: the Pi 3 S1 offset limit and the S6 underrun limit. `scripts/phase8/acceptance.py` now holds every limit in one table, and plan section 5 still shows the older text. The lead proposes to update section 5 in wave 3, with the documents. **Owner, 2026-12-13:** both limits stay open. The lead first gathers more data on both boards, under a test plan in the lab archive.
4. **Publishing.** Decided at this stop and recorded in the work order: the repository goes public as a personal project on the owner's GitHub account, `znerol2/nmos-rpi-airplay`, not in an organization, and its releases and build images go there too. The push still needs the owner's go. **Owner, 2026-12-13:** the README section "How this project was built" stays as written.

## Next: wave 2

WP-D (adapter and route), WP-E (node) and WP-F1 (reproducible artifacts) follow the contract above. The seams listed at stop 1 for the adapter and the node still apply.
