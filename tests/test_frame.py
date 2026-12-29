import pytest

from can_codec import (
    EXTENDED_FLAG,
    MAX_EXTENDED_ID,
    MAX_STANDARD_ID,
    CanError,
    Frame,
    from_socketcan,
    to_socketcan,
)


def test_a_standard_frame_holds_eleven_bit_ids():
    assert Frame(MAX_STANDARD_ID).arbitration_id == 0x7FF
    with pytest.raises(CanError):
        Frame(MAX_STANDARD_ID + 1)


def test_an_extended_frame_holds_twenty_nine_bit_ids():
    assert Frame(MAX_EXTENDED_ID, extended=True).arbitration_id == 0x1FFFFFFF
    with pytest.raises(CanError):
        Frame(MAX_EXTENDED_ID + 1, extended=True)


def test_a_negative_id_is_refused():
    with pytest.raises(CanError):
        Frame(-1)


def test_a_payload_longer_than_eight_bytes_is_refused():
    with pytest.raises(CanError):
        Frame(0x100, bytes(9))


def test_the_length_code_is_the_payload_length():
    assert Frame(0x100, bytes(4)).dlc == 4
    assert Frame(0x100).dlc == 0


def test_the_payload_pads_to_eight_bytes():
    frame = Frame(0x100, b"\x01\x02")
    assert frame.padded() == b"\x01\x02" + bytes(6)


def test_describe_shows_the_fields():
    described = Frame(0x123, b"\xAA\xBB").describe()
    assert described["id_hex"] == "0x123"
    assert described["dlc"] == 2
    assert described["data"] == "AA BB"
    assert described["extended"] is False


def test_socketcan_layout_for_a_standard_frame():
    raw = to_socketcan(Frame(0x123, b"\x01\x02\x03"))
    assert raw[:4] == b"\x23\x01\x00\x00"
    assert raw[4] == 3
    assert raw[8:11] == b"\x01\x02\x03"
    assert len(raw) == 16


def test_socketcan_layout_for_an_extended_frame():
    raw = to_socketcan(Frame(0x18FF50E5, b"\x01", extended=True))
    word = int.from_bytes(raw[:4], "little")
    assert word & EXTENDED_FLAG
    assert word & ~EXTENDED_FLAG == 0x18FF50E5


def test_a_socketcan_frame_round_trips():
    for frame in (Frame(0x7FF, b"\xFF" * 8), Frame(0x18FF50E5, b"\x01\x02", extended=True), Frame(0)):
        again = from_socketcan(to_socketcan(frame))
        assert again.arbitration_id == frame.arbitration_id
        assert again.data == frame.data
        assert again.extended == frame.extended


def test_a_short_socketcan_record_is_refused():
    with pytest.raises(CanError):
        from_socketcan(bytes(15))


def test_a_length_code_above_eight_is_refused():
    raw = bytearray(to_socketcan(Frame(0x123, b"\x01")))
    raw[4] = 9
    with pytest.raises(CanError):
        from_socketcan(bytes(raw))


def test_the_identifier_survives_a_full_socketcan_record():
    raw = to_socketcan(Frame(0x123, b"\xDE\xAD"))
    assert raw.hex(" ") == "23 01 00 00 02 00 00 00 de ad 00 00 00 00 00 00"
