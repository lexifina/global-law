# Local performance and checks

<picture>
<source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
<img alt="How long each command took on a local clone across 16 corpora on 4 November 2026: most commands answer in under a second, well inside their budgets" src="chart-light.svg" width="880">
</picture>

A one-time, general indicator of how fast the tools answer on your own clone, and what they were checked for. It is
not a record to compare over time: timings depend on the machine, its load and the corpora checked out. The hosted
service ([global-law.lexifina.com](https://lexifina.com/api/global-law)) keeps warm caches and text snapshots, so it
answers faster than a fresh clone, text searches especially.

## What to expect on your own machine

From a light run on 15 November 2026 (three small corpora, Antigua and Barbuda, Lazio and New Zealand, one try of
each command on a busy Windows machine) and a fuller run on 4 November 2026 (16 corpora, Romania, Czechia and the US
Code among them):

| What | Typical time |
|---|---|
| A provision on a date, its history, a diff (`show`, `log`, `diff`) | under 1 s |
| The law behind each line (`blame`) | under 1 s |
| The law behind each word (`words`) | under 1 s; 2 to 3 s on long Czech acts |
| The first read of a corpus (its index is built once) | under 1 s for small corpora; 3 to 9 s for the largest |
| `world` and `laws` over every corpus checked out | about 1 s for 3 corpora, 4 s for 16 |
| Germany's federal acts (6.1 million files, 6.5 million commits), 4 December 2026: `read_law`, `provision_history`, `law_details` | under 5 s once the server has made the corpus's tables (in the background, once per pin) |
| A text search of a folder in it (`germany/bund/acts/bund`, 209,000 files) | about 20 s |
| A text search of all of it | 60 s, read in part (see below) |

Times include starting Python and git. The tools search with a deliberately lightweight set of native `git` commands
(`git grep` over the pinned commit, no index of their own). That reads a folder of up to about a million files within
a call. Past that, a search stops in time and answers with what it read: it reads the folders of fewer files first, so
the law is read before the papers beside it, and the answer names where it stopped and what it did not read
(`law_read_in_part`). Germany's federal acts hold 2.8 million Bundestag papers and 2.4 million municipal ones, which a
search of the whole corpus never reaches in a call.

For a corpus that large (5 million commits or more), a search index built locally is by far the most effective way to
search it: the server takes one as `search_index` ([MCP.md](../MCP.md) gives the contract), and with it a search reads
only the files a page needs. Build one yourself, or wait for the improved self-hosting rollout, which will support
one. The hosted service keeps such an index, which is why it answers text searches fastest.

## Files

- `index.html`: the full record of the runs, the checks and what each deep test found. Download it and open it in a
  browser; it needs no network.
- `bench.py`: measures this clone. It times reading each corpus and `show`, `log`, `blame`, `words`, `diff`, `world`
  and `laws` on fixed provisions, and checks that today's text equals the pinned file, that blame covers the text,
  `verify.py`, and (in a full run) the fixture tests and `describe.py --check`.
- `findings.json`: what each speed experiment and deep test found, and what became of it (fixed, open, or handed to a
  corpus's builder). `experiments/` holds each experiment's script, results and write-up.
- `runs.jsonl` and `report.py`: the runs so far, and the script that writes `index.html` from them.

```sh
python tools/countries.py add antigua-and-barbuda/national/acts new-zealand/national/acts   # small corpora to measure
python performance/bench.py --quick --no-record    # one try of each command, nothing written
python performance/bench.py --no-record            # three tries, the fixture tests and describe --check
```

## Budgets

What a reader should wait at most for one command (the marks on the chart; `python performance/charts.py` redraws it):

| Command | Budget |
|---|---|
| `show`, `log`, `diff` | 3 s |
| `blame` | 5 s |
| `words` | 10 s |
| Loading a corpus's index | 3 s |
| `world`, `laws` over every corpus checked out | 60 s |

## Adding a deep test or an experiment

- A deep test: add an entry to `deep_tests` in `findings.json` (when, title, how, and items with a status of clean,
  fixed, open or handed), then run `python performance/report.py`.
- An experiment: put its script and a write-up in `experiments/`, add an entry to `experiments` in `findings.json`
  (question, result, decision, file), and rerun `report.py`.
