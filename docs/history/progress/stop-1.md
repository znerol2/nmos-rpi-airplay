# Review stop 1: wave 0

[Work order](../work-order.md) · [Parked items](../parked.md)

Status: wave 0 is complete, and the external review is done. Work waits for the owner's decisions at the end of this note.

Wave 0 prepares the later waves. It closes no finding. It adds the offline test bed, two design notes that an independent model reviewed, and the history scan for the public repository.

## Packages

| Package | Agent | Result | Independent review | Size against budget |
| --- | --- | --- | --- | --- |
| WP-01 test bed | Sonnet 5.5, High | `tests/run-all.sh` runs five suites in a Debian 13 arm64 container. The lead fixed four things: the image now rebuilds when the Dockerfile changes, the node suite skips without nmos-cpp, a test no longer checks a hard-coded number, and the list of missing seams moved out of the public README into this note. | Lead review of every line | About 30 lines of production script (`nmos/build/rebuild-node.sh`). Tests don't count. |
| WP-M clock design | Opus 5.5, `xhigh` | [er-08-clock-design.md](../clock-design-note.md) | Fable 5.2, High. Two corrections, now in the note: read the applied UTC offset from `GRANDMASTER_SETTINGS_NP`, and give the clock a 15 s recovery window after an outage, because holdover drift is 2.3 ppm (median) to 24 ppm (95th percentile), not under 1 ppm. Also: a lost grandmaster shows only in `portState`. | About two pages plus 10 test rows |
| WP-K driver analysis | Opus 5.5, `xhigh` | [er-09-driver-analysis.md](../driver-v3-analysis.md). The concern in ER-09 can't occur with the deployed sink settings. No v4 patch. | Fable 5.2, High. The analysis holds. One new case, now in the note: v3 raises an extra XRUN after a start when the first completion count lands near half a period (26 of 480 values). The note adds a graph-driver guard and tighter test criteria. | About two pages plus lists |
| WP-P part 1 history scan | Sonnet 5.5, Medium | No secrets in 248 commits. Details below. | Not needed: read-only scan | Not applicable |

## Tests

`NMOS_INSTALL=<nmos-cpp install> tests/run-all.sh` passes all 22 tests: `tools` 12, `rtp_rx` 2, `sender` 2, `adapter` 3, `node` 3. The full run takes about 40 s, or 14 s with the node already built. Without `NMOS_INSTALL`, the three node tests are skipped with a reason.

The tests fail for the right reasons. Four one-line changes to production code, each run on a throwaway copy, made the matching suite fail:

| Change | Suite | Result |
| --- | --- | --- |
| `nmos/rtp_rx.c` (kept in the lab archive): reverse the packet length check | `rtp_rx` | Fails: 16,000 bad packets |
| `scripts/phase4-ptp-sender.c` (kept in the lab archive): timestamp stride one frame too long | `sender` | Fails on the timestamp step |
| `nmos/adapter.py`: skip `rx_stop()` on deactivation | `adapter` | Fails: the receiver is still running |
| `nmos/src/node_implementation.cpp`: ignore an adapter error | `node` | Fails: the refused activation returns 200 |

Each wave 1 package shows its new tests failing on today's code before it fixes anything.

## Defects found during wave 0

These are outside the review's findings. Each now belongs to a package.

| Defect | Found by | Goes to |
| --- | --- | --- |
| The gateway unit uses `Requires=` on the PTP unit. A `ptp4l` crash restart tears down the network namespace under the running gateway. | WP-M review | WP-F2: `BindsTo=` |
| The graph template says the analog sink isn't the graph driver, but PipeWire forces it to be. The Pi 4 driver choice depends on the sink being the driver. | WP-K review | WP-F2: fix the template, check at start |
| The adapter parses `pmc` output with regular expressions that take the first match. Several datasets in one call repeat field names. | WP-M review | WP-D |

## Not proven

- The double close after a start: its likelihood depends on where a start falls in the firmware's 10 ms tick, which nobody has measured. Board runs R4 and R8 measure it.
- Holdover drift comes from one older log. Live test L1 measures it.
- `pmc 'GET GRANDMASTER_SETTINGS_NP'` returning 37 on the boards, and vDSO clock reads on the Pi 3. Both are read-only checks for wave 4.

## External review

