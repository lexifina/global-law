# Data: "Formalizing the US tax code"

Inputs and outputs of the US Code work. Paths in commands are from `lean-proofs/`.

- `drafting/` — the Title 26 drafting checks (OLRC release point 119-138):
  - `findings.csv` / `findings.json`: what the Lean checker (`tax/archive/us-code/TaxCode/Main.lean`) reports;
  - `triage.csv` / `triage_summary.json`: each finding classed as confirmed, intended or false alarm, with the reason and
    what was meant. The 138 confirmed faults have kernel-checked certificates in `tax/archive/us-code/TaxCode/Certs/`;
  - `blame.csv`: the law that wrote each finding's words, from the `lexifina/united-states-law` history (Title 26 from
    the Internal Revenue Code of 1986);
  - `summary.json`: counts.
  - Regenerate: `tools/taxcode/parse_uslm.py` on the OLRC XML, then `lake env lean --run tax/archive/us-code/TaxCode/Main.lean`, then
    `tools/taxcode/report.py`, `tools/taxcode/blame.py`, `tools/taxcode/certs.py`.
- `differential/` — the 2025 model against other calculators:
  - `h2000.json` (2,000 common households) and `x3000.json` (3,000 harder ones), from `tools/taxcode/diff/gen_households.py`;
  - outputs of the Lean model (`lean*`), PolicyEngine-US (`pe*`), Tax-Calculator (`tc*`) and UsTaxes (`ut2000.json`);
  - `rep*.json` and `summary_*.txt`: the comparison (`tools/taxcode/diff/compare.py`). See `tools/taxcode/diff/RESULTS.md`.
