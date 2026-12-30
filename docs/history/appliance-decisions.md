# WP-I: appliance image and setup access point

[Work order](work-order.md#after-the-exit-gate-the-standalone-appliance) · [Parked items](parked.md)

Status: the owner took the decisions below from 2026-12-19. Packages I1 to I5 are built; the settings page and the board tests remain. At review stop 5 the owner agreed to start it before the exit gate. It covers WP-I (image), WP-J (first boot) and WP-W (configuration page) where they meet the user.

Today an install takes a computer with Docker and Ansible, a build of the AirPlay programs on the Pi, and an inventory with addresses. The owner wants a card image that someone who isn't an expert writes with Raspberry Pi Imager or balenaEtcher and sets up from a phone, with no terminal and no login.

## What the user does

1. Write the image to an SD card with Raspberry Pi Imager or balenaEtcher. Imager's own settings aren't needed.
2. Connect Ethernet and the speakers, then power.
3. On a phone, join the Wi-Fi network `rpi3-airplay-<id>` or `rpi4-airplay-<id>`. The configuration page opens.
4. Fill in the required fields and save. The network stays open unless a Wi-Fi password was set there (I-21).
5. While joined to that network, play to the gateway with AirPlay.

## Decisions

| ID | Topic | Owner's decision, 2026-12-19 |
| --- | --- | --- |
| I-1 | Image | One arm64 image for the Pi 3 and the Pi 4, built from Raspberry Pi OS Lite and written with Imager or Etcher. Its name doesn't call it Raspberry Pi OS. |
| I-2 | No root | Root stays locked, with no default password and no `sudo`. The project's services run as their own users with only the capabilities they need; systemd and NetworkManager stay the system's own daemons. An SSH key for a maintenance user without `sudo` is optional. This closes P-41 once built. |
| I-3 | Access point | Always on: it is how AirPlay senders reach the gateway. Open until setup, then WPA2 with the password the owner chose. Changed by I-21: open is the default after setup too. |
| I-4 | Configuration page | Always served on the access point: the setup form until setup is done, then the settings behind a password. |
| I-5 | Routing | Isolated by default: no route from the access point to Ethernet, so joined phones get no internet. Internet through Ethernet is an option on the page. Even then, Wi-Fi clients can't reach the AES67 groups, PTP or NMOS, and forwarded traffic gets a lower priority than the stream. |
| I-6 | AirPlay on Ethernet | An option on the page, off by default. |
| I-7 | Glitches | The board tests measure what the access point does to the audio; fixes follow the results. |

## Decisions of 2026-12-20

The owner accepted each of the lead's recommendations after the design review. The design note,
[wp-i-design.md](appliance-design.md), sets out how they are built.

| ID | Topic | Owner's decision, 2026-12-20 |
| --- | --- | --- |
| I-8 | Gateway MAC | The gateway's MAC follows the board's serial in both address modes, because DHCP needs a fixed MAC. The multicast group still follows the address. This replaces the rule of 2026-12-12 that the MAC follows the address. |
| I-9 | Root steps | Two short root steps stay: setting up the network namespace, and applying the page's settings with the Ansible roles. The gateway's two fixed root commands stay as they are. The interrupt and VCHIQ tuning units move to their own users. |
| I-10 | Maintenance user | Logs in with an SSH key only and may read the journal. No restart rights. |
| I-11 | Network name | The access point uses the gateway's name, `rpi3-airplay-<id>` or `rpi4-airplay-<id>`. |
| I-12 | Band | The first image uses 2.4 GHz channel 6 on both boards. Band, channel and 5 GHz on the Pi 4 are parked. |
| I-13 | Setup reset | Create a file named `reset` on the boot partition, then start the gateway. The settings page also has a reset. |
| I-14 | Page after setup | It doesn't open by itself. It stays at `http://10.42.0.1/`. |
| I-15 | Claim | Setup is accepted only in the first 30 minutes after each boot. |
| I-16 | Page on Ethernet | Not served in the first image. |
| I-17 | Passwords before setup | The setup form travels over the open network in plain HTTP. The first image accepts this, and the page says so. |
| I-18 | AirPlay programs | nqptp and shairport-sync are built into the release. |
| I-19 | Board tests | About 12 runs of 5 minutes or less on each board, on spare SD cards. The lab cards stay as they are. |

## Decision of 2026-12-21

| ID | Topic | Owner's decision, 2026-12-21 |
| --- | --- | --- |
| I-20 | Page name | The page also answers at `http://rpi.internal/` on the access point, before and after setup. ICANN reserved `.internal` for private networks in 2024, so the name never reaches a public site. For phones whose own DNS setting (Private DNS, a DNS-over-HTTPS profile) skips the gateway, the page also answers at the gateway's mDNS name, `http://<gateway name>.local/`: the network's name plus `.local`, announced by Avahi, which Private DNS doesn't affect. `http://10.42.0.1/` stays and works on every phone, also on older Android phones that can't resolve `.local`. Not chosen: `rpi.ap` and `rpi.int` (real or possible public domains), `rpi.local` (needs an mDNS publisher on `wlan0` only), a registered domain (yearly cost). This extends I-14. |
| I-21 | Open network | The Wi-Fi password is optional and starts empty: an empty password leaves the network open after setup, and that is the default. Operators who use the gateway now and then would forget a Wi-Fi password. The page says next to the field that anyone in range can then join and play audio, and that the page password travels unencrypted at each login. The page password stays required. An open network never routes: internet through Ethernet (I-5) stays off by default, the setup form doesn't offer it, and the settings page shows it disabled while no Wi-Fi password is saved (the page has no scripts, so it follows the saved state), with the explanation that an open network with internet would let anyone in range use the venue's connection. The server refuses it too, and the apply builds the isolated firewall for an open network whatever the settings file says. Parked: an AirPlay password, and Wi-Fi Enhanced Open (OWE), which encrypts without a password if the boards' radio firmware supports it as an access point. This changes I-3 and narrows I-5. |

## Settings page decisions of 2026-12-21

The owner took these with the settings page spec, [wp-i-settings-page.md](../settings-page.md), which sets out the views, fields and status values that follow from them. Each one was the lead's recommendation.

| ID | Topic | Owner's decision, 2026-12-21 |
| --- | --- | --- |
| I-22 | Before login | Anyone in range can reach the page (I-21). Before login it shows a short status: the gateway name, model, version, the status badge, and plain lines for AirPlay, the stream and the clock, with the network name and the AirPlay name. The NMOS label, addresses, the registry, PTP details, the diagnostics and every setting need the page password, because they describe the media network that the isolation keeps strangers off. |
| I-23 | No scripts | The page keeps `default-src 'none'` and serves no scripts. The status and diagnostics views reload themselves every 5 seconds with a meta refresh; forms never do, so typing is never lost. The PTP offset graph is an SVG that the server draws. No level meters: they would need an audio tap in the real-time path. |
| I-24 | Volume | The page has no volume, mute or gain control. The AirPlay sender's slider stays the only volume control, and the status says so. |
| I-25 | Layout | One column on every screen, with no horizontal scroll at 320 px. Views are plain links in a top bar. Inputs use 16 px text, so phones don't zoom, and touch targets are at least 44 px. |
| I-26 | Names | The page's title is the gateway name from the serial, which can't be changed. The network name, the AirPlay name and the NMOS label can be changed; each one is empty by default, which means the gateway name. The `.local` address always uses the gateway name. |
| I-27 | Forms | The setup form asks for the country, the address, the page password and the Wi-Fi password with its warning; every other field sits under a closed "More settings" section with its default. The settings form shows the same fields in groups (Wi-Fi, Ethernet, Names, Media network, Maintenance), with the last two closed. Reset has its own page with a confirm button. |
| I-28 | Status source | A new unit, `aes67-status.service`, writes `/run/aes67-status/status.json` every 5 seconds: its own system user in the gateway's network namespace, at normal priority on cores 0 and 1. It reads the adapter's status API (extended with the missing counters), ptp4l's read-only socket, the temperature and the link speed. The page only reads that file; a file older than 15 seconds counts as stale. The real-time runner stays as it is. Board step 6 measures the writer's cost on the Pi 3. |
| I-29 | Values | The page shows only what the gateway measures or is set to do. The profile reads "AES67 · stereo L24 · 48 kHz · 1 ms" (or 125 µs) and multicast, never "ST 2110-30". It shows the real link speed, the sender's and the receiver's rate correction in ppm (diagnostics only), software timestamping and the mean path delay. Stereo is a fact, not a setting. AirPlay shows Ready, Playing or Stopped. After login it adds the sender's name ("Playing from <name>"), which shairport-sync keeps in AirPlay 2: the project's shairport-sync patch exports it to the play hooks next to `SPS_CLIENT_IP`, and the play-begins and play-ends hooks write a small state file. No device model: only a metadata build has it. |
| I-30 | Status badge | The badge answers "is audio leaving the gateway?", and the first match wins: Applying, Change failed, No status, Gateway stopped, Clock lost, Holdover, Sender off, Sending. Sender off is a normal state, because the NMOS controller turns the sender on and off. NMOS registration and the temperature have their own status lines with a warning mark. The badge always has text, never color alone. |
| I-31 | Version and model | The page reads `/proc/device-tree/model` and the release manifest once at start, so both show before setup and while the gateway is stopped. A local build shows `local-` and the first 12 hex digits of the commit; an unreadable manifest shows "version unknown". |
| I-32 | Page rules | No root, plain HTTP, the host and origin checks, the 16 KiB body limit and rule 11 all stay. Added: a Log out button; sessions end after 30 minutes idle or 12 hours in all, and when the page restarts; the headers `X-Content-Type-Options: nosniff` and `Referrer-Policy: same-origin` (not `no-referrer`, because the origin check falls back to the `Referer` header); `HEAD` answered like `GET` without a body. |
| I-33 | Themes | Light and dark themes. The default, Automatic, follows the device's setting. A selector (Automatic, Light, Dark) on every view overrides it for that browser: a small form, kept in a cookie, no login needed, no scripts. |
| I-34 | Back to an open network | The settings form has an "Open network" checkbox in the Wi-Fi group. Checked, it removes the saved Wi-Fi password, so the network is open again without a reset; internet through Ethernet turns off with it (I-21). |
| I-35 | Badge amendments | Two changes to I-30. A neutral "Starting" state follows "No status": the gateway is starting and hasn't reached a ready clock yet, which can take minutes after a boot or a save; "Gateway stopped" then means stopped or failed. "Clock lost" applies only when the sender isn't sending: sending while PTP is invalid (clock mode Fallback) reads "Sending on own clock", as a warning, above "Holdover". |
| I-36 | Login page | The status view before login keeps its 5-second refresh and has no password field, so a reload never empties one. A "Log in" button opens the login page (`GET /login`), which never reloads; after login the page returns to the view that was asked for. This settles a conflict between I-22 and I-23. |
| I-37 | Waiting for the clock | The status writer also reads ptp4l's port state. While the badge reads "Starting" and no grandmaster is followed, the Clock line reads "Waiting for the PTP clock" with the warning mark. After login, the diagnostics show the port state and the PTP domain, so a wrong domain is visible. The badge gains no state. |
| I-38 | Leaner page | After the code review of the plan: themes follow the device only, with no selector, route or cookie (changes I-33). The diagnostics park the receiver's slip, resync, late and ring-fill counters and the sender's overflow and send attempts; the rate corrections of I-29, the sender's name and the offset graph stay. The badge ladder of I-30 and I-35 stays. |
| I-39 | Not sending | A change to I-30 after the spec review. "Sender off" means only that the NMOS controller turned the sender off. A sender that is turned on but doesn't send reads "Not sending", as a warning, so a stopped sender process is never shown as a normal state. |

## Decision of 2026-12-28

The owner took this after the board tests of step 1 and the v2 mock. The
[wording plan](page-wording-plan.md) holds the rows, [`setup/DESIGN.md`](../../setup/DESIGN.md)
the design guidelines, and the [settings page spec](../settings-page.md) the exact texts.

| ID | Topic | Owner's decision, 2026-12-28 |
| --- | --- | --- |
| I-40 | Page wording and readiness | The owner accepts the wording plan's rows P-1 to P-20. Labels name what they show, in the terms of AES67, NMOS and PTP; sentences keep "the gateway". Status opens with a readiness sentence and five area lines (PTP clock, AirPlay, AES67 sender, NMOS, Network), each with a word, one of five mark shapes and an action for a problem. A Playback group with a routing diagram and two disclosures, open when they hold a problem, replace the flat list. The fixed-address fields hide under DHCP. A solid path in the diagram means the path is set, not that audio flows, and the page claims only what the status data proves. The analog output route `mixed` is a fault, "Route not applied": IS-08 switches the output between AirPlay, the network stream and nothing, one at a time, so `mixed` means a failed or partial switch. This amends the texts of earlier decisions, which keep their own words: I-22's "status badge" and plain lines become the readiness sentence and the PTP clock, AirPlay and AES67 sender lines, and the routing diagram, which shows the route and whether the receiver is on, without addresses; I-23's and I-36's 5-second refresh becomes opt-in, with Refresh, Live and Stop links; I-24's volume line shows the phone's setting, "60 % (−12 dB)", from a new status key, and the page still has no volume control; I-30's, I-35's and I-39's badge becomes the readiness ladder, whose first rows stay Applying, Change failed and No status, with one word for each state after them: "Ready", "Starting", "Check" (degraded) and "Not ready" (failed, a sender that is on but doesn't send included); a sender the controller turned off stays "Ready"; I-37's warning mark on "Waiting for the PTP clock" becomes the synchronising ring. I-25 doesn't change. |

