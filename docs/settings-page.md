# Settings page spec

[Appliance image](appliance-image.md) · [Adapter contract](adapter-contract.md) ·
[Design guidelines](../setup/DESIGN.md)

This spec sets out the gateway's settings page: its views, routes, form fields, status data,
readiness rules, texts, look and server rules, and the tests that check them. The code in
`setup/` and `status/` builds it. [`setup/DESIGN.md`](../setup/DESIGN.md) is the design
reference; where the two differ, this spec wins on behaviour and texts.

## Change log

| Date | Change | IDs |
| --- | --- | --- |
| 2026-12-29 | First public version, v0.1.0. The earlier entries are in [`history/settings-page-changes.md`](history/settings-page-changes.md). | All |
| 2026-12-29 | The header shows a warning note while the data partition failed to mount at boot, and setup still works. | U-11, T-40, X-25 |
| 2026-12-30 | The note tells the owner to reset only when the flag says the filesystem is unusable; otherwise it says that a reset doesn't format the storage. | U-11, T-40, T-41, X-25 |
| 2026-12-30 | While the flag is set, a reset file waits, and the note says so. | U-11, T-42, X-25 |
| 2026-12-30 | The note says that a reset waits only for an `unbound:` flag; any other flag keeps its own note. | U-11, T-42, X-25 |
| 2026-12-30 | A partition that passed its check but didn't mount now gets an `unmountable:` flag, which a reset formats, so the note shows T-40 for it too. | U-11, T-40, X-25 |
| 2026-12-30 | While the flag is set, the page refuses its own reset, which would delete only the copies in RAM, and points to the reset file. | R-11, T-43, X-26 |
| 2026-12-30 | A check that e2fsck couldn't finish now gets an `unchecked:` flag, which a reset doesn't format: the note shows T-41, or T-42 with a reset file, as for `unbound:`. | U-11, T-41, T-42, X-25 |
| 2026-12-31 | While two cards with the same ID are attached, the note asks the owner to remove one, and the page refuses its reset with the same advice. The page reads the flag at each request. | U-11, R-11, T-44, T-45, X-25, X-26 |
| 2026-12-31 | The page can reboot the gateway. | V-10, R-14, R-15, R-13, F-3, T-3, T-46 to T-48, H-13, X-27 |
| 2026-12-31 | A box shows the Wi-Fi password while you type it. | F-9, F-19, U-15, X-12 |
| 2026-12-31 | A cookie remembers the live refresh from view to view. | R-1, R-2, R-12, U-23, H-8, X-3, X-28 |
| 2026-12-31 | A cut or damaged SSH key is refused. | F-18, X-29 |

## How to read it

ID families: V views, R routes, F form fields, D status data (the status file and every status
line), B readiness, T other texts, U look and behaviour, H server and security, W the status
writer and its sources, X tests. Examples use the serial `10000000a1b2c3d4`, so the gateway
name `rpi3-airplay-b2c3d4`, and documentation addresses `192.0.2.x`. Multicast groups sit in the
administratively scoped 239/8 that AES67 networks use, by the gateway's own rule
`239.{third}.{fourth}.1`: `239.2.10.1` for a sender at `192.0.2.10`. Braces mark placeholders,
such as `{gateway name}`, the host name. Text in double quotes is verbatim.

## Views

Every view has the header (U-11) and its heading (T-3). Views after login add the top bar (U-10).

| ID | View | Route | Who sees it | Refresh | Content after the heading |
| --- | --- | --- | --- | --- | --- |
| V-1 | Setup | R-1 | Not set up, claim window open | Never | The error summary after a failed post (U-16). The warning note "Plain HTTP: anyone in range can read what you type here, passwords included." The setup form (F-2). |
| V-2 | Setup closed | R-1 | Not set up, claim window over | Never | T-5. |
| V-3 | Status, before login | R-1 | Set up, logged out | Opt-in (U-23) | The readiness sentence (B) and the meta line (U-23). The area lines D-9, D-6 and D-7. The `h3` "Playback": the routing diagram D-41 without addresses, then D-12, D-11 and D-10. The `h3` "More after login": "Log in to see addresses, diagnostics and settings." and the primary link "Log in" to `/login`. No password field. |
| V-4 | Status, after login | R-1 | Logged in | Opt-in (U-23) | The readiness sentence and the meta line. The area lines D-9, D-6, D-7, D-14 and D-18, then D-40 while it warns. The `h3` "Playback": D-41 with addresses, then D-12. The disclosure "Names and addresses": D-10, D-11, D-13, D-16, D-17, D-39. The disclosure "Format and system": D-8, D-15, D-19, D-20. Both disclosures follow U-14. |
| V-5 | Login | R-2 to R-5; failed R-8, R-10, R-11 | Set up, logged out | Never | "Log in to see this page.", or T-6 or T-7 after a failed post. F-23, F-24 and the primary button "Log in". |
| V-6 | Diagnostics | R-2 | Logged in | Opt-in (U-23) | The readiness sentence and the meta line. Sections, each an `h3` with a table (U-13): "PTP" (the graph D-21, then D-22 to D-28), "Sender" (D-29 to D-32), "Receiver" (D-33 to D-37), "Output" (D-38). |
| V-7 | Settings | R-3 | Logged in | Never | T-10 or T-11 when they apply. The error summary after a failed post. The settings form (F-3). |
| V-8 | Reset | R-4 | Logged in | Never | "Reset removes every setting and the page password. The gateway then restarts on the open Wi-Fi network {gateway name}, and needs setting up again." The danger button "Reset the gateway", posting R-11, and the link "Cancel" to `/settings`. |
| V-9 | Message | Replies to posts and errors | Anyone | Never | The message's title is the heading. Then its text (T-15 to T-28, T-48) and the link "Back to the gateway's page" to `/`. |
| V-10 | Reboot | R-14 | Logged in | Never | T-46, and T-47 as `p.note` while the storage flag exists (U-11). The button "Reboot the gateway", posting R-15, and the link "Cancel" to `/settings`. |

### Wireframes

Phone width, 36 characters. Marks (U-13): `●` healthy, `○` synchronising, `–` off, `▲`
degraded, `■` failed. `*text*` is bold, `_text_` a text link, `[ ]` a button, an input or a
checkbox, `[-]` a disabled checkbox, `(•)` a radio, `>` a closed disclosure, `v` an open one, `▲ |`
a warning note, `---` a landmark edge. In the routing diagram, `━` is an active path and `┄` a
possible one; U-24 sets its exact geometry.

V-1, Setup, with the header that every view has:

```text
rpi3-airplay-b2c3d4
Raspberry Pi 3 Model B Rev 1.2 ·
1.4.0
------------------------------------
Set up the gateway
▲ Plain HTTP: anyone in range can
  read what you type here,
  passwords included.
Wi-Fi country
Two letters, such as GB. ...
[__]
Ethernet address
(•) DHCP
( ) Fixed address
Page password
At least 8 characters. ...
[________________________________]
Wi-Fi password (optional)
▲ Leave it empty to keep the
  network open. Then anyone ...
[________________________________]
> More settings
Saving restarts the gateway, so the
audio stops for a moment.
[              Save              ]
```

Choosing "Fixed address" shows IPv4 address and Router under it (F-5). After a failed post,
"Check the highlighted fields." and a link to each field sit under the heading, each error above
its input, and a group that holds an error is open.

V-4, Status after login (from the top bar on; the `h2` is hidden):

```text
Status  Diagnostics  Settings
                         _Log out_
------------------------------------
● *Ready.* Studio iPad is playing;
  the AES67 sender is sending.
Updated 4 s ago. _Refresh_ _Live_
● PTP clock     Locked
● AirPlay       Playing from Studio
                iPad
● AES67 sender  Sending
● NMOS          Registered
● Network       Link up, 1 Gbit/s

Playback
Inputs           Outputs
● AirPlay ━━━━━━ ● AES67 sender
  Studio iPad ╲    239.2.10.1:5004
– AES67 ┄┄┄┄┄ ╲━ ● Analog output
  receiver         AirPlay
  Off
AirPlay is routed to the AES67
sender and the analog output. The
AES67 receiver is off.
Volume
60 % (−12 dB), set on Studio iPad
> Names and addresses
> Format and system
```

The same view with two problems; the PTP clock line is degraded, AirPlay has failed:

```text
■ *Not ready.* AirPlay has stopped,
  so phones can't play to Main
  hall.
Updated 4 s ago. _Refresh_ _Live_
▲ PTP clock     *Holdover*
                The grandmaster is
                gone, ...
■ AirPlay       *AirPlay stopped*
                This often follows
                a save or a crash,
                ...
● AES67 sender  Sending
– NMOS          No registry found
● Network       Link up, 1 Gbit/s
```

- V-3 has no top bar and shows only the first three area lines. Its Playback group holds the
  diagram with names only, then Volume "…, set on the AirPlay sender", AirPlay name and Network
  name (Wi-Fi). Then the `h3` "More after login", the login prompt and a full-width "Log in"
  link.
- With no AirPlay session: "● *Ready.* The AES67 sender is sending."
- Below 22.4 rem, the diagram stacks: the inputs above the outputs (U-24).
- Starting: "○ *Starting.* Waiting for the PTP clock. This usually takes under a minute after a
  start or a save.", and the PTP clock line "○ Waiting for the PTP clock" with T-29.
- In live mode, the meta line reads "Updated 4 s ago. _Stop_".

V-6, Diagnostics (from the heading on; the `h2` is hidden):

```text
● *Ready.* Studio iPad is playing;
  the AES67 sender is sending.
Updated 2 s ago. _Refresh_ _Live_
PTP
....................................
/\/\_/\/\/\__/\/\/\_/\/\/\_/\/\/\__/
....................................
Offset from the grandmaster, last 5
minutes. Scale: ±1 µs. Range: −0.7
to +0.7 µs.
Offset                       +820 ns
------------------------------------
Mean path delay              34.2 µs
Time a PTP message takes across
the network.
------------------------------------
...
```

V-7, Settings (from the heading on; the `h2` is hidden), with no Wi-Fi password saved:

```text
v Wi-Fi
Wi-Fi country ...
New Wi-Fi password
▲ Leave it empty to keep the
  network open. Then anyone ...
[________________________________]
[-] Internet through Ethernet
    Needs a saved Wi-Fi password ...
v Ethernet
(•) DHCP  ( ) Fixed address ...
[ ] AirPlay on Ethernet too
v Names
Network name ... NMOS label ...
The page's address ...
> Media network
> Maintenance
Saving restarts the gateway, ...
[              Save              ]
```

With a saved Wi-Fi password, F-19's hint reads "Empty keeps the current password.", F-20 follows
it, and F-21 is enabled with its own hint. While applying, T-10 sits under the heading and the
form stays usable (H-13).

## Routes

"Set up" means the password file exists. "Logged in" means H-8 accepts the session cookie. A view
answers 200 unless its row gives another status.

