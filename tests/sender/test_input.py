"""aes67-sender reads WAV input: chunks of odd size carry one padding byte."""

import socket
import struct
import time
import subprocess

import rtpcap
from helpers import free_port
from test_smoke import sender  # noqa: F401 (sender is a fixture)

SAMPLE = bytes([0x00, 0x10, 0x00])  # 0x001000 in S24_3LE, sent as 00 10 00 in L24


def wav_with_odd_chunk(audio):
    chunks = b"fmt " + struct.pack("<I", 16) + bytes(16)
    chunks += b"odd " + struct.pack("<I", 3) + b"abc" + b"\0"
    chunks += b"data" + struct.pack("<I", len(audio)) + audio
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks


def payloads(sock, seconds):
    """The payload of every RTP packet that arrives within the time."""
    out = []
    end = time.monotonic() + seconds
    sock.settimeout(0.1)
    while time.monotonic() < end:
        try:
            out.append(sock.recvfrom(2048)[0][12:])
        except socket.timeout:
            pass
    return out


def test_odd_sized_chunk_is_skipped_with_its_padding(sender):
    port = free_port(socket.SOCK_DGRAM)
    capture = rtpcap.open_socket(port)
    audio = SAMPLE * 2 * 72000
    command = [sender, "--dest", "127.0.0.1", "--bind", "127.0.0.1", "--port", str(port)]
    command += ["--no-sap", "--high-ms", "2000", "--seconds", "1"]
    p = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p.stdin.write(wav_with_odd_chunk(audio))
    p.stdin.flush()
    received = payloads(capture, 2.5)
    p.stdin.close()
    p.wait(timeout=10)
    capture.close()
    assert any(SAMPLE * 2 * 48 in packet for packet in received)