Codex (`gpt-6.2-sol`, high effort, read-only) reviewed both wave 0 commits. Its verdict: wave 1 can go ahead once the receiver test is fixed and the wave 1 briefs say what each package must prove. The lead checked each finding against the code and applied it, apart from the two noted below.

| Finding | Change |
| --- | --- |
| The receiver test sent before the multicast join, and the generator wrote a malformed header extension. | The test waits for the join in `/proc/net/igmp`. The extension is one valid RFC 8285 element. |
| Several tests would pass with the behavior broken. | The adapter test also checks an unlocked reply from a second grandmaster. The node tests check that the refusal came from the adapter and that IS-05 `/active` matches. The rate test times the sender, not the capture thread. |
| The test runner split a path with spaces, and the node build used two paths for one CMake cache. | Fixed in `tests/run-all.sh` and `nmos/build/rebuild-node.sh`. |
| D8: a port that loses Sync but keeps Announce stays in `SLAVE`. Clock-driven and IS-05 starts could race. Restart times didn't agree. | The clock note sets `syncReceiptTimeout 3`, sends every `start` and `stop` through one worker with a generation check, and makes every restart follow the 10 s settle rule. New tests M8 and a Sync-only part of L1. |
| D6: plan sections 12.21 and 12.24 already record sink XRUNs with v3. The proof assumes C ≤ S. R5 and R7 changed two things at once. | The driver note records the XRUNs and keeps ER-09 open. R5 is now a matched control. The guard adds interrupt mode and a check of the negotiated parameters. |
| D7: today's results miss both proposed criteria. | Recorded in D7. WP-A builds the limits as settings. |
| Wave 1 briefs were too loose. | WP-A checks full windows and the expected stream. WP-B adds four regression tests and reuses `--quantum`. WP-C binds the socket and tests the source address on the wire. |
| `BindsTo=` alone doesn't restart the gateway. | WP-F2 states the behavior: stop before the namespace goes, start again once PTP is ready. Wave 4 tests it with `kill -9`. |
| Appliance: the claim window doesn't prove possession; no `sudo` blocks Ansible over SSH; first-version scope contradicted itself. | The claim needs the Imager password or a setup code from the boot partition. A developer image keeps `sudo`. Writable paths and rollback are specified. Clock leading, the collision check and the 3B+ moved to "later". |
| Publishing: small compressed captures passed the export, and links to dropped files would break. | The export drops every compressed file, works from a named commit, and the pre-push check covers dead links and the commit author. |
| Upstream stage 1: the control changed both the client and the buffer. | The control uses the same tool with only the buffer changed. A reproduction needs the traced sequence, not an XRUN alone. |

Not applied:

- **Move the model assignments out of the work order.** They stay: they show how a machine-assisted project was run, which is part of what the public repository is for.
- **One commit per package.** Wave 0 is one commit because the owner asked for that. The public import absorbs it, and wave 1 returns to one commit per package.

Parked from the review: the free-port helper releases the port before the test binds it, a small race that hasn't caused a failure.

## Decisions for the owner

The owner agreed to all seven as recommended on 2026-12-12.

