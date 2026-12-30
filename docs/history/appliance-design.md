# WP-I design: the appliance image

[Work order](work-order.md) · [WP-I page](appliance-decisions.md) · [Parked items](parked.md)

Status: design accepted by the owner on 2026-12-20; packages I1 to I6 build it. The settings page packages I9 to I14 build the [settings page spec](../settings-page.md), from decisions I-22 to I-39. I1 to I5 are built; I6 to I14 and the board tests remain. The [WP-I page](appliance-decisions.md) holds the owner's decisions I-1 to I-19 and the fields on the page. This note says how the code and the tests deliver them. Builders and the owner read it as the reference.

## The design in brief

- **Build route.** Change the pinned Raspberry Pi OS Lite arm64 image in place, in a privileged arm64 container. No pi-gen. The chroot runs the image's own arm64 programs natively. The build keeps its work folder in a named Docker volume, so a free-space check measures the VM and loop devices don't sit on a shared Mac folder.
- **One installer.** `image/build.sh` prepares the disk and runs `ansible/appliance.yml` in the chroot. Every setup step lives in a role.
- **Device-time setup.** The root oneshot `aes67-apply.service` runs `ansible/apply.yml` locally at boot and after each save on the page. The page never writes system configuration. Two short root steps exist: `aes67-netns` (ten fixed `ip` commands) and `aes67-apply` (an interpreter over input that came from the network). They differ in risk, and the apply therefore reads page values under the rules below.
- **Layout.** Partition 1 is the boot partition (FAT, writable). Partition 2 is the system (ext4), grown by a fixed headroom. Partition 3, `aes67-data` (ext4), grows to fill the card. overlayroot's device mode makes partition 3 the upper layer of the root, so first-boot steps, the driver in `/lib/modules` and the clock stamp work unchanged.
- **Access point.** NetworkManager runs it from a keyfile: `shared` mode, 10.42.0.1/24, 2.4 GHz channel 6, on both boards. The name is the gateway name (`rpi3-airplay-<id>` or `rpi4-airplay-<id>`). It is open until setup. After setup it stays open by default, or uses WPA2 when the page has a Wi-Fi password (I-21).
- **Page.** Python standard library only, run as `aes67-setup` from `aes67-setup.socket` (port 80, `BindToDevice=wlan0`). It is not served on Ethernet. It writes `/var/lib/aes67-setup/settings.json` and a password file, then starts `aes67-apply.service`. Polkit lets `aes67-setup` do that and nothing else.
- **Gateway changes.** DHCP for the macvlan through `udhcpc` in the namespace. The MAC is `02:aa:67:` plus the last three serial bytes, in both address modes (I-8). The PTP domain, the AirPlay interface and a free AirPlay name become settings.
- **AirPlay programs.** nqptp and shairport-sync are built into the release (I-18). The board never builds them. The live `shairport-sync` unit is masked, so AirPlay plays only through the gateway.
- **Release contents.** The release ships `ansible/` and `setup/`. The image copies both from the release, so one manifest covers all code that root runs. The image has no manifest of its own: `SHA256SUMS` covers the board tests, and WP-R2 adds a manifest and signed provenance.
- **Accounts.** No root login, no `sudo`. The maintenance user `gateway` has no password, an SSH key only, and may read the journal. It has no restart rights, so S1 stays "not proven" on the image. The base image's `pi` user and its sudoers file are removed.

### Rules that apply to every package

**Reading page values.** The apply reads the page's file only with `slurp | b64decode | from_json`. Ansible templates strings that come from vars files, so `include_vars` or `-e @file` would run an AirPlay name such as `{{ lookup('pipe', …) }}` as root. Commands take values through `argv`, never `shell`. `forms.py` refuses control characters and `" \ { } $` and the backtick in every free-text field, and `ssh_key` must be `type base64 [comment]` with no options. The apply runs `python3 -I forms.py check FILE` as root before any value is used.

**Apply speed and failure.**
- An `ExecCondition=` script compares a hash of the page's file, the serial, the `reset` file and the release link with a stamp. The unit writes the stamp after `sync` when a run succeeds. No change means no Ansible. A power cut during a run leaves no stamp, so the next boot applies again.
- `apply.yml` runs the reset, the host name and the access point first, then flushes handlers, then the gateway parts. A failed gateway part still leaves a network and a page. The page shows the last result (`systemctl is-failed aes67-apply`).
- The apply reboots only when the driver for the model changes. Before it reboots, it writes a "rebooted for this hash" stamp, and it fails instead of rebooting when that stamp exists. An assert checks that `/` is an overlay with its upper layer on `aes67-data`, so a root that didn't persist can't reboot in a loop.
- The restart role uses `systemctl --no-block restart`. A blocking restart inside a unit ordered `Before=aes67-netns.service` would wait on itself for ever.
- The playbook uses `gather_subset: min`. The run time on the Pi 3 is measured in board step 1.

**overlayroot.** Set `mkfs=0` (the build makes the filesystem, and a boot never wipes the settings), `recurse=0` (so `/boot/firmware` stays a plain FAT mount and the `reset` file reaches it), and the device `/dev/mmcblk0p3`. The role runs `update-initramfs -u -k all` in the chroot with the boot partition at `/boot/firmware`, and checks `MODULES=` in `initramfs.conf`. The base image's first-boot root resize is turned off in `cmdline.txt` (spike B confirms how). The 64 MB filesystem is made with `mke2fs -T default`, or it keeps a 1 KiB block profile after growing.

