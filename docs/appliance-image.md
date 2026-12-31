# Appliance image

[Settings page spec](settings-page.md) · [Analog output driver](analog-driver.md)

The appliance image is an SD card image for the Raspberry Pi 3 Model B and the Pi 4 Model B; other
models, such as the Pi 3 Model B+, aren't supported. You
write it with Raspberry Pi Imager or balenaEtcher, and you set the gateway up from a phone, with no
terminal and no login. This page describes what the image holds and how its parts work together.

## What you do

1. Write the image to an SD card with Raspberry Pi Imager or balenaEtcher. Answer "No" when Imager
   offers OS customization.
2. Connect Ethernet and the speakers, then power.
3. On a phone, join the Wi-Fi network `rpi3-airplay-<id>` or `rpi4-airplay-<id>`. The settings
   page opens by itself. If it doesn't, open `http://10.42.0.1/` or `http://rpi.internal/`.
4. Fill in the required fields and save: the Wi-Fi country, the Ethernet address (DHCP or a fixed
   address with its router) and a password for the page. The gateway accepts this first setup only
   in the 30 minutes after it starts. If you miss them, unplug it and plug it back in.

   If you set a Wi-Fi password, the network changes from open to protected, and your phone may not
   rejoin it by itself. In the phone's Wi-Fi settings, choose "Forget this network", then join the
   network again with the new password. Do the same after a reset, which makes the network open
   again.
5. While joined to that network, play to the gateway with AirPlay. Connect its AES67 sender in your
   NMOS controller.

The `<id>` is the last six hex digits of the Pi's CPU serial. You can't read it before the first
boot, so look in the phone's list of Wi-Fi networks for a name that starts with `rpi3-airplay-` or
`rpi4-airplay-`.

## The image

- **One image for both boards.** It is the pinned Raspberry Pi OS Lite arm64 image
  ([`image/base.txt`](../image/base.txt)), changed in place by
  [`ansible/appliance.yml`](../ansible/appliance.yml). Its name,
  `nmos-rpi-airplay-<version>-<commit>-arm64.img.xz`, doesn't call it Raspberry Pi OS.
