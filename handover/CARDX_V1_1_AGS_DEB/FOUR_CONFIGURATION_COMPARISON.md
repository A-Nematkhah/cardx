# Four H15 configurations

| Arm | Sealed AGS setting | Sealed DEB setting | Generation policy | Shared experience |
| --- | --- | --- | --- | --- |
| A | Omitted | Omitted | Fixed, subject to existing gates | Frozen native |
| B | AGS_V1 | Omitted | Adaptive, up to three | Frozen native |
| C | Omitted | DEB_V1 | Fixed, subject to existing gates | Native v1, refresh before continuing |
| D | AGS_V1 | DEB_V1 | Adaptive, up to three | Native v1, refresh before continuing |

All four arms ran through the coordinator using deterministic H15 backends and mock provider envelopes. B stopped after Gen1 in a high-clean fixture. D stopped after Gen2 in its target fixture, leaving v2 as the last bank. C completed three generations and advanced each version. The control and a non-attaining B case both reached the three-generation limit. These fixtures assert wiring and recovery. Their timings and mock scores cannot estimate treatment effects.
