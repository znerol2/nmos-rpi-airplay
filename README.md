# nmos-rpi-airplay

![A Raspberry Pi in a case labelled NMOS RPi AirPlay, with power, audio and Ethernet cables](docs/gateway.png)

An AirPlay to AES67 gateway for the Raspberry Pi 3 and Pi 4. Play audio from an iPhone, iPad or
Mac, and the gateway sends it into your media network as an AES67 stream, which an NMOS controller
can route. AES67 is the standard for audio over IP networks. NMOS is the family of open
specifications for finding and connecting media devices. The gateway is for media engineers and
integrators who run AES67 and NMOS and want a plain AirPlay input, and for developers who want to
study the code of a small, tested IP media device.

To try it, download the SD card image, `nmos-rpi-airplay-<version>-<commit>-arm64.img.xz`, from
the [latest release](https://github.com/znerol2/nmos-rpi-airplay/releases/latest), write it to a
card, and set the gateway up from a phone, as [Appliance image](docs/appliance-image.md#what-you-do)
describes.

The repository is also a demo of clean code written with AI assistance. [CONTRIBUTING.md](CONTRIBUTING.md)
sets out the rules it follows.

Names: `aes67-gateway` is the prefix of the install and the services, such as `/opt/aes67-gateway`
and `aes67-gateway.service`. `aes67-nmos` is the build of the NMOS node, its folders and build image.
The repository is `nmos-rpi-airplay`, and the release files carry that name. The other `aes67-*`
service and script names, such as `aes67-airplay`, belong to the gateway.

## How it works

![The audio path: AirPlay from an iPhone, iPad or Mac reaches shairport-sync, then the PipeWire graph, which feeds the analog output and the AES67 sender; the AES67 receiver feeds the graph from the media network. ptp4l clocks the sender and the receiver, and the NMOS node sends changes over HTTP to the adapter](docs/how-it-works.png)

- **AirPlay in.** shairport-sync, an open-source AirPlay receiver, and nqptp, a helper that reads
  the network clock (PTP) that AirPlay 2 uses, receive AirPlay 2. The gateway appears in the AirPlay picker as
  `rpi3-airplay-<id>` or `rpi4-airplay-<id>`, for example `rpi4-airplay-1a2b3c`, where `<id>` is the
  last six hex digits of the Pi's CPU serial. The AirPlay volume slider is the only volume control.
- **AES67 out.** A C sender takes the AirPlay audio from PipeWire, the Linux audio server, and sends
  it as an AES67 multicast stream: stereo L24 at 48 kHz, with a packet time of 1 ms (the default) or
  125 µs.
- **AES67 in.** A C receiver, `rtp_rx`, plays one AES67 stream into the audio graph.
- **Analog output.** The Pi's 3.5 mm output plays the AirPlay input, the network input or nothing.
  The Pi 4 uses a patched analog driver; see [Analog output driver](docs/analog-driver.md).
- **PTP.** PTP (IEEE 1588) is the network clock protocol. `ptp4l`, the Linux PTP daemon, follows the
  PTP grandmaster (the network's master clock) in the gateway's own network namespace, and steers
  the system clock. If PTP is lost, the sender keeps its clock for 30 s of holdover. After that, it stops, or in
  fallback mode keeps sending on its own clock; see [Clock modes](docs/clock-modes.md).
- **NMOS.** A node built on nmos-cpp registers with your NMOS registry, if you run one (IS-04, the
  discovery API). A controller connects the sender and the receiver (IS-05, the connection API) and
  switches the analog output with IS-08, the NMOS API for audio channel mapping. The node never
  touches audio: it sends every change to a Python adapter on localhost, which runs the sender, the
  receiver and the route. See the [adapter contract](docs/adapter-contract.md).
- **Settings page.** On the appliance image, the gateway runs a Wi-Fi access point with a settings
  page for setup and status from a phone.

| Folder | What it holds |
| --- | --- |
| `nmos/` | The NMOS node (`nmos/src`, C++), the adapter and its clock rules (Python) and the build scripts of the node |
| `sender/` | The AES67 sender (C) |
| `receiver/` | The AES67 receiver, `rtp_rx` (C) |
| `setup/` | The settings page (Python standard library, no scripts in the browser) |
| `status/` | The status writer that the settings page reads |
| `scripts/` | The run-time scripts and systemd units of the board, named `aes67-*`, and the build scripts and patches |
| `config/` | The shairport-sync configuration |
| `ansible/` | The playbooks that install a release on a board, and the roles of the appliance image |
| `image/` | The build of the appliance image |
| `release/` | The release build, its manifest, SBOM and verification |
| `tools/` | The acceptance tools for board tests, in `tools/acceptance/` |
| `tests/` | The offline test suites, which run in Docker |
| `docs/` | The specs and design notes; see [docs/README.md](docs/README.md) |

## What you need

- A Raspberry Pi 3 Model B or a Pi 4 Model B, with a wired network connection, and speakers or
  headphones on the 3.5 mm output if you want the analog output. Other models, including the
  Pi 3 Model B+, aren't supported. On the appliance image, the setup stops at every boot on them,
  and the gateway doesn't start.
- A network with multicast and an NMOS controller to connect the streams. The network needs a PTP
  grandmaster, on domain 127 by default: the sender starts only after its clock locks to one.
  After that, in the default `strict` clock mode it stops 30 s after losing the clock, and in
  `fallback` mode it keeps sending on its own clock; see [Clock modes](docs/clock-modes.md). An
  NMOS registry is optional: without one, the node works peer to peer.
- To build a release or the image: a clone of this repository and Docker. The scripts run every
  step in arm64 containers, so on an x86 computer Docker emulates them, which is slower.
- To check a release from GitHub: the GitHub command-line tool, `gh`, because `release/verify.py`
  calls `gh attestation verify`.
- To install with Ansible instead of the image: Raspberry Pi OS Lite 64-bit (Debian 13), with
  kernel `6.18.65+rpt-rpi-v8` (check it with `uname -r` on the Pi), and a computer with Ansible
  and SSH access to the Pi. The tests run `ansible-core` 2.19, the version Debian 13 ships.

## Build a release

A release is one tarball with everything the board runs. Run the build in a clone of this
repository, not a copy of its files, because the build uses only committed files. Commit your
changes first. Then build the build image, which holds the compilers and libraries, and run the
release build in it. `release/build.sh` builds nmos-cpp, the NMOS node and the rest of the
release. From the repository root:

```
docker build --platform linux/arm64 -t aes67-nmos-build nmos/build
mkdir -p tests/.build/release
docker run --rm --platform linux/arm64 -v "$PWD":/repo:ro \
  -v "$PWD/tests/.build/release":/out aes67-nmos-build sh /repo/release/build.sh /out
```

The build needs the network for its pinned downloads and takes about 8 minutes. It writes
`nmos-rpi-airplay-gateway-<version>-<commit>-arm64.tar.gz` to `tests/.build/release`. The
container runs as root, so on Linux the files it writes belong to root. The version comes from the
commit's `v*` tag, and is `local` when the commit has none.

The tagged release workflow in `.github/workflows/` builds in the image that `release/build-image`
names by its digest. The build-image workflow publishes that image; after a change to
`nmos/build/Dockerfile`, commit the new digest before you tag.

To check a release from GitHub instead, download its files to a folder and run:

```
python3 -I release/verify.py <folder> <tag> <commit>
```

The command prints nothing and exits with 0 when the files are valid. A local build has no
attestation, so `release/verify.py` doesn't accept it.

## Install the appliance image

To use the image from a release, skip step 1: download it from the
[latest release](https://github.com/znerol2/nmos-rpi-airplay/releases/latest) and start at step 2.

1. Build the image from the release tarball of the section above:

   ```
   sh image/build.sh "$(ls -t tests/.build/release/*-arm64.tar.gz | head -n 1)"
   ```

   The `ls -t` picks the newest tarball, because `image/build.sh` takes exactly one.

   A second argument names another output folder; without it, the build writes to
   `tests/.build/image`. As with the release, the files may belong to root. The build needs about
   7 GB free on the Docker machine, and it installs packages from the live Raspberry Pi OS archive,
   so two builds of one tag can differ. It writes `nmos-rpi-airplay-<version>-<commit>-arm64.img.xz`
   and a `SHA256SUMS` file.

2. Write the image to an SD card with Raspberry Pi Imager or balenaEtcher. Answer "No" when Imager
   offers OS customization.
3. Connect Ethernet and the speakers, then power.
4. On a phone, join the Wi-Fi network named after the gateway, such as `rpi4-airplay-1a2b3c`. The
   name ends in the last six hex digits of the Pi's CPU serial, which you can't read before the
   first boot, so look in the phone's list of Wi-Fi networks for a name that starts with
   `rpi3-airplay-` or `rpi4-airplay-`. Before setup, the settings page opens by itself, or at
   `http://10.42.0.1/` or `http://rpi.internal/`. Later, it also answers at `http://<gateway name>.local/`.
5. Fill in the Wi-Fi country, the Ethernet address (DHCP or fixed) and a page password, and save.
   The page password protects the settings page. The optional Wi-Fi password is a different
   secret: it protects the network. Leave it empty and the network stays open.

   If you set a Wi-Fi password, the network changes from open to protected, and your phone may
   not rejoin it by itself. In the phone's Wi-Fi settings, choose "Forget this network", then join
   the network again with the new password. Do the same after a reset, which makes the network
   open again.

   Setup is open for the first 30 minutes after each boot. If that time passes, power the gateway
   off and on to open it again.
6. Play to the gateway with AirPlay from a device on that Wi-Fi network, and connect its sender in
   your NMOS controller, such as [NMOS Crosspoint](https://github.com/3dmedium/nmos_crosspoint),
   which needs an NMOS registry.
   The phone stays on the gateway's Wi-Fi network. The gateway sends the audio out of its Ethernet
   port as AES67, so the phone needs no route to your LAN.
7. Check that it works. The AirPlay picker lists the gateway by its name, such as
   `rpi4-airplay-1a2b3c`. The settings page shows "Ready", with a green dot for the PTP clock and
   for AirPlay, and for the AES67 sender once you connect it. The sender appears in your NMOS
   controller.

   ![The settings page on a phone, showing Ready with a green dot for the PTP clock, AirPlay and the AES67 sender, and the playback routes](docs/settings-page-ready.png)

The Wi-Fi network stays open unless you set a Wi-Fi password, and it has no route to your LAN unless
you turn one on. The system stays read-only: every change to it is gone at the next boot, and a
small data partition keeps only the settings, the page password, the NMOS saved state, the SSH host
key and the clock stamp.

Attach one card from the image at a time. Two of them have the same ID, so with a second one in a USB
reader, the gateway doesn't reset, may not load its settings, and asks you to remove one.

To start setup over, use the reset on the settings page, behind its password. Or create an empty
file named `reset`, not `reset.txt`, on the `bootfs` volume, which appears on your computer when you
insert the SD card, and start the gateway. [Appliance image](docs/appliance-image.md) explains the
storage, the access point, the accounts, the firewall and the reset, including what to do when
the data partition is broken.

## Install with Ansible

1. Copy `ansible/inventory.example.yml` and fill in your copy:

   - `ansible_host` and `ansible_user`: the Pi's SSH address and a user with `sudo`. Don't use the
     appliance image's `gateway` account, which has no `sudo` and can't run the playbooks.
   - `gateway_release`: the path of the release tarball on your computer.
   - `gateway_lan_ip`: an unused address in the Pi's network, or `dhcp` to take one from your DHCP
     server.
   - `gateway_router`: the router's address, in the same /24 network. With `dhcp`, the lease
     gives it.

2. Run both playbooks. After the first install, reboot the Pi so it loads the analog driver and
   the CPU governor, then run `device.yml` again. Its output lists each tuning as `active` or
   `not needed on this board`:

   ```
   ansible-playbook -i <inventory> ansible/image.yml
   ansible-playbook -i <inventory> ansible/device.yml
   ```

   `ansible/inventory.local.yml` is not for this step. The image build uses it to run the roles
   inside the image.

3. On the Pi, check the services:

   ```
   systemctl is-active aes67-ptp aes67-gateway aes67-airplay
   ```

   The gateway reports ready after the clock locks, which can take up to 120 seconds. Then the
   node appears in your NMOS registry, and the Pi appears in the AirPlay picker.

To update, run both playbooks again with the new tarball. To switch the gateway off, remove
`/opt/aes67-gateway/enabled`.

## Settings

The gateway reads its settings from `/etc/aes67-gateway/settings.json`. Which file you change
depends on how you installed it:

- **Appliance image:** change the settings on the settings page. The page writes
  `/var/lib/aes67-setup/settings.json`, and `aes67-apply` renders `/etc/aes67-gateway/settings.json`
  from it at each boot, so an edit to the file in `/etc` is gone at the next boot.
- **Ansible install:** edit `/etc/aes67-gateway/settings.json`. The playbook writes it once, and
  after that it is yours. Restart the gateway with `sudo systemctl restart aes67-gateway` after you
  change it.

A wrong value stops the gateway with exit status 2 and names the key.

| Key | Default | Meaning |
| --- | --- | --- |
| `aes67_sender_ptime_us` | `1000` | Packet time of the sender: `1000` or `125` µs. `250` is accepted but not yet tested on a board. |
| `aes67_receiver_latency_ms` | `12` | Receive buffer. At 11 ms, the tested boards slipped under load: the receiver dropped or repeated audio to stay in time. |
| `aes67_clock_mode` | `strict` | `strict` sends only on a valid PTP clock. `fallback` keeps sending on its own clock after 30 seconds without PTP. |
| `aes67_ptp_domain` | `127` | PTP domain, 0 to 127. |
| `aes67_airplay_interface` | empty | Advertise AirPlay on this interface only. Empty means every interface. |

After you change `aes67_clock_mode` or the packet time, switch the sender off and on in your NMOS
controller, so that it stores the new stream description.

`/etc/aes67-gateway/identity.env` holds the gateway's address, MAC and names. The `device` role
writes it from the Pi's CPU serial and your inventory. The serial gives each gateway its own name,
MAC and IS-08 IDs, and the LAN address gives it a multicast group. The gateway's *macvlan* is a
virtual network interface with its own MAC address on top of the Pi's `eth0`. An example:

```
GATEWAY_LAN_IP=192.0.2.21
GATEWAY_GW=192.0.2.254
GATEWAY_MAC=02:aa:67:1a:2b:3c
GATEWAY_ID=1a2b3c
GATEWAY_NAME=rpi4-airplay-1a2b3c
GATEWAY_AIRPLAY_NAME="rpi4-airplay-1a2b3c"
```

## Run the offline tests

The tests run on a computer with Docker and need no Raspberry Pi. On an x86 computer, Docker runs
the arm64 containers by emulation, which is slower. The `units` and `image` suites start a
privileged container with systemd as its first process, so Docker must allow privileged
containers. From the repository root, run one suite at a time:

```
tests/run-all.sh format
tests/run-all.sh setup
```

The `node` suite needs a build of nmos-cpp, which takes about 8 minutes once. From the repository
root, build it into `tests/.build/nmos`, and then run the suite with `NMOS_INSTALL` set to its
install folder:

```
docker build --platform linux/arm64 -t aes67-nmos-build nmos/build
mkdir -p tests/.build/nmos
docker run --rm --platform linux/arm64 -v "$PWD/tests/.build/nmos":/work -v "$PWD":/repo:ro \
  -e WORK=/work aes67-nmos-build sh /repo/nmos/build/build-nmoscpp-container.sh
NMOS_INSTALL="$PWD/tests/.build/nmos/aes67-nmos/install" tests/run-all.sh node
```

[nmos/build/README.md](nmos/build/README.md) explains these steps.
[tests/README.md](tests/README.md) lists every suite and how to add a test.

## Limits

These are the known gaps of `v0.1.0`:

- **Board tests still open on the appliance image:** the access point's isolation from the LAN;
  repeated stress runs while the access point is busy; the reset by file with the 30-minute setup
  window; and the read-only root with its data partition, on both boards.
- **The stress tests aren't rerun on this release.** Two limits of the acceptance tools in
  `tools/acceptance/` aren't settled: the Pi 3's clock offset after a PTP restart, and the
  underruns allowed while connections change under load.
- **The firewall unit runs as root**, as a one-shot at boot that loads the access point's rules,
  and so does `aes67-apply`, which runs the playbook at each boot.
- **Internet sharing blocks only private ranges.** With "Internet through Ethernet" on, the access
  point blocks Wi-Fi clients from private address ranges only, so a media network that uses public
  IPv4 addresses is reachable from the Wi-Fi.
- **No HTTPS.** The settings page is plain HTTP. On an open Wi-Fi network, anyone in range can read
  what you type, the page password included. Set a Wi-Fi password to encrypt the link.
- **A tested profile, not a conformance claim.** The tests cover stereo L24 at 48 kHz on one Pi 3
  and one Pi 4, with the [NMOS Crosspoint](https://github.com/3dmedium/nmos_crosspoint)
  controller, an open-source NMOS controller with a web interface. [Standards](docs/standards.md)
  says what the gateway implements and what it doesn't claim.
- **The analog output** is noisy, and its driver sets the receive latency. The Pi 4's patched
  driver is experimental and built for kernel `6.18.65+rpt-rpi-v8` only.
- **One PTP program per host.** `nqptp` needs UDP ports 319 and 320 on all interfaces, so another
  PTP program on the same host needs its own network namespace, as `ptp4l` has.

## Documentation and contributing

- [docs/README.md](docs/README.md) lists the specs and design notes, and
  [docs/roadmap.md](docs/roadmap.md) the gaps left open on purpose, with the reason for each.
- [CONTRIBUTING.md](CONTRIBUTING.md) has the rules for code, tests, documents and commits.
- To report a bug, open an issue in this repository with your Pi model, the release, and the
  output of `journalctl -u aes67-gateway`.
- To send a change, open a pull request against `main`; [CONTRIBUTING.md](CONTRIBUTING.md) says
  what to run first.

## License

Apache License 2.0 for this repository's own code. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
Third-party components keep their own licenses.
