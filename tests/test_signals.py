import pytest

from can_codec import BIG, LITTLE, Signal, SignalError, pack, unpack


def test_a_signal_needs_a_name():
    with pytest.raises(SignalError):
        Signal("", 0, 8)


def test_the_byte_order_must_be_known():
    with pytest.raises(SignalError):
        Signal("speed", 0, 8, "middle")


def test_the_scale_must_not_be_zero():
    with pytest.raises(SignalError):
        Signal("speed", 0, 8, scale=0)


def test_a_signal_must_fit_in_the_payload():
    Signal("last", 56, 8)
    with pytest.raises(SignalError):
        Signal("past", 57, 8)


def test_an_unsigned_signal_spans_its_full_range():
    signal = Signal("byte", 0, 8)
    assert (signal.minimum_raw, signal.maximum_raw) == (0, 255)
    assert (signal.minimum, signal.maximum) == (0, 255)


def test_a_signed_signal_spans_its_full_range():
    signal = Signal("byte", 0, 8, signed=True)
    assert (signal.minimum_raw, signal.maximum_raw) == (-128, 127)


def test_scale_and_offset_move_the_range():
    temperature = Signal("temperature", 0, 8, offset=-40.0)
    assert temperature.minimum == -40.0
    assert temperature.maximum == 215.0
    assert temperature.raw_from_value(-40.0) == 0
    assert temperature.raw_from_value(25.0) == 65


def test_a_little_endian_value_lands_in_the_first_bytes():
    speed = Signal("speed", 0, 16, LITTLE, scale=0.1)
    payload = pack([speed], {"speed": 250.0})
    assert payload == b"\xC4\x09" + bytes(6)


def test_a_big_endian_value_starts_at_the_most_significant_bit():
    mode = Signal("mode", 23, 3, BIG)
    payload = pack([mode], {"mode": 5})
    assert payload[2] == 0xA0


def test_both_orders_in_one_payload():
    speed = Signal("speed", 0, 16, LITTLE, scale=0.1)
    mode = Signal("mode", 23, 3, BIG)
    payload = pack([speed, mode], {"speed": 250.0, "mode": 5})
    assert payload == bytes.fromhex("C409A0" + "00" * 5)
    back = unpack([speed, mode], payload)
    assert back["speed"] == pytest.approx(250.0)
    assert back["mode"] == 5.0


def test_a_signed_value_round_trips():
    torque = Signal("torque", 16, 12, LITTLE, signed=True)
    for value in (-2048, -1, 0, 1, 2047):
        payload = pack([torque], {"torque": value})
        assert unpack([torque], payload)["torque"] == pytest.approx(value)


def test_a_scaled_signed_value_round_trips():
    current = Signal("current", 24, 10, BIG, signed=True, scale=0.05)
    for value in (-25.6, -10.05, 0.0, 25.5):
        payload = pack([current], {"current": value})
        assert unpack([current], payload)["current"] == pytest.approx(value, abs=0.03)


def test_a_value_that_does_not_fit_is_refused():
    byte = Signal("byte", 0, 8)
    with pytest.raises(SignalError):
        pack([byte], {"byte": 256})
    with pytest.raises(SignalError):
        pack([byte], {"byte": -1})


def test_a_missing_value_is_refused():
    byte = Signal("byte", 0, 8)
    with pytest.raises(SignalError):
        pack([byte], {})


def test_an_unknown_value_is_refused():
    byte = Signal("byte", 0, 8)
    with pytest.raises(SignalError):
        pack([byte], {"byte": 1, "extra": 2})


def test_a_payload_shorter_than_the_signal_is_refused():
    word = Signal("word", 0, 16)
    with pytest.raises(SignalError):
        pack([word], {"word": 1}, length=1)


def test_unpacking_a_short_payload_is_refused():
    word = Signal("word", 0, 16)
    with pytest.raises(SignalError):
        unpack([word], b"\x01")


def test_an_empty_payload_reads_as_zeros():
    byte = Signal("byte", 0, 8)
    assert unpack([byte], bytes(8))["byte"] == 0.0


def test_unpacking_keeps_the_order_of_the_signals():
    first = Signal("first", 0, 8)
    second = Signal("second", 8, 8)
    result = unpack([second, first], bytes([1, 2] + [0] * 6))
    assert list(result) == ["second", "first"]
    assert result["first"] == 1.0
    assert result["second"] == 2.0


def test_the_round_trip_holds_for_a_whole_frame_of_signals():
    signals = [
        Signal("temperature", 0, 8, LITTLE, offset=-40.0),
        Signal("speed", 8, 16, LITTLE, scale=0.1),
        Signal("mode", 31, 3, BIG),
        Signal("current", 35, 12, BIG, signed=True, scale=0.05),
        Signal("counter", 48, 8, LITTLE),
    ]
    values = {"temperature": 25.0, "speed": 250.0, "mode": 5, "current": -12.5, "counter": 200}
    payload = pack(signals, values)
    assert len(payload) == 8
    back = unpack(signals, payload)
    assert back["temperature"] == pytest.approx(25.0)
    assert back["speed"] == pytest.approx(250.0)
    assert back["mode"] == 5.0
    assert back["current"] == pytest.approx(-12.5, abs=0.03)
    assert back["counter"] == 200.0
