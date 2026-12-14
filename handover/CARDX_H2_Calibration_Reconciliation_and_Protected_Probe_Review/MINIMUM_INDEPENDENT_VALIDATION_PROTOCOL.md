# Minimum Independent Validation Protocol

## Goal

Prospective comparison (not another uniform calibration) of:

1. Shared PPT @ 50k with protected probe  
2. Shared PPT @ 50k without probe  
3. Shared 100k Top-2  
4. Shared Uniform Full (reference)

## Design rules

- **New reward panel** (not A/B/C/E calibration panel).
- **Independent training seed configuration**.
- Prefer checking whether **one independent full-curve panel** can support multiple valid retrospective comparisons before expensive live scheduler races.
- Mode B remains **NOT_EXECUTED**.
- Do **not** auto-qualify 50k or 100k from the present panel alone.
- Keep this four-recipient research calibration distinct from any later 3-candidate LLM reward-generation operational pipeline.

## Stop

No execution in this package. Finish at scientific review of probe/replay evidence.
