#!/usr/bin/env python3
"""Checks an audio sender SDP against SMPTE ST 2110-10:2017 section 8, ST 2110-30:2017 section 6
(with AES67 and RFC 7273) and the NMOS transport file rules.

    python3 -I sdp_check.py URL_OR_FILE [...]

A URL is fetched with a plain GET (an IS-05 /transportfile or an IS-04 manifest_href).
The last line is RESULT PASS, FAIL or INVALID (see acceptance.py). It is FAIL when
a check fails, and INVALID when a file or URL can't be read or is empty. Only PASS exits 0.
Checks, which sdp_rules.py holds (S = shall in the standard, R = this project's rule from the
standards' examples):
  S  ST 2110-10 8.1   one session; media-level mediaclk (direct reference); RFC 7273 5.2
  S  ST 2110-10 8.2   media-level ts-refclk: ptp=IEEE1588-2008:<EUI-64>:<domain>, ptp=...:traceable,
                      or localmac=<EUI-48>
  S  ST 2110-30 6.1   audio sampling rate 48000 (44100 and 96000 allowed); media clock rate equals
                      it
  S  ST 2110-30 6.2   AES67: rtpmap L24 or L16, ptime present and one of 1, 0.5, 0.25, 0.125, 0.333,
                      4 ms (AES67 7.2)
  S  ST 2110-30 6.2.2 channel-order, if present: RFC 3190 form, convention SMPTE2110, symbols from
  Table 1, channel count equals the rtpmap channels
  R  RFC 4566         v=0, o= with session id and version, s=, t=, c= with TTL for multicast, one
                      m=audio line
  R  RFC 4570         source-filter incl IN IP4 <group> <source> matching c= (ST 2110-10 Annex B,
                      IS-05)
  R  ST 2110-10 B     session-level a=recvonly (the SDP tells receivers what to do)
"""
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from acceptance import Verdict
from sdp_rules import check


def read_source(src):
    if src.startswith("http"):
        return urllib.request.urlopen(src, timeout=8).read().decode()
    with open(src) as f:
        return f.read()


def judge(text, show=False):
    """One verdict for one SDP. It is INVALID when the text is empty. `show` prints each check."""
    v = Verdict()
    if not v.need(text.strip(), "the SDP is empty"):
        return v
    for good, name, detail in check(text):
        v.meet(good, name + (f" [{detail}]" if detail else ""))
        if show:
            print(
                ("  ok   " if good else "  FAIL ")
                + name
                + (f"  [{detail}]" if detail and not good else "")
            )
    return v


def judge_source(src, show=False):
    try:
        text = read_source(src)
    except Exception as e:
        v = Verdict()
        v.need(False, f"could not read {src}: {type(e).__name__}: {e}")
        return v
    return judge(text, show)


def main():
    total = Verdict()
    for src in sys.argv[1:]:
        print("==", src)
        total.merge(judge_source(src, show=True), src)
    total.need(len(sys.argv) > 1, "no SDP file or URL given")
    total.finish()


if __name__ == "__main__":
    main()