1. **D8, clock behavior.** Approve the revised [recommendation](../clock-design-note.md#recommendation-for-d8): the UTC offset from `ptp4l`, `syncReceiptTimeout 3`, 60 s of holdover and a 15 s recovery window (both provisional until test L1), one start and stop worker, and one snapshot. For step detection, the lead recommends (b), parking it, on the condition that wave 4 tests a `ptp4l` crash. Codex disagreed with the first version; its points are now in the note.
2. **D6, Pi 4 driver.** Keep v3 at 2 × 480 frames, headroom 0, as an experiment with the guards, stock 3 × 480 + 480 as the fallback, and ER-09 open until the board runs. Codex agrees.
3. **D7, release limits.** No decision needed before wave 1. Before wave 4, set the Pi 3 S1 offset limit and the S6 underrun limit.
4. **P-02, continuous integration.** Run `tests/run-all.sh` on GitHub Actions, with a cached nmos-cpp build and a job that fails if the node suite skips. Codex agrees.
5. **The public repository.** Codex advised reviewing the export before switching anything. The lead now proposes this order:
   1. Fix the private values in the lab archive (the build scripts, two files in `nmos/pi4/` (kept in the lab archive), `scripts/phase7/setup-unrouted-ap.sh` (kept in the lab archive), the two serials) and commit.
   2. Build the public repository in a separate folder: commit 1, the import, and commit 2, the tidy. The commit identity is `znerol2` with the account's GitHub no-reply address.
   3. Run the checks, then an external review of both public commits.
   4. Only then, rename this folder to `rpi-airplay-lab` and move the public repository to this path.

   Pushing to `nmos-rpi-airplay` still needs a separate go.
6. **`docs/ENGINEERING_REVIEW_BRIEF.md` (kept in the lab archive).** Keep it there, as Codex suggests. The review's scope table then names it as private evidence.
7. **Upstream report.** upstream/snd-bcm2835/WORK_ORDER.md (kept in the lab archive) has the corrected test plan. You start the outside agent when you want stage 1.

## Next: wave 1

WP-A (acceptance harness), WP-B (C receiver) and WP-C (C sender) run in parallel. If D8 is decided, WP-C also takes the sender part of the clock design. The seams below and the review's additions to the briefs go into each package's prompt.

### Missing seams for the next packages

Found while building the test bed. A seam is a place where a test could control or observe the code.

- **`nmos/rtp_rx.c` (kept in the lab archive) (WP-B).**
  - Counters exist only as text once a second and in the `SUMMARY` line.
  - Nothing is counted per source, or for header extensions, CSRC entries, padding or SSRC changes.
  - Audio is observable only through the `--out` FIFO.
- **`scripts/phase4-ptp-sender.c` (kept in the lab archive) (WP-C).**
  - The clock is `CLOCK_REALTIME` plus a fixed `--utc`, so a test can't step or slew it. The clock note proposes an `LD_PRELOAD` shim.
  - The control socket isn't covered by a test.
- **`nmos/adapter.py` (WP-D).**
  - There is no `main()`: argument parsing, the poll thread and the server start on import.
  - Time is real: a sender PATCH waits 2 s, the PTP poll runs every second, and the receiver wait is up to 6 s.
  - It needs root and a real user.
  - Fixed names: `NS=aes67-mv`, `INST=p3s3`, `ptpmv0`, `aarch64-linux-gnu`.
  - SIGTERM doesn't stop a receiver the adapter started.
- **`nmos/src/*` (WP-E).**
  - It needs a named interface with an IPv4 address and rejects `lo`.
  - A failed activation returns a generic HTTP 500, and the adapter's message appears only in the node log.

## WP-P part 1: history scan

Scanned all 248 commits on all branches, plus the tracked tree. The scan was read-only.

- **Secrets: none.** Gitleaks over the full history reported no leaks. Targeted searches for password hashes, private keys, tokens, `.pem` and `.env` files, `authorized_keys` and vault files found nothing. The words "password" and "passphrase" appear only in rules such as "pass the sudo password through `sudo -S` on standard input". The Wi-Fi access point script prompts for the passphrase at run time and stores none. No secret exists only in history.
- **Commit identity:** one author and committer for all commits, with the owner's short name and a local machine address. No real email address.
- **No attribution lines or AI tool names** in any commit message. Nine documents mention Claude or Anthropic. They are kickoff and handoff prompts, which stay in the lab archive.

Owner decisions on these items (2026-12-12), and how the lead applies them:

| Item | Where | Decision | Applied by |
| --- | --- | --- | --- |
| Two full CPU serials | `docs/AES67_PHASE8_CROSS_PLATFORM_TEST_PLAN.md` (kept in the lab archive) lines 206 and 763 | Shorten to the six-hex suffix. | Export rules |
| The home Wi-Fi network name | `scripts/phase7/setup-unrouted-ap.sh` (kept in the lab archive) line 14. The scan pointed at line 22, but that line holds the access point's own default name. The home network name is the profile the script restores on `--undo`. | Remove it from the code. | Script change: record the active profile at setup, restore it on `--undo`. The access point name defaults to `GATEWAY_NAME`. |
| The owner's user name and home paths | 22 files at `HEAD` and the commit identity | Nothing that goes to GitHub contains it. | Export rules, and a new public commit identity |
| Lab addresses | About 3,000 occurrences, mostly in `docs/phase7-results` (kept in the lab archive) | Keep them. | None |
| WAV captures | 18 files of 13 to 26 MB in history; `.git` is 194 MB | Nothing that goes to GitHub contains them. | Fresh public repository |
| Three tracked `.log` files | `docs/phase7-results/run-*/monitor/alerts.log` | Keep them as records. | None |

The method is in [Publishing: a fresh public repository](../work-order.md#publishing-a-fresh-public-repository-wp-p).
