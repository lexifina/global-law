<p>Mistakes in the law itself, from a reference to a section that no longer exists to a loophole nobody intended. This page is a directory: the explorers, the data and the proofs are linked below.</p>

<p>Every confirmed error, each counted once with its record, is now kept in the <a href="https://github.com/lexifina/global-law-compiler">global law compiler</a>, with the parser, the checks and the proofs. Search them at <a href="https://lexifina.com/errors">lexifina.com/errors</a>.</p>

<h2>Explore the errors</h2>

<table>
<tr><td><a href="https://lexifina.com/errors"><b>Every country</b></a></td><td>Every confirmed error in one list, to search and filter by country, kind and level, with downloads</td></tr>
<tr><td><a href="https://lexifina.com/errors?country=united-states"><b>United States</b></a></td><td>Every error found in US federal law, in its sentence, typed by kind and traced to the law that introduced it</td></tr>
<tr><td><a href="https://lexifina.com/watch/brazil-law-errors"><b>Brazil</b></a></td><td>The same for Brazilian federal law</td></tr>
<tr><td><a href="https://lexifina.com/watch/errors"><b>Every explorer</b></a></td><td>All of them, with the US states and Romania</td></tr>
<tr><td><a href="COUNTRIES.md"><b>Country by country</b></a></td><td>Each country repository's own <code>vulnerabilities/</code> folder, and which hold results so far</td></tr>
<tr><td><a href="data/"><b>All flags</b></a></td><td>CSV, JSON Lines and Parquet, by <a href="data/by_category.csv">category</a> and <a href="data/by_jurisdiction.csv">jurisdiction</a>, with the <a href="data/confirmed.csv">confirmed cases</a> and <a href="data/html/index.html">browsable pages</a></td></tr>
<tr><td><a href="https://github.com/lexifina/global-law-compiler"><b>Global law compiler</b></a></td><td>The parser, the checks and every confirmed error with its record and proof</td></tr>
<tr><td><a href="TAXONOMY.md"><b>Taxonomy</b></a></td><td>The kinds of legislative error and how each one is found</td></tr>
</table>

<h2>Proved in Lean</h2>

<p>A few of the mistakes, each stated as a theorem and checked by the Lean prover:</p>

<table>
<tr><th>Law</th><th>What the theorem says</th><th>Proof</th></tr>
<tr><td>Germany, weapons regulation (AWaffV § 34 no. 11)</td><td>From 1 September 2020, using a shut-down shooting range is banned and the only fine for it cannot apply.</td><td><a href="../lean-proofs/law/LegalProofs/Cases/AWaffV.lean#L52"><code>banned_but_unfineable</code></a></td></tr>
<tr><td>Germany, tax code (AO § 31b(3a))</td><td>On no date can a transfer of tax data rest on a defined recipient: the section that defines it was never enacted.</td><td><a href="../lean-proofs/law/LegalProofs/Cases/GwG50c.lean#L29"><code>transfer_never_valid</code></a></td></tr>
<tr><td>Brazil, labour code (CLT art. 413)</td><td>From 11 November 2017, no legal route is left to fine a failure to report minors' overtime.</td><td><a href="../lean-proofs/law/LegalProofs/Cases/CLT413.lean#L49"><code>no_notice_fine</code></a></td></tr>
<tr><td>Netherlands, criminal fines decree</td><td>For offences on 1 to 4 January 2022, the decree claims a €900,000 maximum but €870,000 binds.</td><td><a href="../lean-proofs/law/LegalProofs/Cases/NLFines.lean#L25"><code>first_four_days</code></a></td></tr>
<tr><td>United States, 1 CFR 602.1</td><td>Cites 5 U.S.C. 522a for the Privacy Act, which is 5 U.S.C. 552a; there is no section 522a.</td><td><a href="https://github.com/lexifina/lean-us-law/blob/main/UsLaw/Faults/Cfr/DanglingRef/F177.lean#L204"><code>f_514fea03eb3c</code></a></td></tr>
<tr><td>United States, 1 CFR 601.3</td><td>Cites 40 U.S.C. 8702(a)(1), but section 8702 has no subsection (a).</td><td><a href="https://github.com/lexifina/lean-us-law/blob/main/UsLaw/Faults/Cfr/DanglingRef/F159.lean#L195"><code>f_28ae35867ff3</code></a></td></tr>
</table>

