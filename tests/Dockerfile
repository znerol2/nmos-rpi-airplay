# Test container for the offline suites. Debian 13 (trixie) arm64, the same base and the same node
# build packages as nmos/build/Dockerfile, plus pytest, the tools the suites call and the formatters
# that tests/format.py runs. The receiver suite builds the receiver's PipeWire callback against
# libpipewire-0.3-dev, and the ansible suite runs the playbooks with ansible-core against the
# container itself, which has the gateway's runtime packages. The image suite builds fake disks
# with fdisk, dosfstools and e2fsprogs, and compresses them with xz-utils; sudo is there so that a
# test can check that an image has none. The setup page's unit tests use the system bus and
# polkit, and udev so that systemd sees the access point's interface. The gateway's DHCP client
# unit runs udhcpc, and its test runs udhcpd as the server on a veth pair. The access point's
# firewall tests load nftables rules, and its keyfile test reads keyfiles with GLib's KeyFile.
# The status writer's unit test runs a real ptp4l and asks it with pmc, from linuxptp.
# The base is pinned by digest. tests/format.py checks the formatter versions.
FROM debian:13@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      build-essential cmake ninja-build pkg-config libboost-all-dev libssl-dev libcpprest-dev \
      libwebsocketpp-dev libavahi-compat-libdnssd-dev zlib1g-dev ca-certificates \
      libpipewire-0.3-dev python3 python3-pytest python3-jsonschema util-linux procps git systemd \
      ansible-core python3-apt kmod alsa-utils iproute2 libsndfile1 \
      clang-format black shfmt fdisk dosfstools e2fsprogs xz-utils sudo dbus polkitd udev \
      udhcpc udhcpd nftables python3-gi gir1.2-glib-2.0 linuxptp \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /repo
