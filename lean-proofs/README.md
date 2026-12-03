# Lean proofs

Lean 4 proofs and models behind global-law.

```sh
cd lean-proofs
lake build                                          # the proofs about law (LegalProofs)
lake build TaxCode FrTax IrsAudit TaxCourtPenalties  # the tax models and audits
lake env lean law/Axioms.lean                       # the axioms each headline theorem uses
```

| Folder | What it holds |
|---|---|
| [law/](law/) | proofs about law in general (dead and phantom references, rules before publication, empty periods), and the US tax and case-law proofs |
| [caselaw/](caselaw/) | US case law: the doctrine of precedent run over the US decisions |
| **[lean-tax-models](https://github.com/lexifina/lean-tax-models)** (separate repository) | **the current tax models: 202 tax systems, every kind of tax, 2026 onwards** |
| [tax-code-search](https://github.com/lexifina/tax-code-search) (separate repository) | drafting faults in tax law across countries |
| [tax/](tax/) | the US Code and French income tax models, the 2025 global tax models, the IRS audit and checks of official tax code |
| [tools/](tools/) | scripts that generate, run and report |
| [media/](media/) | films and interactive pictures |
