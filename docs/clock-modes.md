# Clock modes

[Adapter contract](adapter-contract.md) · [Standards](standards.md)

This page explains how the AES67 sender follows the PTP clock, and what it does when it loses
that clock. The setting `aes67_clock_mode` chooses one of two modes:

- **Strict** (the default) is plain AES67 and ST 2110. After a loss, the sender keeps sending for
  up to 30 s of holdover (the time it keeps its clock after PTP is lost), then stops. The adapter keeps the IS-05 activation and starts the sender
  again once the clock is valid.
- **Fallback** follows the clock signalling of VSF TR-10-1. After 30 s of holdover, the sender
  keeps sending on its own clock, and its SDP and NMOS resources say so. When PTP returns, they
  name the grandmaster again.

Holdover looks the same in both modes, so a short outage never changes the SDP. The modes differ
only once the clock turns invalid.

## Time source

- `ptp4l` (linuxptp 4.2) runs in the gateway's network namespace, client only, with software
  timestamps, on the domain that `aes67_ptp_domain` sets (127 by default). Its configuration is
  [`scripts/aes67-ptp4l.conf`](../scripts/aes67-ptp4l.conf). It steers `CLOCK_REALTIME`, and no
  other process does: the gateway runs no NTP client.
- The sender keeps `CLOCK_REALTIME` and adds the UTC offset U that ptp4l applies. The adapter reads
  U from `currentUtcOffset` in `GRANDMASTER_SETTINGS_NP` and passes it with each `start` command.
  Each RTP timestamp is (start + k packet times + U) × 48,000.
- `CLOCK_TAI` isn't used. With software timestamps, ptp4l sets the kernel's TAI offset only for a
  valid, traceable UTC offset, so it is often 0.
- ptp4l steps the clock once per process, before the gateway starts, and only slews it after that.
  The sender has no step detection of its own. A step while it sends would need a second clock
  writer, a ptp4l restart under a running gateway, or a leap second. The gateway unit is bound to
  `aes67-ptp.service`, so a ptp4l restart stops the gateway and starts it again.
- `syncReceiptTimeout 3` makes the port leave `SLAVE` about 3 s after Sync messages stop, even
  while Announce messages still arrive.

## Clock states

