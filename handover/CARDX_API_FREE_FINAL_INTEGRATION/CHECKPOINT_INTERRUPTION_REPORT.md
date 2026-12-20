# Checkpoint interruption

Fault injection used disposable copies of the previous qualified H15 smoke donor's 400- and 800-step checkpoints. Each isolated child deliberately exited with status 73. The original source bundle was verified unchanged.

| Injected fault | Recovery behavior | Recovered cursor |
|---|---|---:|
| Exit inside serialization | Incomplete unpublished bundle retained for diagnostics and excluded from recovery | 400 |
| Exit after complete bundle publication before durable link update | Verified bundle promoted and linked | 800 |
| Corrupt bundle visible under final name | Integrity failure returned and previous durable link retained | 400 |

Recovery checked SAC optimizer state and parameters, decompressed replay payload SHA-256, authorization reuse rejection and budget journal reconciliation. These checks charged zero physical interactions. They used bounded streaming verification for replay bytes. Full-sized replay restoration remains part of memory qualification. The physical integration smoke separately exercised small-state restoration and reconstruction. A fresh donor acquisition after sealing and a retry of the original authorization were disallowed in these paths.

Earlier harness attempts uncovered fixture/API mismatches. The completed run used the actual SAC model loader and streamed replay verification. It did not simulate an OS reboot, storage controller failure or power loss.

[Fault receipt](VERIFICATION_EVIDENCE.json)
