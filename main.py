"""Fast run-length encoder using a big-integer boundary trick.

The input (up to 900,000 lowercase letters) is loaded as one little-endian
big integer. XOR-ing it with itself shifted by one byte compares every
adjacent pair of letters in a single C-speed bigint pass: a zero byte in
the result marks a position where two neighbouring letters are equal.
From that equality mask, run lengths come from splitting on run
boundaries, the first letter of each run is masked out of the original
integer, and letter/count pairs are laid out with bytearray slice
assignment. Counts of 10 or more get a placeholder digit first and are
then spliced in as decimal strings, so the common single-digit case
never leaves bulk byte operations.
"""

import os
from itertools import repeat

# Translation tables (256 bytes each), built once at import time from
# literal pieces so startup does no per-byte Python work.
# EQ / INV: 0 -> 1, everything else -> 0. Used both to turn XOR results
# into an equality mask and to invert that mask into a run-start mask.
EQ = b"\x01" + bytes(255)
INV = EQ
# FF: 1 -> 255, everything else -> 0. Expands a run-start mask into a
# byte mask suitable for AND-ing against the input integer.
FF = b"\x00\xff" + bytes(254)
# DIGCAP: run_length - 1 -> ASCII digit of the count, capped at '9'
# ('1'..'9' for indices 0..8, then '9' for every larger index). Counts
# >= 10 therefore carry a placeholder '9' that is replaced later.
DIGCAP = bytes(range(49, 58)) + b"9" * 247
# MARK: 1 exactly where run_length - 1 >= 9, i.e. where the count needs
# more than one digit.
MARK = bytes(9) + b"\x01" * 247


def encode(data):
    """Return the run-length encoding of *data* as bytes."""
    n = len(data)
    if n == 0:
        return b""

    # Boundary detection: y[i] = data[i] ^ data[i + 1] for i < n - 1,
    # so y[i] == 0 exactly where a run continues.
    x = int.from_bytes(data, "little")
    y = (x ^ (x >> 8)).to_bytes(n, "little")

    # m[i] = 1 if data[i] == data[i + 1], else 0 (run boundary after i).
    m = y[:-1].translate(EQ)

    # Splitting the mask on boundaries gives one chunk per run whose
    # length is run_length - 1.
    lengths = list(map(len, m.split(b"\x00")))

    # Run-start mask: position 0 always starts a run; position i > 0
    # starts one exactly where the previous pair differed.
    s = b"\x01" + m.translate(INV)
    ff = s.translate(FF)
    # Keep only the first letter of each run, dropping the zero bytes.
    letters = (x & int.from_bytes(ff, "little")).to_bytes(n, "little")
    letters = letters.translate(None, b"\x00")

    # Interleave letters and placeholder digits: L d L d L d ...
    out = bytearray(2 * len(lengths))
    out[0::2] = letters
    if max(lengths) <= 255:
        lb = bytes(lengths)
    else:
        lb = bytes(map(min, lengths, repeat(255)))
    out[1::2] = lb.translate(DIGCAP)

    # Splice in the real decimal counts wherever the count is >= 10.
    marker = lb.translate(MARK)
    p = marker.find(b"\x01")
    if p < 0:
        return bytes(out)
    pieces = []
    prev = 0
    while p >= 0:
        pieces.append(out[prev : 2 * p + 1])
        pieces.append(str(lengths[p] + 1).encode())
        prev = 2 * p + 2
        p = marker.find(b"\x01", p + 1)
    pieces.append(out[prev:])
    return b"".join(pieces)


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"

    names = os.listdir(input_dir)
    name = next((entry for entry in names if entry.endswith(".in")), names[0])

    with open(os.path.join(input_dir, name), "rb") as f:
        data = f.read().rstrip(b"\r\n")

    result = encode(data)

    out_name = os.path.splitext(name)[0] + ".out"
    out_path = os.path.join(output_dir, out_name)
    try:
        with open(out_path, "wb") as f:
            f.write(result)
    except FileNotFoundError:
        os.makedirs(output_dir, exist_ok=True)
        with open(out_path, "wb") as f:
            f.write(result)


if __name__ == "__main__":
    main()
