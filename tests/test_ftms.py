import pytest
from ftms import decode_treadmill_data, control_reply, SessionTracker, PacketError

def test_standard_packet():
    # Flags 0x058C = speed + total distance + incline/ramp + elevation,
    # expended energy, heart rate and elapsed time.
    raw = bytes.fromhex('8c05 8403 110000 0000 0000 0100 ffffff 00 1300')
    decoded = decode_treadmill_data(raw)
    assert decoded['speed_kmh'] == 9.0
    assert decoded['distance_m'] == 17
    assert decoded['elapsed_s'] == 19
    assert decoded['incline_percent'] == 0.0

def test_more_data_packets_do_not_erase_speed():
    s = SessionTracker()
    d1 = s.update(bytes.fromhex('0000 9600'), now=100.0)
    assert d1['speed_kmh'] == 1.50
    d2 = s.update(bytes.fromhex('0100'), now=101.0)
    assert d2['speed_kmh'] == 1.50
    assert abs(d2['distance_m'] - 1.5 / 3.6) < 1e-7

def test_stop_speed_does_not_accumulate():
    s = SessionTracker()
    s.update(bytes.fromhex('0000 9600'), now=0)
    s.update(bytes.fromhex('0000 0000'), now=2)
    dist = s.estimated_distance_m
    s.update(bytes.fromhex('0000 0000'), now=4)
    assert s.estimated_distance_m == dist

def test_truncated_packet():
    with pytest.raises(PacketError):
        decode_treadmill_data(bytes.fromhex('8c05 84'))

def test_control_confirmation():
    assert control_reply(bytes.fromhex('80 02 01')) == (2, 1)
    assert control_reply(bytes.fromhex('02 01')) is None
