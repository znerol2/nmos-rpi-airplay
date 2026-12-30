"""identity_check.py: the gateway name it expects from the board model and the ID."""

from identity_check import conf_name, gateway_name


def test_the_name_holds_the_board_generation():
    assert gateway_name("Raspberry Pi 4 Model B Rev 1.5", "abc123") == "rpi4-airplay-abc123"
    assert gateway_name("Raspberry Pi 3 Model B Rev 1.2", "123abc") == "rpi3-airplay-123abc"


def test_a_model_without_a_generation_gives_the_plain_name():
    assert gateway_name("Raspberry Pi Zero 2 W Rev 1.0", "123abc") == "rpi-airplay-123abc"


def test_the_airplay_name_comes_from_a_setting_not_a_comment():
    stock = '// For example: name = "${SPS_NAME}";\n//\tname = "%H";\n'
    assert conf_name(stock) is None
    assert conf_name(stock + 'general = {\n\tname = "rpi3-airplay-123abc";\n') == (
        "rpi3-airplay-123abc"
    )