## Fields on the page

| Required | Optional |
| --- | --- |
| Wi-Fi country, which the access point needs to be legal | Network name (default: the gateway's name) |
| Gateway address on Ethernet: DHCP, or static with the router | AirPlay name and NMOS label |
| Password for the settings page | NMOS registry URL, if DNS-SD finds none |
| | PTP domain, packet time (1 ms or 125 µs), clock mode |
| | Wi-Fi password (default: none, the network stays open; I-21) |
| | Internet through Ethernet (I-5; settings page only, and only with a saved Wi-Fi password), AirPlay on Ethernet (I-6) |
| | SSH public key for the maintenance user |

## How it works

- The page runs as its own user, `aes67-setup`. systemd passes it port 80 by socket activation.
- NetworkManager runs the access point. A polkit rule lets `aes67-setup` change only that connection. NetworkManager's `shared` mode adds NAT by itself, so isolation needs a firewall rule that drops forwarding, or a manual address with its own DHCP and DNS server.
- While the gateway isn't set up, DNS answers every name with the gateway's address and the page answers the phones' captive portal probes, so the page opens by itself.
- The page writes the settings to a file that only it may write. The gateway reads it at its next start, and the page says when a change needs one.
- nqptp runs on the Wi-Fi interface for AirPlay 2 timing. ptp4l stays in the gateway's own network namespace, so their ports don't meet.

## Changes to the appliance plan

The appliance plan in the lab archive came before these decisions. Where they differ, this page applies:

- **Setup.** The plan opened the page at `http://rpi-airplay.local` on the Ethernet network, claimed with the Imager password or a setup code on the boot partition. Setup now happens on the open access point.
- **AirPlay.** The plan offered AirPlay on the Ethernet network. Now the access point carries it, and Ethernet is the option of I-6.
- **Address (A2).** The plan used DHCP with no choice. Now the user picks DHCP or a static address in the form.

## Open points

The lead proposes these when the packages are designed:

1. **The page on later joins.** The lead leans to opening it by itself once for each phone, then only at a fixed address. A captive portal sheet may hold back other traffic, AirPlay included, until the phone continues.
2. **Setup reset.** No board has a button. The lead leans to a file deleted on the boot partition, plus a reset on the settings page.
3. **The claim.** On an open network, anyone in range can set up an unconfigured gateway first. The appliance plan limited its claim to 30 minutes after each boot; the lead proposes the same window here.
4. **The Wi-Fi country before the first setup.** Raspberry Pi OS keeps Wi-Fi off until a country is set. The access point has to start on settings that are legal everywhere (2.4 GHz, channels 1 to 11); to be checked on both boards.
5. **The Pi 4 band.** The Pi 3 has only 2.4 GHz. The Pi 4 could use 5 GHz channels 36 to 48.
6. **The page on the Ethernet network.** Not decided.
7. **Multi-room AirPlay.** A phone reaches only the gateway whose network it joined, unless I-6 is on. Several gateways still play together through AES67.

## Tests on the boards

For each board, from a freshly written card: boot, join, set up, play with AirPlay through the access point, and connect the stream in the NMOS controller. Then the S tests three times: with the access point idle, with a phone playing through it, and with routing on and traffic passing.
