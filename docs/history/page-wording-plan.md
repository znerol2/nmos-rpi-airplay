# WP-I settings page: wording plan

Status: draft, 2026-12-28, revised after a Codex review the same day. The owner accepted every row on 2026-12-28, and the readiness layout (P-13 to P-19) after the v2 mock. Nothing
here is built until the owner accepts a row. Accepted rows then go into the
[settings page spec](../settings-page.md) with a change log row, then into tests that fail first,
then into code.

This plan builds on the spec's views (V), status lines (D), badge (B) and UI rules (U), and on the
owner's decisions I-20 to I-39 on the [WP-I page](appliance-decisions.md). It changes words and
adds two status lines. It doesn't change the status writer, the routes or the forms.

## Why

The board tests of 2026-12-28 showed three problems for network and broadcast staff:

1. To them, "gateway" means the default router. "Gateway address" next to the "Router" field reads
   as the router's address.
2. The badge "Sending" doesn't say what is sent.
3. The receiver has no line on the Status view. Only Diagnostics shows it.

## Rules

| ID | Rule |
| --- | --- |
| L-1 | A label names what its line shows, and a value claims only what its data proves. |
| L-2 | Use the terms of the standards the reader knows: AES67 *stream*, NMOS *sender* and *receiver* (switched on and off by the controller), PTP and *holdover* (IEEE 1588), *IP address*. |
| L-3 | Sentences keep "the gateway". The product is an AirPlay to AES67 gateway, and a sentence doesn't sit next to network fields. |
| L-4 | No abbreviations of product names, such as "RPi". The header already shows the model (T-2). |
| L-5 | One badge, with a visible label. Other states get a status line with a warning mark, not a second badge. |
| L-6 | Text, not colour alone (I-30). |

## Proposals

**Agreed** means the owner chose it on 2026-12-28; it's in the working tree, not committed.
**Proposed** waits for the owner.

| ID | Change | Spec rows | Status |
| --- | --- | --- | --- |
| P-1 | D-15 "Gateway" becomes "Audio service": the state of `aes67-gateway.service` (the graph, sender, adapter and node), not of the AirPlay service. | D-15 | Agreed |
| P-2 | D-16 "Gateway address" becomes "Media IP address": the gateway's AES67 and NMOS address, `sender.src_ip`. It isn't the host's own Ethernet address, which can differ. | D-16 | Agreed (was "Ethernet IP address") |
| P-3 | Badge texts: "Audio service stopped", "PTP not locked", "Sending on internal clock", "PTP holdover", "Sender on, not sending". "Sender off" and "Sending" stay. "PTP not locked" replaces "PTP clock lost", because `ptp.state` `invalid` also covers start-up and a grandmaster change. | B-6 to B-10 | Agreed |
| P-4 | D-7 and D-9 follow P-3: D-7 says "Sending on internal clock"; D-9's "Lost" becomes "Not locked". | D-7, D-9 | Agreed |
| P-5 | The badge's visible label is "AES67 status", in `--muted` before the pill, in place of the hidden text "Gateway status: ". It covers the whole ladder, including Applying and Starting; "Sending" means what the adapter reports, not that a receiver gets audio. | U-12, U-6 | Agreed |
| P-6 | D-7 "Stream" becomes "AES67 sender", the NMOS term. Values stay. | D-7 | Agreed |
| P-7 | D-33 becomes "AES67 receiver", Status+ and Diag: "Off", "On, from 192.0.2.30 (239.2.30.1:5004)" or "On, from any sender (239.2.30.1:5004)". No warning: an idle receiver is normal, and the stock engine gives no counters. On Diagnostics, D-34 to D-37 stay hidden while it reads "Off". | D-33 | Agreed |
| P-8 | D-38 becomes "Analog output route", Status+ and Diag. Values stay, but `mixed` reads "Route not applied" as a failure: IS-08 switches the output to one route at a time, so `mixed` means a failed or partial switch. "Route" because the value reads the links that are set, not the sound. | D-38 | Agreed |
| P-9 | Order of the Status+ lines on V-4: AirPlay, AES67 sender, AES67 receiver, Analog output route, Format, Clock, then the rest as today. | V-4, D-6 | Agreed |
| P-10 | A new owner decision, I-40, records the accepted rows and names the texts it amends in I-30, I-35 and I-39. Those decisions keep their own words. The I-30 edit in the working tree is undone. | AI | Agreed |
| P-11 | Housekeeping in the spec: the V-4 wireframe; X-7 (the new lines, their login visibility, null and escaping); X-8 (badge names); X-9's file name `test_diagnostics_view.py`; the spec header names I-20 to I-40. | V-4, X-7 to X-9 | Agreed |
| P-12 | Refresh is opt-in. Status and Diagnostics load once and show "Updated {n} s ago", the status file's age from `written_boottime_s` (no wall clock: the board has no time zone, and its clock can be wrong until PTP locks), with a "Refresh" link. A "Live" link (`?live=1`) turns on the 5 s meta refresh, and "Stop" turns it off. Reason: WCAG lists an automatic refresh the user can't stop as a failure (F41); screen readers lose their place. No scripts (I-23). | V-3, V-4, V-6, U-23 | Agreed |

