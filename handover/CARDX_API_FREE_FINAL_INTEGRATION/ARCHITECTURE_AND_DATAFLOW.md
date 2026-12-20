# Architecture and data flow

```mermaid
flowchart LR
  G[Sealed campaign grant] --> D[Native campaign donor]
  D --> B[Frozen H15 training bank]
  G --> P[Gen1 H4 prompt or Gen2 and Gen3 V2 prompt]
  P --> Q[Durable provider or local fixture capture]
  Q --> V[V2 role and edit validation]
  V --> H[Canonical H4 admission]
  H --> S[Thin-3 serial SAC workers]
  B --> S
  S --> E[Receipt-bound development evaluation]
  E --> M[Allowlisted cumulative development memory]
  M --> P
  S --> C[Identity-bound checkpoint and ledgers]
```

Independent verification follows the existing H2 final gate and is omitted from the return path into memory. Canonical evaluation events and scalar reward diagnostics are reduced per episode. Neither diagnostic tuples nor evaluation trajectories enter the frozen training bank. Invalid and abstained slots remain in raw capture and admission evidence. An empty eligible set ends that campaign with existing abstention semantics.

The integrated production option uses H15, an internal 300k Native SAC donor, bank freeze before candidate work, H1 at 0.5, canonical H4, and Thin-3 at the original 50k/100k/300k candidate milestones. Three generations and three slots are fixed. H3, H5 and adaptive stopping are disabled. The metadata path binds environment, source, reward, donor and dataset roles. The physical diagnostic uses separate smoke policies, source-bound grants, budgets and artifact namespaces.
