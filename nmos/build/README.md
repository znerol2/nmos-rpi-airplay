# Building the NMOS node

The node (`nmos/src`) links against nmos-cpp, pinned to revision `b6c83670`.
These scripts build both in a Debian 13 arm64 container, which needs Docker on a Mac or a Linux
computer (on x86, Docker runs it by emulation, which is slower). The same container is the build
image of the release, so the binary runs on the Raspberry Pi gateways with the libraries that
the release bundles in `lib/`.

The two container scripts read the working folder from the `WORK` variable. It
is the folder's path inside the container, and the scripts fail with a message
if it is not set. Mount your own folder there; the examples use `/work`.

1. `docker build --platform linux/arm64 -t aes67-nmos-build .` builds the image.
2. `build-nmoscpp-container.sh` builds nmos-cpp into `aes67-nmos/install` (about 7 minutes). Run it once, inside the image, from the repository root: `docker run --rm --platform linux/arm64 -v <folder>:/work -v "$PWD":/repo:ro -e WORK=/work aes67-nmos-build sh /repo/nmos/build/build-nmoscpp-container.sh`. The script fetches the pinned revision. If `<folder>/aes67-nmos/src` exists from an earlier build, the script uses it only when it is at that revision and has no local changes, and otherwise stops. Remove the folder to fetch the source again.
3. `rebuild-node.sh` builds only the node from `nmos/src` (about 30 seconds). Set `NMOS_INSTALL` to the `aes67-nmos/install` folder from step 2. The binary lands in `tests/.build/node/build/aes67-nmos`, or in the folder you set with `OUT`.
4. `build-node-container.sh` builds two nodes, one from a saved original source and one from the current source. Put the sources in `<folder>/src-orig` and `<folder>/src-new`, and run it the same way as step 2 with `build-node-container.sh`. Use it to compare a change against the original.
5. `release/build.sh` builds the whole release tarball in the same image from the committed source: `docker run --rm --platform linux/arm64 -v "$PWD":/repo:ro -v <output folder>:/out aes67-nmos-build sh /repo/release/build.sh /out`. It stops on uncommitted changes. It needs the network for the pinned downloads and takes about 8 minutes, most of it for nmos-cpp.

The playbooks in `ansible/` install the release tarball on a gateway.
