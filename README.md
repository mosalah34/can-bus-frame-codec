# can-bus-frame-codec

Pack values into a classic CAN payload and read them back out, and convert frames
to and from the 16-byte record Linux uses.

A CAN payload is eight bytes and a device manual describes each value in it by a
start bit, a length, a byte order, a scale and an offset. This package turns that
description into bytes and back, so a logger or a test can work with named values
instead of shifting bits by hand.

Pure Python, no dependencies, no socket, no bus.

## Frames

A classic CAN frame is an 11-bit identifier, or 29 bits in extended format, a
length of up to eight data bytes, and the bytes themselves.

```python
from can_codec import Frame, from_socketcan, to_socketcan

frame = Frame(0x123, b"\x41\xC4\x09\xA0\x0F\x06\xC8\x00")
print(frame)                       # Frame(id=0x123, dlc=8, data=41 C4 09 ...)

record = to_socketcan(frame)       # 16 bytes, struct can_frame
again = from_socketcan(record)     # back to the same frame
```

The SocketCAN layout is the identifier as a 32-bit little-endian word with the top
bit set for extended frames, one length byte, three padding bytes, then the eight
data bytes. An identifier too large for the format, or a payload over eight bytes,
raises `CanError` at construction rather than producing a frame a driver would
reject.

## Signals

```python
from can_codec import BIG, LITTLE, Signal, pack, unpack

signals = [
    Signal("temperature", 0, 8, LITTLE, offset=-40.0),
    Signal("speed", 8, 16, LITTLE, scale=0.1),
    Signal("mode", 31, 3, BIG),
]

payload = pack(signals, {"temperature": 25.0, "speed": 250.0, "mode": 5})
values = unpack(signals, payload)
```

Bit numbering follows the usual DBC convention: bits are numbered from the start
of the payload byte by byte, least significant bit first, so bit 0 is the low bit
of the first byte and bit 8 the low bit of the second.

- **Little-endian (Intel)** signals start at their least significant bit and run
  upwards.
- **Big-endian (Motorola)** signals start at their most significant bit and run
  downwards, wrapping to bit 7 of the next byte when they reach bit 0 of the
  current one.

Both appear in real device descriptions, often in the same frame, which is why
`byte_order` is per signal.

## API

| Call | Meaning |
| --- | --- |
| `Frame(arbitration_id, data=b"", extended=False)` | One classic frame. Validates the identifier and the length. |
| `frame.dlc`, `frame.padded()`, `frame.describe()` | Length code, zero padded payload, and a dictionary of the fields. |
| `to_socketcan(frame)`, `from_socketcan(raw)` | The 16-byte `struct can_frame` layout, both directions. |
| `Signal(name, start_bit, length, byte_order="little", signed=False, scale=1.0, offset=0.0)` | One value inside a payload. |
| `signal.minimum`, `signal.maximum` | The physical range the signal can carry. |
| `signal.raw_from_value(v)`, `signal.value_from_raw(r)` | The integer behind a value, and back. |
| `pack(signals, values, length=8)` | Build a payload from named values. |
| `unpack(signals, payload)` | Read named values back, in the order given. |
| `CanError`, `SignalError` | A bad frame, or a bad signal description or value. |

A value outside what the signal can carry raises `SignalError` with the allowed
range, instead of wrapping silently into a wrong number. The same goes for a
missing value, an unknown name, and a payload too short for the signals.

## Demo

`examples/demo.py` describes a made-up motor controller frame, id 0x123, with five
signals: a temperature with a -40 offset, a speed scaled by 0.1, a three bit mode
in big-endian order, a signed current and a counter. It packs them, prints the
bytes, reads them back, shows the SocketCAN record, and then shows a value and an
identifier being refused. The layout is invented for the demo; nothing was
captured from a vehicle.

```
python examples/demo.py
```

Output, identical on every run:

```
frame 0x123, five signals, 8 byte payload

signal       start  bits   order  signed  scale     value
temperature  0      8      little no      1          25.0
speed        8      16     little no      0.1       250.0
mode         31     3      big    no      1             5
current      35     12     big    yes     0.05      -12.5
counter      48     8      little no      1           200

payload  41 C4 09 A0 0F 06 C8 00

read back from the payload:
  temperature     25.00
  speed          250.00
  mode             5.00
  current        -12.50
  counter        200.00

frame    Frame(id=0x123, dlc=8, data=41 C4 09 A0 0F 06 C8 00)
record   23 01 00 00 08 00 00 00 41 C4 09 A0 0F 06 C8 00
         16 bytes: id, length, three padding bytes, eight data bytes

a value outside a signal's range:
  refused: value 300.0 is outside (-40.0, 215.0) for signal 'temperature' (raw 340, allowed 0..255)

a standard frame with a 29-bit identifier:
  refused: arbitration_id 0x18FF50E5 does not fit in a standard frame
```

## Tests

```
python -m pytest
```

33 tests: identifier limits for both formats, payload length limits, the
SocketCAN layout in both directions including the extended flag, signal
validation, signed and unsigned ranges, scale and offset, little-endian and
big-endian placement against hand-checked bytes, round trips for single signals
and for a whole frame of mixed orders, and the failure paths (value out of range,
missing value, unknown name, payload too short).

## Notes and limits

- Classic CAN only. CAN FD frames carry up to 64 bytes with a different length
  encoding and are not handled.
- The bit numbering is the DBC convention described above. A vendor that numbers
  bits differently will need its start bits translated before they are used here;
  check the first frame by hand against the manual.
- `pack` and `unpack` take the signal list, not a parsed DBC file. Reading `.dbc`
  files is out of scope.
- Nothing here opens a socket or touches a bus. Feeding frames to and from a
  SocketCAN interface, a USB adapter or a microcontroller is left to the caller.
- The demo layout and values are invented. Nothing here has been run against a
  vehicle or a real bus; the code is arithmetic and byte packing, so it behaves
  the same anywhere Python runs, but it has been exercised on a desktop only.