The adapter polls ptp4l once a second and keeps one of three states: `valid`, `holdover` or
`invalid`. The [adapter contract](adapter-contract.md#clock) has the exact rules. In short:

- The clock becomes `valid` after 10 polls in a row that show `SLAVE`, the PTP timescale and an
  offset under 150 µs.
- It goes to `holdover` when the port leaves `SLAVE` or a poll fails.
- It goes back to `valid` when the same grandmaster returns with the same UTC offset. For the next
  15 s, the 250 µs lock limit waits, so that the servo can pull back the drift.
- It becomes `invalid` after 30 s of holdover, 3 polls in a row over 250 µs, another grandmaster or
  UTC offset, or a timescale that isn't PTP.

The holdover length comes from measurements on a Pi 3 and a Pi 4: the clock drifted at most
3.8 µs a second, so 30 s of holdover ends about 0.12 ms off PTP, half the lock limit.

## Modes

### Common to both modes

- `mediaclk:direct=0` in every state. The sender derives its media clock from its own clock,
  whether or not PTP steers it, and ST 2110-10 §8.3 and TR-10-1 §10.5 give `direct=0` for that
  case.
- IS-05 `master_enable` and `rtp_enabled` show the activation that the adapter keeps
  (`sender.enabled`), not whether packets flow. A stop that the clock rules make doesn't change the
  activation or the saved state.
- The IS-05 transport file is the SDP from the adapter's `/status`, within one node poll (1 s). The
  SDP's `o=` version rises whenever its text changes, and the node raises the IS-04 sender's
  version with it.
- The node lists `clk0` (internal) and, once a clock was valid, `clk1` (PTP), with `locked` from
  `ptp.locked`. `clk1.locked` is false in holdover.

### Strict mode

| Clock state | Sender | SDP `ts-refclk` | IS-04 source clock; `clk1.locked` | `/status` |
| --- | --- | --- | --- | --- |
| Before the first valid clock | Not started. An activation gets 409. | `localmac=<MAC>` | `clk0`; no `clk1` | `invalid`, `clock: internal` |
| Valid | Sends while activated. An activation sends `start U G`. | `ptp=IEEE1588-2008:<gmid>:<domain>` | `clk1`; true | `valid`, `clock: ptp` |
| Holdover, up to 30 s | Keeps sending. An activation gets 409. | Unchanged | `clk1`; false | `holdover` |
| Invalid | The adapter sends `stop`. The activation stays. An activation gets 409. | Unchanged: the last valid clock | `clk1`; false | `invalid`, `enabled: true`, `active: false` |
| Same grandmaster back, from holdover | Keeps sending. | Unchanged | `clk1`; true | `valid` |
| Same grandmaster back, from invalid | `start U G` after 10 good polls: same SSRC, next sequence number | Unchanged | `clk1`; true | `valid` |
| New grandmaster or new UTC offset | `stop` at the first poll that shows it, `start U G+1` after 10 good polls. A new U gives a new SSRC. | New `gmid` when the clock turns valid, version +1, before the first packet | `clk1` with the new `gmid`; false, then true | `generation` +1 |

The SDP never changes because the sender stopped. That matches ST 2110-10 §7.3 Note 2: a sender
that restarts with the same parameters lets receivers resume without a new SDP.

### Fallback mode

| Clock state | Sender | SDP `ts-refclk` | IS-04 source clock; `clk1.locked` | `/status` |
| --- | --- | --- | --- | --- |
| Before the first valid clock | As strict: not started, 409 | `localmac=<MAC>` | `clk0`; no `clk1` | `clock: internal` |
| Valid | As strict | `ptp=…` | `clk1`; true | `clock: ptp` |
| Holdover, up to 30 s | Keeps sending. An activation starts the sender with the published U and G. | Unchanged `ptp=…` | `clk1`; false | `holdover`, `clock: ptp` |
| Invalid, offset 1 ms or less | Keeps sending, with no command. An activation starts it. | `localmac=<MAC>`, version +1 at the first invalid poll | `clk0`; false | `invalid`, `clock: internal` |
| Same grandmaster back, from holdover | As strict | Unchanged | `clk1`; true | `valid` |
| Same grandmaster back, from invalid | Keeps sending while ptp4l pulls the clock in. No command when valid. | `ptp=…`, version +1 when valid | `clk1`; true | `clock: ptp` |
| New grandmaster, same U | Keeps sending, then `start U G+1` when valid. That relabels the generation: no gap, same SSRC. | `localmac` at the first poll, then the new `gmid` when valid; +1 each | `clk0`, then `clk1` | `generation` +1 |
| New UTC offset | Keeps sending with the old U, then `stop` and `start U' G+1` when valid: about 2 s of gap, new SSRC | As the row above | As the row above | `generation` +1 |
| Pulling in: invalid, port `SLAVE`, offset over 1 ms | `stop` until the offset is 1 ms or less, then `start` with the published U and G. The activation stays. An activation gets 409. | `localmac=<MAC>` | `clk0`; false | `enabled: true`, `active: false` |

The pull limit exists because ptp4l only slews the clock after its first step, and its correction
grows with the offset. After a long outage or a far-off new grandmaster, it would move the
stream's rate a long way.

### A fallback stream at a receiver

The gateway's own receiver accepts a stream whose `ts-refclk` isn't PTP, and logs a line about
it. `rtp_rx` plays from its ring and follows the sender's rate with a delay-locked loop on the
fill, so it plays a fallback stream too. A receiver that plays on PTP time treats such a stream as
PTP-aligned while it drifts, until it drops late packets. Strict mode avoids that with a clean
stop.

## The setting

| Item | Value |
| --- | --- |
| Key | `aes67_clock_mode` in `/etc/aes67-gateway/settings.json`, or "Clock mode" on the settings page |
| Values | `strict` (default) or `fallback`. Another value stops the gateway with exit status 2 and names the key. |
| Where it's read | The runner passes `--clock-mode` to the adapter. The node doesn't read it; it follows `/status`. |
| A change | Takes effect at the next gateway start. Then switch the sender off and on in your NMOS controller, so that it stores the new SDP. |

The adapter also takes `--holdover-s` (default 30). The tests use it to shorten holdover; it isn't
a settings key.

## Standards and claims

The release makes no IPMX claim. IPMX conformance needs the whole TR-10 set, and TR-10-8 requires
IS-11, which the gateway doesn't implement.

| Mode | What the gateway does | Sources | Not proven, or not claimed |
| --- | --- | --- | --- |
| Strict | Sends only on a valid PTP clock. When PTP is lost, it keeps sending for up to 30 s, then stops, and starts again by itself once the clock is valid. Its SDP always names the PTP grandmaster, with `mediaclk:direct=0`. | [ST 2110-10:2022](https://pub.smpte.org/doc/st2110-10/20220328-pub/st2110-10-2022.pdf#page=15) §8.2 and §8.3; [§7.3 Note 2](https://pub.smpte.org/doc/st2110-10/20220328-pub/st2110-10-2022.pdf#page=10) | No holdover length is defined in the texts read. The AES67 and ST 2059-2 clauses on clock loss weren't read. |
| Fallback | After 30 s without PTP, keeps sending on its own clock, and its SDP names the sender's MAC address (`ts-refclk:localmac`), with `mediaclk:direct=0`. That is the form ST 2110-10 gives for a sender that isn't referenced to PTP, and the form VSF TR-10-1 also uses. When PTP returns, the SDP names the grandmaster again. | ST 2110-10:2022 §8.2, §8.3; [TR-10-1:2024](https://static.vsf.tv/download/technical_recommendations/VSF_TR-10-1_2024-02-23.pdf) §7.1, §10.4, §10.5; [TR-10-9 v2 draft](https://static.vsf.tv/download/technical_recommendations/VSF_TR-10-9_v2_2025-05-13.pdf) §9 and §12 | Not claimed: "IPMX" or "IPMX-compatible". Missing: the `IPMX` token, RTCP Sender Reports with the Info Block, a start without PTP, and IS-11. While it runs on its own clock, the stream doesn't meet AES67 or ST 2110 timing. How receivers handle an SDP change in the middle of a stream isn't proven. |

In both modes, the PTP follower can't become a leader (`clientOnly 1`), as TR-10-1 §7.2 asks of a
default IPMX device.

Avoid the word "asynchronous" for fallback mode. In TR-10-1 and ST 2110-10 terms, the stream stays
synchronous to the sender's own clock, which is why `mediaclk` stays `direct=0`; "asynchronous"
there means `mediaclk:sender`.

## Limits

- **No start without PTP.** The gateway waits up to 300 s for a valid clock at start, then fails.
  A start before ptp4l's first lock would need step detection in the sender.
- **No traceable SDP form.** ST 2110-10 §8.2 has a `traceable` form for a grandmaster that meets
  its timescale, traceability and accuracy conditions. The gateway always names the grandmaster.
- **Leap seconds.** A new UTC offset stops and restarts the sender in both modes. TAI − UTC is
  expected to stay at 37 s, because leap seconds are to end by 2035.
- **Controllers that keep a copy of the SDP.** Fallback mode changes the SDP twice for each outage
  of more than 30 s. A controller that reads the transport file only after an activation keeps the
  `ptp` form and hands receivers the old SDP. Switch the sender off and on to refresh it.
- **The pull limit of 1 ms** in fallback mode is a safe rule, not a measured one. A rate check
  against `CLOCK_MONOTONIC_RAW` would measure the pull-in instead.
