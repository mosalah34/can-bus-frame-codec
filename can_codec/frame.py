"""A CAN frame, and the SocketCAN byte layout Linux uses for one.

A classic CAN frame is an 11-bit identifier (29-bit in extended format), a length
of up to eight data bytes, and those bytes. Linux hands a frame to userspace in a
16-byte ``struct can_frame``: the identifier as a 32-bit little-endian word with
the top bit set for extended frames, the length in one byte, three bytes of
padding, then eight data bytes.

Only classic CAN is covered here. CAN FD frames carry up to 64 bytes and a
different length encoding, and are not part of this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict

MAX_STANDARD_ID = 0x7FF
MAX_EXTENDED_ID = 0x1FFFFFFF
MAX_DATA_BYTES = 8
SOCKETCAN_FRAME_BYTES = 16
EXTENDED_FLAG = 0x80000000


class CanError(ValueError):
    """Raised for an invalid identifier, payload length or frame layout."""


@dataclass
class Frame:
    """One classic CAN frame."""

    arbitration_id: int
    data: bytes = b""
    extended: bool = field(default=False)

    def __post_init__(self) -> None:
        if isinstance(self.arbitration_id, bool) or not isinstance(self.arbitration_id, int):
            raise CanError("arbitration_id must be an integer: %r" % (self.arbitration_id,))
        if self.arbitration_id < 0:
            raise CanError("arbitration_id must not be negative: %r" % (self.arbitration_id,))
        limit = MAX_EXTENDED_ID if self.extended else MAX_STANDARD_ID
        if self.arbitration_id > limit:
            raise CanError(
                "arbitration_id 0x%X does not fit in a %s frame"
                % (self.arbitration_id, "extended" if self.extended else "standard")
            )
        payload = bytes(self.data)
        if len(payload) > MAX_DATA_BYTES:
            raise CanError(
                "a classic CAN frame carries at most %d data bytes, got %d"
                % (MAX_DATA_BYTES, len(payload))
            )
        self.data = payload

    @property
    def dlc(self) -> int:
        """The length code, which for classic CAN is the number of data bytes."""
        return len(self.data)

    def padded(self) -> bytes:
        """The payload padded with zeros to the full eight bytes."""
        return self.data + bytes(MAX_DATA_BYTES - len(self.data))

    def describe(self) -> Dict[str, Any]:
        return {
            "id": self.arbitration_id,
            "id_hex": "0x%X" % self.arbitration_id,
            "extended": self.extended,
            "dlc": self.dlc,
            "data": self.data.hex(" ").upper(),
        }

    def __repr__(self) -> str:
        return "Frame(id=0x%X, dlc=%d, data=%s%s)" % (
            self.arbitration_id,
            self.dlc,
            self.data.hex(" ").upper(),
            ", extended" if self.extended else "",
        )


def to_socketcan(frame: Frame) -> bytes:
    """The 16-byte ``struct can_frame`` layout Linux expects."""
    identifier = frame.arbitration_id | (EXTENDED_FLAG if frame.extended else 0)
    header = identifier.to_bytes(4, "little") + bytes((frame.dlc, 0, 0, 0))
    return header + frame.padded()


def from_socketcan(raw: bytes) -> Frame:
    """Read a 16-byte ``struct can_frame`` back into a Frame."""
    data = bytes(raw)
    if len(data) != SOCKETCAN_FRAME_BYTES:
        raise CanError("a can_frame is %d bytes, got %d" % (SOCKETCAN_FRAME_BYTES, len(data)))
    word = int.from_bytes(data[0:4], "little")
    extended = bool(word & EXTENDED_FLAG)
    identifier = word & ~EXTENDED_FLAG
    dlc = data[4]
    if dlc > MAX_DATA_BYTES:
        raise CanError("length code %d is more than a classic frame allows" % (dlc,))
    return Frame(arbitration_id=identifier, data=data[8:8 + dlc], extended=extended)
