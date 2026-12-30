# Shared settings and helpers for the gateway's PipeWire graph. The runner, the session hook and
# the route script source this file. STAGE is the gateway's runtime folder, S when the caller
# sets it. It holds the link root to the staged PipeWire of the release.
STAGE=${S:-/run/aes67-gateway}
ROOT=$STAGE/root
LIB=$ROOT/usr/lib/aarch64-linux-gnu

# pw_env INSTANCE: environment for a staged PipeWire instance or client.
pw_env() {
  echo "PATH=$ROOT/usr/bin:/usr/bin:/bin" "LD_LIBRARY_PATH=$LIB" \
    "PIPEWIRE_MODULE_DIR=$LIB/pipewire-0.3" "SPA_PLUGIN_DIR=$LIB/spa-0.2" \
    "PIPEWIRE_RUNTIME_DIR=$STAGE/run/$1" "PIPEWIRE_REMOTE=$1" \
    "PIPEWIRE_CONFIG_DIR=$ROOT/usr/share/pipewire" \
    "WIREPLUMBER_DATA_DIR=$ROOT/usr/share/wireplumber" \
    "WIREPLUMBER_MODULE_DIR=$LIB/wireplumber-0.5" "WIREPLUMBER_CONFIG_DIR=$STAGE/wpconf" \
    "XDG_STATE_HOME=$STAGE/home" "XDG_CACHE_HOME=$STAGE/home" "XDG_CONFIG_HOME=$STAGE/home" \
    "HOME=$STAGE/home" "PIPEWIRE_DEBUG=${PWDEBUG:-3}"
}