| ID | Route | Before setup | Set up, logged out | Logged in |
| --- | --- | --- | --- | --- |
| R-1 | `GET /` | V-1 in the claim window, else V-2 | V-3 | V-4 |
| R-2 | `GET /diagnostics` | 303 to `/` | V-5, `next=/diagnostics` | V-6 |
| R-3 | `GET /settings` | 303 to `/` | V-5, `next=/settings` | V-7 |
| R-4 | `GET /reset` | 303 to `/` | V-5, `next=/reset` | V-8 |
| R-5 | `GET /login` | 303 to `/` | V-5, `next=/` | 303 to `/` |
| R-6 | `HEAD` of a `GET` route | The `GET`'s status and headers, no body | Same | Same |
| R-7 | `POST /setup` | In the claim window: H-12, H-13, F-1 (field errors: 400 V-1, U-16), then V-9 (T-19 or T-20). Outside it: 403 V-9 T-5 | 409 V-9 T-18 | 409 V-9 T-18 |
| R-8 | `POST /login` | 303 to `/` | Right password: a new session (H-8), 303 to `next` (H-11). Wrong: 403 V-5 with T-6 and the posted `next` | As logged out |
| R-9 | `POST /logout` | 303 to `/` | 303 to `/` | Ends this session only, clears the cookie (H-10), 303 to `/` |
| R-10 | `POST /save` | 303 to `/` | 403 V-5 with T-7, `next=/settings` | H-13, F-1 (field errors: 400 V-7, U-16), H-14, then V-9 |
| R-11 | `POST /reset` | 303 to `/` | 403 V-5 with T-7, `next=/reset` | Storage failed (U-11): 409 V-9 T-43, or T-45 for a `twins:` flag, and nothing changes. Busy: 409 V-9 T-17. Else ends all sessions, removes both files, starts the apply, V-9 T-26 |
| R-12 | Any other path, query or method: `/?`, `/?live=2`, `/?live=`, `/?live=1&live=1` and `/?live=1&x=1` included | `GET`: 404 V-9 T-15. `POST`: 404. Other methods: the standard library's 501 | Same | Same |
| R-13 | Own paths, the only `next` targets | `/`, `/diagnostics`, `/settings`, `/reboot`, `/reset`. Any other `next` means `/`. | | |
| R-14 | `GET /reboot` | 303 to `/` | V-5, `next=/reboot` | V-10 |
| R-15 | `POST /reboot` | 303 to `/` | 403 V-5 with T-7, `next=/reboot` | Busy: 409 V-9 T-17. Else starts `aes67-reboot.service`, V-9 T-48; if systemd refuses, 500 V-9 T-48. Settings and sessions stay |
| R-16 | R-1's or R-2's path with exactly `?live=1` or `?live=0` | 303 to the path without the query, with the cookie of U-23 | Same | Same |

## Fields

| ID | Rule |
| --- | --- |
| F-1 | The server checks every field and reports every error at once (U-16). A field shows one error: the first that applies, in its row's order. An error text is the field's label, a space, its phrase and a full stop; the rows below give each one whole. Unknown posted fields are ignored (`forms.py check FILE`, which the root apply runs, still refuses unknown keys and wrong types), the last of a repeated field wins, and an empty optional field stays out of `settings.json`. Free-text fields and both Wi-Fi password fields (F-9, F-19) refuse control characters and `"` `\` `{` `}` `$` and the backtick, with the phrase below; the page password fields don't. A save first settles the Wi-Fi password: F-20 ticked removes it, else a typed F-19 replaces it, else the saved one stays; F-21 is checked against that result. |
| F-2 | Setup form: F-4, F-5 (with F-6, F-7), F-8, F-9. Then the closed group "More settings": F-10 to F-18. Then T-4 and the primary button "Save". No internet option. |
| F-3 | Settings form, in groups. "Wi-Fi" (open): F-4, F-19, F-20 (only while a Wi-Fi password is saved), F-21. "Ethernet" (open): F-5 (with F-6, F-7), F-17. "Names" (open): F-10, F-11, F-12, then the note "The page's address http://{gateway name}.local/ always uses the gateway's name." "Media network" (closed): F-13 to F-16. "Maintenance" (closed): F-18, F-22, then the links "Reboot the gateway…" to `/reboot` and "Reset the gateway…" to `/reset`. Then T-4 and "Save". Values come from `settings.json`; a fixed address fills F-6 and F-7. |

The refused-characters phrase, as in "Network name must not hold control characters or any of …":

```text
must not hold control characters or any of " \ { } $ `
```

| ID | Key | Label | Where | Input and attributes | Default | Check | Error texts | Stored as |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-4 | `country` | Wi-Fi country | Setup; Wi-Fi | `text`, `autocomplete="country"`, `maxlength="2"`, `autocapitalize="characters"`, `spellcheck="false"`, `required`. Hint: "Two letters, such as GB. The Wi-Fi radio follows that country's rules." | Empty | Upper-cased, then `[A-Z]{2}` | "Wi-Fi country is missing." "Wi-Fi country must be two letters, such as GB." | `"country": "GB"` |
| F-5 | `address` | Ethernet address (legend); options "DHCP" (`dhcp`), "Fixed address" (`static`) | Setup; Ethernet | Two radios in a `fieldset`, ids `f-address-dhcp` and `f-address-static`, `required` on the first, each before its label (U-15); then `<div class="fixed">` holding F-6 and F-7, all direct children of the `fieldset` (U-15). While DHCP is chosen, CSS hides it with `[value=dhcp]:checked~.fixed{display:none}`: no script and no `:has()`. Without the style sheet, both fields show | DHCP | One of the two | "Ethernet address is missing." | `"dhcp"`, or F-6 and F-7 as `{"ip": …, "router": …}` |
| F-6 | `ip` | IPv4 address | Inside F-5's `fixed`, shown while Fixed address is chosen; ignored with DHCP | `text`, `inputmode="decimal"`, `autocomplete="off"`, `maxlength="15"`, `spellcheck="false"`. Hint: "Such as 192.0.2.10." | Empty | With `static`: an IPv4 address | "IPv4 address is missing." "IPv4 address must be four numbers from 0 to 255 with dots, such as 192.0.2.10." | Part of `address` |
| F-7 | `router` | Router | As F-6 | As F-6. Hint: "Its first three numbers match the address." | Empty | With `static`: an IPv4 address, not the address, in its /24 | "Router is missing." "Router must be four numbers from 0 to 255 with dots, such as 192.0.2.1." "Router must differ from the address and share its first three numbers." | Part of `address` |
| F-8 | `page_password` | Page password | Setup | `password`, `autocomplete="new-password"`, `minlength="8"`, `required`. Hint: "At least 8 characters. You need it to change settings later." | Empty | 8 characters or more | "Page password is missing." "Page password must be at least 8 characters long." | scrypt hash in `password` (H-9) |
| F-9 | `ap_password` | Wi-Fi password (optional) | Setup | `text` with the class `secret`, `autocomplete="off"` (so password managers don't take it for the page password), `spellcheck="false"`, `autocapitalize="none"`, `minlength="8"`, `maxlength="63"`. Before the input, the box "Show the password", with no name, so it isn't posted. The sheet masks the input with `-webkit-text-security` until the box is ticked; a browser without that property shows what you type. Warning note between label and box: "Leave it empty to keep the network open. Then anyone in range can join it and play audio, and the page password travels unencrypted at each login. Otherwise use 8 to 63 characters." | Empty | Empty, or 8 to 63 printable ASCII | "Wi-Fi password must be 8 to 63 ASCII characters, or empty." | `"ap_password"`; absent when empty |
| F-10 | `ssid` | Network name | More settings; Names | `text`, `autocomplete="off"`, `maxlength="32"`, `spellcheck="false"`. Hint: "Empty: the gateway's name, {gateway name}." | Empty | At most 32 bytes, not only spaces, no `;` | "Network name must be at most 32 bytes long; some letters take 2 to 4." "Network name must hold more than spaces." "Network name must not hold a semicolon." | `"ssid"`; absent when empty |
| F-11 | `airplay_name` | AirPlay name | More settings; Names | As F-10, `maxlength="63"`. Same hint. | Empty | At most 63 bytes, not only spaces | "AirPlay name must be at most 63 bytes long; some letters take 2 to 4." "AirPlay name must hold more than spaces." | `"airplay_name"`; absent when empty |
| F-12 | `nmos_label` | NMOS label | More settings; Names | As F-11 | Empty | As F-11 | As F-11, with "NMOS label" | `"nmos_label"`; absent when empty |
| F-13 | `registry_url` | NMOS registry URL | More settings; Media network | `text`, `inputmode="url"`, `autocomplete="off"`, `spellcheck="false"`. Hint: "Empty: the gateway finds it with DNS-SD. Otherwise http://host:port." | Empty | `http://[A-Za-z0-9.-]+:port`, port 1 to 65535 | "NMOS registry URL must look like http://host:port, such as http://192.0.2.5:8010." | `"registry_url"`; absent when empty |
| F-14 | `ptp_domain` | PTP domain | More settings; Media network | `text`, `inputmode="numeric"`, `pattern="[0-9]*"`, `maxlength="3"`, `autocomplete="off"`. Hint: "0 to 127. Empty: 127." | Empty | ASCII digits, 0 to 127 | "PTP domain must be a number from 0 to 127." | `"ptp_domain": 127`; absent when empty |
| F-15 | `ptime_us` | Packet time | More settings; Media network | `select`: "1 ms" (`1000`), "125 µs" (`125`) | 1 ms | One of the two | "Packet time must be one of the listed choices." | `"ptime_us": 1000` |
| F-16 | `clock_mode` | Clock mode | More settings; Media network | `select`: "Strict" (`strict`), "Fallback" (`fallback`). Hint: "Strict sends only on PTP time. Fallback keeps sending on the gateway's internal clock while PTP is lost." | Strict | One of the two | "Clock mode must be one of the listed choices." | `"clock_mode": "strict"` |
| F-17 | `airplay_on_ethernet` | AirPlay on Ethernet too | More settings; Ethernet | `checkbox`. Hint: "Phones on the Ethernet network can play to the gateway too." | Off | None | None | `true` or `false` |
| F-18 | `ssh_key` | SSH public key | More settings; Maintenance | `text`, `autocomplete="off"`, `spellcheck="false"`, `autocapitalize="none"`. Hint: "For the maintenance user gateway. One line, such as ssh-ed25519 AAAA… name." | Empty | One OpenSSH public key line, known type, base64 blob of that type with all its fields, none empty, and 32 bytes for an Ed25519 key | "SSH public key must be one public key line, such as ssh-ed25519 AAAA… name." "SSH public key holds a key that isn't base64." "SSH public key holds a key that isn't {type}." "SSH public key holds a key that isn't complete." | `"ssh_key"`; absent when empty |
| F-19 | `ap_password` | New Wi-Fi password | Wi-Fi | As F-9. With a saved password, hint "Empty keeps the current password." instead of the note | Empty | As F-9; empty keeps the saved state | "New Wi-Fi password must be empty when Open network is ticked." first, then as F-9, with this label | As F-9 |
| F-20 | `ap_open` | Open network | Wi-Fi, while a Wi-Fi password is saved | `checkbox`. Hint: "Removes the Wi-Fi password. Anyone in range can then join it and play audio." | Off | Ticked: F-19 must be empty | See F-19 | Ticked: removes `ap_password` and stores `"internet": false` |
| F-21 | `internet` | Internet through Ethernet | Wi-Fi (settings only) | `checkbox`. Hint: "Wi-Fi clients reach the internet through the venue's network, never the media network." With no saved Wi-Fi password: `disabled`, and the hint "Needs a saved Wi-Fi password: on an open network, anyone in range could use the venue's internet connection." | Off | Ignored with F-20 ticked. Else refused when no Wi-Fi password is saved or typed | "Internet through Ethernet needs a Wi-Fi password." | `true` or `false` |
| F-22 | `page_password` | New page password | Maintenance | `password`, `autocomplete="new-password"`, `minlength="8"`. Hint: "Empty keeps the current one. At least 8 characters." | Empty | Empty, or 8 characters or more | "New page password must be at least 8 characters long." | As F-8 |
| F-23 | `password` | Page password | V-5 | `password`, `autocomplete="current-password"`, `required` | Empty | Matches the stored hash (H-9) | T-6, not a field error | Not stored |
| F-24 | `next` | None | V-5 | `hidden` | The path V-5 was asked for (R-2 to R-5, R-8, R-10, R-11) | R-13 | None | Not stored |