- **Partitions.** Partition 1 is the boot partition (FAT, writable). Partition 2 is the system
  (ext4), which stays as built. Partition 3, `aes67-data` (ext4, 64 MiB), keeps the few files that
  must survive a reboot. [Storage](#storage) describes the layout.
- **The release inside.** The image has a gateway release installed, and takes `ansible/` and
  `setup/` from it, so one release manifest covers all the code that root runs.
- **AirPlay programs.** nqptp and shairport-sync come built in the release. The live
  `shairport-sync` unit is masked, so AirPlay plays only through the gateway.

## Storage

The root file system is read-only. overlayroot puts it under a RAM layer (`tmpfs`, capped at
64 MiB), so every write to the root is gone at the next boot. At each boot, `aes67-apply` renders
the access point, the host name, the gateway's settings and the SSH key again from the page's
settings.

Every card written from one image has the same disk ID, and the boot command line and `fstab` find
the root and the boot partition by it. With two such cards attached, for example one in a USB
reader, the gateway can't tell which one it runs from. So the initramfs first checks that no other
partition in the kernel's list has the root's disk ID. The apply checks again before it looks for a
`reset` file, because a USB card may appear late. Once a check finds two cards, the gateway
mounts no data partition, formats nothing and doesn't reset, and the settings page asks you to
remove one. A card that appears after the last check isn't seen until the next apply.

The initramfs then finds partition 3 on the disk that the root came from, and uses it only when
it holds one ext4 filesystem labelled `aes67-data`, or when `wipefs` and `blkid -p` agree that it
holds no filesystem signature at all, as a never-formatted partition. The partition table's own
tags, such as its PARTUUID, don't count. Two signatures, or a probe that fails, leave the
partition alone. The initramfs checks the partition with `e2fsck -p`. It then mounts it at
`/var/lib/aes67-data`, with `nodev,nosuid,noexec`. Last, it binds the partition's folders over
the paths that their services already use:

| Folder | Owner and mode | Holds | Reached through |
| --- | --- | --- | --- |
| `setup/` | `aes67-setup`, 0700 | The page's settings (with the Wi-Fi password and the SSH key) and the page password | A bind mount on `/var/lib/aes67-setup` |
| `gateway/` | `aes67-gateway`, 0755 | The NMOS node's saved state | A bind mount on `/var/lib/aes67-gateway` |
| `timesync/` | root, 0755 | The clock stamp, which sets the clock at boot before PTP locks | A bind mount on `/var/lib/systemd/timesync` |
| `ssh/` | root, 0700; key 0600 | The SSH host key, made once when the page first has an SSH key | The `HostKey` line of the SSH drop-in |
| `fallback-serial` | root, 0644 | Only on a board that can't read its CPU serial: a serial made once at random, for the names and the NMOS IDs | Read by the apply |

The initramfs makes each folder, and sets and checks its owner and mode at every boot, before
any bind. It refuses an entry that is a link or isn't a folder. systemd keeps those owners
through each unit's `StateDirectory=`, so no service runs as root to reach its folder.

Everything else lives in RAM and is gone at reboot: the journal (`Storage=volatile`, at most
16 MiB), the gateway's logs and the xrun storm snapshots (an xrun is an audio buffer that ran empty or full) in `/var/log/aes67-gateway`, and the
apply's stamp. The gateway keeps its newest five storm snapshots, and caps each log in them at
256 KiB. The base image's swap file is masked, so no swap lands in RAM, and its two units that
make SSH host keys are masked, because every boot would count as the first one.

The board boots with every folder in RAM, and writes the reason to `/run/aes67-data-failed`, when
partition 3 isn't on the root's disk, holds a filesystem with another label or more than one
signature, when `e2fsck -p` can't check or repair it, or when it doesn't mount. A step that fails after the
mount, such as a folder that is a link, first takes every bind and the mount away again. The
settings page then shows that storage failed. Setup still works, though the settings last only
until the next reboot.

The flag's first word says what failed. `unusable:` means that the check found errors it left
uncorrected, exit status 4 of `e2fsck`, or that partition 3 holds no filesystem. `unmountable:`
means that the filesystem passed its check but didn't mount. That counts as broken too, and a
`reset` file formats it: a reset already deletes the settings, the password and the NMOS saved
state, so the only extra loss is the SSH host key, and waiting for a boot that may never mount it
could leave a reflash as the only way out. Only for these two does a `reset` file on the boot partition
make the apply format partition 3 and reboot, and only then does the page tell the owner to reset.
`unchecked:` means that `e2fsck` itself failed or didn't run, with exit status 8 or more, or that
it still asked for a reboot after its second check: that says nothing about the filesystem, which
may be healthy. `unbound:` means that a step failed after a good mount, such as a folder or a
bind, `twins:` means that two cards have the root's disk ID, `unproven:` that none has it, and any other
flag comes from the search for the partition. Those partitions are never
formatted, so their files and the SSH host key stay, and the page says that a reset doesn't format
the storage. The apply formats only the partition that the initramfs found, named in
`/run/aes67-data-device`, and never while it is mounted. A format that fails may leave the
partition damaged, because `mkfs.ext4` can write some of its metadata before it stops. The flag and
the `reset` file stay, the rest of the apply still brings up the access point and the page, and the
next boot flags the partition again.

Formatting a broken partition gives the board a new SSH host key. The old key lies on the broken
filesystem, which the board doesn't read, so SSH clients see a new fingerprint once.

A `reset` file waits while the flag is set and no format runs. The services' folders are then in
RAM, so a reset would delete only those copies, and the old password and settings would come back
once the partition binds again. The apply keeps the file and deletes nothing, whatever the flag
says. For an `unbound:` or `unchecked:` flag, the page says that a reset is waiting; for any other
flag, it shows its usual note. The reset runs at the first boot without the flag. For the same reason, the
settings page refuses its own reset while the flag is set, and points the owner to the `reset` file.

## Accounts

- Root is locked, with no password and no `sudo`. The base image's `pi` user and its sudoers rule
  are removed.
- The project's services run as their own users, with only the capabilities they need.
- Three short root steps remain: `aes67-netns` (fixed `ip` commands that set up the gateway's
  network namespace), `aes67-firewall` (loads the access point's firewall at boot) and
  `aes67-apply` (applies the page's settings with the Ansible roles). Before systemd starts, the
  initramfs mounts the data partition as root, and the kernel runs the analog driver's modprobe
  hook as root when it loads the driver.
- The maintenance user `gateway` has no password. If you add an SSH public key on the page, it can
  log in with that key over Ethernet and read the journal. It can't restart services.

## Access point

- NetworkManager runs it on `wlan0`: 2.4 GHz channel 6 on both boards, at `10.42.0.1/24`. Its name
  is the gateway name, unless you set another one.
- It is always on, because it is how AirPlay senders reach the gateway.
- It is open by default, also after setup. With a Wi-Fi password, it uses WPA2. The "Open network"
  box on the settings page removes the password again.
- Until a country is set, the world regulatory domain applies.

## Routing and isolation

- By default, the access point has no route to Ethernet, so phones that join it get no internet.
- "Internet through Ethernet" on the settings page turns routing on. It needs a saved Wi-Fi
  password: an open network never routes, whatever the settings file says. Even with routing on,
  Wi-Fi clients can't reach private and multicast addresses, PTP, the AES67 port or IPv6.
- Phones can't reach the gateway's SSH port over Wi-Fi, or the gateway itself over IPv6.
- "AirPlay on Ethernet" is off by default. While it is off, the firewall drops AirPlay and PTP
  ports on `eth0` in the host namespace. ptp4l runs in the gateway's own namespace and isn't
  affected.

[`firewall.nft.j2`](../ansible/roles/access-point/templates/firewall.nft.j2) holds the rules.

## Settings page

The page is plain HTTP on port 80 of the access point only. It runs as its own user,
`aes67-setup`, started by `aes67-setup.socket`. It isn't served on Ethernet.

- It answers at `http://10.42.0.1/`, `http://rpi.internal/` and `http://<gateway name>.local/`.
  `.internal` is reserved for private networks, so the name never reaches a public site. Phones
  whose own DNS setting skips the gateway, such as Private DNS, use the `.local` name. Every phone
  reaches the address.
- Before setup, DNS answers every name with the gateway's address, and the page answers the
  phones' captive portal checks, so it opens by itself. After setup it doesn't.
- Setup is accepted only in the first 30 minutes after each boot. On an open network, anyone in
  range could otherwise set up an unconfigured gateway first.
- After setup, the page shows a short status to anyone, and the details and every setting after
  login with the page password.
- The page has no volume control. The AirPlay sender's slider is the only one.

The [settings page spec](settings-page.md) sets out every view, field, status line and server
rule.

## How settings reach the gateway

1. The page writes `/var/lib/aes67-setup/settings.json` (mode 0600) and a password file, and starts
   `aes67-apply.service`. A polkit rule lets `aes67-setup` start that unit
   and `aes67-reboot.service`, which reboots the board, and nothing else.
2. `aes67-apply` runs [`ansible/apply.yml`](../ansible/apply.yml) locally, as root. It reads the
   page's file only as data, checks it with `setup/forms.py check`, and passes values to commands
   as arguments, never through a shell. It skips the run when nothing changed since the last
   successful one.
3. It applies the host name and the access point first, then the gateway parts. A failed
   gateway part still leaves the network and the page. `aes67-netns`, and with it PTP and the
   gateway, requires a successful apply, so the gateway never starts on a run that failed halfway.
4. It never reboots, except to format a broken data partition (see [Storage](#storage)).

The same apply runs at every boot, so a card moved to another board gets that board's name.

## Analog driver

The analog driver follows the board's model each time the kernel loads it, with no copy and no
reboot. The image's `/etc/modprobe.d/aes67-sink.conf` runs `scripts/aes67-sink-driver.sh` of the
release in place of `snd_bcm2835`. The script reads `/proc/device-tree/model` and the table
`/etc/aes67-gateway/sink-driver`, which the image build writes from the device role's model data:
the Pi 3 gets the stock driver, and the Pi 4 the release's patched build for the running kernel.
A model that isn't patched, a release without that build, or a build that fails to load gets the
stock driver. The script writes the driver that loaded to `/run/aes67-sink-driver`, and the
gateway takes the sink settings tested with that driver, from
`/etc/aes67-gateway/sink-defaults-<driver>.json`. The `aes67_sink_driver` setting chooses the
driver only for the [Ansible install](../README.md#install-with-ansible).

| Key | Values | Used by |
| --- | --- | --- |
| `country` | ISO 3166 alpha-2 code | Access point (regulatory domain) |
| `ap_password` | Absent or empty for an open network, or 8 to 63 printable ASCII characters | Access point (WPA2) |
| `address` | `"dhcp"`, or `{"ip": …, "router": …}` in one /24 | Identity |
| `ssid` | Optional; the default is the gateway name | Access point |
| `airplay_name`, `nmos_label` | Optional | Identity, gateway settings |
| `registry_url` | Optional; becomes nmos-cpp's `registry_address` and `registry_port` | Gateway settings |
| `ptp_domain`, `ptime_us`, `clock_mode` | 0 to 127; `1000` or `125`; `strict` or `fallback` | Gateway settings |
| `internet`, `airplay_on_ethernet` | `true` or `false` (default `false`) | Firewall, gateway settings |
| `ssh_key` | One OpenSSH public key line, with no options | Maintenance user |

## Gateway identity

- The gateway's MAC is `02:aa:67:` plus the last three bytes of the CPU serial, in both address
  modes, because DHCP needs a fixed MAC.
- In DHCP mode, `aes67-dhcp.service` runs `udhcpc` in the gateway's namespace. A lease with another
  address stops the gateway, which then starts again with the new one.
- The multicast group follows the address: `239.{third}.{fourth}.1` for a gateway at
  `a.b.{third}.{fourth}`.
- The NMOS IDs follow the CPU serial too: the node derives its seed from the whole serial, so the
  IDs stay the same across reboots and on a new card, and two boards whose serials end alike
  still differ. An explicit `seed_id` in `settings.json` comes first. A board that can't read its
  serial logs an error in the apply and uses `fallback-serial` on the data partition, made once.
  Without any serial, the node falls back to `/etc/machine-id` and logs
  `event=seed source=machine-id`.

## Reset

To reset the gateway, create a file named `reset` on the boot partition (the `bootfs` volume) from a
computer, then start the gateway. The name has no ending: Windows may hide the `.txt` of a new text
file, and the gateway ignores `reset.txt`. The apply removes the page's settings and password, stops the gateway, removes the
NMOS saved state, and only then deletes the file, so a reset that stops halfway runs again at the
next boot. The gateway starts again as unset: an open network and the setup form, with its
30-minute window. The SSH host key stays, so clients still know the board. The settings page has a
reset behind its password with the same effect.

## Build the image

On a computer with Docker, build a release tarball first (see the
[README](../README.md#build-a-release)), then run:

```
sh image/build.sh "$(ls -t tests/.build/release/*-arm64.tar.gz | head -n 1)"
```

The `ls -t` picks the newest tarball, because `image/build.sh` takes exactly one.

The containers are arm64, so on an x86 computer Docker emulates them, which is slower. Without a
second argument, the image goes to `tests/.build/image`.

The build works in a privileged container and a Docker volume, and needs about 7 GB free on the
Docker machine. It writes the `.img.xz` and a `SHA256SUMS` file. The `image` suite in
[`tests/README.md`](../tests/README.md) tests the disk steps on a small fake image.

## Security notes

- **Passwords on an open network.** The setup form, and every later login on an open network,
  travel in plain HTTP. Anyone in range can read them, and anyone in range can play audio through
  the gateway. The page says so next to the fields. The isolation still keeps them off the LAN and
  the media network. A Wi-Fi password encrypts the link with WPA2.
- **The claim window.** In the first 30 minutes after a boot, anyone in range can set up an
  unconfigured gateway first. The reset undoes that.
- **One login lock.** Anyone in range can hold the page's single login lock with wrong passwords,
  so your own login fails while they keep at it. A Wi-Fi password limits that to people who know
  it.
- **Root reads values from the page.** The data-only read, the argument-only commands and the
  `forms.py check` step are the defence.

## Limits

- Multi-room AirPlay works only through AES67: a phone reaches only the gateway whose network it
  joined, unless "AirPlay on Ethernet" is on.
- The band and channel are fixed: 2.4 GHz channel 6, also on the Pi 4.
- The page has no HTTPS.
- See the [README's Limits](../README.md#limits) for the board tests that are still open.
