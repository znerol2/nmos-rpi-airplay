#!/bin/sh
# Runs the offline test suites in a Debian 13 arm64 container.
#   tests/run-all.sh [suite]    suites: format tools receiver sender adapter node build runner ansible
#                               setup status units image (default: all)
# The node suite needs NMOS_INSTALL, the folder where nmos-cpp is installed, mounted read-only.
# Without it, the summary shows the node suite as skipped.
# The units and image suites run in a second, privileged container, where systemd is PID 1.
# Run it from anywhere; the repository is mounted read-only and build output goes to tests/.build.
SUITES="format tools receiver sender adapter node build runner ansible setup status units image"
PRIVILEGED="units image"

# Runs the suites inside a container, where the repository is mounted at /repo.
run_suites() {
  cd /repo || exit 1
  failed=""
  for s in ${1:-$SUITES}; do
    if [ "$s" = node ] && [ -z "$NMOS_INSTALL" ]; then
      echo "suite node: skipped, NMOS_INSTALL is not set"
      continue
    fi
    case " $PRIVILEGED " in *" $s "*) [ -d /run/systemd/system ] || continue ;; esac
    start=$(date +%s)
    python3 -m pytest -q -p no:cacheprovider "tests/$s"
    rc=$?
    echo "suite $s: exit $rc, $(($(date +%s) - start)) s"
    [ $rc -eq 0 ] || failed="$failed $s"
  done
  [ -z "$failed" ] || {
    echo "failed:$failed"
    exit 1
  }
  exit 0
}

check_suite_name() {
  [ -n "$1" ] || return 0
  case " $SUITES " in *" $1 "*) return 0 ;; esac
  echo "unknown suite $1 (choose from: $SUITES)" >&2
  exit 2
}

# Starts the container where systemd is PID 1, and runs the suites in it.
run_privileged() {
  name=aes67-units-$$
  suites=${suite_args:-$PRIVILEGED}
  docker run -d --rm --name $name --privileged --platform linux/arm64 -v "$REPO:/repo:ro" \
    --stop-signal SIGRTMIN+3 aes67-tests /lib/systemd/systemd >/dev/null || exit 1
  # The suite runs once systemd has started, or fails.
  docker exec $name timeout 30 sh -c 'until [ -d /run/systemd/system ]; do sleep 1; done' &&
    docker exec -e AES67_TESTS_INSIDE=1 $name sh /repo/tests/run-all.sh "$suites" || rc=1
  docker stop $name >/dev/null
  exit $rc
}

[ -z "$AES67_TESTS_INSIDE" ] || run_suites "$@"

REPO=$(cd "$(dirname "$0")/.." && pwd)
check_suite_name "$1"
mkdir -p "$REPO/tests/.build"

# Build every time: Docker reuses its cache, and a changed Dockerfile is never ignored.
docker build -q --platform linux/arm64 -t aes67-tests -f "$REPO/tests/Dockerfile" \
  "$REPO/tests" >/dev/null || exit 1

# Build the docker arguments in the positional parameters so that a path with spaces stays one word.
suite_args=$*
set -- --rm --init --platform linux/arm64 -v "$REPO:/repo:ro" -v "$REPO/tests/.build:/scratch"
[ -z "$NMOS_INSTALL" ] || set -- "$@" -v "$NMOS_INSTALL:/nmos-install:ro"
rc=0
case " $PRIVILEGED " in *" $suite_args "*) only_privileged=1 ;; esac
if [ -z "$only_privileged" ]; then
  docker run "$@" \
    -e AES67_TESTS_INSIDE=1 -e SCRATCH=/scratch -e NMOS_INSTALL="${NMOS_INSTALL:+/nmos-install}" \
    aes67-tests sh /repo/tests/run-all.sh $suite_args || rc=1
fi
[ -z "$suite_args" ] || [ -n "$only_privileged" ] || exit $rc
run_privileged
