# Strategy

## Approach

Load the input as one little-endian big integer and XOR it with itself
shifted by one byte. Every adjacent pair of letters is compared in that
single bigint pass: a zero byte in the result means the two neighbours
are equal, so a run continues there. A 256-byte translation table turns
the XOR result into a 0/1 equality mask, and splitting that mask on its
zero bytes yields one chunk per run whose length is `run_length - 1`.

The first letter of each run is recovered by masking the original
integer with a run-start mask (position 0, plus every position whose
predecessor differed) expanded to `0xff` bytes, then deleting the zero
bytes. Letters and count digits are interleaved into a pre-sized
`bytearray` with strided slice assignment (`out[0::2]`, `out[1::2]`).

## Benchmark reasoning

- A per-letter Python loop pays interpreter cost for every one of up to
  900,000 input bytes. The bigint XOR, `bytes.translate`, `bytes.split`,
  and strided slice assignment all run as C loops over the whole buffer,
  so the only Python-level iteration left is over multi-digit counts.
- Counts are first written as a single placeholder digit via a capped
  digit translation table (`'1'`..`'9'`). When every count is a single
  digit — the common case for varied input — the interleaved buffer is
  already the final answer and no string formatting happens at all.
- For counts of 10 or more, a marker table flags those runs and
  `bytes.find` walks only the flagged positions. The output is assembled
  from untouched slices of the placeholder buffer joined with the real
  decimal count strings, so the copying stays in C and the number of
  pieces is proportional to the number of long runs, not the input size.
- Run lengths above 255 are capped at 255 in the byte view of the
  lengths (the true values remain in the list for the splice step), so
  `bytes(lengths)` never overflows on a single huge run.
- Imports are kept to `os` plus `itertools.repeat`, tables are built
  from literal byte pieces at import time, and the output directory is
  created only if the first write attempt fails — all to keep fixed
  startup overhead as low as possible.

## Edge cases

- Empty input produces empty output.
- A single letter produces that letter followed by `1` (the equality
  mask is empty and the split yields one zero-length chunk).
- A single long run (up to 900,000 identical letters) produces one
  letter and the full decimal count, via the capped-length path.
- Counts of exactly 9 stay on the placeholder path; counts of 10, 99,
  and 100 are spliced in as two- and three-digit strings at the right
  offsets, including when a long run is the first or last run.
- Trailing CR/LF is stripped from the input; the output is written
  without a trailing newline.
