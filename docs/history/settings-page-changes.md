# Settings page spec: change log before v0.1.0

The change log of the settings page spec ([`settings-page.md`](../settings-page.md)) up to the first public version. The IDs in the last column are the spec's own row IDs at the time. Decision IDs such as I-38 refer to [`appliance-decisions.md`](appliance-decisions.md), and the P rows to [`page-wording-plan.md`](page-wording-plan.md).

| Date | Change | IDs |
| --- | --- | --- |
| 2026-12-21 | First draft, from decisions I-20 to I-37 (Forgejo `b18c5cc`). | All |
| 2026-12-21 | Leaner after a code review: decision I-38, packages split, mockup mapping dropped. Families P and S renamed H and D, and IDs renumbered; no code cited them yet. | All |
| 2026-12-21 | Review before the build: example groups follow the gateway's own 239/8 rule; "Not sending" badge (I-39); `mixed` route; writer keys named and cycles paced; link speeds, host name and view size made exact. | B-10 to B-12, D-17, D-18, D-33, D-38, H-3, W-4, W-6, X-8, X-22 |
| 2026-12-21 | I12: the writer's main group is `aes67-ptp` and its `pmc` folder mode 0750, because a dynamic user can't make a setgid folder. | W-2 |
| 2026-12-21 | I9: the node writes the registration file at start too, and the URI is the registry's full API base. | W-8, D-2, D-14 |
| 2026-12-21 | After a Codex review: post statuses, the Wi-Fi password order and the strict file check stated; bad status values and a failed `show` defined; writer started like ptp4l, with its defaults; tests placed where they can pass. | R-7, R-10, F-1, D-4, B-1, B-11, H-15, W-1, W-3 to W-7, X-1, X-3, X-10, X-16, X-22 |
| 2026-12-21 | After the challenger's review of I14a: a login starts its session only if the page password it checked is still the one stored; a save after a refused apply start applies again; the Open network error comes first. | H-8, H-14, F-19 |
| 2026-12-28 | Board step 1 (issue 39): dbus-daemon drops a dynamic user's connection, so `systemctl is-active` failed in the writer. The writer runs as the system user `aes67-status`, and the hardening `DynamicUser=` implied is stated. | W-2, W-11, X-16 |
| 2026-12-28 | Board step 1 (issue 40): pmc's offset and path delay of -2^47 ns, ptp4l's value before it has measured one, give null. | W-4 |
| 2026-12-28 | Owner, after the board tests and the v2 mock (I-40): the [wording plan](page-wording-plan.md) P-1 to P-20 and [`setup/DESIGN.md`](../../setup/DESIGN.md). Labels name what they show ("Audio service", "Media IP address", "AES67 receiver", "Analog output route"). A readiness sentence and its ladder (Ready, Starting, Check, Not ready) replace the badge; a `mixed` route is a fault, "Route not applied"; five area lines with five mark shapes and actions, a Playback group with a routing diagram, and two disclosures that open on a problem replace the flat list. Refresh is opt-in. Volume shows the phone's setting from the new key `airplay.volume_db`. NMOS tells peer-to-peer from a registry not found. The fixed-address fields hide under DHCP, by CSS. Type, shapes, notes, the error summary and focus follow DESIGN.md. After a Codex review (findings 1 to 18): strict mode without PTP is failed after the start, the ladder ranks fail, sync, warn, Unknown, keys have accepted values, the diagram follows the v3 construction, a solid path means set, a link read error and a null registry are Unknown, refresh takes only `live=1`, the U rows defer to DESIGN.md, and tests name their guards. | V-1, V-3, V-4, V-6, V-7, R-1, R-2, R-12, F-5 to F-7, F-16, D-2, D-6 to D-20, D-23, D-31 to D-33, D-36 to D-41, B-1 to B-13, T-8, T-9, T-11, T-29 to T-39, U-1 to U-25, H-8, W-10, W-12, X-3, X-7 to X-9, X-12, X-15, X-20, X-22 to X-24 |


## Design deviations of 2026-12-28

`setup/DESIGN.md` listed these changes to the spec and the decisions when it was written. The spec took them over the same day.

| Change | Rows |
| --- | --- |
| The readiness sentence replaces the badge pill and its "AES67 status" label. The badge ladder still decides the AES67 sender's word and the first readiness rows. | B-1, U-12, L-5, P-5, I-30 |
| Area lines, a Playback group and two disclosures replace one flat list. | V-3, V-4, P-9, U-13 |
| Five mark shapes replace the "!" circle. | U-13, U-6 |
| The fixed-address fields hide while DHCP is chosen, by CSS. | F-5, F-6 |
| Diagnostics counters become tables, and four rows gain a hint. | V-6, U-13 |
| Sizes and shapes: `h1` 18 px, 4 px radius, notes and the error summary without boxes. | U-1, U-3, U-16, U-17 |
| The `h2` is visually hidden on Status and after login. | U-8 |
| Focus uses `:focus-visible` only; older WebViews show their own ring. | U-20 |
| NMOS compares the `registry_url` setting to tell "off" from "degraded". | D-14 |
| Volume shows the phone's setting; it needs `airplay.volume_db`. | D-12, I-24 |
| New classes: `ready`, `areas`, `list`, `meta`, `fixed`, and the five states. | U-6 |
