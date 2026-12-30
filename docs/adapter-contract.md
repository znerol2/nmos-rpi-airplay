# Adapter contract

[Clock modes](clock-modes.md) · [Settings page spec](settings-page.md)

The NMOS node never touches audio. It reads the gateway's state from the adapter and sends every change to it, as JSON over HTTP on localhost. `nmos/adapter.py` is the adapter on the gateway, and `nmos/mock_adapter.py` stands in for it in the node tests. This page is the contract between the node and the adapter. It says what each status field means, what a change does when it fails, and how the adapter follows the PTP clock.

## Endpoints

| Request | Body | Answer |
| --- | --- | --- |
| `GET /api/v1/status` | None | The status below. It never waits for a change in progress. |
| `PATCH /api/v1/sender` | `active`, `dst_ip`, `dst_port`, `src_ip`, each optional | `active`, `dst_ip`, `dst_port`, `src_ip`, `src_port` |
| `PATCH /api/v1/receiver` | `active`; to activate, also `sdp`, `port`, `interface_ip`, and optionally `multicast_ip` and `source_ip` | `active`, `multicast_ip`, `source_ip`, `port`, `interface_ip` |
| `PATCH /api/v1/route` | `route`: `ap`, `rx` or `none` | `desired`, `applied` |

An error answer is `{"error": "<reason>"}`, with status 400 for a request the adapter won't try, 409 when the clock isn't valid for a sender start, and 500 when the change failed. The adapter runs one change at a time. A change that fails answers within about 15 s, so the node waits up to 20 s for a change. The SDP is part of the status, so there is no separate SDP request.

## Status

`/status` is one snapshot. The adapter asks the sender for its status first, then builds every field under one hold of its state lock, so the clock, the sender fields and the SDP describe the same moment. A status request doesn't wait for a change, so while one runs it shows that moment: during a receiver replacement, for example, no receiver is active.

