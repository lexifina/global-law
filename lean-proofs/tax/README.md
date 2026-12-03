# Tax

**The current tax models are [lexifina/lean-tax-models](https://github.com/lexifina/lean-tax-models), pinned here as
[lean-tax-models/](lean-tax-models): one kernel and 202 tax systems, every kind of tax, tax years 2026 onwards, with every
change in its history.** Use it for any current work.

## Archive

[archive/](archive/) keeps the earlier tax work in Lean, as a record. It is superseded by lean-tax-models and is not
maintained.

| Folder | What it was | Superseded by |
|---|---|---|
| [global-tax-full/](archive/global-tax-full/) | every OECD tax heading, 199 jurisdictions, tax year 2025 | lean-tax-models |
| [global-tax/](archive/global-tax/) | personal income tax on wages, 197 jurisdictions, tax year 2025 | lean-tax-models |
| [five-tax-systems/](archive/five-tax-systems/) | the US, French, UK, German and Japanese income taxes compared, 2025 | lean-tax-models |
| [france/](archive/france/) | the French income tax for income 2020 to 2025 (`FrTax`) | lean-tax-models (France) |
| [us-tax/](archive/us-tax/) | the 2025 US federal income tax for one household (`LegalProofs.USTax`), with the loophole searches and Tax Court proofs built on it | lean-tax-models (United States) |
| [us-code/](archive/us-code/) | the US Internal Revenue Code (`TaxCode`), 2025, with certificates for its drafting faults and the Tax Court rulings | lean-tax-models (United States) |
| [irs-audit/](archive/irs-audit/) | IRS guidance and the Tax Withholding Estimator checked against the Code, November 2026 | |
| [official-checks/](archive/official-checks/) | open-source government tax code checked against the statute, November 2026 | |

Drafting faults in tax law across countries: [lexifina/tax-code-search](https://github.com/lexifina/tax-code-search).
