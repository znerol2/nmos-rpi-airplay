# Analog output driver

The gateway plays the network stream, or AirPlay, on the Pi's 3.5 mm output. That output uses
`snd-bcm2835`, the Raspberry Pi's VCHIQ audio driver, which hands the audio to the firmware. This
page explains why the Pi 4 needs a patched build of that driver, and how the release ships it.

## Buffer size

The analog output's buffer sets the gateway's receive latency, and it must be the same on every
board model. PipeWire's ALSA sink, `alsa-hw0`, drives the gateway's audio graph. The tested setting
is 2 periods of 480 frames with no headroom: 20 ms at 48 kHz.

| Board | Driver | Periods × frames + headroom | Timer scheduling |
| --- | --- | --- | --- |
| Raspberry Pi 3 Model B | Stock | 2 × 480 + 0 | Off |
| Raspberry Pi 4 Model B | Patched | 2 × 480 + 0 | On |
| Raspberry Pi 4 Model B, stock driver | Stock | 3 × 480 + 480 (40 ms) | Off |

The model data in [`ansible/roles/device/vars/main.yml`](../ansible/roles/device/vars/main.yml)
holds these values. The settings keys `aes67_sink_driver`, `aes67_sink_periods`,
`aes67_sink_period_size`, `aes67_sink_headroom` and `aes67_sink_tsched` override them.

## Why the Pi 4 needs a patch

The firmware reports the bytes it played about every 10 ms, from its own timer. The counts vary
around a period, and they average a little below the nominal rate. The stock driver rounds the
total to whole periods, so the difference grows until one report closes no period and the next
closes two. ALSA takes that as an underrun. With 2 periods of 480 frames on a Pi 4, it happened
about every 41 minutes. The stock driver works with the Pi 4 only at 40 ms.

## What the patch does

[`scripts/patches/snd-bcm2835-follow-played-total.patch`](../scripts/patches/snd-bcm2835-follow-played-total.patch)
changes the driver to:

- Report the played total itself, and move the position between reports by the time passed: at
  most 31/16 of a period, and never past the data sent. A report the firmware drops and adds to
  the next one then doesn't stall the position.
- Drop the `BATCH` flag, so that PipeWire's timer scheduling can time its writes by the position
  and follow the real playback rate.
- Signal a period only once the position that ALSA reads has crossed a period boundary.
- Move the position from the start trigger on, ignore reports while stopped, and never count more
  than was sent since `prepare`.
- Count a merged report that covers a whole buffer like any other, and keep the byte count of a
  completion that has bit 30 set.
- Send the firmware at most a frame less than the buffer past the position that ALSA last read.
- Log late, clipped and stray reports, failed writes and flagged completions, rate-limited.

The patch header has the full reasoning. It was tested on a Raspberry Pi 4 Model B with kernel
`6.18.65+rpt-rpi-v8`, PipeWire 1.4.2, timer scheduling and 2 periods of 480 frames, in a series of
60-minute runs without a sink underrun.

## How the release ships it

- `release/build.sh` builds the module with
  [`scripts/build-snd-bcm2835.sh`](../scripts/build-snd-bcm2835.sh) for the pinned kernel,
  `6.18.65+rpt-rpi-v8`. The driver sources must match
  [`release/snd-bcm2835-sources.sha256`](../release/snd-bcm2835-sources.sha256).
- With the Ansible install, the `device` role installs the module under `updates/` for the
  running kernel, where `depmod` puts it before the stock module. The board loads it at its next
  boot. The role chooses the driver when it runs, so a card moved to another board model keeps the
  first board's driver until the role runs again.
- On the appliance image, a modprobe hook loads the module from the release each time the kernel
  loads the driver, by the board's model, with no copy. A card moved to another model gets that
  model's driver at its next boot. [Appliance image](appliance-image.md#analog-driver) describes
  the hook.

## Limits

- The patch is experimental and out of tree.
- A kernel update leaves the patched module behind. The playbook then stops with a message until
  a release has a build for the new kernel.
- The Pi 3 runs the stock driver. Its analog output is also noisy, as on every Pi.
