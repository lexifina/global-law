# Credits

People whose reports fixed this repository or the law it holds, with the issues they opened. Each is credited by a commit of their own, dated when they reported.

- **awfm9**: law.py read dates through pins the 29/10 cleaning orphaned (Portugal read as repealed) ([#2](https://github.com/lexifina/global-law/issues/2)); shallow clones gave wrong dated answers instead of an error ([#3](https://github.com/lexifina/global-law/issues/3))
- **richardnorthcott**: search_law failed for every jurisdiction when any corpus pin was unreadable ([#7](https://github.com/lexifina/global-law/issues/7))
- **tymrtn**: Spain: provisions of a repealed norm read as in force ([#8](https://github.com/lexifina/global-law/issues/8)); resolve_citations and what_else_changes found no Spanish citations ([#9](https://github.com/lexifina/global-law/issues/9)); find_provision returned the wrong files for Spanish article numbers ([#10](https://github.com/lexifina/global-law/issues/10)); partial checkouts: list_jurisdictions and find_provision failed ([#11](https://github.com/lexifina/global-law/issues/11)); Spain: two amendments in force on the same day collapsed into one ([#12](https://github.com/lexifina/global-law/issues/12))
- **appleoppa**: China: several acts started at a later amendment instead of their adoption ([#17](https://github.com/lexifina/global-law/issues/17))
- **jutas**: the MCP server no longer started on Python 3.9 and 3.10 ([#25](https://github.com/lexifina/global-law/issues/25))
- **HearthCore**: the checks had never passed, and 9 tests failed in a fresh clone ([#30](https://github.com/lexifina/global-law/issues/30))
- **muuvmuuv**: the local server timed out on Germany's 6.1 million files ([#37](https://github.com/lexifina/global-law/issues/37))
- **nickmimic**: find_provision resolved a CFR citation with a subsection to an unrelated provision ([#39](https://github.com/lexifina/global-law/issues/39))
- **DUCKJAIII**: Hong Kong: only superseded versions were read, leaving out 2,911 current consolidations ([#44](https://github.com/lexifina/global-law/issues/44))
- **YinkaiYu** ([Lean CN Law](https://github.com/lean-cn-law)): China: two 2026-08-15 repeals unmarked and five effective dates wrong, found against the NPC catalogue ([china-law#1](https://github.com/lexifina/china-law/issues/1))
