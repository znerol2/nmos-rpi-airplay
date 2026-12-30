# Writes the files that aes67-airplay.service runs shairport-sync from.

# shairport-sync plays into this graph through the ALSA plugin of the staged PipeWire. There is no
# mixer_control_name, so shairport-sync applies the AirPlay volume in software and the analog
# mixer stays at 0 dB. volume_range_db = 30 maps the AirPlay slider (-30 to 0) one to one to -30
# to 0 dB. The software default range is about 96 dB, which would turn a slider position of -20
# into -64 dB. The setting aes67_airplay_interface limits the AirPlay advertisement to one
# interface, which the settings check has limited to a plain name.
write_airplay_files() {
  interface=""
  [ -z "$AIRPLAY_IF" ] || interface=" interface = \"$AIRPLAY_IF\";"
  plugins=$ROOT/usr/lib/aarch64-linux-gnu/alsa-lib
  cat >"$S/asound.conf" <<ASOUND
</usr/share/alsa/alsa.conf>
pcm_type.pipewire { lib "$plugins/libasound_module_pcm_pipewire.so" }
ctl_type.pipewire { lib "$plugins/libasound_module_ctl_pipewire.so" }
pcm.pw { type pipewire playback_node "alsa-hw0" }
ctl.pw { type pipewire }
ASOUND
  cat >"$W/shairport.conf" <<CONF
general = { name = "$AIRPLAY_NAME"; default_airplay_volume = 0.0; volume_max_db = 0.0;
  volume_range_db = 30.0;
  run_this_when_volume_is_set = "$R/scripts/aes67-airplay-state.sh volume ";$interface };
alsa = { output_device = "pw"; };
diagnostics = { log_verbosity = 1; statistics = "yes"; };
sessioncontrol = { run_this_before_play_begins = "$R/scripts/aes67-session-hook.sh";
  run_this_after_play_ends = "$R/scripts/aes67-airplay-state.sh idle"; };
CONF
  {
    pw_env "$INST" | tr ' ' '\n'
    echo "ALSA_CONFIG_PATH=$S/asound.conf"
  } >"$S/airplay.env"
}
