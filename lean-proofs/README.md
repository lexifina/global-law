# Lean proofs

Lean 4 proofs and models behind global-law.

```sh
cd lean-proofs
lake build                                          # the proofs about law (LegalProofs)
lake build USTax TaxCode FrTax IrsAudit TaxCourtPenalties  # the archived tax models and audits
lake env lean law/Axioms.lean                       # the axioms each headline theorem uses
```

| Folder | What it holds |
|---|---|
| [law/](law/) | proofs about law in general (dead and phantom references, rules before publication, empty periods), and the US case-law proofs |
| [caselaw/](caselaw/) | US case law: the doctrine of precedent run over the US decisions |
| **[tax/lean-tax-models](https://github.com/lexifina/lean-tax-models)** (pinned repository) | **the current tax models: 202 tax systems, every kind of tax, 2026 onwards** |
| [tax-code-search](https://github.com/lexifina/tax-code-search) (separate repository) | drafting faults in tax law across countries |
| [tax/](tax/) | archive of the earlier tax work (2025 models, the US Code and French models, the IRS audit); superseded by lean-tax-models |
| [tools/](tools/) | scripts that generate, run and report |
| [media/](media/) | films and interactive pictures |
