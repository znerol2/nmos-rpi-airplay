"""Builds what starts a receiver for a stream: the engine, the command and the configuration."""

import os

import rx_config
from adapter_state import args, stage_path
from pipewire_env import as_pw


def rx_engine():
    """'stock' or 'c': the override file in the run folder wins over the command line."""
    try:
        with open(stage_path("run", "rx-engine")) as f:
            engine = f.read().strip()
        if engine in ("stock", "c"):
            return engine
    except OSError:
        pass
    return args.rx_engine


def rx_c_cmd(binary, stream):
    """The C receiver's command line. It plays only the stream's payload type, and only its
    sender when the stream names one. --quantum lets it check its buffer against the graph."""
    cmd = [binary, "--iface", args.iface_ip, "--group", stream["multicast_ip"]]
    cmd += ["--port", str(stream["port"])]
    cmd += ["--ptime-us", str(int(round(stream["ptime_ms"] * 1000)))]
    cmd += ["--wake-us", "1000", "--fifo", "83", "--pw-node", "rtp-rx"]
    cmd += ["--target-ms", str(args.rx_latency_ms), "--pt", str(stream["payload_type"])]
    cmd += ["--quantum", str(args.quantum)]
    if stream["source_ip"]:
        cmd += ["--source", stream["source_ip"]]
    return cmd


def stock_launch(stream):
    path = stage_path("run", "rx.conf")
    argv = as_pw([stage_path("root/usr/bin/pipewire"), "-c", path])
    return None, argv, (path, rx_config.stock_conf(stream))


def c_launch(stream):
    binary = args.rx_bin or stage_path("rtp_rx")
    if not os.access(binary, os.X_OK):
        return f"the C receiver {binary} is missing or not executable", None, None
    cfgdir = stage_path("run", "rtp_rx-cfg")
    env = {"PIPEWIRE_CONFIG_DIR": cfgdir, "PIPEWIRE_CONFIG_NAME": "client.conf"}
    argv = as_pw(rx_c_cmd(binary, stream), env)
    return None, argv, (os.path.join(cfgdir, "client.conf"), rx_config.CLIENT_CONF)


def rx_launch(stream):
    """Everything that starts the receiver for a stream: (error, launch). The adapter keeps it,
    so that it can start this receiver again after a failed replacement."""
    engine = rx_engine()
    error, argv, conf = (stock_launch if engine == "stock" else c_launch)(stream)
    if error:
        return error, None
    return None, {"engine": engine, "stream": stream, "argv": argv, "conf": conf}