### The readiness layout (owner, 2026-12-28, after the v2 mock)

The owner found the flat list of about 15 rows too much for a new user. [`setup/DESIGN.md`](../../setup/DESIGN.md)
holds the design guidelines, the state model and the full list of deviations; these rows are the
decisions it rests on.

| ID | Change | Spec rows | Status |
| --- | --- | --- | --- |
| P-13 | Status opens with one readiness sentence: a word, a mark and what's happening ("Ready. Studio iPad plays to the AES67 network."). It replaces the badge and its label (P-5). The badge ladder still decides the first readiness words: Applying, Change failed, No status. After them, one word for each state: Ready, Starting, Check (degraded), Not ready (failed). | B-1 to B-12, U-12, V-3, V-4 | Agreed |
| P-14 | Five area lines follow, in a fixed order: PTP clock, AirPlay, AES67 sender, NMOS, Network. Each has a word, a mark shape for its state, and an action when it has a problem. "AirPlay" becomes "Audio" once P-69 proves a signal. | new D rows, U-13 | Agreed |
| P-15 | Five states, each with its own mark shape: healthy (filled circle), synchronising (ring), off (dash), degraded (triangle), failed (square). They replace the "!" mark. | U-13, U-6 | Agreed |
| P-16 | Below the areas, a Playback group (Volume, Analog output route, AES67 receiver), then two disclosures, "Names and addresses" and "Format and system". A disclosure that holds a problem is open. This replaces P-9's single list. | V-4, P-9 | Agreed |
| P-17 | Volume shows the phone's setting while AirPlay plays, "60 % (−12 dB)", from a new `airplay.volume_db` that shairport-sync's `run_this_when_volume_is_set` hook writes. | D-12, W rows, I-24 | Agreed |
| P-18 | NMOS compares the `registry_url` setting to tell "off" (peer-to-peer by choice) from "degraded" (a registry set but not found). | D-14 | Agreed |
| P-19 | While DHCP is chosen, the fixed-address fields are hidden, by CSS only. | F-5, F-6 | Agreed |
| P-20 | The Status view shows a routing diagram, a small server-drawn SVG: inputs (AirPlay, AES67 receiver) on the left, outputs (AES67 sender, analog output) on the right. Solid lines are active paths, dashed ones possible paths; the analog output's line follows `route.applied`, and `mixed` shows the failed mark and "Route not applied", with no active line to the analog output. Each end carries its area's mark. After login it shows the addresses; before login only the names (I-22). A text equivalent says the same for screen readers. It replaces the Playback group's "Analog output route" and "AES67 receiver" lines; Volume stays as text. It stacks vertically at 320 px. | V-3, V-4, D-33, D-38, U-19 | Agreed |


Dropped after the review: a warning for a receiver with 0 packets per second, renamed Diagnostics
sections, and moving design-note items into `parked.md`.

Not changed: T-8 and T-9 ("The gateway reports no status") follow L-3. AirPlay's "Stopped" (D-6)
and "Audio service stopped" are on different lines.

## V-4 after the change

```text
Status  Diagnostics  Settings
                         [Log out]
------------------------------------
Status
AES67 status { Sending }
AirPlay  Playing from Studio iPad
AES67 sender                 Sending
AES67 receiver  On, from 192.0.2.30
                   (239.2.30.1:5004)
Analog output route          AirPlay
Format   AES67 · stereo L24 · 48 kHz
                              · 1 ms
Clock                         Locked
...
Audio service                Running
Media IP address
                 192.0.2.10 (DHCP)
...
Temperature                    48 °C
```

Before login (V-3), the page shows the badge with its label, "AirPlay" and "AES67 sender" as
today. The receiver and route lines appear only after login, because the receiver line holds
addresses (I-22).

## Order of work

1. The owner decides on the design review's proposals, if any.
2. The spec: one change log row, then the rows listed above. I-40 on the WP-I page.
3. Tests that fail first: `test_badge.py` (texts and label), `test_status_view.py` (lines, order,
   login visibility, null), `test_diagnostics_view.py` (the renamed lines), `test_style.py` (the
   new class in U-6).
4. Code in `setup/status_views.py`, `setup/diagnostics_views.py` and `setup/style.py`. About 30
   lines.
5. The setup suite and the format check; the export check; the push to Forgejo.
6. A release and an image. Board step 2's phone checks then include the longest badge and the
   receiver line at 320 px and at 200 % zoom: no clipping, no horizontal scroll.

## Working tree today

P-1, P-3 and P-5 are in the working tree with "Ethernet IP address" and "PTP clock lost",
uncommitted. One setup test fails, because U-6 doesn't list the new class `badge-line` yet. The
edit of I-30 is there too, and P-10 undoes it.