## Status data

| ID | Rule |
| --- | --- |
| D-1 | Path `/run/aes67-status/status.json`, mode 0644, in the runtime folder of `aes67-status.service` (mode 0755). Only the writer (W-1) writes it: a temporary file in that folder, then a rename, so a reader sees a whole file or the previous one. |
| D-2 | One JSON object of nested objects: `gateway.unit` is the key `unit` in the object `gateway`. Every key of the example below is always there; a value the writer couldn't read is `null`. The example is the shared fixture `tests/fixtures/status.json`. |
| D-3 | Age is the page's `time.clock_gettime(time.CLOCK_BOOTTIME)` minus `written_boottime_s`, because ptp4l steps the wall clock. Over 15 s is stale. |
| D-4 | The page reads the file at each request of V-3, V-4 and V-6. Missing, unreadable, not a JSON object, `schema` other than 1, or `written_boottime_s` not a finite number: no status (B-4, T-8). Stale, or an age below 0: B-4, T-9. Then every value from the file shows as Unknown. The page never fails on this file. |
| D-5 | A line shows T-14 "Unknown" when the file is missing or stale, or when a key it reads is null or of the wrong type, unless its row says what null shows. Offsets and delays: under 1000 ns as "820 ns", under 1 ms as "34.2 µs", else "1.23 ms"; offsets carry "+" or "−" (U+2212), and zero is "0 ns". Rate corrections are signed: "+12.4 ppm" for the sender, "+12 ppm" for the receiver. Counts are whole numbers without separators. Temperature: "48 °C". A warning puts the mark (U-13) before the value. |

The example, with the receiver off:

```json
{
  "schema": 1, "written_boottime_s": 8123.4, "gateway": {"unit": "active"},
  "airplay": {"unit": "active", "state": "playing", "client": "Studio iPad",
              "volume_db": -12.0},
  "ptp": {"state": "valid", "gmid": "02-00-00-FF-FE-00-00-01", "domain": 127,
          "port_state": "SLAVE", "offset_ns": 820, "mean_path_delay_ns": 34200,
          "offset_history_ns": [640, null, 820]},
  "sender": {"enabled": true, "active": true, "clock": "ptp", "clock_mode": "strict",
             "src_ip": "192.0.2.10", "dst_ip": "239.2.10.1", "dst_port": 5004,
             "ptime_us": 1000, "packets_per_s": 1000.0, "send_errors": 0, "underflow": 0,
             "ratio_ppm": 12.4},
  "receiver": {"active": false, "source_ip": null, "multicast_ip": null, "port": null,
               "packets_per_s": null, "lost": null, "under": null, "corr_ppm": null},
  "route": {"applied": "ap"},
  "nmos": {"registry": "http://192.0.2.5:8010/x-nmos/registration/v1.3"},
  "board": {"eth_speed_mbps": 100, "temperature_c": 48.2}
}
```

Where the D rows don't say it: `written_boottime_s` counts seconds since boot; `airplay.client`
is `""` when unknown, and `ptp.gmid` `""` before the first valid clock; `airplay.volume_db` is the
AirPlay volume that shairport-sync last set, 0 to −30 dB or −144 for muted, and null before a
sender sets one (W-12); the offset history runs oldest first; counts are totals since that sender
or receiver started, null for the receiver with the stock engine.

"Status" lines show on V-3 and V-4, "Status+" lines on V-4 only, "Diag" lines on V-6. The
Shown column also names the line's place: an area line, Playback, or one of the two disclosures.

Area lines (U-13) take one of the five states of the
[state model](../setup/DESIGN.md#state-model): `ok`, `sync`, `off`, `warn` or `fail`. An area
row's rules run in order and the first match wins. When a rule reads a key that is null, of the
wrong type or not a value the rules name, the line reads "Unknown" with no state and no action,
unless its row says what null shows. A rule reads its keys in the order it names them and stops at
the first one it can't use; keys of later rules aren't read. The accepted values:

| Key | Accepted values |
| --- | --- |
| `gateway.unit`, `airplay.unit` | `active`, `activating`, `deactivating`, `inactive`, `failed` |
| `airplay.state` | `playing`, `idle` |
| `ptp.state` | `valid`, `holdover`, `invalid` |
| `ptp.port_state` | ptp4l's port states: `INITIALIZING`, `FAULTY`, `DISABLED`, `LISTENING`, `PRE_MASTER`, `MASTER`, `PASSIVE`, `UNCALIBRATED`, `SLAVE`, `GRAND_MASTER` |
| `sender.clock`, `sender.clock_mode` | `ptp`, `internal`; `strict`, `fallback` |
| `route.applied` | `ap`, `rx`, `none`, `mixed`, `unknown` |
| `sender.enabled`, `sender.active`, `receiver.active` | `true` or `false` |
| `airplay.client`, `ptp.gmid`, `nmos.registry`, and the addresses `sender.src_ip`, `sender.dst_ip`, `receiver.source_ip`, `receiver.multicast_ip` | A string |
| Every other key | A number: an `int` or a `float` that is finite; a `bool` isn't a number |
 An action is a T row, shown under the value. For the other
lines, the Warning column gives the values that carry the `warn` mark, or the `fail` mark for
"Failed".

| ID | Label | Shown | Value | Keys | Warning |
| --- | --- | --- | --- | --- | --- |
| D-6 | AirPlay | Area, Status | 1. `gateway.unit` is `inactive`, `failed` or `deactivating`: `fail` "Audio service stopped", T-33. 2. `activating`: `sync` "Starting". 3. `active`, and `airplay.unit` is a listed state other than `active`: `fail` "AirPlay stopped", T-33. 4. `airplay.state` is `playing`: `ok` "Playing"; on V-4, "Playing from Studio iPad" when `airplay.client` isn't `""`. 5. `idle`: `ok` "Ready". The label becomes "Audio" only once the status data proves a signal | `gateway.unit`, `airplay.*` | By state |
| D-7 | AES67 sender | Area, Status | 1. `gateway.unit` is `activating`: `sync` "Waits for the PTP clock", because the adapter starts only once the clock is ready. 2. `sender.active` is true: `ok` "Sending" on `sender.clock` `ptp`, `warn` "Sending on internal clock" with T-34 on `internal`; this holds also for the adapter's brief `enabled` false while `active` is true after a lost reply. 3. `sender.enabled` is false: `off` "Off". 4. `sender.clock_mode` is `strict` and `ptp.state` is `invalid`: `fail` "Stopped: waits for the PTP clock", with no action of its own: D-9 carries T-32. 5. Else `fail` "On, not sending", T-35 | `gateway.unit`, `sender.*`, `ptp.state` | By state |
| D-8 | Format | Status+, Format and system | "AES67 · stereo L24 · 48 kHz · 1 ms", or "· 125 µs" | `sender.ptime_us` | None |
| D-9 | PTP clock | Area, Status | 1. `gateway.unit` is `activating`: `ptp.port_state` `SLAVE` with `ptp.state` `valid` gives `ok` "Locked", with `holdover` `warn` "Holdover" and T-30; any other listed port state, a null port state, or a `ptp.state` that is null or `invalid`, gives `sync` "Waiting for the PTP clock", T-29, because the adapter starts only once the clock is ready. 2. `ptp.state` is `valid`: `ok` "Locked". 3. `holdover`: `warn` "Holdover", T-30. 4. `invalid` while `sender.active` is true on `sender.clock` `internal`: `warn` "Not locked", T-31. 5. `invalid`: `fail` "Not locked", T-32 | `gateway.unit`, `ptp.port_state`, `ptp.state`, `sender.active`, `sender.clock` | By state |
| D-10 | Network name (Wi-Fi) | Status, Playback; on V-4 Names and addresses | `ssid`, else the gateway name. Never Unknown | `settings.json` | None |
| D-11 | AirPlay name | Status, Playback; on V-4 Names and addresses | `airplay_name`, else the gateway name. Never Unknown | `settings.json` | None |
| D-12 | Volume | Status, Playback | While `airplay.state` is `playing` and `airplay.volume_db` is a number: "60 % (−12 dB), set on Studio iPad" on V-4 when `airplay.client` isn't `""`, else "60 % (−12 dB), set on the AirPlay sender". The percentage is `(volume_db + 30) / 30 × 100` and the decibels `volume_db`, both rounded to whole numbers, with "−" (U+2212) and "0 dB" unsigned: −11.53 gives "62 % (−12 dB)". −144 gives "Muted, set on …". Otherwise, and for null: "Set on the AirPlay sender". A number outside 0 to −30 that isn't −144: Unknown. A late hook from the last session can show its value for a moment, until the phone sends its own (W-12). The page has no volume control | `airplay.state`, `airplay.volume_db`, `airplay.client` | None |
| D-13 | NMOS label | Status+, Names and addresses | `nmos_label`, else the gateway name. Never Unknown | `settings.json` | None |
| D-14 | NMOS | Area, Status+ | 1. `gateway.unit` is `activating`: `sync` "Starting". 2. `nmos.registry` isn't `""`: `ok` "Registered". 3. `""` and no `registry_url` setting: `off` "No registry found", as DNS-SD found none. 4. `""` with a `registry_url` setting: `warn` "Not registered", T-36. A null `nmos.registry` after the start, a missing or unreadable file, is Unknown | `gateway.unit`, `nmos.registry`, `registry_url` in `settings.json` | By state |
| D-15 | Audio service | Status+, Format and system | "Running" (`active`), "Starting" (`activating`), "Stopping" (`deactivating`), "Stopped" (`inactive`), "Failed" (`failed`) | `gateway.unit` | "Failed" |
| D-16 | Media IP address | Status+, Names and addresses | "192.0.2.10 (DHCP)" or "192.0.2.10 (fixed)": the AES67 and NMOS address, which can differ from the host's own Ethernet address | `sender.src_ip`; the mode from `settings.json` | None |
| D-17 | Sends to | Status+, Names and addresses | "239.2.10.1:5004" | `sender.dst_ip`, `sender.dst_port` | None |
| D-18 | Network | Area, Status+ | 1. `board.eth_speed_mbps` above 0: `ok` "Link up, 100 Mbit/s"; from 1000 in Gbit/s with up to one decimal, "Link up, 1 Gbit/s", "Link up, 2.5 Gbit/s". 2. 0: `fail` "Link down", T-37. Null, a read error (W row), is Unknown | `board.eth_speed_mbps` | By state |
| D-19 | Temperature | Status+, Format and system | "48 °C" | `board.temperature_c` | 80 °C or more |
| D-20 | Last change | Status+, Format and system, last | "Applying", "Applied", "Failed" (H-15). Hidden until the page has started a run since it started | The page | "Failed" |
| D-21 | Offset graph | Diag, first | U-19 | `ptp.offset_history_ns` | None |
| D-22 | Offset | Diag | "+820 ns" | `ptp.offset_ns` | None |
| D-23 | Mean path delay | Diag | "34.2 µs". Hint: "Time a PTP message takes across the network." | `ptp.mean_path_delay_ns` | None |
| D-24 | Port state | Diag | "SLAVE", as ptp4l says it | `ptp.port_state` | All but "SLAVE" |
| D-25 | Grandmaster | Diag | "02-00-00-FF-FE-00-00-01", monospace; "None yet" for `""` | `ptp.gmid` | None |
| D-26 | PTP domain | Diag | "127" | `ptp.domain` | None |
| D-27 | Timestamping | Diag | "Software", from ptp4l's configuration. Never Unknown | None | None |
| D-28 | Clock mode | Diag | "Strict", "Fallback" | `sender.clock_mode` | None |
| D-29 | Packets sent | Diag | "1000 packets/s", whole | `sender.packets_per_s` | None |
| D-30 | Send errors | Diag | "0" | `sender.send_errors` | None |
| D-31 | Input underflows | Diag | "0". Hint: "Times the sender had no audio ready to send." | `sender.underflow` | None |
| D-32 | Rate correction | Diag | "+12.4 ppm". Hint: "How far the sender adjusts to the PTP clock." | `sender.ratio_ppm` | 3000 ppm or more either way |
| D-33 | AES67 receiver | Diag | "Off"; "On, from 192.0.2.30 (239.2.30.1:5004)"; "On, from any sender (239.2.30.1:5004)". D-34 to D-37 are hidden while it reads "Off" | `receiver.*` | None |
| D-34 | Packets received | Diag | "1000 packets/s", whole | `receiver.packets_per_s` | None |
| D-35 | Lost packets | Diag | "0" | `receiver.lost` | None |
| D-36 | Underruns | Diag | "0". Hint: "Times the output ran out of received audio." | `receiver.under` | None |
| D-37 | Rate correction | Diag | "+12 ppm". Hint: "How far the receiver adjusts to the sender." | `receiver.corr_ppm` | None |
| D-38 | Analog output route | Diag | "AirPlay" (`ap`), "Network stream" (`rx`), "Nothing" (`none`), "Unknown" (`unknown`). `mixed`, links that match no route after a failed or partial switch, is a fault: `fail` "Route not applied", with T-39 as its hint. IS-08 switches the output to one route at a time | `route.applied` | "Route not applied" |
| D-39 | NMOS registry | Status+, Names and addresses | "http://192.0.2.5:8010/x-nmos/registration/v1.3"; "None found" for `""`; "Starting" for null while `gateway.unit` is `activating`, else Unknown | `nmos.registry`, `gateway.unit` | None |
| D-40 | Board | Area, Status+, only while it warns | `board.temperature_c` 80 or more: `warn` "Hot, 82 °C", T-38. Below 80, null or a wrong type: no line | `board.temperature_c` | By state |
| D-41 | Routing diagram | Status, Playback, first | U-24 and U-25, drawn by `setup/route_diagram.py` | `route.applied`, `sender.active`, `sender.dst_ip`, `sender.dst_port`, `receiver.*`, `airplay.client`, D-6, D-7 | `mixed`, as D-38 |

## Readiness

B-1: the readiness sentence (U-12) answers "is the gateway working?". It opens V-3, V-4 and V-6,
first after the heading. The page checks the rows below in order at each request, and the first
match wins. The rows read the states of every area line, D-6, D-7, D-9, D-14, D-18 and D-40, and D-38, on
every view, also those V-3 doesn't show, so a hidden problem still sets the word. Before login a
sentence names no address and no client name. Where a row takes "the first area", it takes them
in this order: D-18, D-9, D-6, D-7, D-38, D-14, D-40, so a link that's down comes before the clock
it stops. Each state has one word: `ok` and `off` read "Ready", `sync` "Starting", `warn`
"Check" and `fail` "Not ready"; no row shows "Ready" with a triangle. The ladder puts a proven fault first, then a start in progress, then a proven warning, then what
the page can't prove: during a start little is proven yet, and a known warning says more than an
unknown line. When B-2 or B-3 wins over a missing or stale file, T-8 or T-9 follows as a
paragraph.
[`setup/DESIGN.md`](../setup/DESIGN.md) gives the reasons.

| ID | Word | State | Rule | Sentence |
| --- | --- | --- | --- | --- |
| B-2 | Applying | `sync` | The apply state is "applying" (H-15) | "The gateway is applying the last change, so the audio stops for a moment." |
| B-3 | Change failed | `fail` | The apply state is "failed" (H-15) | T-11 |
| B-4 | No status | `off` | The status file is missing, unreadable, malformed or stale (D-4) | T-8, or T-9 when stale |
| B-6 | Not ready | `fail` | An area is `fail`, or D-38 reads "Route not applied" | The first one's: D-18 "The Ethernet link is down, so no audio reaches the AES67 network."; D-9 "The PTP clock isn't locked."; D-6 "Audio service stopped": "The audio service has stopped, so no audio reaches the AES67 network."; D-6 "AirPlay stopped": "AirPlay has stopped, so phones can't play to {AirPlay name}." (D-11's value); D-7 "On, not sending": "The AES67 sender is on but doesn't send, so no audio reaches the AES67 network."; D-38 "The analog output route didn't apply." |
| B-5 | Starting | `sync` | An area is `sync` | The first such area's: D-9 "Waiting for the PTP clock. This usually takes under a minute after a start or a save."; D-6 "The gateway is starting. This usually takes under a minute after a start or a save."; D-7 "The AES67 sender waits for the PTP clock."; D-14 "The NMOS node is starting." |
| B-8 | Check | `warn` | An area is `warn` | The first such area's: D-9 "Holdover": "The PTP clock is in holdover until the grandmaster is back."; D-9 "Not locked" or D-7 "Sending on internal clock": "The AES67 sender runs on the gateway's internal clock until PTP locks again."; D-14 "The NMOS registry isn't found, so controllers that use it can't see the gateway."; D-40 "The board is hot." |
| B-13 | Unknown | None | An area reads Unknown, or D-38 does: `route.applied` is `unknown`, null or not a listed value | The first one's: an area "The gateway reports only part of its status."; D-38 "The analog output route is unknown." |
| B-11 | Ready | `off` | D-7 reads "Off" | "The AES67 sender is off in the NMOS controller." |
| B-12 | Ready | `ok` | None of the above | While `airplay.state` is `playing`: "Studio iPad is playing; the AES67 sender is sending." on V-4 and V-6 when `airplay.client` isn't `""`, else "AirPlay is playing; the AES67 sender is sending."; with no session, "The AES67 sender is sending." |