**Data partition growth.** `aes67-grow-data.service` has no `ConditionFirstBoot`, so a growth that a power cut stopped finishes at the next boot. It runs at every boot: `growpart` exits 1 on "no change", and `resize2fs` does nothing on a full filesystem. The appliance role installs `cloud-guest-utils`.

**Imager.** Don't mask `systemd-run-generator`: Imager's `systemd.run=` line needs the target it creates, and a masked generator drops the board into rescue mode. Keep `user-data` and `network-config` on the boot partition, so Imager writes cloud-init files that the disabled cloud-init ignores. The user answers "No" to OS customisation anyway.

**Firewall.** `table inet aes67`, loaded by `aes67-firewall.service` before `NetworkManager.service`. A reload runs `delete table inet aes67` and then the table in one file, so it is atomic and never flushes NetworkManager's table.
- Isolated (I-5 off): forwarding from and to `wlan0` is dropped.
- I-5 needs a Wi-Fi password (I-21). The template builds the isolated form when the network is open, whatever `internet` says, so a settings file that the page didn't write can't route an open network.
- With I-5 on: forwarding drops 224/4, 10/8, 172.16/12, 192.168/16, 169.254/16 and 100.64/10 from `wlan0`, UDP 319, 320 and 5004 from `wlan0` (the QoS script would put them in the stream's top class), and all IPv6.
- With I-6 off (default): input drops TCP 7000 and UDP 319 and 320 arriving on `eth0` in the host namespace. The macvlan's ptp4l is in its own namespace and isn't affected. `interface = "wlan0";` in `shairport.conf` limits only the advertisement.
- Input drops TCP 22 on `wlan0`. NetworkManager's dnsmasq still resolves names through Ethernet when isolated. That is no route, and the docs say so.

**Access point details.**
- The regulatory domain comes from `/etc/modprobe.d/aes67-regdom.conf` (`options cfg80211 ieee80211_regdom=XX`) and `iw reg set XX` in the handler. No `raspi-config`: it rewrites `cmdline.txt`, which the boot depends on.
- Until a country is set, the world domain applies on channel 6.
- WPA2 keyfile: `proto=rsn`, `pairwise=ccmp`, `group=ccmp`, PMF off, `autoconnect-retries=0`. Values are escaped for GKeyFile. The keyfile has mode 0600.
- The role clears the shipped rfkill state, and installs `dnsmasq-base` (shared mode fails without it).
- The name file `aes67-name.conf` in `dnsmasq-shared.d` (`address=/rpi.internal/10.42.0.1`) exists before and after setup (I-20). It answers only on the access point, because NetworkManager's dnsmasq serves only `wlan0`.
- For phones with Private DNS, the page's second name is the gateway's mDNS name `<gateway name>.local` (I-20), the network's name plus `.local`. Avahi, enabled in the base image, announces it with each interface's own address, so on `wlan0` it is `10.42.0.1`. The page's socket listens on `wlan0` for IPv4 and IPv6, and the firewall lets mDNS in from `wlan0`. The apply sets the host name while the system runs; if Avahi still announces the base name afterwards, the host name task notifies a restart of `avahi-daemon` (I7, after board step 1).
- The captive DNS file (`address=/#/10.42.0.1`) exists only before setup. After setup the page doesn't open by itself (I-14): the probe URLs get 404, phones keep their mobile data, and the page stays at `http://10.42.0.1/`.

**Page server.** The [settings page spec](../settings-page.md#server-and-security) holds the server's rules: hosts, origin checks, body limit, sessions, claim window, headers and the unit's sandbox.

**Reset (I-13).** The user creates a file named `reset` on the boot partition and starts the gateway. The first task of `apply.yml` deletes the file, removes the page's settings and password, and goes on as an unset gateway (open network, setup form). The settings page has a reset behind its password with the same effect.

**Units without root.** `aes67-irq-cpus` and `aes67-vchiq-prio` use `DynamicUser=yes` and `CAP_SYS_NICE`, as `aes67-kworker-prio` does. The gateway's two fixed `+` lines stay (I-9); the `shairport-sync` restore line is dropped on the appliance, where that unit is masked. `aes67-netns` has `ConditionPathExists=/etc/aes67-gateway/identity.env`, so the gateway stays off until setup. `aes67-airplay` has `BindsTo=aes67-nqptp.service`, because a stopped nqptp under `DynamicUser=yes` loses its shared memory.

**DHCP start order.** `identity` never needs the lease (it returns the mode and the MAC). Only `gateway` does, and in DHCP mode `verify` skips that check. `aes67-dhcp.service` has `PartOf=` and `After=aes67-netns.service`, and `aes67-netns.service` has `Wants=aes67-dhcp.service`, because the script deletes and recreates the namespace at each start. The unit applies the lease's own mask, and the /24 rule then refuses other LANs clearly.

## Settings file contract

`/var/lib/aes67-setup/settings.json`, written only by the page (mode 0600). The password hash is in a separate file, `/var/lib/aes67-setup/password` (0600).

| Key | Values | Used by |
| --- | --- | --- |
| `country` | ISO 3166 alpha-2 code | access point (regulatory domain) |
| `ap_password` | empty (open network, the default; I-21), or 8 to 63 printable ASCII characters | access point (WPA2) |
| `address` | `"dhcp"`, or `{"ip": …, "router": …}` in one /24 | identity |
| `ssid` | optional; default is the gateway name | access point |
| `airplay_name`, `nmos_label` | optional; the checks above | identity, `settings.json` |
| `registry_url` | optional; becomes nmos-cpp's `registry_address` and `registry_port` | `settings.json` |
| `ptp_domain`, `ptime_us`, `clock_mode` | 0 to 127; `1000` or `125`; `strict` or `fallback` | `settings.json` |
| `internet`, `airplay_on_ethernet` | true or false (default false) | firewall, `settings.json` |
| `ssh_key` | one OpenSSH public key line | maintenance user |

## Packages in build order

Waves keep at most three builders running. Tests use documentation values only: 192.0.2.x addresses, the serial `10000000a1b2c3d4` and `02:aa:67:…` MACs.

### L0 and the spikes (lead, before wave A)

- Pin the base image: the Raspberry Pi OS Lite arm64 image of 2026-12-18, with its published sha256. Its kernel is the one the release driver build targets.
- Each package adds to `tests/Dockerfile` the packages its own tests need. I2 adds `sudo`, so the "sudo is gone" test of I5a can fail before.
- **Spike A** (spare card, each board, owner's go): a NetworkManager access point with no country, on channel 6. Join a phone to the open form and to the WPA2 form with the keyfile details above. Confirm `iw reg set` after boot. Settles I5b.
- **Spike B** (spare card, Pi 3): boot with overlayroot's device mode on partition 3. Read the installed `overlayroot.conf`, confirm the four settings, and find how the base image's root resize is turned off. Settles I5a.

### Wave A

**I1. AirPlay programs in the release.** Script builder (Sonnet 5.5, High), about 200 lines.
- New: `scripts/build-airplay.sh` (builds the two programs; `build-airplay2.sh` (kept in the lab archive) and the release build both source it) and `scripts/aes67-nqptp.service` (release binary, `DynamicUser=yes`, `CAP_NET_BIND_SERVICE`).
- Changed: `release/build.sh` (builds both into `bin/`, writes the runtime package list from `ldd` and `dpkg -S`), `nmos/build/Dockerfile`, `release/manifest.py` and its schema (both commits), `scripts/aes67-airplay.service`, `scripts/aes67-airplay-run.sh`, `ansible/roles/airplay/tasks/main.yml` (installs the listed packages, enables nqptp), `ansible/roles/gateway/vars/main.yml`.
- `tests/build/test_airplay_build.py`: with fake build tools and local repositories, the release holds `bin/nqptp` and `bin/shairport-sync` and the manifest names both commits. A volume patch that doesn't apply stops the build. Fails before: the release builds neither.
- `tests/ansible/test_playbook.py`: the fake board has no `/usr/local/bin/shairport-sync` or `nqptp`, and the playbook still passes and enables `aes67-nqptp`. Fails before: the airplay role stops on the missing programs.
- `tests/units/test_units.py`: starting `aes67-airplay` starts `aes67-nqptp`, stopping nqptp stops it, and nqptp isn't root. Fails before: no unit.

**I2. Image build.** Script builder, about 350 lines. Needs the base pin.
- New: `image/Dockerfile` (debian:13 by digest), `image/base.txt` (one `SHA256 URL` line), `image/build.sh` (stops under 7 GB free in the volume), `image/layout.sh`, `image/disk.sh` (mounts by offset, creates a missing loop node with `mknod`, a `trap` undoes everything), `image/chroot.sh` (writes `/usr/sbin/policy-rc.d` with exit 101 for the run, installs `ansible-core`, runs `ansible/appliance.yml`, clears apt lists), `image/check-rootfs.py`, `ansible/appliance.yml`, `ansible/inventory.local.yml` (local, no become; the only inventory).
- Output: `nmos-rpi-airplay-<version>-<commit>-arm64.img.xz` and `SHA256SUMS`. The name doesn't say Raspberry Pi OS (I-1).
- Changed: `tests/run-all.sh` (an `image` suite, privileged), `tests/Dockerfile`, `tests/build/test_downloads.py` (checks `image/base.txt`).
- `tests/image/test_layout.py`: on a 64 MB fake base, partition 1 is unchanged byte for byte and the disk identifier is unchanged (`cmdline.txt` and `fstab` use `PARTUUID`). Partition 2 grows and keeps its marker file. Partition 3 is ext4, labelled `aes67-data`, right after it. Fails before: no script.
- `tests/image/test_disk.py`: a failing step inside the mounted image leaves no mount, and `losetup -j` shows no loop device. Fails before: no script.
- `tests/image/test_check_rootfs.py`: a clean tree passes. Each planted fault is refused with a message naming the file: machine-id, SSH host key, password hash in `shadow`, `authorized_keys`, Wi-Fi client profile. Fails before: no checker.
- `tests/ansible/test_appliance.py`, first version: `appliance.yml` runs against the test container and a second run changes nothing. Fails before: no playbook.

**I4. Setup page.** Real-time builder (Opus 5.5, High): the one network-facing service with passwords. About 600 lines. Needs the contract.
- New: `setup/server.py`, `setup/forms.py` (fields, checks, `check FILE`), `setup/store.py` (atomic writes, modes, `O_EXCL`), `setup/auth.py` (scrypt, session token, delay, claim window), `setup/views.py` (`html.escape`), `scripts/aes67-setup.socket`, `scripts/aes67-setup.service`, `scripts/aes67-setup.rules`.
- Changed: `tests/run-all.sh` (a `setup` suite), `tests/Dockerfile` (`polkitd`, `dbus`). Tests run the server on loopback with a fake `systemctl` and a fake uptime file. All fail before: no modules.
- `test_setup_form.py`: before setup, `/` lists the required fields. A post that misses one gets 400 naming it and writes nothing. A valid post writes the settings (0600) and a password file with no plain text, then starts the apply once. A name of `{{ 1 + 1 }}`, one with `\`, and an `ssh_key` with options are refused.
- `test_host.py`: before setup, a request with a foreign `Host` gets 302 to the gateway. After setup it gets 404.
- `test_login.py`: after setup the settings need the password. A wrong one gets 403 after the delay. A post without a same-origin `Origin` is refused. The view never contains the stored password. The cookie has `HttpOnly; SameSite=Strict`. Reset removes both files and starts the apply.
- `test_claim.py`: with uptime over 30 minutes and no setup, a setup post is refused with the "unplug and replug" text. With a password file present, a setup post is refused at any uptime.
- `test_server_limits.py`: a stalled connection doesn't block a second request, a body over 16 KiB gets 413, and a save while the apply is active is refused.
- `tests/units/test_setup_units.py`: with a dummy link named `wlan0` (deleted and added again), the real socket starts and restarts the page as `aes67-setup`. Through polkit, `aes67-setup` may start `aes67-apply.service` but not stop or restart it, not start `aes67-gateway.service`, and not run a `systemd-run` transient unit.

### Wave B

**I3. Gateway settings that the page sets.** Script builder, about 250 lines. A second reader reviews the DHCP path.
- New: `scripts/aes67-dhcp.service` (`udhcpc -f -i ptpmv0`, `NetworkNamespacePath=`, `DynamicUser=yes`, `CAP_NET_ADMIN CAP_NET_RAW CAP_NET_BIND_SERVICE`, `RuntimeDirectory=aes67-dhcp`, DHCP mode only), `scripts/aes67-dhcp-event.sh` (applies address, mask and route; writes `lease.env` atomically), `scripts/aes67-ptp-start.sh`.
- Changed: `ansible/roles/device/templates/identity.env.j2` (MAC from the serial; `GATEWAY_LAN_IP=dhcp`), `scripts/aes67-settings.py` (mode and MAC without a lease; `gateway` reads `lease.env`; the AirPlay name refuses `"` and control characters; keys `aes67_ptp_domain` 0 to 127 default 127 and `aes67_airplay_interface`), `scripts/aes67-ptp-run.sh`, `scripts/aes67-ptp.service`, `scripts/aes67-clock-stamp.sh` and `scripts/aes67-run-clock.sh` (the `pmc -d` domain), `scripts/aes67-run-parts.sh` (adapter `--domain`), `scripts/aes67-run-airplay-files.sh` (the `interface` line), `scripts/aes67-run-folder.sh` (waits up to 60 s for a lease), `scripts/aes67-run-watch.sh` (a lease with another address stops the gateway with status 3), `ansible/roles/restart/tasks/main.yml` (`--no-block`; restart on a changed `settings.json`; `verify` skips `gateway` in DHCP mode), `ansible/roles/base/tasks/main.yml`, `ansible/roles/gateway/vars/main.yml`.
- `tests/runner/test_settings.py`: `identity` in DHCP mode works with no lease file. `gateway` with a lease gives `LANIP` and `GW` from it, and without one it fails clearly. A name without the ID passes, and one with `"` or `\` fails. Fails before: the old code refuses or ignores `dhcp`.
- `tests/runner/test_runner.py`: with domain 0 set and a fake `pmc` that answers only on that domain, the runner reaches "clock ready". A lease with a new address stops the gateway with status 3. Fails before: the domain is fixed at 127.
- `tests/runner/test_netns.py`: `up` in DHCP mode with no lease file adds no address and no route.
- `tests/units/test_dhcp.py`: privileged, `aes67-dhcp` gets a lease from `busybox udhcpd` over a veth pair and writes `lease.env`. After `systemctl restart aes67-netns`, `udhcpc` runs in the new namespace.
- `tests/ansible/test_playbook.py`: the MAC follows the serial. A changed `settings.json` restarts the gateway.

**I5a. Appliance system role.** Script builder, about 300 lines. A second reader reviews accounts, polkit and the root apply. Needs spike B.
- New: `ansible/roles/appliance/tasks/main.yml` (image time: purge `sudo` and `userconf-pi`, remove `pi`, disable cloud-init, mask the live `shairport-sync`, add `gateway` with password `*` and group `systemd-journal`, sshd drop-in `PasswordAuthentication no` and `AllowUsers gateway`, overlayroot, `cloud-guest-utils`, the units and the polkit rule, `ansible/` from the release), `ansible/roles/appliance/tasks/apply.yml` (device time: reset first, the checker, identity facts, `settings.json` keys, root-owned `authorized_keys`, ssh only with a key), `ansible/apply.yml`, the files `aes67-apply.service` (root oneshot, `Before=aes67-netns.service`, `AllowedCPUs=0-1`, `ExecCondition=` stamp check, reboot rules above), `aes67-grow-data.service` and `50-aes67.rules`.
- Changed: `release/build.sh` (ships `ansible/` and `setup/`), `image/check-rootfs.py`, `image/build.sh` (runs the boot test after each build), `ansible/appliance.yml`, `ansible/roles/device/tasks/main.yml` (identity only when an address is known), `ansible/roles/device/tasks/driver.yml` (the reboot flag), `scripts/aes67-netns.service`, `scripts/aes67-irq-cpus.service`, `scripts/aes67-vchiq-prio.service`.
- `tests/ansible/test_appliance.py`: after `appliance.yml`, `sudo` and `pi` are gone, cloud-init is disabled, the generator is not masked, `user-data` exists, and a fake boot folder's `cmdline.txt` and `overlayroot.conf` hold the settings above. `apply.yml` with no page file writes the host name but no identity. With a file it writes a static or DHCP identity, the `settings.json` keys and a root-owned `authorized_keys`. A name with a newline stops the apply, and one with `{{ 1 + 1 }}` comes out literally. A `reset` file resets and is deleted. A second run with the same stamp skips. A second reboot for one hash fails. Fails before: no role.
- `tests/image/test_check_rootfs.py`: one planted fault each for `sudo`, a uid 1000 other than `gateway`, active cloud-init, a missing overlayroot setting, an `initramfs*` older than the base or without the overlayroot script, no `/lib/modules/<kernel>` for a kernel in the release's `modules/`, and a missing `user-data`. Fails before: the checker doesn't know them.
- `tests/image/test_rootfs_boots.py`: the built image's root boots under systemd in a privileged container and no project unit fails. It also boots with Imager's `systemd.run=` and `systemd.unit=kernel-command-line.target` arguments and reaches the target. Fails before: the appliance role is missing.
- `tests/units/test_units.py`: the irq and VCHIQ units run as dynamic users. The gateway's two `+` lines remain. A unit ordered before `aes67-netns` that runs the restart command ends within 10 s. Without an identity, `aes67-ptp` and `aes67-gateway` don't start and no unit is failed. Fails before: root units, and a blocking restart.

**I5b. Access point role.** Script builder, about 200 lines. Needs spike A.
- New: `ansible/roles/access-point/tasks/main.yml` (image time: nftables, `dnsmasq-base`, `aes67-firewall.service`, rfkill cleared, the page's user, socket and rule), `tasks/apply.yml` (the keyfile, the regdom file and handler, the captive file before setup only, the firewall, `nmcli connection reload` and `up` as a handler), `templates/aes67-ap.nmconnection.j2`, `templates/firewall.nft.j2`, `files/aes67-firewall.service`. The lead adds the role to `apply.yml` at merge.
- `tests/ansible/test_access_point.py`: before setup, the keyfile is open, its SSID is the gateway name, and the captive file exists. After setup, it is WPA2 with a password holding `\`, `;` and a leading space, and GLib's `KeyFile` (`python3-gi`, NetworkManager's parser) reads back the same value, also for an SSID with `;`. The country is applied through the modprobe file and `iw`, and the captive file is gone. Fails before: no role.
- `tests/units/test_firewall.py`: privileged. `nft -c` accepts all three forms. With veths named `wlan0` and `eth0` in two namespaces, isolated forwarding fails. With I-5, 192.0.2.1 is reached, while 10.0.0.1, 239.1.2.3, UDP 319 and IPv6 aren't. With I-6 off, TCP 7000 on `eth0` is dropped. A rule in another table survives a reload. Fails before: no rules.

### Wave C

**I7. Page name (I-20).** Script builder, about 20 lines with tests. Before the board tests, so steps 1 and 2 check the name.
- Changed: `ansible/roles/access-point/tasks/main.yml` (image time: installs `aes67-name.conf`, root 0644; the captive file stays separate), `setup/server.py` (`rpi.internal` in `own_hosts`; the redirect before setup keeps `10.42.0.1`, which works on every phone), `setup/changes.py` (the messages after setup are T-19 and T-20 of the spec, which name the three addresses). If board step 1 shows Avahi announcing the base name after the first apply: `ansible/roles/appliance/tasks/apply.yml` notifies a restart of `avahi-daemon` when the host name changes, with a test in `tests/ansible/test_appliance.py` that fails first.
- `tests/ansible/test_access_point.py`: the name file exists after the image play, and after an apply both before and after setup. Fails before: no file.
- `tests/setup/test_host.py`: a request with `Host: rpi.internal` gets the page, not the redirect before setup or the 404 after. A post with `Origin: http://rpi.internal` is accepted, and one from another origin is refused. Fails before: the name isn't an own host. `Host: <host name>.local` is already accepted but no test covers it; I7 adds one (it guards existing code, so it can't fail first).

**I8. Open network (I-21).** Script builder, about 40 lines with tests, after I7 and before the board tests.
- Changed: `setup/forms.py` (`ap_password` leaves `REQUIRED`; empty is valid, otherwise 8 to 63 characters as now; `internet` without `ap_password` is refused, for a post that skips the page), the setup and settings views (the field starts empty; the warning next to it; the page-password note; the setup form has no internet option; the settings page shows it disabled, with the explanation, while no Wi-Fi password is saved, because the page has no scripts and follows the saved state), `ansible/roles/access-point/templates/aes67-ap.nmconnection.j2` (no security section when `ap_password` is empty after setup), `ansible/roles/access-point/templates/firewall.nft.j2` (routing only when `internet` and `ap_password` are both set).
- `tests/setup/test_setup_form.py`: setup with an empty Wi-Fi password is accepted; the setup form has no internet option; the settings page shows it disabled with its explanation while no Wi-Fi password is saved, and enabled once one is; a post with `internet` and an empty password is refused, and with a password accepted. Fails before: the field is required.
- `tests/ansible/test_access_point.py`: after setup with an empty password, the keyfile is open and the captive file is gone; a settings file with `internet` true and no password gives the isolated firewall. Fails before: the keyfile is WPA2-only after setup, and the firewall follows `internet` alone.

- **Board tests**, by the lead with the owner's go for each step (next section).
- **I6. Docs.** Writer (Sonnet 5.5, Medium), after the board tests. Changes `README.md` (an "Appliance image" section), `tests/README.md` (the `image` and `setup` suites), `parked.md` (close P-40, P-41, P-51, P-54, P-60; add band and channel, S1 on the image, a Wi-Fi client mode), the WP-I page status and the work order's status line.
- **WP-R2.** Script builder, after the board tests and before the first tag. Adds an image job to `.github/workflows/release.yml` (arm64 runner, the image manifest, attestation of the `.img.xz`) and updates `tests/build/test_workflows.py`. It waits for the owner's push decision.

## Settings page packages (I9 to I14)

The [settings page spec](../settings-page.md) sets out what these packages build; each package
names the spec IDs it delivers and the tests that fail first. They run after wave C and before
the board tests, at most three builders at a time. Each package keeps today's views working and
every suite green, and adds a route only with the view it delivers. The settings file contract
above doesn't change: "Open network" (F-20, I-34) removes `ap_password` and stores `internet` as
`false`.

Before I9 starts, the lead adds the W-7 fields to [adapter-contract.md](../adapter-contract.md).
Before I12 and I13a start, the lead adds the example of D-2 as `tests/fixtures/status.json`, which
the writer's and the page's tests both use.

Budgets are limits, not estimates. A file nearing 200 lines splits by job. Texts live beside the
view that shows them. Each new or changed file's header names its one job. Tests change with the
behaviour they check, through the real server, with no new test framework.

### Relation to I7 and I8

- Both stay as designed and merge before I11a.
- I11a keeps I7's `rpi.internal` host (H-3) and its test. I7 and I8 use the spec's final texts:
  T-19 and T-20 after setup, and the hints of F-9 and F-21. Later packages keep them.
- I8 also keeps an absent Wi-Fi password in `changes.save`, which today reads
  `settings["ap_password"]` and fails with `KeyError` once the key is optional, and tests that save
  through `POST /save`.

### Files

| File | Job | Package |
| --- | --- | --- |
| `setup/server.py` | Guards the HTTP boundary. | I11a |
| `setup/routes.py` | Sends each request to its view or post handler. | I11a; each later page package adds its routes |
| `setup/sessions.py` | Keeps login sessions within their time limits. | I11b |
| `setup/auth.py` | Decides who may change the gateway. | I11b |
| `setup/store.py` | Keeps the page's files on disk. | I11c |
| `setup/apply_state.py` | Tracks the apply unit for the page. | I11c |
| `setup/changes.py` | Carries out the posts that change the gateway. | I11c, I14a |
| `setup/page.py` | Draws the page frame around each view. | I11d |
| `setup/style.py` | Holds the style sheet. | I11d |
| `setup/status_views.py` | Builds the status view from the status file. | I13a |
| `setup/diagnostics_views.py` | Builds the diagnostics view. | I13b |
| `setup/graph.py` | Draws the offset history as SVG. | I13b |
| `setup/forms.py` | Checks settings values. | I14a |
| `setup/form_input.py` | Turns posted fields into settings. | I14a |
| `setup/fields.py` | Draws form fields with their labels, hints and errors. | I14b |
| `setup/form_views.py` | Builds the views that hold a form. | I14b |
| `status/writer.py` | Runs the writer's cycle. | I12 |
| `status/gateway_sources.py` | Reads the gateway's sources. | I12 |
| `status/board_sources.py` | Reads the board's sources. | I12 |

`setup/views.py` keeps today's views until I14b moves the last of them into `form_views.py` and
removes it.

### Order

| Step | Packages | Needs |
| --- | --- | --- |
| 1 | I9, I10, I11a | Wave C, the contract text |
| 2 | I11b, I12 | I11a; I9 and the fixture |
| 3 | I11c | I11b |
| 4 | I11d | I11c |
| 5 | I13a, I14a | I11d and the fixture; I11d |
| 6 | I13b, I14b | I13a; I14a |

In steps 5 and 6 the two packages share no file but `routes.py`: I13a and I13b don't touch
`views.py`, and I14a and I14b add their routes only in I14b. I13b and I14b each add one route;
the lead merges the two.

### Packages

Real-time builder: Opus 5.5, High. Script builder: Sonnet 5.5, High. The challenger reviews
I9's diff.

**I9. Status from the adapter and the node.** Real-time builder, at most about 60 lines.
- New: `nmos/src/registration_file.cpp` and `.h`; a fake registry on loopback in `tests/node`.
- Changed: `nmos/adapter.py`, `nmos/mock_adapter.py`, `nmos/src/node_implementation.cpp`, the
  node's settings defaults, `nmos/CMakeLists.txt`.
- Delivers W-7, W-8. Tests: X-17, and X-18 where `NMOS_INSTALL` is set.

**I10. The AirPlay sender's name and state.** Script builder, at most about 35 lines.
- New: `scripts/patches/shairport-sync-5.6.3-client-name.patch`, `scripts/aes67-airplay-state.sh`.
- Changed: `scripts/build-airplay.sh`, `scripts/phase6-session-hook.sh` (kept in the lab archive),
  `scripts/aes67-run-airplay-files.sh`, `scripts/aes67-airplay-run.sh`.
- Delivers W-9, W-10. Tests: X-19, X-20.

**I11a. HTTP boundaries.** Real-time builder, at most about 120 lines.
- New: `routes.py`, which takes today's dispatch out of `server.py`. Changed: `server.py`.
- Delivers H-1 to H-7, H-17, R-6, R-12, T-15, T-16. Tests: X-3, X-14.

**I11b. Authentication.** Real-time builder, at most about 150 lines.
- New: `sessions.py`. Changed: `auth.py`, `routes.py` (`/login`, `/logout`, and `/settings` with
  today's settings view), `views.py` (the login view takes `next`), `changes.py` (login moves to
  the routes), `tests/setup/conftest.py` (a replaceable clock).
- Delivers H-8 to H-12, R-3, R-5, R-8, R-9, R-13, the logged-out cells of R-10 and R-11, V-5,
  F-23, F-24, T-6, T-7. Tests: X-1, X-2.

**I11c. Apply coordination.** Real-time builder, at most about 100 lines.
- New: `apply_state.py`. Changed: `changes.py`, `store.py`, `views.py` (T-10 and T-11 in today's
  settings view), `tests/setup/conftest.py` (the fake `systemctl` answers `show`).
- Today's reset form on the settings view stays the way to post R-11 until I14b adds V-8.
- Delivers H-13, H-15, H-16, the logged-in cell of R-11, T-10 to T-12, T-17, T-26 to T-28. Tests:
  X-5, X-21.

**I11d. Page frame and style.** Script builder, at most about 200 lines.
- New: `page.py` (with the model and version, and V-2 and V-9), `style.py`. Changed: `views.py`
  (its views move into the frame).
- Delivers U-1 to U-11, U-20, T-1 to T-3, T-5, V-2, V-9. Tests: X-6, X-22.

**I12. Status writer.** Real-time builder, for the privileged unit test X-16, at most about 300
lines; a second reader reviews the unit's sandbox.
- New: `status/writer.py`, `status/gateway_sources.py`, `status/board_sources.py`,
  `scripts/aes67-status.service`.
- Changed: `scripts/aes67-netns.service`, `ansible/roles/gateway/vars/main.yml`
  (`gateway_units`), `release/build.sh` (ships `status/`), `tests/run-all.sh` (a `status` suite),
  `tests/Dockerfile` (`linuxptp`).
- Delivers D-1, D-2, W-1 to W-6. Tests: X-15, X-16.

**I13a. Status view.** Script builder, at most about 250 lines.
- New: `status_views.py`. Changed: `routes.py` (`/`), `tests/setup/test_login.py` (its form
  checks move from `/` to `/settings`).
- Delivers R-1, V-3, V-4, D-3 to D-20, B-1 to B-12, U-12, U-13, U-23, T-8, T-9, T-14. Tests: X-7,
  X-8.

**I13b. Diagnostics view.** Script builder, at most about 150 lines.
- New: `diagnostics_views.py`, `graph.py`. Changed: `routes.py` (`/diagnostics`).
- Delivers R-2, V-6, D-21 to D-38, U-19. Tests: X-9.

**I14a. Checks and post behaviour.** Real-time builder, at most about 200 lines.
- New: `form_input.py` (`from_form` moves here). Changed: `forms.py` (one error per field; the
  `check FILE` command and its messages stay), `changes.py` (H-14 and the messages),
  `views.py` (today's views list the field errors).
- Delivers F-1, the checks, errors and stored forms of F-4 to F-22, H-14, R-7, the logged-in cell
  of R-10, T-18 to T-25. Tests: X-4, X-10, X-11, X-13. `tests/setup/test_forms_cli.py` passes
  unchanged.

**I14b. Forms.** Script builder, at most about 250 lines.
- New: `fields.py`, `form_views.py`. Changed: `routes.py` (`/reset`). Removed: `views.py`.
- Delivers R-4, V-1, V-7, V-8, F-2, F-3, the labels, attributes and hints of F-4 to F-22,
  U-14 to U-18, U-21, U-22, T-4, T-13. Tests: X-12.

### Board test additions

The lead adds these to the board steps above, within the run budget:

- **Step 2:** on an iPhone and an Android phone at their own width, and at 320 px in a desktop
  browser: no horizontal scroll, light and dark following the device's setting, and the setup
  form's errors at their fields. The lead records which accessibility checks ran and which
  remain open.
- **Steps 3, 4 and 6:** the checks of W-11, the writer's CPU cost on the Pi 3 among them.

### Docs and parked items

I6 adds the page's views to the README's "Appliance image" section. `parked.md` gains: CPU use on
the page (not in I-28); the under-voltage flag and the other throttle flags (not in I-28; the
throttle flags need the `video` group and `/dev/vchiq`); the sender's device model (it needs a
metadata build); the receiver's slip, resync, late and ring-fill counters and the sender's
overflow and send attempts (I-38).

## Board tests

Each step needs the owner's go, runs on spare cards at 1 ms or 125 µs, and lasts 5 minutes or less. Streams and routes go through Crosspoint only. Steps 1 to 9 run on the Pi 3, then the Pi 4, then step 10. The budget is about 12 runs per board (I-19).

1. **Write and boot.** Write the image with Imager and no customisation. Pass: the network `<gateway name>` appears within 4 minutes with at most one automatic reboot, an open phone join works, and the page opens from `http://10.42.0.1/`, `http://rpi.internal/` and `http://<gateway name>.local/` (and by itself on an iPhone). With Private DNS on (an Android phone, or an iPhone with a DNS-over-HTTPS profile), `rpi.internal` fails as expected and the `.local` name works.
2. **Set up.** Fill the required fields with DHCP and an SSH key, then save, first with no Wi-Fi password, then with one. Pass: with no password, the network stays open, the captive answer is gone, and the settings page shows the internet option disabled with its explanation. With a password, the network returns with WPA2 within 3 minutes and the phone rejoins with the new password. The page asks for its password, at `http://rpi.internal/` too. SSH as `gateway` with the key works over Ethernet, and a password login is refused. `sudo` doesn't exist.
3. **No root.** Read-only, over SSH. Pass: no project process runs as root apart from the finished `aes67-netns` and the apply run. `systemctl show -p User,AmbientCapabilities` matches this note.
4. **AirPlay and the stream.** Play from the phone through the access point. In Crosspoint, connect the gateway's sender to the other board's receiver at 1 ms, then 125 µs. Pass: sound at the other board and at the gateway's own output after routing. This also proves the release's AirPlay libraries on the board.
5. **Isolation.** A computer joins the access point. Pass: with I-5 off, no answer from the LAN address, the NMOS ports, the registry or any LAN host, and no AES67 or PTP multicast arrives. With I-5 on, a public site loads and the LAN checks still fail. With I-6 off, the gateway is not in a LAN device's AirPlay list.
6. **S tests three times.** S0, S2 and S5 or S6, each with the access point idle, with a phone playing through it, and with I-5 on and a download running. Pass: the gate rules on loss, xruns, restarts and throttling; small drops pass (2026-12-19). S1 is "not proven": the maintenance user can't restart services.
7. **Persistence.** Reboot. Pass: the settings, the page password, the name and the NMOS device (same IDs) persist, and the system partition's last write time doesn't change. Then S0 and S2 again.
8. **Reset and claim.** Create `reset` on the boot partition (from a computer), then boot. Pass: an open network and the setup form, and the file is gone. The page's reset does the same. Left unset for 30 minutes, the page refuses setup.
9. **Country.** Pass: before setup, `iw reg get` shows the world domain and the access point is on channel 6. After setup, the country applies and the channel stays 6.
10. **Moved card.** Move the Pi 3 card into the Pi 4 and back. Pass: the name follows each board's serial and the right driver loads after one reboot each time.

## Risks that remain

- **Passwords on the open network.** Anyone in range at setup can read the posted passwords; the page says so (I-17). With the open default (I-21), that holds for every page login, and anyone in range can play audio through the gateway. The isolation still keeps them off the LAN and the media network.
- **The claim race.** In the first 30 minutes, anyone in range can set up the gateway first; the window and the reset limit it.
- **The Pi 3 radio.** The access point may add to the Ethernet stalls of issue 30; board step 6 measures it and fixes follow.
- **Library mismatch.** shairport-sync is built on Debian 13 libraries and runs on Raspberry Pi OS's; board step 4 proves it.
- **Base image behavior.** The first-boot resize, rfkill state and `userconf-pi` vary by release; the checker and spike B pin what the chosen image does.
- **Shared build VM.** The build peaks near 5 GB; the 7 GB guard, the trap and `test_disk.py` limit it, and a leaked loop device is detached by hand, never with a blanket command.
- **Apply time on the Pi 3.** The first boot is slower; step 1 measures it, and the skip stamp covers later boots.
- **DHCP in the namespace.** It is new code on the gateway's network path; a lost lease is logged and left alone.
- **Root reads values from the page.** The slurp-only, argv-only and `forms.py check` rules are the defence; the reader of I5a checks them.
- **S1 on the image.** The restart test is "not proven" without a maintenance restart right.
- **Page name.** A phone with Private DNS or a DNS-over-HTTPS profile doesn't ask the gateway, so `rpi.internal` fails there and `<gateway name>.local` takes its place. Older Android phones can't resolve `.local`; `http://10.42.0.1/` works on every phone.
- **Multi-room AirPlay.** A phone reaches only the gateway whose network it joined unless I-6 is on; AES67 still plays rooms together.
- **One login lock.** Anyone in range can hold the page's one login lock with wrong passwords, so the operator's login fails with T-6 for as long as they keep at it. The code does this today; the open network (I-21) makes it cheap. A Wi-Fi password limits it to those who know that password.
