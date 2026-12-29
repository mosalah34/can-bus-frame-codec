"""Build a CAN payload from named values, then read it back.

A made-up motor controller publishes one classic CAN frame, id 0x123, with five
signals described the way a device manual would describe them: a temperature with
a -40 offset, a speed scaled by 0.1, a three bit mode in big-endian order, a
signed current, and a counter.

The demo packs those values into the eight byte payload, prints the bytes, reads
them back out, and shows the 16 byte record Linux would hand to a program. Then it
shows two things being refused: a value outside a signal's range, and a standard
frame with an identifier too large for eleven bits.

The signal layout is invented for the demo. No bus is involved and nothing here
was captured from a vehicle.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from can_codec import (  # noqa: E402
    BIG,
    LITTLE,
    CanError,
    Frame,
    Signal,
    SignalError,
    pack,
    to_socketcan,
    unpack,
)

FRAME_ID = 0x123

SIGNALS = [
    Signal("temperature", 0, 8, LITTLE, offset=-40.0),
    Signal("speed", 8, 16, LITTLE, scale=0.1),
    Signal("mode", 31, 3, BIG),
    Signal("current", 35, 12, BIG, signed=True, scale=0.05),
    Signal("counter", 48, 8, LITTLE),
]

VALUES = {
    "temperature": 25.0,
    "speed": 250.0,
    "mode": 5,
    "current": -12.5,
    "counter": 200,
}


def main() -> None:
    print("frame 0x%X, five signals, 8 byte payload" % FRAME_ID)
    print()
    print("%-12s %-6s %-6s %-6s %-7s %-6s %8s"
          % ("signal", "start", "bits", "order", "signed", "scale", "value"))
    for signal in SIGNALS:
        print("%-12s %-6d %-6d %-6s %-7s %-6g %8s"
              % (signal.name, signal.start_bit, signal.length, signal.byte_order,
                 "yes" if signal.signed else "no", signal.scale, VALUES[signal.name]))

    payload = pack(SIGNALS, VALUES)
    print()
    print("payload  %s" % payload.hex(" ").upper())

    back = unpack(SIGNALS, payload)
    print()
    print("read back from the payload:")
    for signal in SIGNALS:
        print("  %-12s %8.2f" % (signal.name, back[signal.name]))

    frame = Frame(FRAME_ID, payload)
    record = to_socketcan(frame)
    print()
    print("frame    %r" % (frame,))
    print("record   %s" % record.hex(" ").upper())
    print("         %d bytes: id, length, three padding bytes, eight data bytes" % len(record))

    print()
    print("a value outside a signal's range:")
    try:
        pack(SIGNALS, dict(VALUES, temperature=300.0))
    except SignalError as exc:
        print("  refused: %s" % exc)

    print()
    print("a standard frame with a 29-bit identifier:")
    try:
        Frame(0x18FF50E5, payload)
    except CanError as exc:
        print("  refused: %s" % exc)


if __name__ == "__main__":
    main()