<h2>More</h2>

<ul>
<li><a href="https://github.com/lexifina/global-law-compiler">global-law-compiler</a>: the world's law parsed, checked and formalised in one versioned system, with every confirmed error</li>
<li><a href="https://github.com/lexifina/lean-us-law">lean-us-law</a>: US federal and state law in force, in Lean 4, with every error typed and the proved ones checked by the prover</li>
<li><a href="https://github.com/lexifina/lean-brazil-law">lean-brazil-law</a>: Brazilian federal law in force, in Lean 4</li>
<li><a href="https://github.com/lexifina/lean-romania-law">lean-romania-law</a>: Romanian law in force, in Lean 4</li>
<li><a href="https://github.com/lexifina/lean-tax-models">lean-tax-models</a>: 202 tax systems in Lean 4</li>
<li><a href="https://github.com/lexifina/tax-code-search">tax-code-search</a>: drafting faults in tax law, country by country</li>
<li><a href="../lean-proofs/">Lean proofs in this repository</a>: the cases above, a certificate for every reference flag, and the US case law</li>
<li><a href="https://github.com/lexifina/awesome-formal-law">awesome-formal-law</a>: everyone else's projects that formalise law</li>
<li><a href="../monitoring/README.md#vulnerability-scan-off-by-default">Monitoring</a>: how new law could be checked for these mistakes as it arrives</li>
<li><a href="scripts/">Scripts</a>: the detectors, the review and the accuracy benchmark</li>
</ul>

<h2>FAQ</h2>

<p><b>Are these real loopholes?</b> They are drafting mistakes confirmed against official sources, but none has been tested in court; this is theoretical research.</p>

<p><b>How were they found?</b> Detectors read the git history of 107 national law corpora in this repository, the 74,000 flags were screened, and the strongest survivors were checked by hand against gazettes and consolidated texts.</p>

<p><b>Isn't a lot of this deliberate? Law is grey on purpose.</b> Often, yes. The detectors look for mechanical mistakes, not grey areas: a reference to a section that was repealed or renumbered, a fine that points at a deleted rule, a rule in force before it was published. Whether a gap is a mistake or a choice is a legal judgement, so every review gives a verdict, and most flags turn out to be lawful, cured, intended or errors in a corpus rather than defects in the law.</p>

<p><b>Courts read law by its purpose, history and case law. Isn't a check of the text alone dangerous?</b> Courts do read purpose, context and precedent, which is why each case lists the strongest objections and rates them, and why none is presented as settled. The cases shown are ones where that reading has least room, such as fines, which need an exact statutory basis. A flag is a prompt for a lawyer or a legislature to look, not legal advice. This repository also holds case law for many jurisdictions, so a flag can be checked against the decisions that apply it.</p>

<p><b>Doesn't version-controlled law already exist?</b> In places. legislation.gov.uk shows each UK act as it stood on any date, and the District of Columbia publishes its code on GitHub, where a resident once fixed a typo in the law with a pull request. Amending acts are already written as diffs ('insert ...', 'omit ...'). What is missing is coverage: the same versioned format for every jurisdiction, so the same checks run everywhere at once, and <code>git blame</code> shows which law wrote each word.</p>

<p><b>The law isn't software. Why apply software-style checks?</b> It isn't, and these checks do not try to prove a statute correct. They work like a linter: they catch the mechanical slips (references that point nowhere, impossible dates, amendments that could not be carried out) that drafters would fix if they saw them.</p>

<p><b>Who benefits, and will legislators ever adopt this?</b> It needs no one's adoption: published law is public, so anyone can run the checks. Finding these mistakes used to take legal training and time; publishing them puts pressure on legislatures to repair them, and lets everyone, not only well-advised insiders, see where the text fails.</p>

<p><b>Can I report a correction?</b> Yes: open an issue in this repository with the provision and an official source.</p>
