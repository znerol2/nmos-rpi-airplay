"""Runs rtp_rx on loopback, sends it crafted L24/48000/2 packets and reads back what it did."""

import os
import socket
import struct
import subprocess
import tempfile
import time

PORT = 5190
PAYLOAD_BYTES = 36


def packet(seq):
    """A packet of 6 frames (125 us) with the sequence number in the first two payload bytes."""
    payload = struct.pack(">H", seq & 0xFFFF) + bytes([0xAA]) * (PAYLOAD_BYTES - 2)
    header = struct.pack("!BBHII", 0x80, 97, seq & 0xFFFF, (seq * 6) & 0xFFFFFFFF, 0x1234)
    return header + payload


def start_receiver(binary, seconds, out_path=None):
    command = [binary, "--iface", "127.0.0.1", "--group", "127.0.0.1", "--port", str(PORT)]
    command += ["--ptime-us", "125", "--wake-us", "1000"]
    if out_path:
        command += ["--out", out_path]
    command += ["--seconds", str(seconds)]
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def send(sequence_numbers, every=1, pause=0.0002):
    """Sends the packets in order and sleeps after every `every` packets."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for i, seq in enumerate(sequence_numbers):
        sock.sendto(packet(seq), ("127.0.0.1", PORT))
        if (i + 1) % every == 0:
            time.sleep(pause)


def run_receiver(binary, sequence_numbers, seconds, timeout, out_path=None, every=1, pause=0.0002):
    """Returns the receiver's standard output after it saw the packets."""
    receiver = start_receiver(binary, seconds, out_path)
    time.sleep(0.4)
    send(sequence_numbers, every, pause)
    return receiver.communicate(timeout=timeout)[0]


def counters(stdout):
    """The key=value pairs of the receiver's last SUMMARY line."""
    summary = [l for l in stdout.splitlines() if l.startswith("SUMMARY ")][-1]
    return dict(x.split("=", 1) for x in summary.split()[1:] if "=" in x)


def run_to_file(binary, sequence_numbers, seconds):
    """Returns the receiver's standard output and the output file's packets as 36-byte chunks."""
    out = tempfile.NamedTemporaryFile(delete=False)
    out.close()
    stdout = run_receiver(binary, sequence_numbers, seconds, 10, out.name)
    with open(out.name, "rb") as f:
        data = f.read()
    os.unlink(out.name)
    chunks = [data[i : i + PAYLOAD_BYTES] for i in range(0, len(data), PAYLOAD_BYTES)]
    return stdout, chunks
