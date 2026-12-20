# Production storage envelope

The prospective campaign and checkpoint roots are both on D:. The volume had **75.54 GiB** free and cleared the current 70 GiB floor at preflight. The temporary directory is on C: and had **21.71 GiB** free. Transition and checkpoint publication use the campaign volume, with same-volume staging and verified rename.

The conservative peak is **38.75 GiB** of additional D: space. It covers the native archive, two additional immutable bank versions, all candidate training archives, six donor and 27 candidate checkpoint bundles, two extra temporary bundles for publication and recovery, superseded prefixes, telemetry, independent receipts, provider responses and final evidence. The scientific pilot path retains scheduled candidate checkpoints. The model budgets roughly 0.96 GiB per bundle from a 948 MB uncompressed replay plus envelope and state allowances. File compression on the small synthetic probe is not a suitable sizing bound for a full H15 campaign.

Maintaining the unchanged 70 GiB guard through the conservative peak requires **108.75 GiB** at launch, **33.21 GiB** more than measured. Use a qualifying output volume with this headroom or verify a tighter production-scale peak that still maintains the guard. No files or host settings were changed for this assessment. [Storage calculation](DISK_REQUIREMENT_EVIDENCE.json)
