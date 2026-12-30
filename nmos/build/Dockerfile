# Build image of the release: Debian 13 with the compilers and libraries that the node, the patched
# PipeWire, the receiver, the AirPlay programs and the analog driver need. The base is pinned by
# digest, the same one as tests/Dockerfile. apt reads the Debian snapshot of the base image's date,
# so every package, dependencies included, has the same version at each build. Snapshot keeps its
# Release files after their expiry dates, so apt must not reject them as too old.
FROM debian:13@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2
ENV DEBIAN_FRONTEND=noninteractive
RUN sed -i -E 's|deb\.debian\.org/(debian\S*)|snapshot.debian.org/archive/\1/20261123T000000Z|' \
      /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Check-Valid-Until=false update -qq \
    && apt-get install -y -qq --no-install-recommends \
      build-essential cmake ninja-build pkg-config libboost-all-dev libssl-dev libcpprest-dev \
      libwebsocketpp-dev libavahi-compat-libdnssd-dev zlib1g-dev git ca-certificates \
      curl python3 meson libasound2-dev libudev-dev libdbus-1-dev \
      autoconf automake libtool libpopt-dev libconfig-dev libavahi-client-dev libsoxr-dev \
      libplist-dev libsodium-dev uuid-dev libgcrypt-dev xxd libplist-utils libavutil-dev \
      libavcodec-dev libavformat-dev systemd-dev \
    && rm -rf /var/lib/apt/lists/*
