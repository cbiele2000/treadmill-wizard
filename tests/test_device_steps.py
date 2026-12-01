from ftms import decode_treadmill_data, SessionTracker


def test_fitshow_step_extension_from_real_capture():
    empty = decode_treadmill_data(bytes.fromhex("01 20 00 00 00"))
    walking = decode_treadmill_data(bytes.fromhex("01 20 14 00 00"))
    assert empty["speed_kmh"] is None
    assert empty["device_steps"] == 0
    assert walking["device_steps"] == 20


def test_keep_speed_and_read_real_steps_in_complementary_packets():
    track = SessionTracker()
    speed = track.update(bytes.fromhex("8c 05 d2 00 10 00 00 00 00 00 00 01 00 ff ff ff 00 1e 00"), now=0)
    assert speed["speed_kmh"] == 2.1
    steps = track.update(bytes.fromhex("01 20 0b 00 00"), now=0.01)
    assert steps["speed_kmh"] == 2.1
    assert steps["device_steps"] == 11
    assert steps["steps_source"] == "sensor"


def test_no_steps_field_without_extension():
    result = decode_treadmill_data(bytes.fromhex("00 00 64 00"))
    assert result["device_steps"] is None
