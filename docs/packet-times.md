# AES67 packet times

This note records what the standards say about AES67 packet times. The
gateway sends and receives two of them, 1 ms and 125 us; the note covers the
others too, for anyone who extends the sender or the receiver. Each number
names its source. Facts that come only from a secondary source, or that we could not
confirm, are marked UNVERIFIED. Research date: 2026-12-15.

AES67-2013 and AES67-2018 are paywalled. We could not read the clauses
themselves. The AES67 numbers below come from a paper by AES67 contributors
(S1), a vendor conformance form (S3) and AIMS material (S2, S4), and they agree
with each other.

## Table

Payload arithmetic: the AES67 limit is 1440 bytes of RTP payload (1500-byte
MTU, minus 20 IP, 8 UDP and 12 RTP bytes, minus a margin kept for IPv6; S1).
Bytes per channel per packet = samples x bytes per sample (L24 is 3). Maximum
channels = floor(1440 / bytes per channel). We computed the last two columns
ourselves. Rows 125 us to 4 ms at 48 kHz L24 match S1 Table 3 and S6.

| Packet time | Samples at 48 kHz | L24 bytes per channel | Max L24 channels (1440) | AES67 status | ST 2110-30:2025 status |
|---|---|---|---|---|---|
| 125 us | 6 | 18 | 80 | recommended | Levels B, BX, C, CX (48 kHz and 96 kHz) |
| 250 us | 12 | 36 | 40 | recommended | not listed (AES67 only) |
| 333 1/3 us | 16 | 48 | 30 | recommended | not listed (AES67 only) |
| 1 ms | 48 | 144 | 10 | required for all devices | Levels A, AX, and all receiver levels |
| 4 ms | 192 | 576 | 2 | recommended (EBU Tech 3326, WAN) | not listed (AES67 only) |

Other figures from S1 and S6:

- 96 kHz doubles the samples: 12, 24, 32, 96 (1 ms), and "n.a." at 4 ms.
  Max L24 channels at 96 kHz: 40, 20, 15, 5, and 1 at 4 ms.
- L16 at 48 kHz: 120, 60, 45, 15 and 3 channels for 125 us, 250 us, 333 us,
  1 ms and 4 ms.
- 44.1 kHz: S1 and S2 list the same sample counts as 48 kHz (6, 12, 16, 48,
  192). So the packet time in seconds is longer at 44.1 kHz. UNVERIFIED against
  the standard text.
- Receivers must accept 1 to 8 channels. Senders must offer at least one
  stream of 8 channels or fewer. More channels are optional (S1).
- Senders and receivers may support other packet times. The maximum is limited
  by the MTU (S1).
- Receivers need a buffer of at least 3 packet times. 20 packet times or 20 ms
  (whichever is smaller) is recommended (S1).

## Meaning of "333 us" and exact timing

- "333 us" is 1/3 ms: 16 samples at 48 kHz, which is 333.333 us (S1, S2).
- Because 16 samples is an integer, a 48 kHz sender needs no rounding. Send
  each packet when the media clock has advanced by exactly 16 samples. Do not
  use a timer of 333 us.
- The RTP timestamp advances by the sample count: +16 per packet at 333 us
  (+6, +12, +48, +192 for the others). The RTP clock equals the sampling rate
  (S5, clause 6.1). The free sources give no sentence that states the increment
  per packet. This is derived from RFC 3550 and S5. UNVERIFIED as a quote from
  AES67.
- ST 2110 requires an RTP timestamp offset of 0 from the media clock. AES67
  allows a random offset (S4).

## SDP

- AES67 uses `a=ptime:<milliseconds>` and `a=maxptime:<milliseconds>` from
  RFC 4566 (S1). `ptime` is the preferred packet time. `maxptime` is the
  largest allowed. With more than two supported times, the description should
  use RFC 5939 capability negotiation (S1).
- The value needs enough precision that the sample count rounds to the correct
  integer in floating point. S1 gives `a=ptime:0.33` as an example of this.
- Non-integer values may confuse non-AES67 devices. Fall back to integer
  milliseconds for such devices (S1).
- RFC 8866 allows a fractional value: `non-zero-real = zero-based-integer "."
  *DIGIT POS-DIGIT` (S8). So 0.125, 0.25, 0.33 and 0.333 are valid syntax.
- Seen in practice: AES67 examples use `a=ptime:1` and `a=ptime:0.250` (S1).
  Q-SYS writes `a=ptime:0.333` for 333 us (S7). S1 writes `0.33`.
  We found no example of `a=ptime:0.125`. UNVERIFIED.
- Check: 0.333 x 48 = 15.98 (rounds to 16). 0.33 x 48 = 15.84 (rounds to 16).
  At 96 kHz: 31.97 and 31.68 (both round to 32).

Recommendation for 333 us: send `a=ptime:0.333`. It matches Q-SYS and rounds
correctly at 48 and 96 kHz. On receive, read the value as a floating point
number and compute `round(ptime x rate / 1000)`. Accept 0.33, 0.333 and 0.3333
for 16 samples. Also trust the real packet size, because `ptime` is only a
recommendation (RFC 8866, S8).

## ST 2110-30

Primary text: ST 2110-30:2025, clause 7 (S5). Level A is mandatory for all
senders and receivers.

| Level | Rate | Packet time | Channels (sender) | Channels (receiver) |
|---|---|---|---|---|
| A | 48 kHz | 1 ms | 1 to 8 | 1 to 8 |
| AX | 96 kHz | 1 ms | 1 to 4 | 1 to 4, plus all of A |
| B | 48 kHz | 125 us | 1 to 8 | 1 to 8, plus 1 ms |
| BX | 96 kHz | 125 us | 1 to 8 | 1 to 8, plus 1 ms and all of B, AX |
| C | 48 kHz | 125 us | 9 to 64 | 1 to 64, plus 1 ms 1 to 8 |
| CX | 96 kHz | 125 us | 9 to 32 | 1 to 32, plus 1 ms 1 to 4 |

