"""Packing values into a CAN payload and reading them back out.

A payload is eight bytes, and a device's documentation describes each value by a
start bit, a length, a byte order, a scale and an offset. ``Signal`` holds that
description; ``pack`` writes values into a payload and ``unpack`` reads them back.

Bit numbering follows the usual DBC convention. Bits are numbered from the start
of the payload, byte by byte, least significant bit first: bit 0 is the low bit of
the first byte, bit 8 the low bit of the second, and so on.

For a little-endian (Intel) signal the start bit is the least significant bit of
the value, and the value's bits run upwards from there. For a big-endian
(Motorola) signal the start bit is the most significant bit of the value, and the
value runs downwards, wrapping to bit 7 of the next byte when it reaches bit 0 of
the current one. Both orders appear in real device descriptions, often in the same
frame.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Mapping, Sequence

from .frame import MAX_DATA_BYTES, CanError

LITTLE = "little"
BIG = "big"


class SignalError(CanError):
    """Raised for an invalid signal description or a value that does not fit."""


def _bit_positions(start_bit: int, length: int, byte_order: str) -> Sequence[int]:
    """The payload bit each value bit occupies, most significant first."""
    if byte_order == LITTLE:
        return [start_bit + i for i in range(length - 1, -1, -1)]
    if byte_order == BIG:
        positions = []
        bit = start_bit
        for _ in range(length):
            positions.append(bit)
            if bit % 8 == 0:
                bit += 15
            else:
                bit -= 1
        return positions
    raise SignalError("byte_order must be 'little' or 'big', got %r" % (byte_order,))


@dataclass(frozen=True)
class Signal:
    """One value inside a payload."""

    name: str
    start_bit: int
    length: int
    byte_order: str = LITTLE
    signed: bool = False
    scale: float = 1.0
    offset: float = 0.0

    def __post_init__(self) -> None:
        if not self.name:
            raise SignalError("a signal needs a name")
        if not isinstance(self.start_bit, int) or self.start_bit < 0:
            raise SignalError("start_bit must be a non-negative integer")
        if not isinstance(self.length, int) or self.length < 1:
            raise SignalError("length must be a positive integer")
        if self.length > 64:
            raise SignalError("length above 64 bits is not supported")
        if self.byte_order not in (LITTLE, BIG):
            raise SignalError("byte_order must be 'little' or 'big', got %r" % (self.byte_order,))
        if self.scale == 0:
            raise SignalError("scale must not be zero")
        positions = _bit_positions(self.start_bit, self.length, self.byte_order)
        if max(positions) >= MAX_DATA_BYTES * 8:
            raise SignalError(
                "signal %r runs past the end of an 8 byte payload" % (self.name,)
            )

    @property
    def minimum_raw(self) -> int:
        return -(1 << (self.length - 1)) if self.signed else 0

    @property
    def maximum_raw(self) -> int:
        if self.signed:
            return (1 << (self.length - 1)) - 1
        return (1 << self.length) - 1

    @property
    def minimum(self) -> float:
        return self.minimum_raw * self.scale + self.offset

    @property
    def maximum(self) -> float:
        return self.maximum_raw * self.scale + self.offset

    def raw_from_value(self, value: float) -> int:
        """The integer this signal would carry for ``value``."""
        raw = int(round((float(value) - self.offset) / self.scale))
        if not self.minimum_raw <= raw <= self.maximum_raw:
            raise SignalError(
                "value %r is outside %r for signal %r (raw %d, allowed %d..%d)"
                % (value, (self.minimum, self.maximum), self.name, raw,
                   self.minimum_raw, self.maximum_raw)
            )
        return raw

    def value_from_raw(self, raw: int) -> float:
        if self.signed and raw >= (1 << (self.length - 1)):
            raw -= 1 << self.length
        return raw * self.scale + self.offset

    def __repr__(self) -> str:
        return "Signal(%r, start=%d, len=%d, %s%s)" % (
            self.name,
            self.start_bit,
            self.length,
            self.byte_order,
            ", signed" if self.signed else "",
        )


def pack(signals: Iterable[Signal], values: Mapping[str, float], length: int = MAX_DATA_BYTES) -> bytes:
    """Build a payload from named values.

    Every signal must have a value. A payload is returned at the requested
    ``length``, zero filled where no signal writes.
    """
    if not 0 <= length <= MAX_DATA_BYTES:
        raise SignalError("payload length must be 0..%d" % (MAX_DATA_BYTES,))
    bits = [0] * (length * 8)
    wanted = set()
    for signal in signals:
        wanted.add(signal.name)
        if signal.name not in values:
            raise SignalError("no value given for signal %r" % (signal.name,))
        raw = signal.raw_from_value(values[signal.name])
        for position, bit in zip(_bit_positions(signal.start_bit, signal.length, signal.byte_order),
                                 _bits_of(raw, signal.length)):
            if position >= length * 8:
                raise SignalError(
                    "signal %r does not fit in a %d byte payload" % (signal.name, length)
                )
            bits[position] = bit
    extra = set(values) - wanted
    if extra:
        raise SignalError("no signal named %s" % (", ".join(sorted(extra)),))
    payload = bytearray(length)
    for position, bit in enumerate(bits):
        if bit:
            payload[position // 8] |= 1 << (position % 8)
    return bytes(payload)


def unpack(signals: Iterable[Signal], payload: bytes) -> Dict[str, Any]:
    """Read named values out of a payload, in the order the signals are given."""
    data = bytes(payload)
    if len(data) > MAX_DATA_BYTES:
        raise SignalError("a classic CAN payload is at most %d bytes" % (MAX_DATA_BYTES,))
    bits = []
    for byte in data:
        for index in range(8):
            bits.append((byte >> index) & 1)
    result = {}
    for signal in signals:
        raw = 0
        for position in _bit_positions(signal.start_bit, signal.length, signal.byte_order):
            if position >= len(bits):
                raise SignalError(
                    "signal %r runs past the end of a %d byte payload" % (signal.name, len(data))
                )
            raw = (raw << 1) | bits[position]
        result[signal.name] = signal.value_from_raw(raw)
    return result


def _bits_of(raw: int, length: int) -> Sequence[int]:
    return [(raw >> i) & 1 for i in range(length - 1, -1, -1)]
