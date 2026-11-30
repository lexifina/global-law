# Freshness: is it true right now?

Law changes after a corpus is built. Every corpus here records when it was last checked against its official source,
so an answer about today's law can say how current it is.

<!-- freshness-summary -->
**389 of 991 corpora current** on 2026-11-30: 17.2% checked against their official source in the last 7 days, 79.1% in the last 30.

| | Corpora | Current | Pending a change | Stale | Unverified | Checked in 7 days |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 991 | 389 | 276 | 316 | 9 | 17.2% |
| National | 383 | 3 | 132 | 242 | 5 | 3.7% |
| Subnational | 608 | 386 | 144 | 74 | 4 | 25.7% |

National law longest since a check: `armenia/national/acts` (2026-10-28), `azerbaijan/national/acts` (2026-10-28), `china/national/acts` (2026-10-28), `fiji/national/acts` (2026-10-28), `georgia/national/acts` (2026-10-28), `mauritius/national/acts` (2026-10-28).

Never checked: `bangladesh/national/acts`, `pakistan/national/acts`, `switzerland/bund/acts`, `tuvalu/national/acts`, `united-states/district-of-columbia/statutes`, `united-states/indiana/statutes`, `united-states/new-jersey/statutes`, `united-states/utah/statutes` and 1 more.
<!-- /freshness-summary -->

## Check one

```
python tools/freshness.py united-states/federal/usc                  a corpus: status, last check, official source
python tools/freshness.py <corpus>/<path to a provision>             a provision: its act's own row, where published
python tools/freshness.py --stale                                    every corpus past its threshold
```

The MCP server does this for you: when the date asked is on or after a corpus's last check, `read_law` ends with a note
such as "united-states/federal/usc: stale, last checked against its official source on 2026-10-27 (10 days ago); later
changes may be missing".

## What the statuses mean

| Status | Meaning | What to do |
| --- | --- | --- |
| `current` | checked within its threshold, and its newest commit is pinned here | rely on it as far as any consolidated text goes |
| `pending-change` | the corpus has a newer commit than the one pinned here | read the corpus's own repository, or wait for the next pass |
| `stale` | not checked within its threshold (7 days for national law, 30 for sub-national) | confirm against the official source |
| `unverified` | never checked against its source after it was built | confirm against the official source |
| `source-unavailable` | due for a check, but the official source is not answering | confirm once the source is back |

`last_verified` is the day of the last check (`act-checks`: every act checked, as
[Romania](https://github.com/lexifina/romania-law#how-current-is-it) does; `source-retrieval`: the day the build read
the source; `stated`: the day the corpus states). Rows: [data/freshness.tsv](data/freshness.tsv); totals:
[data/freshness.json](data/freshness.json). Only each country's official publication has legal force.

To replace build dates with daily checks, each corpus can watch its official source for changes: see
[WATCHING.md](WATCHING.md).
