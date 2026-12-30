# Work order: act on the engineering review

[Review summary](review-summary.md) · [Findings](findings.md) · [Roadmap](review-roadmap.md) · [Requirements matrix](requirements-matrix.md)

Status: approved by the owner on 2026-12-12, with the recommended defaults for D1 to D7 and D9. Wave 0 finished on 2026-12-12. At [review stop 1](progress/stop-1.md) the owner agreed to every recommendation, including D8. The public repository and wave 1 were finished on 2026-12-12; see [review stop 2](progress/stop-2.md). At stop 2 the owner approved the adapter contract and kept WP-A as it is. D7 stays open while the lead gathers more board data. Wave 2 was finished on 2026-12-14; see [review stop 3](progress/stop-3.md). At stop 3 the owner kept WP-D, WP-E and WP-F1 over budget, chose the kernel commit for the Pi 4 driver, retired the tone node and agreed to start wave 3. Wave 3 was finished on 2026-12-15; see [review stop 4](progress/stop-4.md). At stop 4 the owner kept WP-F2a, WP-F2b and WP-R1 over budget, chose the hex MAC rule and the sink settings by board model, and left AirPlay in the release, `sudo` and the clock stamp path to the image work (WP-I). Next: the sink settings change, then wave 4. Wave 4 was finished on 2026-12-19; see [review stop 5](progress/stop-5.md). At stop 5 the owner held the release tag until Raspberry Pi's stable firmware fixes issues 19 and 20, and agreed to start WP-I before the exit gate meanwhile, with a boot capture for issue 29. On 2026-12-20 the owner accepted issue 14 as known, dropped the Wi-Fi-off capture for issue 30 in favour of the WP-I access point tests, and closed issue 29 as not reproduced after two boot captures. Next: WP-I.

The code reviewed is unchanged. Commit b810f1a added only the review files, so every file and line the findings cite still matches `HEAD`.

## How this order differs from the roadmap

The roadmap lists the right changes. This order changes how the work runs, for these reasons.

1. **The Ansible playbook covers roadmap orders 1 and 3.** Plan section 11 step 6 was going to start the Ansible roles next anyway. ER-01, ER-02, ER-10, ER-11 and ER-12 describe what a correct installer must do: a root-owned release, a pinned artifact set, functional readiness, durable state and one settings source. Build those into the playbook instead of hardening `phase5-install.sh` (kept in the lab archive) and `aes67-boot-stage.sh` (kept in the lab archive), which the playbook replaces.
2. **Every fix starts with a test that fails.** The review read the code and never ran it. Each code package first writes an offline test that reproduces the finding on today's code. That test confirms the finding and stays as the regression test. If an agent can't reproduce a finding, it stops and reports back without changing anything.
3. **Work packages split by file, not by finding.** Six findings cite `nmos/adapter.py` and six cite `scripts/phase5-gateway-run.sh` (kept in the lab archive). If each finding went to its own agent, parallel agents would edit the same files. Each file has one owner per wave, and each package fixes every finding in the files it owns.
4. **Only the lead session touches the Pis.** Subagents work offline in their own git worktrees. Board work stays serial and follows the plan section 8 rules.
5. **Retire the Phase 6 prototype sender instead of fixing it.** ER-03 and ER-13 also cite `scripts/phase6-ptime-sender.c` (kept in the lab archive). The gateway runs `scripts/phase4-ptp-sender.c` (kept in the lab archive). Fix the sender that runs, and label the prototype as historical.
6. **Two design notes come before any code.** The ER-08 clock behavior and the ER-09 driver accounting are design questions. A strong model writes a short note for each, and you approve it before anyone writes code.
7. **A model that didn't write the code reviews it.** The challenger gets the finding text and the diff, not the lead's conclusion.

## Scope guard

The goal is a gateway that works reliably on the Pi 3 and Pi 4 in normal use. It isn't a gateway that handles every possible case. Every package and every agent follows these rules.

1. **Every change traces to a finding or a decision.** At each merge, the lead removes any hunk that doesn't name a finding ID (ER-xx) or a decision (Dx or Ax).
2. **Handle the likely cases. Fail loudly on the rare ones.**
   - Handle a case fully only if the finding names it as its trigger, or it happens in normal operation on these boards and this network. Normal operation means start, stop, restart, reboot, connect, disconnect, a sender restart, clock loss and return, and load.
   - For a rare or theoretical case, choose the simplest safe behavior: reject it, stop, or report `INVALID`, with a clear message. Don't build a recovery path for it.
3. **Park instead of building.** Anything an agent notices but doesn't build gets one line in [parked.md](parked.md): what it is, which finding it relates to, and why it was parked. The owner reviews the list at each stop and may promote an item.
4. **No speculative generality.** Don't add a configuration option, command-line flag, abstraction or helper unless a finding or decision needs it now. Refactors stay within the lines a package already changes (ER-15).
5. **Keep tests in proportion.**
   - Each finding gets tests for the triggers it names, plus at most three more for likely variations.
   - Each tool option gets one test.
   - Rare cases from rule 2 get a single test that checks the clear failure.
6. **Keep within size budgets.**
   - Production code, not counting tests:
     - small findings: about 150 changed lines
     - medium findings: about 400 lines
     - large findings: no fixed cap
   - Design notes: about two pages.
   - Board tests in a package: at most 8 runs of 5 minutes.

   When a package goes over, the lead trims it or explains why at the next stop.
7. **Ask instead of expanding.** If a fix turns out to need more than its finding describes, the agent stops and reports. The lead decides, or brings the question to the owner at the next stop.

## Standards for a public repository

The owner plans to publish this repository on GitHub as an example of a clean, safe project built with machine help that people can review. A reader should be able to trust every line without knowing which model wrote it. These rules come on top of the scope guard.