- A sender must support one channel count within its level range. A receiver
  must support every combination in its row (clause 7).
- 250 us, 333 us and 4 ms appear in no level. The standard does not say
  "AES67 only" in these words. We infer it: streams must conform to AES67
  (clause 6.2.1), and AES67 allows these times. Treat as inference.
- 44.1 kHz and 96 kHz are "should" (clause 6.1).
- The 2025 edition cites AES67-2023 and RFC 8866. The 2017 edition levels
  were quoted as 1 to 64 for C by some secondary sources (S2, S9). The 2025
  sender table says 9 to 64.

## NMOS

- The AMWA register has `urn:x-nmos:cap:transport:packet_time` (milliseconds,
  "number as per RFC 4566", maps to `a=ptime`) and
  `urn:x-nmos:cap:transport:max_packet_time` (maps to `a=maxptime`) (S10, S11).
  Related: `urn:x-nmos:cap:format:channel_count`, `sample_rate`, `sample_depth`.
- A receiver advertises these in the IS-04 `caps.constraint_sets` (BCP-004-01,
  S12). A controller compares them with the sender SDP.
- The packet time is not in IS-04 JSON. It lives only in the SDP, which is the
  IS-05 transport file (S13, secondary).
- nmos-cpp writes `a=ptime` only when the value is not 0 and matches
  `packet_time` constraints against the SDP (S14, secondary).
- The AMWA text defines no AES67 or ST 2110-30 packet time rule beyond these
  constraints. No constraint means no restriction is declared. UNVERIFIED:
  the exact BCP-004-01 wording for an absent constraint was not read.

## Sources and confidence

All URLs were opened in this session.

- S1 https://ravenna-network.com/wp-content/uploads/2020/02/AES67_Presentation_NAB_2014_-_Session_Paper_-_Hildebrand.pdf
  (NAB 2014 paper on AES67-2013: Tables 2 and 3, 1440 limit, SDP rules).
  Confidence: high, but secondary (not the standard).
- S2 https://www.aimsalliance.org/wp-content/uploads/2018/11/AES67-101-the-basics-of-AES67.pdf
  (sample counts at 44.1, 48, 96 kHz; 1460 payload; Level A to C slides).
  Confidence: medium, secondary.
- S3 https://aes.org/wp-content/uploads/2024/05/AES67-2018-PICS-Summary_ALC-NetworX_COM.iMX__RAVENNA-OEM-SoM.pdf
  (AES67-2018 PICS form lists 1 ms, 125, 250, 333 us, 4 ms). Confidence:
  medium. It is a vendor form on the AES form template.
- S4 https://aimsalliance.org/wp-content/uploads/2019/04/AES67-SMPTE-ST-2110-Commonalities-and-Constraints-Updated-April-2019.pdf
  (Levels, 1440 MTU note, timestamp offset). Confidence: medium.
- S5 https://drastic.tv/images/documentation/st2110-30-2025.pdf
  (ST 2110-30:2025 full text, hosted by a third party). Confidence: high.
- S6 https://en.wikipedia.org/wiki/AES67 (tables for packet time and maximum
  channels). Confidence: medium. Matches S1 and our arithmetic.
- S7 https://help.qsys.com/Content/Schematic_Library/aes67_rx.htm
  (`a=ptime:0.333` example). Confidence: medium, a product example.
- S8 https://www.rfc-editor.org/rfc/rfc8866.html (ptime, maxptime, ABNF).
  Confidence: high.
- S9 https://www.ravenna-network.com/st-2110-audio-transport-methods/
  (levels, old edition). Confidence: low to medium.
- S10 https://specs.amwa.tv/nmos-parameter-registers/latest/capabilities/ and
  S11 https://github.com/AMWA-TV/nmos-parameter-registers/blob/main/capabilities/README.md
  (capability URNs). Confidence: high.
- S12 https://specs.amwa.tv/bcp-004-01/latest/ (constraint sets, high level).
  Confidence: medium. The page does not list packet_time.
- S13 https://www.obe.tv/understanding-sdps-nmos-pitfalls/ appeared in search
  results only and was not opened. Do not rely on it.
- S14 https://raw.githubusercontent.com/sony/nmos-cpp/master/Development/nmos/sdp_utils.cpp
  (ptime handling). Confidence: medium, an implementation.
- Also opened, little use: https://www.aes-67.com/en/aes67-vs-st2110/,
  https://www.digisynthetic.com/en/aes67/aes67-vs-st2110,
  https://www.normsplash.com/Samples/AES/185178812/AES-67-2018-en.pdf
  (table of contents only: 7.2 Packet time, 8.1 SDP packet time).
- Blocked or unreadable: AES store page (403), Broadcast Bridge (403), RTS
  note (certificate error), DirectOut PDF (not text).

## Unverified

- The AES67-2018 and AES67-2023 clause text itself, including any change from
  2013 to 2018 in packet times. S3 (2018) lists the same five times as S1 (2013).
- A normative sentence on RTP timestamp increments per packet.
- Packet time in seconds at 44.1 kHz (S1 and S2 give sample counts only), and
  whether 333 us at 44.1 kHz is 16 samples.
- A real device writing `a=ptime:0.125`.
- An explicit "AES67 only" statement for 250 us, 333 us and 4 ms in ST 2110-30.
- BCP-004-01 behavior for an absent `packet_time` constraint.
- Whether the 1440 limit (S1, S4) or the 1460 limit (S2, S6) is the
  normative figure. Only 1440 reproduces the 80-channel result at 125 us.
