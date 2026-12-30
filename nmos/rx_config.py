"""The PipeWire configuration files that the two receivers read."""

from adapter_state import args

CLIENT_CONF = """# PipeWire client configuration for rtp_rx (written by adapter.py): data loop at SCHED_FIFO 87, below the graph's loop (88).
context.properties = { log.level = 2  support.dbus = false }
context.spa-libs = { audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }
context.modules = [
    { name = libpipewire-module-rt  args = { nice.level = -11  rt.prio = 87  rt.time.soft = -1  rt.time.hard = -1 }  flags = [ ifexists nofail ] }
    { name = libpipewire-module-protocol-native }
    { name = libpipewire-module-client-node }
    { name = libpipewire-module-client-device }
    { name = libpipewire-module-adapter }
]
"""


def stock_conf(stream):
    """The configuration of the stock engine: a PipeWire client that hosts the rtp-source module."""
    return f"""context.properties = {{ core.daemon = false  support.dbus = false  log.level = 2 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }}
context.modules = [
    {{ name = libpipewire-module-rt
      args = {{ nice.level = -11  rt.prio = 87  rt.time.soft = -1  rt.time.hard = -1 }}
      flags = [ ifexists nofail ] }}
    {{ name = libpipewire-module-protocol-native }}
    {{ name = libpipewire-module-client-node }}
    {{ name = libpipewire-module-client-device }}
    {{ name = libpipewire-module-adapter }}
    {{ name = libpipewire-module-rtp-source
      args = {{
          local.ifname = ptpmv0
          source.ip = {stream['multicast_ip']}
          source.port = {stream['port']}
          sess.latency.msec = {args.rx_latency_ms}
          sess.ignore-ssrc = true
          sess.media = audio
          rtp.ptime = {stream['ptime_ms']:g}
          audio.format = S24BE
          audio.rate = 48000
          audio.channels = 2
          audio.position = [ FL FR ]
          stream.props = {{ node.name = rtp-rx  media.class = Audio/Source  node.always-process = true  node.virtual = false }}
      }} }}
]
"""
