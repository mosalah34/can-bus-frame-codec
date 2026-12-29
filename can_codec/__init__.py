"""CAN bus frames and payload signals.

``Frame`` is one classic CAN frame, ``to_socketcan`` and ``from_socketcan`` move
between it and the 16-byte layout Linux uses. ``Signal`` describes one value
inside the payload, ``pack`` writes named values into a payload and ``unpack``
reads them back out, with little-endian (Intel) and big-endian (Motorola) bit
orders.

Pure Python, no dependencies, no bus or socket.
"""

from .frame import (
    EXTENDED_FLAG,
    MAX_DATA_BYTES,
    MAX_EXTENDED_ID,
    MAX_STANDARD_ID,
    SOCKETCAN_FRAME_BYTES,
    CanError,
    Frame,
    from_socketcan,
    to_socketcan,
)
from .signals import BIG, LITTLE, Signal, SignalError, pack, unpack

__all__ = [
    "BIG",
    "EXTENDED_FLAG",
    "LITTLE",
    "MAX_DATA_BYTES",
    "MAX_EXTENDED_ID",
    "MAX_STANDARD_ID",
    "SOCKETCAN_FRAME_BYTES",
    "CanError",
    "Frame",
    "Signal",
    "SignalError",
    "from_socketcan",
    "pack",
    "to_socketcan",
    "unpack",
]

__version__ = "0.1.0"