The word ends with a full stop: "Ready.", then the sentence. A failed area beats Starting, and Starting beats Check and Unknown, so a start with no
adapter yet reads Starting.

## Texts

`{network name}` is the network name after the change: `ssid`, else the gateway name.

| ID | Where | Text |
| --- | --- | --- |
| T-1 | `<title>` | "{view heading} · {gateway name}"; after a failed post "Error: {view heading} · {gateway name}" |
| T-2 | Header, second line | "{model} · {version}", such as "Raspberry Pi 3 Model B Rev 1.2 · 1.4.0". The page reads both once at start: the model from `/proc/device-tree/model` without its trailing NUL, else "model unknown"; the version from the manifest's `version`, for `local` "local-" and the first 12 hex digits of `source_commit`, else "version unknown" |
| T-3 | View headings | V-1 "Set up the gateway"; V-2 "Setup is closed"; V-3 and V-4 "Status"; V-5 "Log in"; V-6 "Diagnostics"; V-7 "Settings"; V-8 "Reset the gateway"; V-10 "Reboot the gateway" |
| T-4 | Above Save | "Saving restarts the gateway, so the audio stops for a moment." |
| T-5 | V-2; R-7 outside the claim window, with the title "Setup is closed" | "The gateway accepts setup only in the first 30 minutes after it starts. Unplug it, plug it back in, and set it up then." |
| T-6 | V-5 after a failed login | "Wrong password, or another login was running. Try again in a moment." |
| T-7 | V-5 after a post without a session | "Your login has ended. Log in again." |
| T-8 | B-4's sentence, no status | "The gateway reports no status. It may be starting or stopped." |
| T-9 | B-4's sentence, stale | "The gateway's status is out of date." |
| T-10 | V-7 while applying | "The gateway is applying the last change. You can save again once it ends." |
| T-11 | B-3's sentence, and V-7 after a failed change | "The last change failed to apply. Check the values and save again." |
| T-12 | Error summary, setup or save while applying (409) | "The gateway is still applying the last change. Save again in a minute." |
| T-13 | Error summary, field errors | "Check the highlighted fields." |
| T-14 | Missing value | "Unknown" |
| T-15 | V-9, 404 | Title "Not found"; "This page doesn't exist." |
| T-16 | V-9, refused posts | Title "Refused"; "Post from this page only." (403), "The post has no length." (411), "The post is too long." (413), "The post isn't a form." (400) |
| T-17 | V-9, reset or reboot while applying (409) | Title "Busy"; "The gateway is applying the last change. Try again in a minute." |
| T-18 | V-9, setup when set up (409) | Title "Already set up"; "This gateway is set up. Log in to change its settings." |
| T-19 | V-9 after setup, open network | Title "Saved"; "The gateway restarts with these settings. If your phone leaves the Wi-Fi network {network name}, join it again. Then open this page at http://rpi.internal/, http://{gateway name}.local/ or http://10.42.0.1/." |
| T-20 | V-9 after setup, with a Wi-Fi password | Title "Saved"; "The gateway restarts with these settings. Join the Wi-Fi network {network name} again with its new password. Then open this page at http://rpi.internal/, http://{gateway name}.local/ or http://10.42.0.1/." |
| T-21 | V-9 after a save | Title "Saved"; "The gateway restarts with the new settings, so the audio stops for a moment." |
| T-22 | Added to T-21 when the network name, the Wi-Fi password or F-20 changed | Open after the save, or the password unchanged: " Join the Wi-Fi network {network name} again." With a new password: " Join the Wi-Fi network {network name} again with its new password." |
| T-23 | Added last to T-21 when the page password changed | " Log in again with the new page password." |
| T-24 | V-9, save with no change (H-14) | Title "No change"; "These are the settings the gateway already has, so it keeps running." |
| T-25 | V-9, save of the page password alone (H-14) | Title "Saved"; "The page password is changed. Log in again with the new one." |
| T-26 | V-9 after reset | Title "Reset"; "The gateway restarts without settings, on the open Wi-Fi network {gateway name}. To set it up again, unplug it, plug it back in, and set it up within 30 minutes." |
| T-27 | V-9, apply didn't start (500) | Title "Saved, but not applied"; "The settings are saved, but the gateway couldn't start applying them. Unplug the gateway and plug it back in to apply them." Then the line "Details: {systemctl's message}" |
| T-28 | V-9, settings unreadable (500, H-16) | Title "Can't read the settings"; "The gateway can't read its saved settings. To start again, put a file named reset on the SD card's boot partition, then plug the gateway back in." |
| T-29 | Action, D-9 "Waiting for the PTP clock" | "If this takes more than 2 minutes, check that a grandmaster runs on PTP domain 127." from `ptp.domain`; on V-3, or with a null domain, "on the gateway's PTP domain" |
| T-30 | Action, D-9 "Holdover" | "The grandmaster is gone, and the clock runs on its own for now. Check the grandmaster and its network cable." |
| T-31 | Action, D-9 "Not locked" as `warn` | "The sender keeps sending on the gateway's internal clock, so receivers can drift. Check the grandmaster and its network cable." |
| T-32 | Action, D-9 "Not locked" as `fail` | "Check the Ethernet cable, then check that a grandmaster runs on PTP domain 127.", with the domain as in T-29 |
| T-33 | Action, D-6 "Audio service stopped" and "AirPlay stopped" | "This often follows a save or a crash, and the gateway restarts it by itself. If it stays stopped for more than a minute, unplug the gateway and plug it back in." |
| T-34 | Action, D-7 "Sending on internal clock" | "Receivers can drift until the PTP clock locks again." |
| T-35 | Action, D-7 "On, not sending" | "The NMOS controller turned the sender on, but it doesn't send. If this lasts more than a minute, unplug the gateway and plug it back in." |
| T-36 | Action, D-14 "Not registered" | "Check that the registry at http://192.0.2.5:8010 runs and that the media network reaches it.", with the `registry_url` setting |
| T-37 | Action, D-18 "Link down" | "Check the Ethernet cable and the switch port." |
| T-38 | Action, D-40 "Hot" | "Give the gateway more air, or move it out of the sun." |
| T-39 | Action, D-38 and D-41 "Route not applied" | "The last route change didn't apply. Set the route again in the NMOS controller." |
| T-40 | Header note, data partition unusable or unmountable (U-11) | "Storage failed: the gateway keeps its settings only until it restarts. To format the storage, put a file named reset on the SD card's boot partition, then plug the gateway back in." |
| T-41 | Header note, data partition failed and kept (U-11) | "Storage failed: the gateway keeps its settings only until it restarts. A reset doesn't format this storage, because it may still hold files." |
| T-42 | Header note, data partition unbound or unchecked with a reset waiting (U-11) | "Storage failed: the gateway keeps its settings only until it restarts. A reset is waiting: the gateway resets once its storage works again." |
| T-43 | V-9, reset while storage failed (409, R-11) | Title "Can't reset"; as `p.note`: "Storage failed, so the page can't reset the gateway. Put a file named reset on the SD card's boot partition, then plug the gateway back in. The reset waits until the storage works, or formats the storage if it's broken." |
| T-44 | Header note, two cards with one ID (U-11) | "Two cards with the same ID are attached, so the gateway may not keep its settings and doesn't reset. Unplug the gateway, remove one card, then plug it back in." |
| T-45 | V-9, reset while two cards with one ID are attached (409, R-11) | Title "Can't reset"; as `p.note`: "Two cards with the same ID are attached, so the page can't reset the gateway. Unplug the gateway, remove one card, then plug it back in." |
| T-46 | V-10 | "The gateway is off for about a minute, and the audio stops. Your phone may have to join the Wi-Fi network again." |
| T-47 | V-10, while the storage flag exists | "The gateway may forget its settings and the page password when it reboots." |
| T-48 | V-9 after reboot | Title "Rebooting"; "The gateway reboots, which takes about a minute. Join the Wi-Fi network again if your phone left it, then open this page." When systemd refuses (500): title "Can't reboot"; "Unplug the gateway and plug it back in." Then the line "Details: {systemctl's message}" |

## UI and UX

[`setup/DESIGN.md`](../setup/DESIGN.md) is the design reference: principles, the eleven colour
tokens and their contrast ratios, type, spacing, components and the state model. Where it and this
spec differ, this spec wins on behaviour and texts. The rows below hold only class and markup
contracts, the page's exceptions and the limits a test can measure.

| ID | Part | Rule |
| --- | --- | --- |
| U-1 | Type | DESIGN.md's type table. Inputs 16 px, so phones don't zoom. Monospace for the grandmaster and F-18 only. `font-variant-numeric: tabular-nums` on `body`. |
| U-2 | Spacing | DESIGN.md's scale. Groups are made by space: no border, background or card outside V-6's tables (DG-8). |
| U-3 | Shape | Radius 4 px on inputs and buttons only. Error borders 2 px. |
| U-4 | Themes | The device decides: light tokens on `:root`, dark tokens inside `@media (prefers-color-scheme: dark)`, and `<meta name="color-scheme" content="light dark">`. No selector, no cookie. |
| U-5 | Budget | One `<style>` block in `<head>`, its content at most 4,096 bytes in UTF-8; no other style source, no `style` attributes, no scripts, no fonts or images to fetch. A view, its SVGs included, is at most 24 KiB. No animation or transition; the only motion is `button:active{transform:scale(.97)}`. The sheet uses no `:has()`, `oklch()`, `color-mix()` or flex `gap` (older WebViews lack them), and keeps `word-wrap:break-word` beside `overflow-wrap:anywhere`. To fit, the sheet is served without line breaks, gives spacing as margins instead of `gap`, and leaves the graph's stroke width and caps to SVG attributes (U-19). |
| U-6 | Class names | The sheet styles elements and these classes only: the states `ok`, `sync`, `off`, `warn`, `fail`; `mark`; `ready`; `meta`; `areas`; `list`; `flow`, with `h` (the wide drawing) and `v` (the stacked one); `visually-hidden`; `hint`, `error`, `choice`; `secret`; `fixed`; `error-summary`; `note`; `primary`, `danger`, `secondary`; `graph` with `zero`, `scale`, `data`. A state class sets `--c`, which the marks, the readiness word and the diagram's groups use. Element states use `[aria-current]`, `[aria-invalid]`, `[disabled]`, `:checked`, `:focus-visible` and `:active`. No `badge` class is left. |
| U-7 | Layout | One column on every screen, content at most 36 rem wide and centred. No horizontal scroll at 320 px; nothing lost at 200 % text zoom. Graphs and inputs are 100 % wide at most, with `box-sizing: border-box`. |
| U-8 | Landmarks | `<header>` holds the title block and the top bar, `<main>` the rest. One `h1` (the gateway name), one `h2` (the view heading), with `visually-hidden` on V-3, V-4, V-6 and V-7. `h3` for "Playback", "More after login" and V-6's sections. `<html lang="en">`. |
| U-9 | Touch targets | Links, buttons, checkboxes and radios with their labels, and summaries are at least 44 px high. Checkboxes and radios are 24 px. |
| U-10 | Top bar | After login only. `<nav aria-label="Views">` with the links "Status", "Diagnostics" and "Settings", the current one with `aria-current="page"` and the only one underlined; then "Log out", a `button.secondary` in a small form posting R-9, drawn as a text link. |
| U-11 | Header | `h1` with the gateway name; under it, `p.hint` with T-2. While `/run/aes67-data-failed` exists, which the boot leaves when it can't mount the data partition, or which the boot or the apply leaves when a second card has the root's disk ID, `p.note` follows: T-44 when the flag starts with `twins:`; otherwise T-42 when the flag starts with `unbound:` or `unchecked:` and a reset file is on the boot partition, which the apply keeps until a boot without the flag; otherwise T-40 when the flag starts with `unusable:` or `unmountable:`, the only kinds that a reset formats, and T-41 for any other flag. The page reads the flag at each request, and while it exists, R-11 answers T-43, or T-45 for a `twins:` flag. |
| U-12 | Readiness | `<p class="ready {state}">`, B's state class, none for B-13: the mark, then a `<span>` holding `<strong>{word}.</strong>` and the sentence. The meta line (U-23) follows. |
| U-13 | Lines and marks | The mark is an empty `<span class="mark" aria-hidden="true">`, drawn by CSS from the nearest state class: `ok` a filled circle, `sync` a ring, `off` a short dash, `warn` a triangle, `fail` a square; with no state class it draws nothing and keeps its place. Area line: a `<div>` with its state class in `<dl class="areas">`; `<dt>` the mark, then the area name, 8.5 rem wide; `<dd>` the hidden text "In progress: ", "Off: ", "Warning: " or "Failed: " (none for `ok` and Unknown), the value, in `<b>` for `warn` and `fail`, then the action as `<p class="hint">`. List line: a `<div>` in `<dl class="list">`, `<dt>` above `<dd>`; a line that warns gets `warn`, or `fail` for "Failed", and its `<dd>` starts with the mark, the hidden text and the value in `<b>`. Table line (V-6): `<tr>` with `<th scope="row">` (the label, then its hint as `<p class="hint">`) and `<td>` (the value); a row that warns has the class on `<tr>` and the mark in `<td>`. |
| U-14 | Disclosure | `<details>` with a `<summary>`, named for what it holds. It renders `open` when a line in it has `warn` or `fail`. On V-4 that's "Format and system" with D-15 "Failed", D-19 at 80 °C or more or D-20 "Failed"; "Names and addresses" holds no line that warns, so it stays closed. On forms, a group with a field error opens (U-16), and F-3's open groups stay open. |
| U-15 | Field | Label (`<label for>`; radios in a `<fieldset>` with a `<legend>`), then the hint (`p.hint`), then the error (`p.error`), then the input. Ids: input `f-{key}`, hint `h-{key}`, error `e-{key}`; `aria-describedby` lists the hint and the error, when present. A checkbox or radio comes first, then its `<label class="choice">`, then its hint, so CSS reacts to `:checked` and `[disabled]` without `:has()`. For the same reason, F-9's and F-19's box "Show the password" (`show-{key}`) comes just before their input. In F-5, both radios, their labels and `div.fixed` are direct children of the same `fieldset`, in that order. |
| U-16 | After a failed post | The server renders the form again (400) with `novalidate`, the typed values except the three password fields, and every group that holds an error open. First in `<main>` after the heading: `<div class="error-summary" role="alert">` holding `<p class="fail">` with the mark and T-13, then a `<ul>` with one link `<a href="#f-{key}">{label}</a>` for each field with an error, in form order (F-5's is `#f-address-dhcp`). For a busy gateway (409) the paragraph holds T-12 and there's no list. No box. Each field with an error shows it (U-15, U-21). |
| U-17 | Notes | V-1's and F-9's warning notes are `<p class="note">`, with a triangle drawn before the text and no box. T-4, T-10, T-11 and the Names note are plain paragraphs. |
| U-18 | Buttons | Primary ("Save", "Log in", and V-3's "Log in" link drawn as one) and danger (V-8) are full width; secondary for "Log out". One primary per view (DG-11). |
| U-19 | Offset graph | Inline `<svg>` drawn by the server: 100 % wide, 120 px high, `viewBox="0 0 300 120"`, strokes with `vector-effect="non-scaling-stroke"`, no text inside. X: the 60 slots of `ptp.offset_history_ns`, newest at the right edge. Y: ±R, the smallest of 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000 µs that holds every value; values beyond 1000 µs sit on the edge, and the caption says so. Lines: 0 in `--border`, ±R in `--rule`, the data in `--accent` with `stroke-width="2"` and `stroke-linecap="round"` as attributes; a null breaks the line. No data at all: no SVG. The SVG has `role="img"` and `aria-labelledby` its caption: "Offset from the grandmaster, last 5 minutes. Scale: ±{R}. Range: {min} to {max}.", plus "Some values are off the scale." when clipped; with no data, only "No offset data yet." |
| U-20 | Focus | `:focus-visible` draws a 3 px `--accent` outline, offset 2 px, on links, buttons, inputs and summaries. No `:focus` fallback: older WebViews show their own ring. |
| U-21 | Error state | `aria-invalid="true"` and a 2 px `--fail` border on the input; the error text at the field; T-1's "Error: " title. |
| U-22 | Disabled | F-21 with no saved Wi-Fi password: `disabled`, its label muted through `[disabled]+.choice`, its hint gives the reason. Never hidden. |
| U-23 | Refresh | Opt-in. V-3, V-4 and V-6 load once. After the readiness sentence, `<p class="hint meta">` holds "Updated 4 s ago." (D-3's age in whole seconds, rounded down; left out when the age is unknown or below 0), then the links "Refresh" to the view's own path and "Live" to it with `?live=1`. That sets the cookie `live=1; HttpOnly; SameSite=Strict; Path=/` and returns to the view (R-16). With the cookie, the views have `<meta http-equiv="refresh" content="5">`, and "Stop", to `?live=0`, replaces both links; it clears the cookie. The cookie has no lifetime, so it ends with the browser session. Any other query is 404 (R-12), an empty query (`/?`), a repeated or empty `live` and an extra field included. No wall-clock time: the board has no time zone, and its clock can be wrong until PTP locks. Forms never refresh. |
| U-24 | Routing diagram | Drawn by `setup/route_diagram.py` as two inline SVGs. Both SVGs have `role="img"`, `aria-labelledby="route-text"`, `fill="currentColor"` and `font-size="14"`. `svg.flow.h` is 328 × 156 with that `viewBox`; `svg.flow.v` is 166 × 242. The sheet shows `.h` and hides `.v`, and below 22.4 rem (`@media(max-width:22.4rem)`) the reverse; `.flow{max-width:100%;height:auto}`. Under both, a visible `<p class="hint" id="route-text">` holds the text equivalent. The geometry, wide and then stacked: headings "Inputs" at (0, 14) and "Outputs" at (188, 14), or both at x 52, y 14 and 146, each in `<g class="off">`. Ends (x, y): AirPlay (0, 40), AES67 receiver (0, 110), AES67 sender (188, 40), Analog output (188, 110); stacked (34, 36), (34, 80), (34, 166), (34, 210). An end draws its mark centred on (x + 6, y − 5) in `<g class="{state}">`, its name at (x + 18, y) with `font-weight="600"`, and up to two detail lines at (x + 18, y + 18) and (x + 18, y + 36) in `<g class="off">`. Marks: `ok` a circle r 6; `sync` a circle r 5 with no fill and a 2 px stroke; `off` a 12 × 3 rectangle; `warn` the path `M{x−6} {y+5}h12l-6-11z`; `fail` an 11 × 11 square; no state, no mark. Paths, wide and then stacked: AirPlay to AES67 sender `M132 35H180` or `M30 31H22V161H30`; AirPlay to Analog output `M132 37C156 37 156 105 180 105` or `M30 33H6V201H30`; AES67 receiver to Analog output `M132 105H180` or `M30 75H14V209H30`. Set paths are solid in `<g fill="none" stroke="currentColor" stroke-width="2">`; the others dashed in `<g class="off" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 4">`, drawn first. See U-25 for what each end and path shows. |
| U-25 | Diagram content | A solid path means the path is set, not that audio flows: AirPlay to AES67 sender while `sender.active` is true; AirPlay to Analog output for `route.applied` `ap`; AES67 receiver to Analog output for `rx`. Any other value, `mixed` included, leaves a path dashed. Ends: AirPlay has D-6's state and as detail its value, or on V-4 `airplay.client` while it plays with a name; AES67 receiver is `ok` while `receiver.active` is true, with "On", or on V-4 "from 192.0.2.30" or "from any sender" and "239.2.30.1:5004", and `off` with "Off" while false; AES67 sender has D-7's state and value, or on V-4 "239.2.10.1:5004" while it sends; Analog output is `ok` for `ap` and `rx`, `off` for `none`, `fail` for `mixed`, and no state for `unknown`, with D-38's value, and for `mixed` T-39 under the drawing. A detail over 17 characters is cut to 16 and "…"; the text equivalent keeps it whole. V-3 shows no address and no client name. A key that is null or of the wrong type leaves its path dashed and its end with no state and "Unknown". The text equivalent, in order: "AirPlay is routed to the AES67 sender." or "AirPlay isn't routed to the AES67 sender."; for the analog output, "AirPlay is routed to the analog output.", "The AES67 receiver is routed to the analog output.", "Nothing is routed to the analog output.", "The analog output route didn't apply." or "The analog output route is unknown." When AirPlay feeds both, the first two join as "AirPlay is routed to the AES67 sender and the analog output." Then "The AES67 receiver is off." or "The AES67 receiver is on.", on V-4 "The AES67 receiver is on, from 192.0.2.30 (239.2.30.1:5004)." For a key that can't be read, "The route from AirPlay to the AES67 sender is unknown." or "The AES67 receiver's state is unknown.". With no status (B-4), every path is dashed, no end has a state, and the text equivalent is only "The routes are unknown, because the gateway's status is missing or out of date." |

## Server and security

| ID | Rule |
| --- | --- |
| H-1 | No root. The page's unit: `aes67-setup`, `NoNewPrivileges`, `ProtectSystem=strict`, empty `CapabilityBoundingSet=`, `RestrictAddressFamilies=AF_UNIX`, `MemoryMax=96M`, `TasksMax=32`. |
| H-2 | Plain HTTP on `wlan0` port 80 from `aes67-setup.socket`; HTTP/1.0, one response per connection, a 10 s handler timeout. |
| H-3 | Own hosts: `10.42.0.1`, `rpi.internal`, the host name and the host name plus `.local`, compared without the port and in lower case. The host name comes from `socket.gethostname()` at each request, so tests replace that function. A foreign `Host`: 302 to `http://10.42.0.1/` before setup, 404 after. |
| H-4 | Every `POST`: `Origin` must equal `http://{Host}`; without `Origin`, `Referer` must start with `http://{Host}/`; else 403 T-16. |
| H-5 | Bodies: `Content-Length` of digits only (else 411), at most 16 KiB (else 413, unread), ASCII and at most 50 fields (else 400). |
| H-6 | Every response has `Cache-Control: no-store`, `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'`, `X-Content-Type-Options: nosniff` and `Referrer-Policy: same-origin`, added in `end_headers` so the standard library's own 400, 414 and 501 carry them too. Bodies are `text/html; charset=utf-8`. |
| H-7 | Every value from a form, a file or the status file goes through `html.escape`; the graph uses numbers the server computed. |
| H-8 | Sessions: a token from `secrets.token_urlsafe(32)`, kept in memory with two `time.monotonic()` times, its start and its last use, read through one function that tests replace. Cookie `session={token}; HttpOnly; SameSite=Strict; Path=/`. A session ends 30 minutes after its last use or 12 hours after its start, when the page restarts, on R-9 (its own), and on a page password change or a reset (all). A login starts its session under the change lock, and only if the password hash it checked is still the stored one, so no login that overlaps a change or a reset survives it. Every request with the cookie counts as use, except `GET /` and `GET /diagnostics`, which a live view reloads. A lookup drops the session it finds expired; each login drops the other expired ones. |
| H-9 | Password file `{salt hex} {hash hex}`: scrypt n=2^14 r=8 p=1, 16-byte salt, compared with `hmac.compare_digest`. One login lock: a failed login holds it for 1 s, and a login that finds it taken fails at once (T-6). |
| H-10 | Logout removes the session and sends `session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/`. |
| H-11 | `next` (F-24) is compared with the R-13 list as a whole string; nothing else is ever a redirect target. |
| H-12 | Claim: setup only while `/proc/uptime` is under 1800 s; the first setup wins by creating the password file with `os.link`. |
| H-13 | Setup, save, reboot and reset run one at a time under one lock. While the apply state is "applying": setup and save answer 409 with their form, T-12 and the typed values except passwords; reboot and reset answer 409 T-17. An accepted reboot counts as "applying" for up to 60 s, so no change begins before the board goes down. |
| H-14 | Save, after the checks. Settings equal to the stored ones, no new page password, the apply state not "failed" and no refused start since the last start that went through: nothing is written or started (T-24). The same with a new page password: only the password file changes, and all sessions end (T-25). Otherwise: write `settings.json`, then the new page password if given (ending all sessions), then start the apply (T-21 to T-23). |
| H-15 | Apply state, from `systemctl show --property=ActiveState,StateChangeTimestampMonotonic aes67-apply.service`; the first match wins. "applying": `ActiveState` is `activating` or `deactivating`, or the page started a run less than 60 s ago and the unit hasn't changed state since (`StateChangeTimestampMonotonic`, µs of `CLOCK_MONOTONIC`, is below the start's `time.monotonic()` times 10^6). A `show` that fails or doesn't parse also counts as "applying", so no second run starts. "failed": `ActiveState` is `failed`. Else "idle", shown as "Applied" (D-20) after a run the page started. The page keeps each answer for 5 s, so a crowd of refreshing phones costs one call per 5 s; H-13 and the page's own start ask again at once. The start is `systemctl --no-block start aes67-apply.service`; if it fails, 500 T-27. |
| H-16 | While the gateway is set up, a missing `settings.json`, or either file unreadable or not parsing: 500 T-28 on every view and post that reads them, V-3 included. The server keeps serving. |
| H-17 | The server takes every path it reads as an argument: the settings folder, the status file, `/proc/uptime`, the model and the manifest. |

## Status writer and its sources

| ID | Rule |
| --- | --- |
| W-1 | `aes67-status.service` runs `status/writer.py`, which reads the sources below and writes the status file (D-1). It takes its paths, the adapter's URL and the `pmc` path as arguments whose defaults are the board's, so the unit passes none and tests run one cycle directly. `{release}` is `/opt/aes67-gateway/current`. The real-time runner doesn't read it. |
| W-2 | Unit: `User=aes67-status`, a system user without a login that the base role makes, and `Group=aes67-ptp` (ptp4l's socket folder). Not `DynamicUser=`: dbus-daemon drops the connection of a user it can't resolve, so `systemctl` fails. `NoNewPrivileges=yes`, `ProtectSystem=strict`, `PrivateTmp=yes`, `NetworkNamespacePath=/run/netns/aes67-mv`, `RuntimeDirectory=aes67-status`, `RuntimeDirectoryMode=0755`, `UMask=0022`, `CapabilityBoundingSet=`, `RestrictAddressFamilies=AF_UNIX AF_INET`, `PrivateDevices=yes`, `ProtectHome=yes`, `AllowedCPUs=0-1`, normal priority, `CPUAccounting=yes`, `MemoryMax=48M`, `TasksMax=8`, `Restart=always`, `RestartSec=5`. `ExecStart=/usr/bin/python3 /opt/aes67-gateway/current/status/writer.py`, without `-I`, which would hide the script's own folder from its imports. ptp4l answers into the client's socket, so at start the writer makes `/run/aes67-status/ptp` with mode 0750 for its `pmc` socket; the folder and the socket get the writer's main group, `aes67-ptp`. |
| W-3 | `PartOf=` and `After=aes67-netns.service`. The namespace unit's `ExecStartPost=` line, which starts `aes67-ptp` after each successful start, starts `aes67-status` too. So the writer starts only in a namespace that exists, stops and restarts with it, and an unset gateway never starts it. |
| W-4 | A cycle starts every 5 s and reads every source within one 3 s deadline; each read gets the time left, and a command past it is killed (`subprocess.run` with `timeout=`). At start it reads the PTP domain with `python3 -I /opt/aes67-gateway/current/scripts/aes67-settings.py ptp-domain /etc/aes67-gateway`. |

The reads of each cycle:

| Keys | Source | How |
| --- | --- | --- |
| `gateway.unit`, `airplay.unit` | systemd | `systemctl is-active aes67-gateway.service aes67-airplay.service` |
| `airplay.state`, `airplay.client` | The AirPlay state file (W-10) | `/run/aes67-gateway/airplay-state`; missing means `idle`. The name is decoded as UTF-8 with replacement, keeping only characters for which `str.isprintable()` holds |
| `airplay.volume_db` | The AirPlay volume file (W-12) | `/run/aes67-gateway/airplay-volume`: one line `volume_db={number}`, read as a float; missing gives null. A file that doesn't parse fails this source only (W-5) |
| `ptp.state`, `ptp.gmid`, `route.applied`, and each `sender` and `receiver` key of the fixture but `packets_per_s` (W-6) | The adapter's status API (W-7), same key names | `GET http://127.0.0.1:8090/api/v1/status` inside the namespace |
| `ptp.port_state`, `ptp.offset_ns`, `ptp.mean_path_delay_ns` | ptp4l's read-only socket | `{release}/root/usr/sbin/pmc -u -b 0 -d {domain} -s /run/aes67-ptp/ptp4l.ro.sock -i /run/aes67-status/ptp/pmc.sock "GET CURRENT_DATA_SET" "GET PORT_DATA_SET"`: `offsetFromMaster`, `meanPathDelay` and `portState`; an offset or delay of -140737488355328 (-2^47 ns, ptp4l's lowest value before it has measured one) gives null. The adapter starts only once the clock is ready, so the writer asks ptp4l itself while the gateway starts |
| `ptp.domain` | The setting | Read once at start (W-4) |
| `nmos.registry` | The node's registration file (W-8) | `/run/aes67-gateway/nmos-registration`; missing (the folder goes with the gateway unit) or unreadable gives null; an empty line gives `""` |
| `board.eth_speed_mbps` | sysfs | `/sys/class/net/ptpmv0/speed` (a macvlan, a virtual interface on top of a real one, reports its parent's speed), or `eth0/speed` where `ptpmv0` doesn't exist; `-1`, the kernel's unknown speed, which drivers report while the link is down, gives `0`; a read error fails the source and gives null (W-5) |
| `board.temperature_c` | sysfs | `/sys/class/thermal/thermal_zone0/temp`, millidegrees |

| ID | Rule |
| --- | --- |
| W-5 | A source that fails or misses the deadline gives `null` for its keys, and nothing else changes; the writer logs one line when a source starts or stops failing. It exits when it can't write the file or can't read the PTP domain at start, and systemd restarts it. |
| W-6 | `packets_per_s` is the change of the adapter's `sender.packets` or `receiver.packets` over the change of `CLOCK_BOOTTIME` between two cycles, with one decimal; null unless this cycle and the one before both read the total and it didn't drop. The writer keeps the last 60 offsets in memory, null included; a restart empties them. |
| W-7 | The adapter's status API adds `sender.ratio_ppm` (from the sender's control reply, which has it), `receiver.lost` (from the C receiver's `t=` report line) and `receiver.under` and `receiver.corr_ppm` (from its `pw` line). The receiver's are null with the stock engine and 0 before its first report, as its other counters; `ratio_ppm` is null while the sender doesn't answer. The [adapter contract](adapter-contract.md) and `mock_adapter.py` have the same fields. |
| W-8 | The NMOS node writes its registration state to the file of its setting `aes67_registration_file` (default `/run/aes67-gateway/nmos-registration`) at start and at each change: one line holding the registry's URI, such as `http://192.0.2.5:8010/x-nmos/registration/v1.3`, or an empty line while not registered; temporary file and rename, mode 0644. The log line stays. |
| W-9 | A second local patch for shairport-sync, `scripts/patches/shairport-sync-5.6.3-client-name.patch`, sets `SPS_CLIENT_NAME` in `player_play` only, beside its call of `export_session_identity`: `conn->ap2_client_name`, or `""` when null or without AirPlay 2. The stop path never reads the name, because the connection's own thread can free it meanwhile. `scripts/build-airplay.sh` applies the patch after the volume patch. |
| W-10 | `scripts/aes67-airplay-state.sh STATE` (`playing` or `idle`) writes `$S/airplay-state`, `S` defaulting to `/run/aes67-gateway`: a line `state=STATE` and a line `name=`, which holds `SPS_CLIENT_NAME` for `playing` (control characters removed, at most 64 bytes) and nothing for `idle`. It writes a `mktemp` file in that folder with mode 0644, then moves it into place. `aes67-session-hook.sh` runs it with `playing` right after it sets `HERE`, before its early exit and re-exec; `shairport.conf` gains `run_this_after_play_ends = "{release}/scripts/aes67-airplay-state.sh idle";`; `aes67-airplay-run.sh` runs it with `idle` before it starts shairport-sync. `idle` also removes `$S/airplay-volume` (W-12), so a new session never shows the last one's volume. |
| W-12 | `aes67-airplay-state.sh volume V` writes `$S/airplay-volume`: one line `volume_db=V`, by the same `mktemp`, mode 0644 and move as W-10. V must be a decimal number (an optional `-`, digits, an optional fraction); else the script exits 2 and leaves the file as it is. `shairport.conf`'s `general` group gains `run_this_when_volume_is_set = "{release}/scripts/aes67-airplay-state.sh volume ";`, with the trailing space, because shairport-sync appends the AirPlay volume to the command line: 0.00 down to −30.00, and −144.00 for muted. With `volume_range_db = 30.0` and `volume_max_db = 0.0` (`aes67-run-airplay-files.sh`), that number is the software attenuation in dB. The volume has its own file because `playing` and `idle` rewrite `airplay-state` whole, and a volume change can come while a play hook writes; with one writer for each file, no lock is needed. Hooks carry no session identity, so a late volume hook can write after `idle` removed the file; the page then shows that value until the phone sends its own (D-12). |
| W-11 | Checks on a board, by hand. The writer runs as `aes67-status` in `aes67-mv`, with group `aes67-ptp` and no capabilities; with a locked clock, `ptp.port_state` is `SLAVE` and `ptp.mean_path_delay_ns` isn't null. After login, V-4 shows "Playing from {the phone's name}" while it plays and "Ready" after; the registry line names the NMOS registry. On a Pi 3, with the stream and AirPlay playing, and V-4 open on the playing phone, the writer's `CPUUsageNSec` grows by at most 6 s in 5 minutes (2 % of one core), and the stream and the analog output play without loss. |

## Tests

Page tests run the real server on loopback, as `tests/setup/conftest.py` does, with fakes for
`systemctl`, the status file, the model and the manifest. Status cases start from
`tests/fixtures/status.json` (D-2). Each row names a test file and what it checks. The tests read markup: the
state classes, the order and the sibling structure. Rendered layout (the diagram's geometry and
stacking, wrapping at 320 px and 200 % zoom, touch targets, keyboard focus, and the fixed-address
fields hidden under DHCP) is checked by hand, by DESIGN.md's validation steps, because the test
container has no browser.

| ID | File | Checks |
| --- | --- | --- |
| X-1 | `tests/setup/test_routes.py` | Before setup, `/settings` and `/login` answer 303 to `/`. Logged out, `/settings` gives V-5 with `next=/settings`, `/login` gives it with `next=/`, and a post to `/save` gives it (403) with `next=/settings`. A login with `next=/settings` answers 303 to `/settings`; `next=http://attacker.example/` and `next=//attacker.example` answer 303 to `/`. Logged in, `/login` answers 303 to `/`. |
| X-2 | `tests/setup/test_sessions.py` | With the time function replaced: a session ends after 30 idle minutes and after 12 hours in all; status refreshes don't extend it, a `GET /settings` does; an expired session is gone after the next login; logout ends only its own session and clears the cookie. |
| X-3 | `tests/setup/test_headers.py` | `/?`, `/?live=2`, `/?live=`, `/?live=1&live=1` and `/?live=1&x=1` answer 404. Responses 200, 303, 403, 404 and 413, the standard library's 501 for `PUT /` and its 400 for a bad request line (sent on a raw socket) carry the H-6 headers; `/?x=1` is 404; `HEAD /` gives the status and H-6 headers of `GET /` and no body. |
| X-4 | `tests/setup/test_save_rules.py` | With the fake `systemctl` answering `show`: while `activating`, a save answers 409 with T-12 and the typed values, and V-7 shows T-10; while `failed`, V-7 shows T-11; a save equal to the stored settings starts nothing (T-24) but starts the apply while `failed`; a new page password alone ends all sessions and starts nothing (T-25). |
| X-5 | `tests/setup/test_store_errors.py` | A corrupt `settings.json`, and a missing one beside a password file, give 500 T-28 on `GET /settings`, and the next request is still served. A second reset with the old cookie answers 303 to `/`. |
| X-6 | `tests/setup/test_page_frame.py` | A model with a trailing NUL and manifest version `1.4.0` give T-2; `local` gives `local-` and 12 hex digits; an unreadable manifest and a missing model give their T-2 fallbacks; files changed after start change nothing. |
| X-7 | `tests/setup/test_status_view.py` | Before login, V-3 holds, in order, the readiness sentence, the meta line, the area lines PTP clock, AirPlay and AES67 sender only, the `h3` "Playback" with D-41, D-12, D-11 and D-10, and the `h3` "More after login" with a "Log in" link to `/login`: no client name, no address, no registry, no NMOS, Network or Board line. After login, V-4 holds the five area lines in order, Playback with D-41 and D-12, and the disclosures "Names and addresses" (D-10, D-11, D-13, D-16, D-17, D-39) and "Format and system" (D-8, D-15, D-19, D-20). Both are closed with the fixture; "Format and system" is `open` with `gateway.unit` `failed`, with a temperature of 85 and after a failed change, while "Names and addresses" stays closed in each of those cases and with a null registry. The `h2` has `visually-hidden` on V-3 and V-4. A missing file gives no "Updated". Volume: the fixture gives "60 % (−12 dB), set on Studio iPad" after login and "…, set on the AirPlay sender" before it; −11.53 gives "62 % (−12 dB)"; −144 "Muted, set on Studio iPad"; null, or `airplay.state` `idle` with a number, "Set on the AirPlay sender"; 5 and `true` give Unknown. Stale and missing files give "No status" and every area Unknown. A `registry_url` holding `<b>&"` comes out escaped in T-36. No password field before login; stale (`written_boottime_s` 20 s old), missing, malformed and `schema` 2 give "No status" with T-9 or T-8; a null or a wrong type gives Unknown on its own lines only; a client name and a registry URI holding `<b>&"` come out escaped; a corrupt `settings.json` gives 500 T-28 on V-3; after the page's own start, D-20 reads Applying, then Applied. |
| X-8 | `tests/setup/test_readiness_sentence.py` | One fixture per readiness row gives its word, state class and sentence: B-2 from `activating` and from a start the unit hasn't taken up yet; B-3; B-4 with T-8 when missing and T-9 when stale; B-6 for each failed area (link down, not locked, audio service stopped, AirPlay stopped, sender on but not sending) and for `route.applied` `mixed`; B-5 for each synchronising area; B-8 "Check" for holdover, Fallback on the internal clock, NMOS not registered and a temperature of 85; B-13 for a null `ptp.state` with the gateway `active`, for `route.applied` `unknown` and for a null route; B-11; B-12 playing with a client after login, playing before login, and with no session. Strict mode with `gateway.unit` `active`, `ptp.state` `invalid` and the sender enabled but not active gives "Not ready" with "The PTP clock isn't locked."; the same with `activating` gives "Starting". Pairs: fail and sync give "Not ready", with a link down while `activating` and the link's sentence before the clock's; sync and warn give "Starting"; warn and Unknown give "Check"; sync and Unknown give "Starting"; fail and Unknown give "Not ready"; Unknown with the sender off gives "Unknown". `activating` with port state `SLAVE` and a null `ptp.state` gives "Starting". No fixture gives "Ready" with `warn`. Before login, a link down and an NMOS registry not found set the word and sentence though their lines aren't shown, and no sentence holds an address or the client name. Applying beats a stale file; a failed apply beats the status rows. |
| X-9 | `tests/setup/test_diagnostics_view.py` | Before setup, `/diagnostics` answers 303 to `/`; logged out, it gives V-5 with `next=/diagnostics`. The view opens with the readiness sentence and the meta line, and its `h2` is hidden. Each section is a table of `th scope="row"` and `td`; D-23, D-31, D-32, D-36 and D-37 carry their hints; the labels read "AES67 receiver" and "Analog output route"; `mixed` reads "Route not applied" in `fail` with T-39; a warning row has the class on `tr`. The graph: 60 samples give a line with the newest at the right edge; a null splits it; R follows the 1-2-5 rule; values over 1 ms are clipped, with the caption's note; no text inside the SVG; no data gives "No offset data yet." and no SVG. The formats of D-5. Receiver "Off" hides D-34 to D-37; null receiver counters give Unknown. |
| X-10 | `tests/setup/test_setup_form.py` | A setup post with three bad fields gives three errors, one per field, with the texts of their rows. A Wi-Fi password holding `$` is refused; a page password holding it isn't. `forms.py check FILE` refuses a file with an unknown key and one with `$` in a name. The existing cases stay, with the new texts. |
| X-11 | `tests/setup/test_settings_rules.py` | F-20 ticked removes the Wi-Fi password and stores internet off, even with F-21 posted; with a typed F-19, it is refused. F-21 with no saved or typed Wi-Fi password is refused. Router errors sit at the router field. Clearing a name removes its key. A save of settings without `ap_password` works. |
| X-12 | `tests/setup/test_forms.py` | The field order and attributes of F-2 and F-3; the groups' open state; no `internet` field in setup. F-21 disabled with its reason while no Wi-Fi password is saved, enabled once one is; F-20 shown only then. After a failed post: T-13, each error at its field with `aria-invalid`, the group that holds it open, typed values back except passwords, `aria-describedby` with hint and error. F-5's two radios, their labels and `div.fixed` are direct children of one `fieldset`, in that order, and `div.fixed` holds F-6 and F-7 with the new hints; the error summary links to each field in form order (`#f-ip`), and a busy 409 has no list; a disabled F-21 comes before its `label.choice`. V-7 links to `/reset` and holds no reset form. Before setup `/reset` answers 303 to `/`; logged out it gives V-5 with `next=/reset`; V-8 posts R-11. F-9 and F-19 follow their unnamed box and never hold a value. |
| X-13 | `tests/setup/test_messages.py` | T-19 and T-20 by Wi-Fi password, with the network name and the three addresses; T-21 with T-22 and T-23 by what changed, a new network name with the password unchanged among them. |
| X-14 | `tests/setup/test_host.py` | A host name changed after the page started is accepted as `Host`, with and without `.local`. A host name holding `<b>&"` comes out escaped in the header and the title. |
| X-15 | `tests/status/test_file_sources.py` | An `airplay-volume` file with `volume_db=-12.5` gives −12.5; no file gives null; `volume_db=loud` gives null and the source's log line, and the other `airplay` keys still read. A link-speed read error gives null, while `-1` still gives 0. A missing and an unreadable registration file give null, and an empty one `""`. Calling the cycle function, with a fake adapter on loopback, a fake `pmc` and `systemctl`, and a fake run and sysfs folder: one cycle writes the keys, nesting and types of the fixture, mode 0644, with no temporary file left. Adapter down: its keys null, the units still read. A source past the deadline gives null. `pmc` failing: port state and offset null, and the history gains a null. Two cycles give `packets_per_s`; 61 keep 60 offsets. A tab in the AirPlay name is dropped. Link speed from `ptpmv0`, from `eth0` without it, and `0` for `-1`. A failed domain read at start exits. |
| X-16 | `tests/units/test_status_unit.py` | Privileged, under systemd, with `linuxptp` in `tests/Dockerfile`: with a namespace `aes67-mv`, a fake adapter in it and a real ptp4l on a veth link as user `aes67-ptp`, the unit runs as `aes67-status` with group `aes67-ptp`, writes the file with both unit states and a port state from ptp4l and a link speed other than 0, and `aes67-setup` can read it. Stopping `aes67-netns` stops it; starting it starts it. A failed first start of the namespace unit, and a gateway with no identity, leave no failed or restarting unit. |
| X-17 | `tests/adapter/test_status_counters.py` | A fake sender reply with `ratio_ppm`, and C receiver report lines, give the W-7 fields; the stock engine gives null. |
| X-18 | `tests/node/test_registration_file.py` | With `registry_address` on a closed port, the file holds an empty line; with a new fake registry on loopback that accepts registration and heartbeats, it holds that registry's URI. The node suite skips without `NMOS_INSTALL`. |
| X-19 | `tests/build/test_airplay_build.py` | The build applies both patches in order; a client-name patch that doesn't apply stops it. |
| X-20 | `tests/runner/test_airplay_state.py` | `volume -12.50` writes `volume_db=-12.50` with mode 0644; `volume loud` exits 2 and keeps the file; `idle` removes it; the `shairport.conf` that `scripts/aes67-run-airplay-files.sh` generates has the volume line in `general`, with its trailing space. The script writes `playing` with a name stripped of control characters, then `idle` with an empty name while `SPS_CLIENT_NAME` is still set, mode 0644, in the folder `S` gives. The hook writes `playing` before it waits for the stream. The generated `shairport.conf` has the play-ends line; `aes67-airplay-run.sh` writes `idle` before it starts a fake shairport-sync. |
| X-21 | `tests/setup/test_apply_state.py` | With a fake `systemctl` and a replaced clock: `activating` and `deactivating` give applying; a page start with an older `StateChangeTimestampMonotonic` gives applying until 60 s pass; `failed` gives failed; else idle. Two reads within 5 s make one `show` call; a read after the page's own start asks again. Through HTTP, a save while applying answers 409, and a reset 409 T-17. |
| X-22 | `tests/setup/test_style.py` | The served `<style>` content is at most 4,096 bytes; no class `badge` or `badge-line` is left; the sheet holds no `:has(`, `oklch(`, `color-mix(`, `gap:`, `transition`, `animation` or `@keyframes`, holds `word-wrap`, `[value=dhcp]:checked~.fixed` and the `22.4rem` query, and defines exactly the eleven tokens of DESIGN.md; every class the views use is in U-6 and styled. Every view the fixtures reach is at most 24 KiB and has one `<style>` in `<head>`, no `style` attribute and no other style source; light tokens sit on `:root` and dark ones inside the `prefers-color-scheme` query. |
| X-23 | `tests/setup/test_status_view.py` | Each area rule of D-6, D-7, D-9, D-14, D-18 and D-40 has a fixture that gives its value, state class, hidden text, `<b>` for `warn` and `fail`, and its action (T-29 to T-38) or none. Wrong types and values: `airplay.unit` `"running"`, `sender.active` `1`, `board.eth_speed_mbps` `true` and a port state `"slave"` give Unknown, and a rule doesn't read keys its branch doesn't need (a null `sender.clock_mode` with the sender active still gives "Sending"). D-9 during `activating`: port states `LISTENING`, null and `SLAVE` with a null `ptp.state` give "Waiting for the PTP clock"; `SLAVE` with `valid` gives "Locked". D-7: `enabled` false with `active` true gives "Sending"; strict, `invalid`, enabled and not active gives `fail` "Stopped: waits for the PTP clock" with no action, and D-9 T-32. T-29 and T-32 name domain 127 after login and "the gateway's PTP domain" before it. NMOS: null after the start gives Unknown; `""` without `registry_url` gives `off` "No registry found" with no action; `""` with `registry_url` `http://192.0.2.5:8010` gives `warn` "Not registered" with T-36 naming it; a URI gives `ok` "Registered". Network: 0 gives "Link down", null Unknown. Board shows only from 80 °C. |
| X-24 | `tests/setup/test_status_view.py` | The routing diagram (D-41, U-24, U-25): both SVGs, `flow h` and `flow v`, name `route-text`, which follows them as a visible `p.hint`. For `route.applied` `ap`, `rx`, `none`, `mixed`, `unknown` and null, with `sender.active` and `receiver.active` true and false, the paths in the solid group and the dashed group, and the ends' state groups, in both SVGs: `ap` with no AirPlay session and `rx` with the receiver off still draw their path solid; `mixed` draws no solid analog path, the failed end, "Route not applied" and T-39. The text equivalent says "is routed to", never "plays", with its `mixed`, unknown and no-status sentences. Before login, neither the SVGs nor the text equivalent hold an address or the client name; after login they hold them, escaped, and a client name of 20 characters is cut to 13 and "…" in the SVGs only. |
| X-25 | `tests/setup/test_page_frame.py` | With an `unusable:` flag at start, every view's header holds T-40 as `p.note`, before and after setup, and a setup post is saved; with an `unmountable:` flag, the header holds T-40 too; with any other flag, the header holds T-41 and no reset advice; with an `unbound:` or an `unchecked:` flag and a reset file, T-42, and with any other flag and a reset file, T-40 or T-41 as without it; with a `twins:` flag, T-44, with or without a reset file; without a flag, no view holds a note. |
| X-26 | `tests/setup/test_reset_refused.py` | With an `unbound:`, an `unusable:` or any other flag at start, R-11 after setup and login answers 409 with T-43 as `p.note`, keeps both files, starts no apply and ends no session. With a `twins:` flag that appears after the start, it answers 409 with T-45. |
| X-27 | `tests/setup/test_reboot.py` | V-7 links to V-10, which posts R-15 and holds T-47 only with the storage flag. R-15 starts the unit once and changes no file and no session; from another origin, 403; while applying, 409, and so does a change after an accepted reboot, for 60 s; refused, 500 with the escaped error. Logged out, both routes ask for a login that returns to `/reboot`. |
| X-28 | `tests/setup/test_live.py` | R-16 for both paths, by `GET` and `HEAD`. With the cookie, V-4 and V-6 refresh and show "Stop"; without it, or with another value, they don't. V-1, V-5, V-7, V-8 and V-10 never refresh. |
| X-29 | `tests/setup/test_ssh_keys.py` | A whole key of each type passes. Cut at any byte, its type included, with a byte or a field more, or with an empty field, it's refused, and so is an Ed25519 key of 31 bytes. |