1. **The lead reads every line before it lands.** Agent output is a draft. If the lead can't explain a line in one sentence, it gets rewritten or removed.
2. **Comments explain why, in plain words, never the history.** A newcomer should understand every comment without reading the review or the phase documents (owner's rule, 2026-12-12).
   - No reference numbers or labels in code, comments, docstrings or test names: no findings (ER-04), packages (WP-B), decisions (D8, A2), options ("option (b)", "lever C"), test or run IDs (S1, M3, R4), phases, stages or dates.
   - No "fixed", "new:" or "updated to". That history belongs in commit messages.
   - Don't write comments that restate the code.
   - Reference IDs appear only in commit messages and the documents under `docs/review/` (kept in the lab archive).
3. **Match the file you're in.**
   - Follow the project's existing conventions first, then Google's C++, Python, Shell and Markdown guides. Use kernel style for kernel patches.
   - Layout comes from the formatters (rule 11). Apart from the one formatting commit, don't reformat lines you didn't change.
4. **No defensive clutter.**
   - No catch-all exception handlers.
   - No checks for states the code can't reach.
   - No logging every step.
   - No retry loops without a stated reason.
5. **No duplicates.** Search for an existing helper before writing one. One place per fact in the docs: update the existing document instead of adding a summary or recap file.
6. **Tests check behavior through real interfaces.**
   - No tests that only check that a mock was called.
   - No snapshot dumps.
   - No near-identical copies of one test.
7. **Plain claims.**
   - Say what was measured, where and for how long. Write "not proven" where something isn't proven.
   - No marketing words, such as robust, seamless, comprehensive or production-ready.
   - No emoji. Use bold sparingly.
   - No conformance claims beyond what the tests show (ER-07).
8. **Clean commits.**
   - One commit per package.
   - An imperative subject line of 72 characters or fewer.
   - A body that says why, and what was tested.
   - No attribution lines, no "WIP" and no fix-up chains.
9. **No leftovers.** No `.bak` or `.orig` files, scratch logs, build output, caches or local paths such as `~/...` in committed files.
10. **Nothing private.** No passwords, keys, tokens, Wi-Fi names or personal data in any commit. WP-P checks the full history before the first push.
11. **Small, readable code.** A senior developer should enjoy reading every file (owner's rule, 2026-12-12). The code is minimal and easy to review, and each file has one job (owner's rule, 2026-12-15). These limits apply to new and rewritten files. Older files over them wait for a later package (P-65), and nobody rewrites a file only to meet them.
    - One file, one job. The file's header says the job in one sentence, with no "and".
    - The main path comes first. Rare cases fail clearly, or live in their own file.
    - A function does one thing: about 25 lines, 40 at most. Split a longer function when you change it.
    - A file holds about 5 to 10 functions or about 200 lines. Past that, split it by job.
    - Lines aim for 100 characters at most. The formatters wrap code, and comments are wrapped by hand. The formatters don't break long strings, shell commands or Python import lists, and the format suite doesn't flag them, so a package wraps those in the lines it changes.
    - One statement per line, with no chains joined by `;` or `&&` to save lines.
    - Names say what a value holds. Use only the abbreviations of the field, such as RTP, PTP and SDP.
    - Each package leaves the code it touches easier to read than it found it, without changing behavior outside its finding.
    - The formatters configured in the repository decide the layout: clang-format for C and C++, black for Python, shfmt for shell. `tests/format.sh` applies them, and the format suite in `tests/run-all.sh` checks them.

## Roles and models

| Role | Model | Effort | Used for |
| --- | --- | --- | --- |
| Lead (this session) | Opus 5.5 | Session setting | Decisions with the owner, agent briefs, review of every diff, merges, all board work, commits only when the owner asks. |
| Real-time builder | Opus 5.5 | High | C receiver, C sender, adapter transactions, C++ node state. |
| Script builder | Sonnet 5.5 | High | Test bed, acceptance harness, build manifests, Ansible roles. |
| Writer | Sonnet 5.5 | Medium | Documentation, labels and comments (ER-07, ER-14, the text parts of ER-15). |
| Designer | Opus 5.5 | Extra high (`xhigh`) | ER-08 clock design note and ER-09 driver analysis. Read-only. |
| Challenger | Fable 5.2 (fallback: Opus 5.5, fresh context) | High | Independent review of the real-time diffs and both design notes. Read-only. |
| Checker | Haiku 5.5 | Low | Runs the full offline test suite in a clean container, reads long logs and result files, checks links. Read-only. |

Keep at most three builders running at once. That limit keeps each wave small enough for the lead to review carefully. Read-only agents (designer, challenger, checker) don't count toward it.

The plan below uses about 12 builder runs, 4 designer and challenger runs, and a checker run after each wave. That's roughly 20 agent runs in total.

## Decide before you start

The owner decides these. Each one shows a recommended default.

| ID | Decision | Recommended | Blocks |
| --- | --- | --- | --- |
| D1 | Boards this release supports | Pi 3B and Pi 4B only. Add the 3B+ and newer boards when each has its own evidence. | WP-F2 |
| D2 | Release layout | Root-owned `/opt/aes67-gateway/releases/<version>/` with a `current` symlink, state in `/var/lib/aes67-gateway`, and runtime files in `/run/aes67-gateway` (systemd `RuntimeDirectory=`). Nothing root runs lives under `/tmp`. | WP-F1, WP-F2 |
| D3 | Overlay and where state persists | Three partitions: boot, a read-only system partition and a data partition that grows on first boot. The fresh cards in wave 4 use this layout. See the appliance plan (kept in the lab archive). | WP-F2 |
| D4 | Build on the target or ship built artifacts | Ship built artifacts. Releases are built automatically from version tags, with digests and provenance (owner decision, 2026-12-12; see [Release builds and provenance](#release-builds-and-provenance-wp-r)). Pin the kernel and build the Pi 4 driver for that kernel at build time too. Builds on the Mac stay possible for development. | WP-F1, WP-R1 |
| D5 | ST 2110 receiver claim | Name the tested profile: stereo L24, 48 kHz, 125 µs and 1 ms, multicast. Drop "Level A/B receiver" from labels and docs. | WP-E, WP-G |
| D6 | Pi 4 analog driver | A per-host variable `bcm2835_driver: stock \| v3`. Pi 4 host vars keep `v3` to hold the 20 ms target, marked experimental until WP-K and the board trials close ER-09. | WP-F2 |
| D7 | Acceptance criteria that are still open | S1: 180 s of offsets after lock, 5 restarts. S6: the same zero-counter rules as S5 plus no sink xrun. Write both into plan section 5. Today's results miss both: the Pi 3 S1 offset p99 is over 50 µs in 3 of 5 restarts (plan section 12.15), and every Pi 4 S6 run had 10 to 19 underruns (section 12.21). WP-A builds the checks with the limits as settings. The owner sets the release limits before wave 4. **Owner, 2026-12-16** (the lead's proposal): S1 locks within 120 s with an offset 99th percentile under 150 µs in 5 of 5 restarts, on both boards. 50 µs held on the Pi 4 (22 to 30 µs) but on no Pi 3 restart of 2026-12-13 (108 to 196 µs); 150 µs is about 7 samples at 48 kHz, well inside the receiver buffer. S6 passes 6 of 6 connect rounds under the load mix with no increase of `under`, `resync` or `lost` after the first 15 s and no sink xrun; slips under load are reported, not judged, while S2 and S3 keep 0 slips. | WP-A |
| D8 | ER-08 clock behavior | Decided at stop 1: the recommendation in the [clock note](clock-design-note.md#recommendation-for-d8). Step detection is parked (option b), on the condition that wave 4 tests a `ptp4l` crash. | WP-C, WP-D, WP-E, WP-H |
| D9 | Commits | One local commit per work package after the lead's review and the checker run. No push until the owner says so. | All |

## Waves

### Wave 0: test bed and design notes

The test bed is a writer. The two design notes are read-only, so all three run in parallel.

#### WP-01: offline test bed

- **Agent:** Sonnet 5.5, High, own worktree.
- **Owns:** a new `tests/` folder, `tests/run-all.sh`, and a copy of the node build script in the repo (today it lives outside the repo, in the owner's build folder).
- **Builds:**
  - Python tests (pytest) for `nmos/adapter.py`. Fake `pw-cli`, `pw-link`, `pw-cat` and child processes with shims on `PATH`.
  - A Linux test container (Debian 13 arm64, the same base as the node build) that compiles `nmos/rtp_rx.c` (kept in the lab archive) without PipeWire and `scripts/phase4-ptp-sender.c` (kept in the lab archive).
  - A Python RTP packet injector. It must generate sequence wrap, SSRC change, header extensions, contributing sources (CSRC), padding, reordering and two sources on one group.
  - Node tests that run the node against `nmos/mock_adapter.py` and its `/mock/fail` controls.
- **Done when:** `tests/run-all.sh` runs on the Mac through Docker and one smoke test per component passes on today's code.
- **Doesn't touch:** any production source.

#### WP-M: ER-08 clock design note

- **Agent:** Opus 5.5, `xhigh`, read-only. Then the challenger (Fable 5.2, High) reviews the note.
- **Input:** the ER-08 finding, S-07 and S-08 in `standards.md`, `scripts/phase4-ptp-sender.c` (kept in the lab archive), `nmos/adapter.py` lines 50 to 200, `nmos/src/node_implementation.cpp` lines 880 to 940, `scripts/phase2-mv-ptp4l.conf` (kept in the lab archive), and the persistent PTP design in `docs/AES67_PHASE5_PERSISTENCE.md` (kept in the lab archive).
- **Answers:**
  - Where the sender gets TAI, and how it gets the UTC offset from ptp4l through `pmc` instead of a fixed 37.
  - How the sender detects a forward or backward step.
  - What the sender does on a step: re-anchor, burst limit, or a new SDP version.
  - When the clock counts as valid and fresh, and how long holdover lasts.
  - How SDP and media state come from one clock snapshot.
  - Which file owns each change: sender, adapter, node or runner.
- **Delivers:** `docs/review/er-08-clock-design.md` (kept in the lab archive), two pages at most, with mock-clock test cases for WP-H.
- **Owner gate:** D8.

#### WP-K: ER-09 driver analysis

- **Agent:** Opus 5.5, `xhigh`, read-only. Then the challenger reviews the analysis.
- **Input:** the ER-09 finding, `scripts/patches/snd-bcm2835-close-short-periods.patch` (kept in the lab archive), `scripts/build-snd-bcm2835.sh`, plan sections 12.7 to 12.20, `docs/AES67_PHASE8_UPSTREAM_BCM2835_DRAFT.md` (kept in the lab archive), and the upstream driver and `pcm-indirect.h` links in the finding.
- **Answers:**
  - Whether the reported pointer can pass successfully queued data.
  - A v4 rule with a queue bound, wrap-safe counters and explicit drain behavior.
  - A board test list: partial start, ordinary and flagged completions, full and partial drain, failed write, wrap, re-prepare.
- **Delivers:** `docs/review/er-09-driver-analysis.md` (kept in the lab archive) and, if justified, `scripts/patches/snd-bcm2835-close-short-periods-v4.patch`. Not built, not deployed.
- **Priority:** low. The result feeds D6 and wave 4.

### Wave 1: harness, receiver, sender

Three builders in parallel, each in its own worktree. All start after WP-01 merges.

#### WP-A: acceptance harness (ER-06, plus the tool parts of ER-14 and ER-15)

- **Agent:** Sonnet 5.5, High.
- **Owns:** `scripts/phase8/*.py`, `scripts/phase7/floor.py` (kept in the lab archive), `scripts/phase7/stress.py` (kept in the lab archive), `scripts/phase6-sdp-check.py` (kept in the lab archive), `scripts/aes67-identity-check.py` (kept in the lab archive), and a new shared module for verdicts.
- **Changes:**
  - Every tool returns one of three results: `PASS`, `FAIL` or `INVALID`. Only `PASS` exits 0.
  - Each tool checks that its commands succeeded and that the run covered the full window with the expected number of samples, within 1%. A tool that restarts something checks that the run belongs to the new process generation (compare PID and start time before and after).
  - Each tool checks the inputs its scenario needs: the expected RTP stream (group, port and source), the AirPlay session where the scenario has one, and the load mix where it applies. Tools that measure the sink read its xrun counter. The SDP and identity checkers check only what they read.
  - Each tool keeps raw timestamps.
  - Floor adds steady-state splits for slips and resyncs.
  - `rtpan.py` gets a shebang and the executable bit.
  - The identity checker reports SSH failures by host instead of a parse error further down.
- **Test first:** fixtures for a failed SSH or sudo, a stale lock, partial and rotated logs, empty samples, zero RTP, a missing session and a missing sink counter. Each must give `INVALID` or `FAIL` and never `PASS`. Also one genuine clean fixture that passes.
- **Needs:** D7.

#### WP-B: C receiver (the C parts of ER-04 and ER-13)

- **Agent:** Opus 5.5, High. The challenger reviews the diff.
- **Owns:** `nmos/rtp_rx.c` (kept in the lab archive) only.
- **Changes:**
  - Add `--source` (source-specific join or a source check on each packet) and `--pt`. The callback block size comes from the existing `--quantum`.
  - Parse the RTP header length from CSRC count, extension and padding before checking the PCM size.
  - Track SSRC: a new SSRC resets the sequence history.
  - On resync, keep the fill at least one callback block.
  - A second consecutive slip still gets a fade-in.
  - Without the new flags, behavior stays as today.
- **Keep:** batched receive, the single-producer, single-consumer ring with acquire and release, the reorder bounds, the stale high-water fix, and the 15 ms target behavior.
- **Test first:** using the injector, show that today's code rejects extended packets and drops audio after a restart with a negative sequence delta. Then show the fix at both 125 µs and 1 ms. Also test:
  - A packet from the wrong source is dropped with `--source`.
  - A new SSRC with a lower sequence number plays.
  - The fill after a resync is at least one callback block.
  - Two slips in a row each get a fade-in.

#### WP-C: C sender (the sender parts of ER-03 and ER-13)

- **Agent:** Opus 5.5, High. The challenger reviews the diff.
- **Owns:** `scripts/phase4-ptp-sender.c` (kept in the lab archive). Add a one-line "historical prototype" header to `scripts/phase6-ptime-sender.c` (kept in the lab archive) and change nothing else in it.
- **Changes:**
  - Bind the socket explicitly to the interface address, and report the real local address and port. `getsockname()` on an unbound UDP socket can report a wildcard address.
  - Count attempts, accepted sends and errors separately.
  - Read the logging counters under the existing mutex or from a snapshot.
  - Keep blocking I/O outside the critical section.
- **Keep:** the 6- and 48-tick steps, absolute deadlines, FIFO priming and the resampler.
- **Test first:**
  - A forced `sendto` failure from a fault-injection shim, so the test doesn't depend on the network, must not raise the accepted count.
  - After a change of destination, a capture shows the reported source address and port on the wire.

### Wave 2: adapter, node, build provenance

Three builders. Before they start, the lead writes the adapter contract into a new public note, `docs/review/adapter-contract.md`: the new status fields, the receiver source and payload type, the route `desired` and `applied` fields, and the clock snapshot from WP-M. WP-D and WP-E then build against the same written contract.

#### WP-D: adapter and route (adapter parts of ER-03, ER-04, ER-05, ER-12 and ER-13, plus ER-08 if D8 is settled)

- **Agent:** Opus 5.5, High. The challenger reviews the diff.
- **Owns:** `nmos/adapter.py`, `scripts/phase3-route-fan.sh` (kept in the lab archive), `nmos/mock_adapter.py` (keep it in step with the contract).
- **Changes:**
  - Pass source, payload type and graph quantum to the receiver.
  - On a retune, keep the old receiver running until the new one is ready. If that isn't possible, restart the old one with its old parameters.
  - Confirm readiness by process identity and arriving audio.
  - Record the desired route separately from the applied route, read back the live links, and never drop the AirPlay-to-network link.
  - Confirm the sender with the accepted-send counter.
  - Publish the real source port.
  - Don't hold the lock during sleeps or packet-count waits.
- **Test first:** with shims, a replacement that fails at startup and a `pw-link` failure. Today both leave silence and report success.

#### WP-E: NMOS node (node parts of ER-03, ER-04, ER-05, ER-07, ER-08, ER-11 and ER-12, plus ER-15 where touched)

- **Agent:** Opus 5.5, High. The challenger reviews the diff.
- **Owns:** `nmos/src/*`, `nmos/CMakeLists.txt`.
- **Changes:**
  - Copy the real sender source port into the active transport parameters.
  - Keep the saved desired state until replay succeeds or an operator changes it.
  - Parse settings once and use one packet-time list for the published capabilities.
  - Change the labels to the D5 profile name.
  - Move the activation translation into small pure functions, but only where this package already changes the code.
- **Test first:** with `mock_adapter.py` fault injection, show replay with expired retries overwriting a desired activation, and a source port mismatch.
- **Build:** the repo copy of the Docker node build from WP-01.

#### WP-F1: reproducible artifacts (ER-10)

- **Agent:** Sonnet 5.5, High.
- **Owns:** `scripts/build-*.sh`, `scripts/patches/build-*.sh`, `nmos/build/*`, and a new `release/` folder holding the manifest schema and the build entry point.
- **Changes:**
  - Pin source revisions for shairport-sync, nqptp, nmos-cpp and the kernel series.
  - Apply the volume patch in the AirPlay build.
  - Fail on any patch error instead of printing "already applied".
  - Never remove the installed AirPlay before the new build succeeds.
  - Build `rtp_rx` and the sender in the arm64 container.
  - Write `manifest.json` with checksums for every binary and library, the source commit and tag, and the digest of the build image.
  - Make the driver builder take the patch name as a required argument.
- **Test first:** a deliberately stale workspace and a rejected patch must both fail the build.
- **Needs:** D2, D4.

### Wave 3: installer, release builds and documentation

WP-R1, the automated release build, also runs in this wave. It's described in [Release builds and provenance](#release-builds-and-provenance-wp-r).

#### WP-F2: Ansible playbook and runner (ER-01, ER-02, the deploy parts of ER-11 and ER-12, and plan section 6)

- **Agent:** Sonnet 5.5, High. The lead reviews every role. Start a fresh agent for each role group instead of one long run.
- **Owns:** a new `ansible/` folder, `scripts/phase5-gateway-run.sh` (kept in the lab archive), `scripts/aes67-*.service`, `scripts/aes67-ptp-run.sh`, `scripts/aes67-clock-stamp.sh`, `scripts/phase3-s3-cleanup.sh` (kept in the lab archive), `scripts/phase6-session-hook.sh` (kept in the lab archive). Mark `scripts/phase5-install.sh` (kept in the lab archive) and `scripts/aes67-boot-stage.sh` (kept in the lab archive) as retired.
- **Changes:**
  - Roles as in plan section 6: base, airplay, pipewire-stage, nmos-node, gateway, verify.
  - Split the roles into image-time roles, which run in a chroot with no Pi attached, and device-time roles, which need the Pi's serial, model or network. The appliance plan (kept in the lab archive) builds its SD image from the image-time roles.
  - Installs the WP-F1 release root-owned (D2) and switches `current` only after the release passes validation.
  - Runs each long-running service as its own system user with only the capabilities it needs. Root runs only short, fixed setup steps, such as creating the namespace and macvlan. The appliance has no root login and no `sudo`. See the appliance plan (kept in the lab archive).
  - Keeps the previous release for rollback.
  - The runner reads one validated settings file (no regex) and declares itself ready only when capture, adapter, Node API and links work, each check with a time limit.
  - The runner reports a failed state save as a failure.
  - PTP cleanup acts only on the service's own process and namespace and never starts timesyncd.
  - The graph template (`scripts/phase3-s3-graph.conf.in` (kept in the lab archive)) says what actually happens: the analog sink drives the graph. The runner checks this at start, because the Pi 4 driver choice depends on it (ER-09).
  - When ptp4l exits for any reason, the gateway stops before the namespace goes, and starts again once PTP and the namespace are ready. Today the gateway has `Requires=` on the PTP unit, so a ptp4l crash restart tears down the namespace under a running gateway (found in the WP-M review). `BindsTo=` with `After=` is the likely fix. Wave 4 proves it with a `kill -9` of ptp4l.
  - The clock stamp is written to the persistent path.
  - The playbook includes the D3 partition layout, the D6 driver variable and identity values derived from the serial.
  - The roles follow [One installer and one image for every Pi model](#one-installer-and-one-image-for-every-pi-model).
  - Installs `nmos/ptp_clock.py` next to `nmos/adapter.py`, which imports it (stop 3).
  - The node's unit doesn't restart the node in a loop when the node stops on a setting it can't use (stop 3).
- **Test first:** a dry run (`ansible-playbook --check`) and the `verify` role against containers. Real Pis come in wave 4.
- **Needs:** D1, D2, D3, D6, WP-F1.

#### WP-G: documentation (ER-07, ER-14, ER-15 text)

- **Agent:** Sonnet 5.5, Medium. Follow the Google developer documentation style and the language table at the end of `findings.md`.
- **Owns:** `README.md`, `docs/AES67_PHASE8_HANDOFF.md` (kept in the lab archive) (add a dated current-status block at the top and keep the history below), and the claim text in `docs/AES67_PHASE6_LEVEL_B_IMPLEMENTATION.md` (kept in the lab archive).
- **Changes:**
  - Name the profile from D5.
  - Split the README into "Standalone AirPlay speaker" and "Gateway (Ansible)".
  - State host, working directory, privileges and expected output before each procedure.
- **Done when:** the checker walks every command example from a clean checkout.

### Wave 4: board acceptance (lead only)

The lead runs this with the owner, one step at a time.

1. Flash a fresh SD card for each board. Run the playbook twice. The second run must change nothing.
2. Run S0 to S6 with the WP-A tools at both packet times, in both directions, on both boards, alternating which board goes first.
3. Run the fault tests: a failure injected before cutover and then rollback, a missing capture library, a state write failure, a cold reboot with the identity, mDNS and IS-08 check, and exactly one clock writer.
4. ER-09: run matched trials of stock and `v3` (or `v4`, if WP-K justifies it) on the Pi 4 with the same settings, plus the WP-K board test list. Waits for Raspberry Pi's next stable firmware, with issues 19 and 20 (2026-12-19).
5. ER-08: clock step and grandmaster loss tests from the WP-M note, in both clock modes of [WP-N](clock-modes-design.md).
6. S8 soak in 5-minute checks, only with the owner's approval of the total length.
7. On the D3 layout, reboot each board, and check that the settings and the identity persist and the system partition is unchanged. Then repeat S0 and S2. Moved to [WP-I](appliance-decisions.md), which builds that layout (2026-12-19).

The checker (Haiku 5.5, Low) reads the result files and fills the tables. The lead checks each verdict against the raw output.

#### WP-N: clock modes (added in wave 4)

The owner asked on 2026-12-18 for a strict and a fallback clock mode, compatible with plain AES67 and ST 2110 and with the clock signalling of IPMX. The design, the decisions and the tests are in [WP-N](clock-modes-design.md). N0 (the ptp4l config), N1 (adapter) and N2 (node) are built; step 5 above tests both modes on the boards.

## Review stops

Work pauses for an external review after each wave, not after each step. At each stop, the lead writes `docs/review/progress/stop-<N>.md` and waits for the owner. The note covers:
- the commits since the last stop
- each package's size against its budget
- new items in the parked list
- the test results before and after
- which findings each package closed
- what is still not proven
- the decisions the owner needs to make next

| Stop | After | What the reviewer checks | Owner decides before work continues |
| --- | --- | --- | --- |
| 1 | Wave 0: test bed, WP-M note, WP-K analysis | That the tests can fail for the right reasons. That the clock design and driver analysis hold up, together with the challenger's comments. | D8 (clock behavior). Whether WP-K changes D6. |
| 2 | Wave 1: harness, C receiver, C sender | That the real-time changes keep the timing behavior listed in each package. Each fix next to its failing test. | The adapter contract for wave 2. |
| 3 | Wave 2: adapter, node, build artifacts | Failed-change handling, state replay, and whether the release can be reproduced. | The start of the installer work. |
| 4 | Wave 3: Ansible and docs, before any board work | The installer, privileges, rollback, and the docs. | Permission to start board tests and the order to run them in. |
| 5 | Wave 4: board acceptance | Results against the exit gate. | Release or rework. |

Between stops, the lead keeps working without asking. The lead stops early only for a decision that isn't in this order, a finding that turns out wrong, or anything that would touch a Pi.

## Board rules

These come from plan section 8 and the project notes, and they apply to every wave.

- No subagent runs `ssh`, `scp` or `ansible` against a Pi.
- Pi 3 SSH goes to `.100` (Ethernet) only; its Wi-Fi is too weak (owner, 2026-12-16).
- Runs and captures last 5 minutes at most. Don't run commands on a Pi during a measurement window.
- Ask the owner before each restart and reboot. The sudo password goes only through `sudo -S` on standard input.
- Make one change at a time, back up with `.bak-YYYYMMDD`, and write down a rollback line.
- End the AirPlay session before a reboot. Afterwards, check gateway, PTP, route and sender, then switch the sender off and on in IS-05 for Crosspoint.
- Write "not proven" wherever something isn't proven.

## Brief template for each agent

The lead fills in this template for every agent. An agent only knows what's in its brief.

```text
Goal: <work package ID and one sentence>.
Findings: <paste the full finding sections from docs/review/findings.md>.
Files you own: <list>. Don't edit any other file. If you need a change
elsewhere, stop and say what and why.
Keep these behaviors: <list from the package>.
Test first: write the listed tests, run them on the unchanged code and
show that they fail for the reason in the finding. If a test passes on the
unchanged code, stop and report. Don't fix anything.
Then make the change, run tests/run-all.sh, and report:
- what changed, by file, with the finding or decision ID for each change
- the test names and their results before and after
- anything not proven offline that needs a board check
- a "Parked" list: one line for each case you noticed and didn't build
Scope guard: handle the triggers the finding names and normal operation
on the two boards. For rare cases, fail loudly with a clear message
instead of building recovery. No new options, flags or abstractions
unless the finding needs them. Stay within about <budget> changed
production lines. If the fix needs more than the finding describes,
stop and report.
Public repository: follow "Standards for a public repository" in
docs/review/work-order.md. Comments explain why, in plain words a
newcomer understands. No reference IDs anywhere in code, comments or
test names: no findings, packages, decisions, options, test IDs, phases
or dates. Match the style of the file you're in.
No defensive clutter, no duplicate helpers, no marketing words.
Readable code (rule 11): small functions with one job, lines within
100 characters, one statement per line, clear names. Leave the code you
touch easier to read than you found it.
Rules: work only in your worktree. No git commit, no push, no network
access to the Pis. Write comments and messages in plain, active English.
```

## Exit gate

The shared installation is ready when these are all true:

- Every major finding is fixed, with a test, or has a written decision from the owner.
- The wave 4 checks pass on both boards with the WP-A tools.
- The release manifest matches what runs on each board.

ER-16 (a shared time base for drop analysis) stays deferred, as the roadmap says. WP-A's raw timestamps are its first part.

## Publishing: a fresh public repository (WP-P)

Owner decisions of 2026-12-12:
- Shorten full CPU serials to the six-hex suffix.
- Nothing that goes to GitHub contains the owner's user name.
- Nothing that goes to GitHub contains WAV recordings.
- A fresh repository is acceptable. The lead chooses the method.
- The GitHub repository is named `nmos-rpi-airplay`.
- It is a public, personal project on the owner's GitHub account, `znerol2/nmos-rpi-airplay`, not in an organization. Its releases, attestations and build images go there as well (stop 2).

**Part 1: scan.** Done 2026-12-12 (Sonnet 5.5, Medium, read-only). It found no secrets in the 248 commits. See [stop 1](progress/stop-1.md).

**Method.** Keep the lab history private, and start a public history at the point where the reviewed work begins.

1. **This repository becomes the private lab archive.** It keeps its full history, the recordings and the raw captures, and it's never pushed. At stop 1, its folder is renamed to `rpi-airplay-lab`.
2. **A new repository at the original path holds the public history.**
   - **Commit 1, "Import the gateway at the start of the engineering review":** the tree after wave 0, cleaned by the export rules below. Its message says that the earlier lab history is kept privately.
   - **Commit 2, the tidy:** `README.md` becomes the single entry point (ER-14). `LICENSE` is Apache-2.0 for the project's own code (owner decision, 2026-12-12), the same license as nmos-cpp. `NOTICE` states that each patch follows the license of the code it changes, for example GPL-2.0 for the kernel patches. The README gets a short "How this project was built" draft for the owner to edit.
   - **Commit 3, plain comments:** every code comment and docstring rewritten under rule 2: what the code does and why, without phase, stage, option or test labels or dates. No code changes: the C and C++ files compare equal with comments removed, the Python compares equal as a syntax tree with docstrings removed, and the shell scripts compare equal after `shfmt --minify`.
   - **Commit 4, formatting:** the formatter configuration, a `format` suite in `tests/run-all.sh`, and every C, C++, Python and shell file run through the formatters with a 100-character target. No behavior change: the C objects compile to the same code, black checks that the Python still parses to the same program, and the tests pass. Patches and `upstream/` (kept in the lab archive) keep their own style.
   - **After that, one commit per work package,** as before. A reader sees the review and each fix as its own commit.
3. **The export script lives in the lab archive, not in the public repository,** because it contains the private patterns it removes. It exports a named commit with `git archive`, never the working folder. It removes the excluded files, applies the replacements, and runs the checks. Running it twice gives the same result. Every privacy fix lands in the lab archive or in the export rules before commit 1. The tidy commit fixes no privacy issue.
4. **A pre-push check blocks mistakes.** A git hook in the public repository (hooks are never pushed) runs these checks over the full public history before every push:
   - gitleaks
   - a search for the private patterns
   - a search for audio files and compressed files
   - links to files that don't exist
   - author and committer on every commit match the public identity

   Any match blocks the push. Only the public repository has a GitHub remote.
5. **Later board tests** store raw captures in the lab archive. The public repository gets the result tables.

**Export rules.**
- **Drop:**
  - audio files
  - compressed captures, logs and traces of any size (`*.gz` and similar): GitHub can't show them, and the scan can't search inside them
  - untracked files and caches

  A document that links a dropped file says the raw file stays in the lab archive. Plain-text logs stay, after the pattern scan.
- **Replace:**
  - The lab login name becomes `gateway` in code, configuration, logins and home folder paths, the account name the appliance plan uses. In prose about a person, it becomes "the owner".
  - Mac home folder paths become `~`.
  - The Mac's host name becomes `mac.local`.
  - Lab IP addresses, CPU serials and MAC addresses become placeholders or documentation values (owner decision at the preview after stop 2).
  - The plan names no lab host, only what the gateway needs from a PTP grandmaster.
- **Fix in the lab first:** hard-coded Mac paths in the `nmos/build` scripts become settings, as in `rebuild-node.sh`.
- **Change in code, as a commit in the lab archive before the export,** in `scripts/phase7/setup-unrouted-ap.sh` (kept in the lab archive):
  - The access point's network name defaults to `GATEWAY_NAME` from `identity.env`, so it matches the gateway's name and differs for each gateway.
  - The script records the active Wi-Fi client profile at setup and restores that profile on `--undo`, instead of naming the home network in the code.
- **Keep:** the dated phase documents.
- **Commit identity:** `znerol2` with the account's GitHub no-reply address (owner decision, stop 1).

**Order (owner decision, stop 1).** Build the public repository in a separate folder, run the checks, and have an external review read both public commits. Only then rename this folder to `rpi-airplay-lab` and move the public repository to the original path. Pushing needs a separate go.

**After the switch: continuous integration (P-02, promoted at stop 1).** A GitHub Actions workflow on an arm64 runner runs `tests/run-all.sh` on every push, with the nmos-cpp install cached and a job that fails if the node suite skips. Sonnet 5.5, High. It runs for the first time after the first push.

**Agents.**
- Export script and the setup script change: Sonnet 5.5, High.
- Running the checks against the result: Haiku 5.5, Low.
- Tidy commit: Sonnet 5.5, High.
- The lead reviews every line of the exported tree's changes and the tidy commit.

## Release builds and provenance (WP-R)

Owner decision, 2026-12-12: every release is built automatically, and anyone can check which source a release file was built from.

**What a release proves.** For each file in a release, a user can check three things:
- **This repository's release workflow built it, from a named commit and tag.** The workflow attests every release file directly: a provenance attestation in the SLSA format, signed through GitHub's Sigstore integration, binds the file's SHA-256 digest to the repository, the workflow, the commit and the tag. `SHA256SUMS`, the manifest and the SBOM are release files too, so they are attested the same way. A digest that matches `SHA256SUMS` alone only shows that the file matches the list.
- **It meets the release policy.** The check names the policy, not only the repository:

  ```
  gh attestation verify <file> --repo znerol2/nmos-rpi-airplay \
    --signer-workflow znerol2/nmos-rpi-airplay/.github/workflows/release.yml \
    --source-ref refs/tags/<tag> --source-digest <commit> --deny-self-hosted-runners
  ```

  A script in the repository runs this for every file of a downloaded release and then compares the digests with the manifest.
- **What went into it.** The release manifest lists:
  - the source commit and tag
  - the digest of each build image
  - the pinned revisions of nmos-cpp, PipeWire and its patches, and the kernel and its driver patch (shairport-sync and nqptp are still built on the board, not shipped: P-60)
  - the checksum of every binary

  An SBOM in SPDX format lists the installed packages, and an SBOM attestation binds it to the release file it describes.

**What it doesn't prove.** Provenance records what the workflow says it used. It can't show that the list of inputs is complete, that the code is safe, or that the SBOM is accurate. A matching second build is the evidence for reproducibility, not the attestation.

**How it builds.**
- Releases come only from annotated version tags, such as `v0.1.0`. A repository ruleset protects `v*` tags, so only the owner can create them. The workflow checks that the tag is annotated and that its commit is on the protected `main` branch, and fails otherwise. A push without a tag starts no release.
- The workflow runs on GitHub-hosted arm64 runners, never on self-hosted ones.
- Every build step runs in a container image pinned by digest, never by a moving tag. A separate workflow builds these images from base images pinned by digest and from pinned package versions and downloads, publishes them to the GitHub container registry under `ghcr.io/znerol2/`, and records their digests.
- Workflows reference each action by its full commit hash.
- Permissions are per job and as small as each job needs: `contents: read` to check out; `id-token: write` and `attestations: write` to attest; `contents: write` only for the job that uploads the files to the draft release; `packages: write` only for the image workflow, plus `id-token: write` and `attestations: write` if it attests the images it publishes.
- Third-party sources are fetched by commit hash and checked against a recorded checksum.
- File names carry the version and the short commit, for example `nmos-rpi-airplay-gateway-0.1.0-<commit>-arm64.tar.gz`.
- Archives are built for a stable digest: file times from the commit time (`SOURCE_DATE_EPOCH`, for the tools that honor it), files in sorted order, fixed owner and permissions, and fixed compression settings. For the gateway tarball, the workflow builds twice from clean folders and fails if the digests differ. The SD card image doesn't get this check, because a bit-for-bit reproducible image is parked.
- A running gateway reports its version, commit and manifest digest in `/status`, the NMOS node description and the diagnostics file. That names the release a gateway claims to run; the files themselves are checked with the script above.

**What stays manual.** The owner creates each tag. The workflow creates a draft release, and the owner checks it and publishes it. A build on the Mac is for development only, and it has no attestation. Built in the image that `release/build-image` names, a rebuild of a commit gets the workflow's manifest, so its digest can match the release's.

**Packages.**
- **WP-R1, in wave 3 after WP-F1:** the gateway release tarball, the build-image workflow, `SHA256SUMS`, the SBOM and the attestations. A script checks a downloaded release against its digests and manifest, and the same build entry point runs in a local container for offline tests. Sonnet 5.5, High. The challenger reviews the workflow permissions and the pinning. Two stop 3 decisions land here too: the Pi 4 driver builds from the raspberrypi/linux commit of `6.18.65+rpt-rpi-v8`, and the retired tone node (`nmos/tone_adapter.py` (kept in the lab archive), `nmos/tone_sender.c` (kept in the lab archive), `nmos/pi4/` (kept in the lab archive)) leaves the repository.
- **WP-R2, with the appliance image (WP-I):** the same for the SD card image. The update package (WP-U) installs only a release whose digest and signature check out.

The image workflow runs on pushes to `main` that change a build image, so it first runs with the first such push. The release workflow runs only for a version tag, so it first runs with the first tag.

## One installer and one image for every Pi model

The Ansible roles (WP-F2) set up every Pi model the same way, and the image (WP-I) is built from them. Where the board itself can answer a question, neither keeps a list of models.

- **One installer.** The roles are the only code that sets up a board. A manual install, a run across several boards and the image build all use them, so no setup step exists in two places. A second run changes nothing.
- **Decide on the board, at boot.** One 64-bit image runs on the Pi 3, Pi 4 and Pi 5. The image-time roles therefore install every tuning unit, and each unit decides at boot whether it applies. A card moved to another board still works. First-boot provisioning (WP-J) and the device-time roles use the same checks.
- **Check for the part, not the model.** Each tuning unit looks for the thing it tunes and does nothing if it's absent. `scripts/aes67-irq-cpus.sh` already works this way: it pins the USB interrupt threads only where the `dwc_otg` controller exists. The macvlan kworker priority, the VCHIQ thread priority, the stream port's traffic priority and the reply route for the access port follow the same rule. A new model then needs no code change.
- **A model list only for what tests found.** Some behavior can't be detected, such as the Pi 4 firmware stall that the patched driver handles under D6. Keep these facts in one small data file, keyed by the model string in `/proc/device-tree/model`, and let the settings file override each one.
- **The same latency on every model.** The receiver target, graph quantum, sink periods and packet time get one value for all models, set from the slowest model's measured limit. The models differ only in how they reach it: drivers, pinning and priorities. To run a board that measured better at a lower value, change its settings file.
- **Keep the patched driver through kernel updates.** Where the data file asks for the patched `snd-bcm2835`, the role installs it so that each kernel update rebuilds it, for example with DKMS.
- **Show what's active.** The `verify` role, and a command on the board, list each tuning with its state: active, not needed on this board, or missing. A loaded stock driver where the data file asks for the patched one counts as missing. The wave 4 results include this list for each board.

## Upstream: the `snd-bcm2835` period fix

An outside agent follows the separate order in upstream/snd-bcm2835/WORK_ORDER.md (kept in the lab archive). It writes only into that folder and doesn't touch the boards.
- **Stage 1:** a plain ALSA reproduction tool and an issue text. The issue is sent only if the tool reproduces the bug on a stock Pi 4.
- **Stage 2:** the general v4 patch. It follows only if Raspberry Pi engineers respond and want one.

Until then, the Pi 4 keeps v3 under decision D6. If upstream never takes a fix, the cheapest long-term option is the stock driver at 3 × 480 + 480 (40 ms), with no module to maintain.

## After the exit gate: the standalone appliance

The appliance plan (kept in the lab archive) takes the release from here to a ready-made SD card image that someone who isn't an expert can set up. It adds these packages:

- WP-I: image build
- WP-J: first-boot provisioning
- WP-W: web page
- WP-S: interoperability
- WP-U: updates and rollback
- WP-T: user test

The appliance plan also lists owner decisions A1 to A7.

On 2026-12-19 the owner decided how the image is written and set up: a setup access point with a configuration page, no root and no default password. [WP-I](appliance-decisions.md) records those decisions and what they change in the appliance plan.

## Alternative: run a wave as a workflow

Each wave could run as one scripted multi-agent workflow instead of separate agent calls. Prefer separate agent calls driven by the lead: each wave needs a contract or a design decision from the owner before the next one, and each diff needs the lead's review. If you want a wave to run unattended, say "use a workflow" for that wave.
