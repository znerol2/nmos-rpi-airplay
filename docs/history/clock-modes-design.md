# WP-N: clock modes

[Work order](work-order.md) · [Clock note](clock-design-note.md) · [Adapter contract](../adapter-contract.md) · [Requirements matrix](requirements-matrix.md) · [Parked items](parked.md)

Status: the owner settled every [decision](#open-decisions) on 2026-12-18, each as recommended. The holdover length waits for L1. The owner's aim for the build: safe code that a senior developer reviews, maintains and enjoys reading; no detail beyond what the rules need.

This package decides what the sender does when it loses PTP. The owner asked for two modes on 2026-12-18, "compatibility with both modes", designed in a work page first:

- **Strict mode** is plain AES67 and ST 2110, the D8 design in the [clock note](clock-design-note.md#recommendation-for-d8). After a loss, the sender keeps sending for up to 30 s of holdover, then stops. The adapter keeps the IS-05 activation and starts the sender again once the clock is valid.
- **Fallback mode** follows the clock signalling of VSF TR-10-1 (IPMX). After 30 s of holdover the sender keeps sending on its own clock, and its SDP and NMOS resources say so. When PTP returns, they name the grandmaster again.

## Why

Board run of 2026-12-18: the Pi 3 sent at 125 µs on the release of commit 25cca79 for 290 s. PTP (UDP 319 and 320, both directions) was blocked in the gateway namespace for 45 s, then for 90 s, then only incoming Sync (UDP 319) for 10 s. The other board captured the stream.

- ptp4l: on each block, `sendto` failed and the port went from `SLAVE` to `FAULTY`, then to `LISTENING` 16 s later. With `clientOnly 1` it never became a leader.
- The adapter showed `holdover` 2 s after each full block. After the 45 s block it was `valid` again 4 s after the return; ptp4l's first offset was −242 µs, about 5 ppm of drift.
- The 90 s block made the clock `invalid` at 60 s of holdover, and it was `valid` again 12.5 s after the return. Throughout, `sender.active` stayed true, and the capture showed 8,000 packets a second with no gap of 1 ms or more and no sequence jump.
- The Sync-only block went unseen: ptp4l logged no offsets for 10 s, the port stayed `SLAVE`, and the adapter stayed `valid`. `scripts/phase2-mv-ptp4l.conf` (kept in the lab archive) in that release lacks `syncReceiptTimeout 3`, which D8 approved. That is a separate bug (see [N0](#n0-prerequisite-outside-this-package)).
- An earlier `kill -9` of ptp4l stopped the whole gateway (`BindsTo=`, `scripts/aes67-gateway.service:5`), and it came back in 62 to 66 s.

So today the gateway follows neither mode. It keeps sending after the clock turns invalid, because the clock-driven stop isn't built (`adapter-contract.md` "Not built"; `poll_ptp` only logs a state change, `nmos/adapter.py:161-162`). Its SDP keeps naming the grandmaster (`nmos/adapter.py:216-217`), so after 60 s it claims a reference that the stream no longer follows.

At stop 3 (decision 2) the owner deferred the clock-driven stop until the wave 4 ptp4l crash test. That test has run: the gateway sends nothing while ptp4l restarts, so the condition is met. The same test meets the condition of D8 option (b).

## Modes

### Common to both modes

- The clock states and their rules stay as in the [adapter contract](../adapter-contract.md#clock): settle after 10 good polls, holdover up to 30 s, 15 s recovery window, 250 µs lock limit (`nmos/ptp_clock.py:12-18`). L1 set the 30 s and supports the 15 s: the offset was under 250 µs within 5.4 s of each return.
- `mediaclk:direct=0` in every state. The sender's RTP timestamps are (start + k packet times + U) × 48,000 on `CLOCK_REALTIME` (`scripts/phase4-ptp-sender.c:484-486`), so the media clock is derived from the sender's own clock whether or not PTP steers it. ST 2110-10 §8.3, TR-10-1 §10.5 and TR-10-9 §9 give `direct=0` for that case. `mediaclk:sender` is for media that runs on another clock than the sender's, such as an unlocked baseband input.
- IS-05 `master_enable` and `rtp_enabled` show the activation the adapter keeps (`sender.enabled`, new), not whether packets flow. Today the node copies `sender.active` into both (`nmos/src/node_implementation.cpp:442-443`) and saves `master_enable` to the state file (`:597`, `:680-700`), so a clock-driven stop would also erase the saved activation.
- The IS-05 transport file is the SDP from `/status`, within one node poll (1 s). The SDP's `o=` version rises whenever its text changes (`nmos/adapter.py:238-241`).
- The node keeps listing `clk0` (internal) and, once a clock was valid, `clk1` (PTP) with `locked` from `ptp.locked` (`node_implementation.cpp:262-270`).

### Strict mode

| Clock state | Sender | SDP `ts-refclk` | IS-04 source clock; `clk1.locked` | `/status` |
| --- | --- | --- | --- | --- |
| Before the first valid clock | Not started. An activation gets 409. | `localmac=<MAC>` | `clk0`; no `clk1` | `invalid`, `clock: internal` |
| Valid | Sends while activated. An activation sends `start U G`. | `ptp=IEEE1588-2008:<gmid>:<domain>` | `clk1`; true | `valid`, `clock: ptp` |
| Holdover, up to 30 s | Keeps sending. An activation gets 409. | Unchanged | `clk1`; false | `holdover` |
| Invalid: 30 s of holdover, 3 polls over 250 µs, or timescale off | The worker sends `stop`. The activation stays. An activation gets 409. | Unchanged: the last valid clock | `clk1`; false | `invalid`, `enabled: true`, `active: false` |
| Same grandmaster back, from holdover | Keeps sending. The 250 µs rule waits 15 s. | Unchanged | `clk1`; true | `valid` |
| Same grandmaster back, from invalid | `start U G` after 10 good polls: same SSRC, next sequence number | Unchanged | `clk1`; true | `valid` |
| New grandmaster or new UTC offset | `stop` at the first poll that shows it, `start U G+1` after 10 good polls. A new U gives a new SSRC (`scripts/phase4-ptp-sender-control.h:109-110`). | New `gmid` when the clock turns valid, version +1, before the first packet | `clk1` with the new `gmid`; false, then true | `generation` +1 |

The SDP never changes because the sender stopped. That matches ST 2110-10 §7.3 Note 2: a sender that restarts with the same parameters lets receivers resume without a new SDP.

### Fallback mode

| Clock state | Sender | SDP `ts-refclk` | IS-04 source clock; `clk1.locked` | `/status` |
| --- | --- | --- | --- | --- |
| Before the first valid clock | As strict: not started, 409 | `localmac=<MAC>` | `clk0`; no `clk1` | `clock: internal` |
| Valid | As strict | `ptp=…` | `clk1`; true | `clock: ptp` |
| Holdover, up to 30 s | Keeps sending. An activation starts the sender with the published U and G. | Unchanged `ptp=…` | `clk1`; false | `holdover`, `clock: ptp` |
| Invalid, any cause, no pull over 1 ms | Keeps sending, no command. An activation starts it. | `localmac=<MAC>`, version +1 at the first invalid poll | `clk0`; false | `invalid`, `clock: internal` |
| Same grandmaster back, from holdover | As strict | Unchanged | `clk1`; true | `valid` |
| Same grandmaster back, from invalid | Keeps sending while ptp4l pulls the clock in. No command when valid: the generation is unchanged. | `ptp=…`, version +1 when valid | `clk1`; true | `clock: ptp` |
| New grandmaster, same U | Keeps sending, then `start U G+1` when valid. That changes the generation, not the stream: no gap, same SSRC (`tests/sender/test_control.py:140-146`). | `localmac` at the first poll, then the new `gmid` when valid; +1 each | `clk0`, then `clk1` | `generation` +1 |
| New UTC offset | Keeps sending with the old U, then `stop` and `start U' G+1` when valid: about 2 s of gap, new SSRC | As the row above | As the row above | `generation` +1 |
| Pull over 1 ms: invalid, port `SLAVE`, offset over 1 ms | `stop` until the offset is 1 ms or less, then `start` with the published U and G. The activation stays. An activation gets 409. | `localmac=<MAC>` | `clk0`; false | `enabled: true`, `active: false` |

Holdover looks the same in both modes, so short outages never change the SDP. The modes differ only once the clock turns invalid.

The pull limit exists because ptp4l steps the clock only once per process and then only slews it ([clock note](clock-design-note.md#evidence)). Its correction grows with the offset, so after a long outage or a far-off new grandmaster it would move the stream's rate a long way. The 2026-12-18 run suggests the scale: after the 90 s block the clock was valid 12.5 s after the return, so ptp4l pulled roughly 0.3 ms or more in under 3 s, about 100 ppm or more (an inference from the drift rate, not a measurement). The 1 ms limit is provisional; L1 measures the rate.

### A fallback stream at a Pi receiver

No work is needed. `sdp_check` accepts a non-PTP `ts-refclk` with a log line (`nmos/adapter.py:514-517`). `rtp_rx` plays from its ring and follows the sender's rate with a delay-locked loop on the fill (`nmos/rtp_rx.c:23-24`). The stock engine gets no PTP option (`nmos/adapter.py:648-662`). In the lab, the Pi receivers already play the macOS AES67 endpoint, which sends with `ts-refclk:localmac`, at 1 ms. A receiver activated with the `ptp` form keeps playing when the sender switches. Not tested: a `localmac` stream at 125 µs into a Pi receiver.

## The setting

| Item | Value |
| --- | --- |
| Key | `aes67_clock_mode` in `settings.json`, named like `aes67_sender_ptime_us` |
| Values | `strict` (default) or `fallback`. The name says what happens; it doesn't claim a standard. |
| Validation | One entry in `GATEWAY_SETTINGS`, `scripts/aes67-settings.py:33-42`: `("CLOCKMODE", "strict", ("strict", "fallback"))`. Another value stops the gateway with status 2 and names the key (`:137-138`). |
| Where it's read | The runner passes `--clock-mode "$CLOCKMODE"` to the adapter in `start_adapter`, `scripts/aes67-run-parts.sh:22-29`. The node doesn't read it; it follows `/status`. |
| A change | Takes effect at the next gateway start, like every `aes67_*` key. Edit `settings.json` and restart the gateway service, then switch the sender off and on in Crosspoint so it stores the new manifest. |

Recommended default: `strict`. It is the approved D8 behavior and matches the release's AES67 and ST 2110 claim. A stream that runs off PTP drifts against receivers that play on PTP time, by about 0.3 ms a minute at the 5 ppm measured, until they drop late packets. Strict mode ends that with a clean stop. Fallback mode helps where continuity matters more and the receivers follow the sender's rate, as the Pi receivers do.

The adapter also gets `--holdover-s` (default 30), in the pattern of `--lock-ns` (`nmos/adapter.py:47-52`). The tests use it to shorten holdover. It isn't a settings key; L1 decides whether the release needs one.

## Design

### Files

`nmos/adapter.py` has 818 lines, over the rule 11 limits (P-65). New logic goes into a new module, and the adapter only wires it in.

| File | Job | Change |
| --- | --- | --- |
| `nmos/clock_policy.py` (new) | What the sender does in each clock state, under the strict or the fallback mode. Pure functions, no I/O, tested with virtual time like `ptp_clock.py`. | `PULL_LIMIT_NS = 1_000_000`; `pulling(poll)`; `sender_clock(mode, clock)` returns `ptp` or `internal`; `start_refusal(mode, clock, poll)` returns `None` or the 409 text; `next_command(mode, clock, poll, enabled, running)` returns `None`, `start`, `stop` or `restart`. About 70 lines. |
| `nmos/ptp_clock.py` | Clock rules, unchanged | `next_clock` takes the holdover time, `check_holdover` uses it, `HOLDOVER_S` stays the default. About 4 lines. |
| `nmos/adapter.py` | Wiring | `--clock-mode`, `--holdover-s`; the worker; `patch_sender` asks `start_refusal`; `sender_sdp` takes the clock to name; three status fields. About 45 lines. |
| `scripts/aes67-settings.py`, `scripts/aes67-run-parts.sh`, `release/build.sh:43` | Setting and shipping | One line each. The release copies modules by name, so the new module must be listed. |
| `nmos/src/node_implementation.cpp` | NMOS signalling | Parse `enabled` and `clock`; `master_enable`, `rtp_enabled` and the IS-04 subscription from `enabled`; `source_clock` from `clock`; IS-04 sender version on a transport file change (P-30). About 25 lines. |
| `nmos/mock_adapter.py` | Contract double | The three fields and a `POST /mock/sender` control. About 20 lines. |
| `scripts/phase4-ptp-sender.c` (kept in the lab archive), `nmos/rtp_rx.c` (kept in the lab archive) | None | `start U G` while sending with the same U already only relabels the generation. |

### Rules of `next_command`

`running` is the sender's status reply (`sending`, `utc_offset`, `clock_generation`), or `None` when it doesn't answer. `enabled` is the adapter's kept activation, `sender["active"]` (`nmos/adapter.py:103-107`, set at `:363-364`).

1. Not enabled, or no answer from the sender: `None`. IS-05 owns the sender then.
2. Strict, clock `invalid` and sending: `stop`. Strict, `holdover`: `None`.
3. Fallback, pulling in (clock `invalid`, port `SLAVE`, offset over 1 ms): `stop` if sending, else `None`. A clock that comes back from holdover stays `valid` and keeps sending, as in strict mode.
4. Fallback, not sending, a clock was published: `start`. Strict, `valid`, not sending: `start`.
5. `valid` and sending with another U than the published one: `restart`. With the same U but another generation: `start` (relabel).

`start_refusal`: strict refuses unless `valid`; fallback refuses before the first valid clock and while `pulling`. `sender_clock`: `internal` before the first valid clock, and in fallback mode while the state is `invalid`; `ptp` otherwise.

### One worker for clock-driven commands (P-23, M8)

- All sender commands already run one at a time: a PATCH holds `change_lock` across its waits (`nmos/adapter.py:811-812`). A new worker thread sends the clock-driven ones under the same lock, so a clock command never interleaves with an IS-05 one.
- The poll thread (`:149-163`) sets a `threading.Event` when the state, the generation or `pulling` changes. `patch_sender` sets it at its end. The worker waits on it, takes `change_lock`, asks the sender for its status, reads the clock under `state_lock`, and runs `next_command` once. It runs `start`, `stop` and `restart` through `sender_switch` (`:326-337`), which checks the packet counter.
- While a command fails or the sender doesn't answer, the poll wakes the worker once a second, so it tries again; it logs the fault when it changes and when it clears. A sender that stops sending for good is the runner's case.
- The race in P-23: `patch_sender` reads U and G once (`:345-346`) and starts the sender about 2 s later. A change in between sets the event, and the worker runs right after the PATCH releases the lock, with the current snapshot. In strict mode it stops a sender that started on a clock that turned invalid. In fallback mode it relabels or restarts once the clock is valid. Until then, `/status` shows the sender's own U and G next to `ptp.generation`. This closes P-23.

### How the node learns of a change

Through the one `/status` snapshot it already reads every second (`node_implementation.cpp:1552-1600`). The adapter builds the clock, the sender fields and the SDP under one hold of `state_lock` (`nmos/adapter.py:246-261`). The node's change key covers every non-counter field (`node_implementation.cpp:198-215`), and its clock key covers the clock list and the source clock (`:1444-1463`). The new fields reach both without further change.

| `/status` field | Meaning |
| --- | --- |
| `sender.enabled` (new) | The activation the adapter keeps: true from an IS-05 start until an IS-05 stop, through any clock-driven stop |
| `sender.active` | Unchanged: the sender answers and sends |
| `sender.clock` (new) | `ptp` or `internal`: the clock the SDP names now |
| `sender.clock_mode` (new) | `strict` or `fallback`, from `--clock-mode` |

The node takes `master_enable`, `rtp_enabled` and the IS-04 subscription from `enabled`. Its source refers to `clk0` when `gmid` is empty or `clock` is `internal`, and to `clk1` otherwise. In IS-04, `clk1.locked` false already means "no defined relationship to the external reference" ([`clock_ptp.json`](https://github.com/AMWA-TV/is-04/blob/v1.3.3/APIs/schemas/clock_ptp.json)), and `clk0` is "a clock with no external reference" ([`clock_internal.json`](https://github.com/AMWA-TV/is-04/blob/v1.3.3/APIs/schemas/clock_internal.json)).

### SDP versions and Crosspoint

- Strict mode changes the SDP only for a new grandmaster or UTC offset, as today. Fallback mode adds two changes per outage of more than 60 s: to `localmac` at the first invalid poll and back when the clock is valid. Each raises `o=` and, through the node, the transport file.
- Crosspoint, the lab's controller, stores a sender's manifest after a restart only once the sender is switched off and on in IS-05. If it treats an SDP change the same way, it keeps the `ptp` form during the free run, and a connection made through it then hands receivers the old SDP. Not proven either way. A Pi receiver accepts either form. A receiver that plays on PTP time would treat the stream as PTP-aligned while it drifts.
- N2 promotes P-30: the node raises the IS-04 sender's version when the transport file changes, so a controller that watches the registry can see it. Whether Crosspoint then reads the manifest again is not proven; L1 records it.

## Packages

Each package uses the work order's [brief template](work-order.md#brief-template-for-each-agent), with one commit each and the challenger's review of N1 and N2.

### N0: prerequisite outside this package

- `syncReceiptTimeout 3` in `scripts/phase2-mv-ptp4l.conf` (kept in the lab archive), the D8 line missing from the release of commit 25cca79, with a test in the pattern of `tests/units/test_units.py:57-61`. One line plus a test. It must be committed and on both boards before L1, because L1's Sync-only part needs it.
- The same D8 line also asks for `utc_offset 37`. It doesn't change WP-N's behavior; the lead may fold it into the same fix.

### N1: adapter clock modes

- **Role:** real-time builder (Opus 5.5, High), own worktree.
- **Owns:** `nmos/clock_policy.py` (new), `nmos/ptp_clock.py`, `nmos/adapter.py`, `scripts/aes67-settings.py`, `scripts/aes67-run-parts.sh`, `release/build.sh`; tests in `tests/adapter/` (new `test_clock_policy.py` and `test_clock_follow.py`, `harness.py`, `conftest.py`), one row in `tests/runner/test_settings.py`, and the module lists in `tests/build/test_release_source.py:22` and `tests/ansible/release.py:55`.
- **Budget:** about 150 changed production lines.
- **Needs:** this page approved, the open decisions settled, and the lead's update of `adapter-contract.md` (fields, sender, clock, and the "Not built" paragraph) before it starts.
- **Done when:** every N1 test below passes, each with its fail-before evidence, `tests/run-all.sh` is green in a clean container (checker), and the challenger finds no open issue.

### N2: node clock signalling

- **Role:** real-time builder (Opus 5.5, High), in parallel with N1. The files don't overlap, and both build against the updated contract.
- **Owns:** `nmos/src/node_implementation.cpp`, `nmos/mock_adapter.py`, `tests/node/`.
- **Budget:** about 60 changed production lines.
- **Done when:** the N2 tests pass with fail-before evidence, and the node suite runs, not skipped.

### N3: documents

- **Lead:** `adapter-contract.md` before N1 and N2; afterwards S-14 and a new clock-loss row in `standards.md`, the new parked items, a pointer from the clock note to this page, and the work order's entry for WP-N.
- **Writer** (Sonnet 5.5, Medium): the setting and the claims of [Standards](#standards-and-claims) in the README's "Notes and limits". The README describes only what is built.

The RTCP Sender Report package is not part of WP-N; see [Parked items and risks](#parked-items-and-risks).

## Tests

Each test fails on today's code for the reason given, and stays as a regression test. Live runs come after N1 and N2 land.

### Offline: the rules, in virtual time (N1, `tests/adapter/test_clock_policy.py`)

Each test steps `ptp_clock.next_clock` with `pmc_reply` polls and chosen times, as `tests/adapter/test_ptp_clock.py` does, and feeds each clock to `clock_policy`. No test waits. Before N1 the module doesn't exist; the adapter tests below show the missing behavior on the running code.

| ID | Mode | Case | Expected |
| --- | --- | --- | --- |
| M3 | Strict | `LISTENING` with `gmPresent` still true, for 30 s, then for 70 s | 30 s: no command. 70 s: `stop` at the poll where 60 s have passed; `start` with (37, 1) at the 10th good poll. `sender_clock` is `ptp` throughout. `start_refusal` refuses in holdover and while invalid. |
| M4 | Strict | New grandmaster, same U, offset 80 µs | `stop` at the first poll; `start` with (37, 2) after 10 good polls |
| M5 | Strict | U from 37 to 38 | `stop` at the first poll; `start` with (38, 2) after settling. The sender picks the new SSRC itself. |
| F1 | Fallback | `LISTENING` for 70 s, then back | No command at any poll. `sender_clock` is `ptp` until 60 s, `internal` from the invalid poll, and `ptp` from the 10th good poll. |
| F2 | Fallback | New grandmaster, same U | No `stop`. `internal` at once; `start` with (37, 2) at valid, to a sender that sends |
| F3 | Fallback | U from 37 to 38 | No command while invalid; `restart` with (38, 2) at valid |
| F4 | Fallback | Back in `SLAVE` at 1.2 ms, falling 0.2 ms a poll | `stop` at the first poll over 1 ms; `start` at the first poll at or under 1 ms; nothing at valid |
| F5 | Fallback | Activation in holdover, while invalid, before the first valid clock, while pulling | Allowed, allowed, refused, refused |
| F6 | Both | Not enabled, or a sender that doesn't answer | Never a command |

### Offline: the adapter process (N1, `tests/adapter/test_clock_follow.py`)

Hooks: `run_adapter` (`tests/adapter/conftest.py:135-142`) takes extra options, so a fixture can pass `--holdover-s 2` and `--clock-mode`. `FakeSender` (`tests/adapter/harness.py:64-110`) gets `start_delay_s`, a wait before it answers `start`. `adapter.script("pmc", …)` already switches the poll replies. Each test walks one scripted sequence, about 35 s with the real 1 s poll and 10-poll settle, so the suite grows by about 70 s.

| ID | Sequence | Expected | Fails today because |
| --- | --- | --- | --- |
| M8 + M3 + M4, strict | Valid; PATCH `active: true` with `start_delay_s` 1.5; a new grandmaster during the delay; settle; then `LISTENING` until invalid; then `SLAVE` | The PATCH answers 200. The fake gets `stop` within 2 polls of the change and `start 37 2` after settling. On the outage, `stop` within one poll of invalid; `enabled` stays true, `active` false; the SDP version doesn't change. `start 37 2` after the return. | No command follows a clock change (`nmos/adapter.py:161-162`) |
| M8 + F1 + F2, fallback | The same sequence with `--clock-mode fallback` | No `stop` after the first start. `start 37 2` once the new grandmaster is valid. The SDP shows `ts-refclk:localmac` with a higher version within 2 s of invalid, and `ptp` again with a higher version after the return; `sender.clock` matches. | The SDP keeps the `ptp` form once a clock is published (`:216-217`) |

The builder shows the failure once on the unchanged adapter, with the real 60 s and a 75 s wait instead of `--holdover-s`, and records that run in the report. The committed tests use `--holdover-s 2`.

Also in N1: `aes67_clock_mode: "ipmx"` stops the gateway with status 2 and names the key (a row in `test_a_value_it_cant_use_is_refused_by_name`); one assertion in an existing runner start test that `/status` shows `sender.clock_mode: strict`; and the release lists name `clock_policy.py`.

### Offline: the node (N2, `tests/node/`, against the mock)

N2 adds the `/mock/sender` control first, then shows each test failing on the unchanged node.

| ID | Case | Expected | Fails today because |
| --- | --- | --- | --- |
| M7a | `/mock/sender {"sending": false}` while activated | IS-05 `/active` keeps `master_enable` and `rtp_enabled` true; the state file keeps `master_enable` true | The node copies `active` (`node_implementation.cpp:442-443`) |
| M7b | `/mock/sender {"clock": "internal"}`, then `"ptp"` | Source `clock_name` `clk0`, `clk1` listed with `locked` false, transport file with `localmac`, IS-04 sender version raised; then `clk1` and the `ptp` form, version raised again | The source clock follows only `gmid` (`:271-276`); the sender version doesn't move (P-30) |

### Live: L1 per mode (lead only, after N0, N1 and N2)

Eight runs of 290 s: two modes, both boards as sender, at 125 µs and 1 ms. The other board captures, locked to PTP. Each mode or packet time change is a gateway restart, which needs the owner's approval, followed by the Crosspoint off and on.

- Timeline: at 20 s block PTP for 45 s; at 105 s block it for 90 s; at 240 s block only incoming Sync for 10 s.
- Recorded every second: `/status` (state, `enabled`, `active`, `clock`, SDP version). Every 5 s: IS-05 `/active` and the source's `clock_name`, read only. ptp4l's log with offsets, servo state and the frozen `freq`.
- Gap rule: no gap of 1 ms or more at 125 µs or of 3 ms or more at 1 ms; no 100 ms window with more than 2 packets over nominal; no sequence jump.

| Part | Strict passes when | Fallback passes when |
| --- | --- | --- |
| 45 s block | `holdover` within 2 s, `valid` within 5 s of the return, the gap rule holds, the SDP version doesn't change, and the offset is under 250 µs within 15 s of the return. That time sets the recovery window. | The same |
| 90 s block | `invalid` at the end of holdover ±1 s; the last packet within 3 s of it; `enabled` true and `master_enable` true while stopped; packets again 10 to 25 s after the return, with the same SSRC and the next sequence number; SDP version unchanged | The gap rule holds for the whole run, with no SSRC change. `localmac` and a higher version within 2 s of `invalid`, source `clk0`; `ptp`, a higher version and `clk1` within 25 s of the return. Recorded: the largest rate change over 1 s windows during the pull-in, which tests the 1 ms limit. |
| Sync only | `holdover` within 5 s, `valid` again, no `stop` | The same |
| Whole run | ptp4l logs no step (servo state `s1`) after its first lock | The same; plus Crosspoint's stored SDP after the switch, recorded and not judged |

## Standards and claims

The owner changed the scope of S-14 on 2026-12-18. The fallback clock behavior is now in scope. The rest of IPMX stays out of scope, so the release makes no IPMX claim. IPMX conformance needs the whole TR-10 set, and TR-10-8 alone requires IS-11 (§7 item v), which S-14 keeps out of scope.

| Mode | The README and labels may say | Sources | Not proven, or not claimable |
| --- | --- | --- | --- |
| Strict | The sender sends only on a valid PTP clock. When PTP is lost, it keeps sending for up to 60 s, then stops and starts again by itself once the clock is valid. Its SDP always names the PTP grandmaster with `mediaclk:direct=0`. | [ST 2110-10:2022](https://pub.smpte.org/doc/st2110-10/20220328-pub/st2110-10-2022.pdf#page=15) §8.2 (`ptp` form for a device referenced to PTP) and §8.3; [§7.3 Note 2](https://pub.smpte.org/doc/st2110-10/20220328-pub/st2110-10-2022.pdf#page=10) (restart with the same parameters) | Holdover isn't defined in the texts read. The AES67 and ST 2059-2 clauses on clock loss weren't read. 60 s and 15 s are provisional until L1 on both boards. |
| Fallback | After 60 s without PTP, the sender keeps sending on its own clock, and its SDP names the sender's MAC address (`ts-refclk:localmac`) with `mediaclk:direct=0`. That is the form ST 2110-10 gives for a sender that isn't referenced to PTP, and the form VSF TR-10-1 (IPMX) also uses. When PTP returns, the SDP names the grandmaster again. The gateway isn't an IPMX device. | ST 2110-10:2022 §8.2, §8.3; [TR-10-1:2024](https://static.vsf.tv/download/technical_recommendations/VSF_TR-10-1_2024-02-23.pdf) §7.1 (free-running internal clock), §10.4, §10.5; [TR-10-9 v2 draft](https://static.vsf.tv/download/technical_recommendations/VSF_TR-10-9_v2_2025-05-13.pdf) §9 (`direct=0` for a synchronous sender) and §12 (a sender should update its clock description when its sync state changes) | Not claimable: "IPMX", "IPMX-compatible" or "IPMX sender". Missing: the `IPMX` token (TR-10-1 §10.1); RTCP Sender Reports with the Info Block (TR-10-1 §8.7, §8.10.1; [TR-10-3](https://static.vsf.tv/download/technical_recommendations/VSF_TR-10-3_2024-02-23.pdf) §11; TR-10-9 §8); a start without PTP (TR-10-1 §7); IS-11 ([TR-10-8](https://static.vsf.tv/download/technical_recommendations/VSF_TR-10-8_2026-01-06.pdf) §7 v). Unverified: the other TR-10-8 items, such as unicast DNS-SD by default (§7 b to e). While free-running the stream doesn't meet AES67 or ST 2110 timing. Receivers' handling of a mid-stream SDP change is not proven. |

Supported already, in both modes: the follower can't become a leader (`clientOnly 1`, `scripts/phase2-mv-ptp4l.conf:7` (kept in the lab archive)), as TR-10-1 §7.2 asks of a default IPMX device.

Avoid the word "asynchronous" for fallback mode. In TR-10-1 and ST 2110-10 terms the stream stays synchronous to the sender's own clock, which is why `mediaclk` stays `direct=0`; "asynchronous" there means `mediaclk:sender`. "Sends on its own clock and says so" is accurate.

## Open decisions

All settled by the owner on 2026-12-18, as recommended. The notes after the table add what the owner said.

| ID | Decision | Recommended and decided | Why |
| --- | --- | --- | --- |
| N-D1 | Default mode | `strict` | The D8 design and the release's AES67 and ST 2110 claim; a clean stop beats a drifting stream for receivers that play on PTP time |
| N-D2 | Setting name and values | `aes67_clock_mode`: `strict` or `fallback` | Says the behavior; `ipmx` as a value would read as a conformance claim |
| N-D3 | When strict mode stops | At the end of holdover (30 s, set from L1), not at the first poll that shows the loss | The 45 s block recovered with no gap and a 242 µs offset; an immediate stop turns every short loss into at least 10 s of silence (settle rule) |
| N-D4 | Holdover in fallback mode | The same 60 s with the `ptp` form, before switching to `localmac` | One state machine; short losses change nothing that controllers store |
| N-D5 | New grandmaster | Strict: stop, settle, restart (M4). Fallback: keep sending on `localmac`, relabel the generation when valid, unless the pull limit trips. | Strict never sends on an unsettled clock; fallback keeps the stream when the two grandmasters agree |
| N-D6 | Pull limit in fallback mode | 1 ms, provisional until L1 | Covers outages up to about 200 s at the measured 5 ppm; stops the far-off slews the clock note warns about |
| N-D7 | RTCP Sender Reports with the Info Block | A later package (P-66), with the `IPMX` token, not in WP-N | See below |
| N-D8 | `IPMX` token in the SDP's `fmtp` | No | It declares an IPMX sender (TR-10-1 §10.1), and receivers then expect Sender Reports (TR-10-9 §11) |
| N-D9 | Start in fallback mode while in holdover or invalid | Allowed once a clock was valid; refused before that (P-67) | ptp4l has made its one step by then, so a running stream can't see it |
| N-D10 | Promote P-30 into N2 | Yes | Fallback mode makes SDP changes outside activations routine |

Owner's notes, 2026-12-18:

- N-D3 and N-D4: one holdover length for both modes, set from the L1 drift on both boards. The owner accepts 30 s if the drift asks for it; 60 s is the upper end. Decided on 2026-12-18: 30 s. L1 measured up to 3.8 µs/s on the Pi 3, so 60 s would end about 0.23 ms off PTP, just under the lock limit, and 30 s ends about 0.12 ms off.
- Sync-only detection, decided on 2026-12-18: 5 s, not 2 s. ptp4l times `syncReceiptTimeout` in the port's own `logSyncInterval`, 1 s by default (linuxptp `port.c`, `port_set_sync_rx_tmo`), so 3 missed Syncs take about 3 s, and the adapter's next poll adds up to 1 s. Setting `logSyncInterval -3` would cut it to about 0.4 s, but a grandmaster that sends Sync less often would then trip it.
- Neither number is set by a standard. ST 2059-2:2021 gives only `announceReceiptTimeout` (default 3, range 2 to 10). ST 2110-10:2022 §7.1 and VSF TR-10-1 §7.1 and §10.4 say what a sender without PTP signals, not when. No holdover length or loss detection time was found in them, in the AMWA NMOS specifications or in EBU documents. AES67 and VSF TR-10-9 weren't read.
- Holdover indicator: IS-04 `clk1.locked` false is the indicator, in both modes, with no SDP change. L1 checks that `locked` turns false in holdover, and the lab checks whether Crosspoint shows it. Status monitoring with BCP-008-02 needs IS-12 and stays out of scope.
- N-D7 and N-D8 go together into P-66: the `IPMX` token makes sense only with the Sender Reports.

Why RTCP waits (N-D7): TR-10-9 §11 says a receiver uses the `IPMX` token to decide whether a sender is an IPMX sender with Sender Reports. Without the token, Sender Reports wouldn't change what an IPMX receiver does (an inference), and the token can't be declared while TR-10-8 items such as IS-11 are out of scope. The package would add about 150 lines of C to the real-time loop on the Pi 3: a compound packet of a Sender Report with the Info Block and the PCM Media Info Block (148 bytes in the TR-10-3 example) plus an SDES CNAME, every N packets (N = 80 at 125 µs, 10 at 1 ms), to the media port + 1, before its packet, with the PTP time in seconds and nanoseconds, not the NTP format.

## Parked items and risks

New parked items for `parked.md`:

| Proposed ID | Item | Why parked |
| --- | --- | --- |
| P-66 | IPMX sender: RTCP Sender Reports with the Info Block, the PCM Media Info Block and SDES CNAME; the `IPMX` token; `measuredsamplerate` set to 48000 as TR-10-9 §10 asks of a sender without baseband input; even destination ports (TR-10-3 §7; `nmos/adapter.py:317` accepts odd ones) | N-D7. Worth building only with a TR-10-8 review that brings IS-11 into scope. |
| P-67 | Fallback mode without any PTP: start before ptp4l's first lock | The runner waits up to 300 s for the clock and fails without it (`scripts/aes67-run-clock.sh:7`, `:24-42`). ptp4l's first step would make a running sender burst or pause (`scripts/phase4-ptp-sender.c:408` (kept in the lab archive), sleep on `CLOCK_REALTIME`). It needs step detection, D8 option (a). |
| P-68 | A rate check on the stream during ptp4l's pull-in, against `CLOCK_MONOTONIC_RAW` | The pull limit is the simple safe rule; the clock note parks the same check for fast slews. |

Closed by WP-N: P-23 (N1). Promoted: P-30 (N2).

Risks:

- **Holdover drift.** 5 ppm comes from one Pi 3 run. At that rate, 60 s of holdover ends about 0.3 ms off PTP, beyond the 250 µs lock limit, while the SDP still names the grandmaster (both modes). The older log in the clock note shows frequency swings of 24 ppm at the 95th percentile, which would give 1.4 ms. L1 measures both boards. If the drift is larger, the owner shortens holdover. L1 on both boards measured at most 3.8 µs/s, and the owner set 30 s.
- **Pull-in rate.** In fallback mode the stream's rate moves while ptp4l pulls the clock back. The size is inferred, not measured, and receivers with a narrow rate range could glitch. L1 records it.
- **A single offset outlier over 1 ms** stops a fallback sender for about 4 s (stop, start and their packet checks). L1 shows whether outliers happen.
- **Crosspoint keeps a stale manifest** in fallback mode, as described above.
- **ptp4l crash.** Both modes stop the whole gateway for 62 to 66 s. Fallback mode doesn't cover it.
- **Pi 4 graph stalls** (issue 19) can show as sender underflow during L1 on the Pi 4. Record them; don't judge them in L1.

Sources read for this page: TR-10-1:2024, TR-10-3:2024, TR-10-8:2026-01-06 and the TR-10-9 v2 draft from the [VSF list](https://vsf.tv/Technical_Recommendations.shtml); ST 2110-10:2022; the IS-04 v1.3.3 clock and source schemas. Not read: AES67, ST 2059-2 and IEEE 1588 (not public), TR-10-0 beyond its scope list, and the IS-04 behavior pages.