| Field | Meaning |
| --- | --- |
| `ptp.state` | `valid`, `holdover` (PTP lost, clock kept for up to 30 s) or `invalid`, by the rules under [Clock](#clock). |
| `ptp.locked` | `true` only while the state is `valid`. |
| `ptp.gmid`, `ptp.domain`, `ptp.utc_offset`, `ptp.traceable` | The published clock: the last clock that was valid. `gmid` is empty and `utc_offset` is null until the first one. |
| `ptp.generation` | 0 until the first valid clock. It rises by one each time a clock becomes valid with another grandmaster, domain or UTC offset than the published one. |
| `ptp_detail.offset_ns`, `ptp_detail.port_state` | The last poll, for diagnosis. |
| `sender.enabled` | The activation the adapter keeps: true from an IS-05 start until an IS-05 stop, through any stop the clock rules make. |
| `sender.active` | The sender answers and sends. |
| `sender.clock` | `ptp` or `internal`: the clock the SDP names now. See [Clock modes](#clock-modes). |
| `sender.clock_mode` | `strict` or `fallback`, from the adapter's `--clock-mode`. |
| `sender.dst_ip`, `sender.dst_port` | The destination the adapter set. |
| `sender.src_ip`, `sender.src_port` | The address and port that the sender's socket is bound to, from the sender's status. Null while the sender doesn't answer. |
| `sender.packets`, `sender.send_errors` | Packets the kernel accepted, and failed sends. |
| `sender.ratio_ppm` | The rate correction of the sender's resampler, in ppm, from its status reply. Null while the sender doesn't answer. |
| `sender.utc_offset`, `sender.clock_generation`, `sender.ssrc` | What the running sender started with. |
| `sender.channels`, `sender.ptime_us`, `sender.encoding`, `sender.underflow`, `sender.fifo_ms` | The stream format and the sender's input buffer. |
| `sender.sdp` | The SDP text, described below. |
| `receiver.active` | The receiver process runs. |
| `receiver.multicast_ip`, `source_ip`, `port`, `interface_ip`, `payload_type` | The stream the receiver plays. An empty `source_ip` means any sender. |
| `receiver.packets`, `lost`, `src_drop`, `pt_drop`, `ssrc_change` | Totals since the receiver started, from the last report line of the C receiver. Null with the stock engine. |
| `receiver.under`, `receiver.corr_ppm` | Underruns since the receiver started, and the rate correction in ppm, from the `pw` line under that report line. Null with the stock engine. |
| `route.desired`, `route.applied` | See [Route](#route). |
| `uptime_s` | Seconds since the adapter started. |

The SDP follows ST 2110-10 section 8 and ST 2110-30. Its origin and source filter name `sender.src_ip`, or the media interface address while the sender doesn't answer. `ts-refclk` names the published grandmaster while `sender.clock` is `ptp`, and the sender's MAC address (`localmac`) while it is `internal`; with no `--src-mac`, the `localmac` line is left out. `mediaclk:direct=0` stays in every state. The session version rises each time the text changes.

## Sender

- `active: true` answers 409 when the clock mode refuses a start: strict mode needs a valid clock; fallback mode needs a published clock and refuses while the clock is pulled in (see [Clock modes](#clock-modes)). Otherwise the adapter sets the destination, sends `start U G` with `U` from `ptp.utc_offset` and `G` from `ptp.generation`, and then checks that `packets_sent` moves within 2 s. `active: false` sends `stop` and checks that the count stands still. Either way, `enabled` follows the request once it succeeds.
- The sender refuses a start with another `U` while it sends, so that request answers 500. After a stop, a start with another `U` gets a new SSRC (the number that names one RTP stream).
- The answer's `src_ip` and `src_port` come from the sender's status after the change.

## Receiver

An activation is checked before anything stops:
- The SDP must be L24, 48 kHz, 2 channels, multicast, with a packet time of 1 ms or 125 µs. A PTP `ts-refclk` must name the published grandmaster and domain.
- The source is `source_ip` from the body, or the one sender in the SDP's `a=source-filter: incl` line. If both name a sender and they differ, or the filter names more than one sender, the answer is 400. With neither, the receiver takes any sender.
- The payload type comes from the SDP's `a=rtpmap` line.

The C receiver (`--rx-engine c`) gets `--source`, `--pt`, and `--quantum` with the graph cycle in frames, which the runner passes to the adapter (`--quantum`, 480 by default). The stock engine, PipeWire's RTP source module, has no source or payload type filter and gets neither.

Then the adapter stops the old receiver and starts the new one. The new one is ready when, within 5 s, its process still runs, the graph shows a node named `rtp-rx` whose PipeWire client is that process, and the route script has applied the route again. Otherwise the adapter stops it, starts the old receiver again with its old parameters, applies the route again and answers 500 with the reason, for example the receiver's own error line. After a short gap, the old stream plays again. If the old receiver fails too, status shows the receiver inactive, and the node shows the stop.

The two receivers never run at once: both would be named `rtp-rx`, and the route script finds the receiver by that name. Readiness doesn't wait for packets, because IS-05 lets a controller connect a receiver before its sender starts. `receiver.packets` shows whether audio arrives.

## Route

`scripts/aes67-route.sh` sets the links into the analog output in the audio graph.

| Route | The analog output plays |
| --- | --- |
| `ap` | The AirPlay stream |
| `rx` | The network receiver |
| `none` | Nothing |

In every route, the AirPlay stream also feeds the sender, so the network carries AirPlay whatever the analog output plays.

After each apply, the script reads the live links back. The route counts as applied when no other input feeds the analog output, the route's own input feeds both channels in order, and the AirPlay stream feeds the sender. An input that has no stream counts as linked, because the session hook and the adapter apply the route again when its stream starts. So at idle, with no AirPlay session, `ap` stays applied.

- `desired` is the route last applied with success. The script keeps it in `<stage>/route` and changes it only after a read-back that passes.
- `applied` is `desired` when the last read-back passed. Otherwise it's what the links showed: `ap`, `rx`, `none`, or `mixed` for anything else. It's `unknown` before the first read-back, and when the script can't list the links. The script writes it to `<stage>/run/route-applied` after every apply, whoever runs the script.
- When a change fails, the script exits 1 and names the link it missed. The adapter then applies the previous route again and answers 500, and `desired` stays the previous route.

## Clock

The adapter polls `ptp4l` once a second through `pmc` on the read-only socket. It reads each management dataset separately, because several datasets repeat field names. A reply that lacks a dataset or a field counts as a failed poll. The UTC offset is `currentUtcOffset` from `GRANDMASTER_SETTINGS_NP`, the value that `ptp4l` applies. The timescale is `ptpTimescale` from `TIME_PROPERTIES_DATA_SET`.

| From | To | When |
| --- | --- | --- |
| `invalid` | `valid` | 10 polls in a row from one grandmaster show `SLAVE`, the PTP timescale and an offset under 150 µs. The adapter starts in `invalid`. |
| `valid` | `holdover` | The port leaves `SLAVE`, or a poll fails. |
| `holdover` | `valid` | The same grandmaster returns in `SLAVE` with the same UTC offset. For the next 15 s the 250 µs rule waits, so that the servo can pull back the drift. |
| `valid` or `holdover` | `invalid` | 30 s of holdover (`--holdover-s`), 3 polls in a row over 250 µs (`--lock-ns`), another grandmaster or UTC offset, or the PTP timescale off. |

The sender has no step detection of its own. ptp4l steps the clock once, before the gateway starts, and only slews it after that; [Clock modes](clock-modes.md#time-source) explains why.

### Clock modes

The clock mode decides what the sender does once the clock leaves `valid`. [Clock modes](clock-modes.md) has the full tables. Holdover looks the same in both modes: the sender keeps sending and the SDP doesn't change.

| Mode | Clock `invalid` | Clock `valid` again | `sender.clock` |
| --- | --- | --- | --- |
| `strict` (default) | The adapter stops the sender. `enabled` stays true. | The adapter starts it again with the published `U` and `G`. | `internal` only before the first valid clock |
| `fallback` | The sender keeps sending on its own clock. | With another `U`, the adapter stops and starts it; with another `G` only, it sends `start U G` to relabel the generation. | `internal` before the first valid clock and while the state is `invalid` |

In fallback mode, an `invalid` clock whose port is back in `SLAVE` with an offset over 1 ms counts as pulling in: the adapter stops the sender until the offset is 1 ms or less, then starts it with the published `U` and `G`.

These commands come from one worker in the adapter. The poll wakes it when the clock state, the generation or the pull-in changes, and each sender PATCH wakes it at its end, whether it succeeds or fails. It takes the same lock as an IS-05 change, so the two never interleave. It doesn't act while the sender doesn't answer. While `enabled` is false, IS-05 owns the sender, and the worker only stops it if it still sends, as after a start whose reply was lost. A stop whose reply was lost fails its PATCH, so `enabled` stays true and the worker starts the sender again: a failed change leaves the activation as it was. While a command fails or the sender doesn't answer, the poll wakes the worker once a second to try again; the adapter logs the fault when it changes and when it clears.

## What the node does with it

- It reads `/status` every second and takes the SDP from it, so the transport file matches the published clock.
- It lists the PTP clock while a published clock exists, with `locked` from `ptp.locked`. The source refers to that clock while `sender.clock` is `ptp`, and to the internal clock while it is `internal`.
- It takes the sender's `master_enable`, `rtp_enabled` and IS-04 subscription from `sender.enabled`, so a stop that the clock rules make doesn't change the activation or the saved state.
- It raises the IS-04 sender's version when the transport file changes.
- It copies `sender.src_ip` and `sender.src_port` into the sender's active transport parameters.
- The IS-08 output map and the saved state follow `route.desired`.
- A change that the adapter refuses leaves the active parameters as they were.
- It skips a status that it read while one of its own changes ran, because that status can show the change half done.

## Mock adapter

`nmos/mock_adapter.py` has the same endpoints and fields and keeps state only. Its `src_port` is a fixed port that differs from the destination port, as a bound socket's would. A change that fails changes nothing. Its test controls aren't part of the contract:
- `POST /mock/ptp` sets the clock fields. `generation` follows the rule above.
- `POST /mock/fail` makes the next changes to the sender, the receiver or the route fail until it's cleared.
- `POST /mock/route` changes the route as a local command would.
- `POST /mock/sender` sets `sending` (the sender stops or sends while `enabled` stays) and `clock` (`ptp` or `internal`), as the clock rules would, and `src_port`, as a sender restart would.
- `POST /mock/slow` makes the next receiver activation show no active receiver for some seconds first, as a replacement does.
