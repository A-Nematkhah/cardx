# SHARED_PPT_V1 Algorithm Specification

## Six-candidate reference
- Donor 300k isolated (or existing sealed donor)
- 5 recipients screen at 50k shared 0.5
- Advance top-2 + optional 3rd probe to 100k
- Finalists 2 continue 100k→300k without reshuffle
- Final Task A compares valid H policies (donor + finalists)

Planned train: 1100000 vs uniform 1800000 (nominal reduction 0.388889).

## SHARED_PPT_NO_PROBE_V1
Same without probe; planned train 1050000 (reduction 0.416667).

Priority at common fidelity: `(unsafe>2, max(0,unsafe-2), -clean, unsafe, ordinal)`.
