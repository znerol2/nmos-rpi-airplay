# Standards

[Clock modes](clock-modes.md) · [Packet times](packet-times.md) · [Adapter contract](adapter-contract.md)

This page lists the standards and specifications that the gateway follows, what it implements of
each, and what it doesn't claim. It is a summary for integrators, not a conformance statement. The
offline tests check the behaviour that this page describes; [`tests/README.md`](../tests/README.md)
lists them. The board tests covered one Pi 3 and one Pi 4 with one PTP grandmaster and one NMOS
controller.

## Media

| Standard | What the gateway does | Not claimed |
| --- | --- | --- |
| AES67, ST 2110-30 | The sender sends stereo L24 at 48 kHz over RTP, with payload type 97, to an IPv4 multicast group, at a packet time of 1 ms or 125 µs. It uses one packet time per start, set by `aes67_sender_ptime_us`. The RTP payloads are 288 and 36 bytes, well under the AES67 limit of 1,440 bytes. Samples go left then right, in network byte order. | The full sender profile of either standard, which includes clauses not read for this project. |
| AES67, ST 2110-30 | The receiver plays stereo L24 at 48 kHz from an IPv4 multicast group, at 1 ms or 125 µs. It accepts RTP header extensions, contributing sources and padding, and drops packets from other sources and payload types than the SDP names. This holds for the default C receiver; the fallback stock PipeWire receiver plays any packet on its group and port, and refuses a source filter. | ST 2110-30 Level A or B as a receiver: those levels need 1 to 8 channels. Unicast streams. |
| ST 2110-10 §8, RFC 8866 | The sender's SDP has `a=ptime:1` or `a=ptime:0.125`, a source filter, `ts-refclk` and `mediaclk:direct=0`. Its version rises whenever its text changes. SAP announcements are off: controllers read the SDP through IS-05. | The `traceable` clock form of §8.2. |
| ST 2110-10 §7, RFC 7273 | RTP timestamps follow the sample count: 6 ticks a packet at 125 µs, 48 at 1 ms. They are (send time + UTC offset) × 48,000 on the PTP-steered clock, so the offset to the reference epoch is zero. | Measured alignment of an audio sample to TAI on the wire. |

## Clock

| Standard | What the gateway does | Not claimed |
| --- | --- | --- |
| IEEE 1588-2008, ST 2059-2 | `ptp4l` follows the grandmaster as a client only, on domain 127 by default (`aes67_ptp_domain`), over UDPv4, with end-to-end delay requests and software timestamps. | Hardware timestamps; the gateway as a grandmaster; the full profile, whose text wasn't read. |
| ST 2110-10, VSF TR-10-1 | On a loss of PTP, the sender stops after holdover (strict mode) or keeps sending on its own clock and says so in its SDP (fallback mode). [Clock modes](clock-modes.md) has the rules. | IPMX: the gateway isn't an IPMX device. |

## Control

| Specification | What the gateway does | Not claimed |
| --- | --- | --- |
| AMWA IS-04 v1.3 | The node registers a device with one sender, one receiver and their sources and flows, with a registry it finds through DNS-SD or one you set. It publishes the PTP clock while one is known, with `locked` true only while the clock is valid. Without a registry, it works peer to peer. | A fresh run of the AMWA NMOS Testing Tool on this release. |
| AMWA IS-05 v1.1 | Controllers connect the sender and the receiver with RTP transport parameters. The active parameters show the sender's real source address and port. A change that the gateway refuses leaves the active parameters as they were. The gateway saves its connections and applies them again after a restart. | Scheduled activations, which aren't tested. |
| AMWA IS-08 v1.0 | A channel mapping device switches the analog output between the AirPlay input, the network input and nothing. The active map follows the last route that applied, which the gateway reads back from the audio graph. | Any mapping other than whole stereo inputs. |
| AMWA BCP-004-01, BCP-004-02 | The sender and receiver publish constraint sets for the tested profile: stereo L24 at 48 kHz, with the packet time in milliseconds. | Other formats. |
| AMWA IS-11, IS-12, BCP-008 | Not implemented. | |

## AirPlay

The gateway receives AirPlay 2 through [shairport-sync](https://github.com/mikebrady/shairport-sync)
and [nqptp](https://github.com/mikebrady/nqptp). It isn't certified by Apple.

## Tested controller

The board tests used the [NMOS Crosspoint](https://github.com/3dmedium/nmos_crosspoint)
controller. After a restart, or a change of clock mode or packet time, switch the sender off and on
in it, so that it stores the new SDP.

## Further reading

- [Packet times](packet-times.md) has the arithmetic and sources for every AES67 packet time.
- The [ST 2110-30:2017](https://pub.smpte.org/latest/st2110-30/st2110-30-2017.pdf) and
  [ST 2110-10:2022](https://pub.smpte.org/doc/st2110-10/20220328-pub/st2110-10-2022.pdf) texts
  are public. AES67, ST 2059-2 and IEEE 1588 aren't.
- The AMWA specifications are at [specs.amwa.tv](https://specs.amwa.tv/).
