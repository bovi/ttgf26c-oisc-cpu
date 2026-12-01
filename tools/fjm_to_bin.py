"""Convert an assembled 16-bit FlipJump memory image to flat SPI RAM bytes."""
import argparse
from pathlib import Path

from flipjump.fjm.fjm_reader import Reader


def flat_image(source):
    image = Reader(source)
    if image.memory_width != 16:
        raise ValueError("assemble with -w 16 for this CPU")
    image.assert_runnable()
    end = max(s.segment_start + s.segment_length for s in image.memory_segments)
    if end > 4096:
        raise ValueError("program exceeds the 8 KiB address space")
    data = bytearray(2 * end)
    for address, value in image.get_memory().items():
        data[2 * address:2 * address + 2] = value.to_bytes(2, "little")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_bytes(flat_image(args.source))
