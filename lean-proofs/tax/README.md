# Tax work in Lean

**The current tax models are in [lexifina/lean-tax-models](https://github.com/lexifina/lean-tax-models)** (202 tax systems, every kind of tax, 2026 onwards).
This folder holds the earlier and the US and French work.

| Folder | What it holds |
|---|---|
| [us-code/](us-code/) | the US Internal Revenue Code in Lean (`TaxCode`), with kernel-checked certificates for its confirmed drafting faults, its data (`data/`) and the Tax Court rulings recreated with it (`tax-court/`); the US tax and Tax Court proofs in [../law/LegalProofs/USTax/](../law/LegalProofs/USTax/) build on it |
| [france/](france/) | the French income tax for income 2020 to 2025 (`FrTax`), checked against the DGFiP's own program, with its data (`data/`) |
| [global-tax/](global-tax/) | personal income tax on wages, 197 jurisdictions, tax year 2025 |
| [global-tax-full/](global-tax-full/) | every OECD tax heading, 199 jurisdictions, tax year 2025 |
| [five-tax-systems/](five-tax-systems/) | the US, French, UK, German and Japanese income taxes compared, 2025 |
| [irs-audit/](irs-audit/) | IRS guidance and the Tax Withholding Estimator checked against the Code |
| [official-checks/](official-checks/) | open-source government tax code checked against the statute |

## Related repositories

| Repository | What it holds |
|---|---|
| [lexifina/lean-tax-models](https://github.com/lexifina/lean-tax-models) | the current Lean 4 models: one kernel and 202 tax systems, every kind of tax, tax years 2026 onwards, with every change in its history. It supersedes `global-tax/`, `global-tax-full/`, `five-tax-systems/` and `france/` here, which stay as the 2025 record |
| [lexifina/tax-code-search](https://github.com/lexifina/tax-code-search) | drafting faults in tax law across countries: the laws searched and every finding |
