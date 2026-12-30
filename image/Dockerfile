# Build image of the appliance image: Debian 13 with the tools that cut up, mount and compress a
# disk image, and boot its root folder. The base is pinned by digest, the same one as
# tests/Dockerfile and nmos/build/Dockerfile. apt reads the Debian snapshot of the base image's date, so every package
# has the same version at each build. Snapshot keeps its Release files after their expiry dates,
# so apt must not reject them as too old.
FROM debian:13@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2
ENV DEBIAN_FRONTEND=noninteractive
RUN sed -i -E 's|deb\.debian\.org/(debian\S*)|snapshot.debian.org/archive/\1/20261123T000000Z|' \
      /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Check-Valid-Until=false update -qq \
    && apt-get install -y -qq --no-install-recommends \
      fdisk e2fsprogs dosfstools xz-utils util-linux curl ca-certificates python3 \
      systemd-container \
    && find /var/lib/apt/lists -mindepth 1 -delete
