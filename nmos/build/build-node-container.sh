#!/bin/sh
# Builds the node twice in the build image (nmos/build/Dockerfile), once from <WORK>/src-orig and
# once from <WORK>/src-new, so you can compare the two builds.
#
#   WORK=<folder mounted in the container> sh build-node-container.sh
#
# WORK  the working folder inside the container. It holds aes67-nmos/install, src-orig and src-new;
#       the builds go to <WORK>/node. Required.
set -u
[ -n "${WORK:-}" ] || {
  echo "set WORK to the working folder inside the container" >&2
  exit 2
}
B=$WORK/aes67-nmos
O=$WORK/node
mkdir -p $O
echo "START $(date -Is)" >$O/status.txt
for v in orig new; do
  if [ $v = orig ]; then SRC=$WORK/src-orig; else SRC=$WORK/src-new; fi
  cmake -S $SRC -B $O/build-$v -G Ninja -DCMAKE_BUILD_TYPE=Release -Dnmos-cpp_DIR=$B/install/lib/cmake/nmos-cpp >$O/configure-$v.log 2>&1 || {
    echo "DONE FAIL configure $v" >>$O/status.txt
    exit 1
  }
  ninja -C $O/build-$v -j4 >$O/build-$v.log 2>&1 || {
    echo "DONE FAIL build $v" >>$O/status.txt
    exit 1
  }
  echo "built $v $(date -Is)" >>$O/status.txt
done
echo "DONE OK $(date -Is)" >>$O/status.txt
