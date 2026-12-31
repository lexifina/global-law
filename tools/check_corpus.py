"""The checks every country law repo must pass before global-law pins it. Standard library only.

  python tools/check_corpus.py <repo folder or URL> [...] [--until 2026-10-28] [--pin <sha>]

Country builders run it on their own repo before pushing; global-law's builder runs the same checks on every repo it
finds and leaves out (with the reason, in manifest.json `not_pinned`) any repo that fails. Fatal problems keep a repo
out; warnings are reported but do not. The fields it checks are those in MCP.md ("How a corpus describes itself").
Needs only git and Python: a URL is cloned bare into a temporary folder. Several repos, or a global-law checkout
(every corpus its manifest.json lists that is checked out there), are checked in one run and counted at the end.

Exit 0: pass. Exit 1: a failure. Record-standard problems (codes history, kind, publisher, as-enacted and path; see
REFUSED below) are warnings by default, so they never hold a pin; with --strict (or GITLAW_STRICT_RECORD=1) they refuse:
each line reads "FAIL: refused (<code>): ..." and the exit is 3.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REQUIRED = ('corpus',)  # without a path the repo cannot be placed; the rest have defaults, so they only warn
EXPECTED = ('name', 'language', 'history_from', 'record_to', 'in_force_trailer')
# current-only: the source keeps no past versions (Fiji); dated as last updated. replayed: past versions were rebuilt
# by applying each amending act to the text, and only some dates are checked against an official text (`verification`).
# as-enacted: each law as first published, with later amendments not applied (a gazette is all the source has).
# metadata-only: catalogue entries only, no law text (tools/describe.py writes it for such repos), so nothing is dated.
HISTORY = ('in-force', 'current-only', 'replayed', 'as-enacted', 'metadata-only')
PLACEHOLDER = 'sources, before any law'
NO_CORPUS_JSON = 'no corpus.json'  # every problem for a missing corpus.json starts with this, so a run can count them
DATE_TRAILERS = ('In-force', 'In-Kraft', 'Corrected', 'Enacted', 'Made', 'Adopted', 'Signed', 'Published',
                 'Text-as-of')
# Consolidated: canonically the day the publisher's consolidated text took force, with its link in Source:. Most
# corpora built before 4 November 2026 wrote the link itself here, and their history is append-only, so readers and
# this check take either: tools/law.py dates a change by it only when it is a date, mcp_server.py cites it when a link.
DATE_OR_LINK_TRAILERS = ('Consolidated',)
ISO_DAY = re.compile(r'\d{4}-\d{2}-\d{2}')
LINK = re.compile(r'https?://\S')
ACT_DATES = ('Enacted', 'Made', 'Adopted', 'Dated', 'Signed')  # the act's own date, when the corpus gives one
# data/acts.json fields that end an act (tools/law.py act_ends, which reads every row here: reader_act_ends)
ACT_END_FIELDS = ('repealed', 'expired', 'annulled')
STARTING_KINDS = ('baseline', 'consolidated', 'current', 'current-only', 'current-text', 'publisher', 'consolidation',
                  'first published version (publisher)')

# The record standard (MCP.md, "How a corpus describes itself"): a corpus that breaks it is refused, not warned about,
# so the pointer loop holds its pin. Every such failure starts with REFUSED and a code in brackets ("refused (kind):"),
# and the run exits with EXIT_REFUSED. Builders write trailers and folders each their own way; readers can only guess
# at what they did not declare (audit rows 77-80).
#   history     corpus.json / data/repo.json `history` is not one of HISTORY, or contradicts the commits
#   kind        a commit's Kind: is a word readers do not know (they would read it as a law)
#   publisher   a version readers would take as a law is credited to the publisher
#   as-enacted  an as-enacted record credits a law's text to the publisher, or gives it as a starting text
#   path        a folder's name carries a listing page's furniture (view or download counters, posting dates)
# The commit checks (kind, publisher, as-enacted) look at the commits added since the pin: a history is append-only,
# so what is already pinned is reported as a warning. A corpus not yet pinned is checked in full.
REFUSED = 'refused'
EXIT_FAIL, EXIT_REFUSED = 1, 3
COMPILED_TRAILERS = ('Compilation-id', 'Consolidated')  # the publisher's own compiled text, not a replay
_MONTHS = ('january|february|march|april|may|june|july|august|september|october|november|december|'
           'januari|februari|maret|mei|juni|juli|agustus|oktober|desember')
# A listing page's furniture in a folder name: JDIH's "137 views 105 downloads" (also cut short: "-73-views-72"),
# its "Lihat Unduh" buttons, and the posting date before "tahun" or at the end of a cut name ("-6-november-2025-tahun",
# "-21-november"). Lamongan: perda-2021-004-kawasan-tanpa-rokok-18-april-2022-tahun-2021-137-views-105-downloads.
PATH_FURNITURE = re.compile(r'(?:^|-)\d+-(?:views|downloads)(?:-|$)|(?:^|-)lihat-unduh(?:-|$)'
                            r'|-\d{1,2}-(?:' + _MONTHS + r')(?:-\d{4})?-tahun(?:-|$)|-\d{1,2}-(?:' + _MONTHS + r')$')


# Record-standard refusals are warnings unless strict: GITLAW_STRICT_RECORD=1 or --strict (a deliberate check, such as a
# contributor's corpus before its first pin). The pointer loop calls problems() without it, so it never holds a pin.
STRICT = os.environ.get('GITLAW_STRICT_RECORD') == '1'
# A history longer than this is checked in bounded memory (India's 15.4 million commits, Turkey's 11 million): only the
# commits added since the pin keep a row for the publisher checks, and the Redates index holds only redated commits.
HUGE = int(os.environ.get('CHECK_CORPUS_HUGE', '1000000'))


def git_records(*args: str, cwd: Path, sep: str = '\x1d'):
    """Each record of a git command's output, split on `sep`, read as it streams: a long history's log is never held
    whole in memory. The text before the first separator is dropped, as `stdout.split(sep)[1:]` does."""
    proc = subprocess.Popen(['git', *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            encoding='utf-8', errors='replace')
    buf, first = '', True
    try:
        while True:
            chunk = proc.stdout.read(1 << 20)
            if not chunk:
                break
            buf += chunk
            *done, buf = buf.split(sep)
            for rec in done:
                if first:
                    first = False
                    continue
                yield rec
        if not first:
            yield buf
    finally:
        proc.stdout.close()
        proc.wait()


class Tally:
    """A list of commits kept as its count and its first item: what every report line uses (len and [0])."""
    __slots__ = ('n', 'first')

    def __init__(self) -> None:
        self.n, self.first = 0, None

    def append(self, item) -> None:
        if not self.n:
            self.first = item
        self.n += 1

    def __len__(self) -> int:
        return self.n

    def __bool__(self) -> bool:
        return self.n > 0

    def __getitem__(self, i):
        if i != 0 or not self.n:
            raise IndexError(i)
        return self.first


def commit_count(repo: Path) -> int:
    done = git('rev-list', '--count', '--first-parent', 'HEAD', cwd=repo)
    return int(done.stdout.strip() or 0) if not done.returncode else 0


def refused(code: str, text: str) -> str:
    return f'{REFUSED} ({code}): {text}'


def is_refusal(problem: str) -> bool:
    """Whether a fatal problem breaks the record standard (the pointer loop refuses the corpus for it)."""
    return problem.startswith(f'{REFUSED} (')


def path_furniture(repo: Path) -> list[str]:
    """Folders at HEAD whose own name carries a listing page's furniture (PATH_FURNITURE)."""
    folders = git('ls-tree', '-r', '-d', '--name-only', 'HEAD', cwd=repo).stdout.splitlines()
    return [f for f in folders if PATH_FURNITURE.search(f.rsplit('/', 1)[-1].strip('"').lower())]


def layout_regressions(repo: Path) -> list[str]:
    """Folders a layout move took away that are back at HEAD: data/layout-moves.tsv (old<TAB>new, written by the
    documentation commit that moved a corpus into its standard layout, as the US state corpora on 2026-12-01) names
    each old top-level folder; a tool still writing the old layout would recreate it beside the new one."""
    shown = git('show', 'HEAD:data/layout-moves.tsv', cwd=repo)
    if shown.returncode:
        return []
    moved = dict(line.split('\t', 1) for line in shown.stdout.splitlines()[1:] if '\t' in line)
    top = set(git('ls-tree', '-d', '--name-only', 'HEAD', cwd=repo).stdout.splitlines())
    return [f'{old} (moved to {moved[old].strip()})' for old in sorted(moved) if old in top]


def since_pin(repo: Path, pin: str | None) -> set[str] | None:
    """The commits on main added since the pin; None when there is no pin to measure from (every commit is new)."""
    if not pin or git('merge-base', '--is-ancestor', pin, 'HEAD', cwd=repo).returncode:
        return None
    return set(git('rev-list', '--first-parent', f'{pin}..HEAD', cwd=repo).stdout.split())


def _json_at(repo: Path, name: str) -> dict:
    shown = git('show', f'HEAD:{name}', cwd=repo)
    try:
        got = json.loads(shown.stdout) if not shown.returncode else {}
    except json.JSONDecodeError:
        return {}
    return got if isinstance(got, dict) else {}


# Redates:, Retroactive:, trailers and data/acts.json are read with tools/law.py's own code (REDATES, _redate,
# trailer_lines, act_ends), never a copy of its rules: the check then says what readers do, not what a copy guesses.
LAW_PY_URL = 'https://github.com/lexifina/global-law.git'
_LAW: list = []  # [module or None], once found
_LAW_TRAILERS = ('Redates', 'Retroactive', 'Kind', 'Corrects', 'Text-as-of')  # reported when outside the trailer block


def reader():
    """tools/law.py, loaded as a private module (so this check may patch its copy without touching the readers'):
    beside this file in a global-law checkout, else at $GLOBAL_LAW_PY, else global-law main's, fetched once. None
    when none can be read; the checks that need it then say so instead of guessing."""
    if _LAW:
        return _LAW[0]
    import importlib.util
    import os
    found, tmp = None, None
    for cand in (Path(__file__).resolve().parent / 'law.py', os.environ.get('GLOBAL_LAW_PY')):
        if cand and Path(cand).is_file() and 'def act_ends' in Path(cand).read_text(encoding='utf-8', errors='replace'):
            found = Path(cand)
            break
    mod = None
    try:
        if found is None:
            # Only tools/law.py is needed: a blobless, depth-1 fetch, so the one blob is all that is downloaded.
            tmp = Path(tempfile.mkdtemp(prefix='check-corpus-law-'))
            if (not git('init', '-q', '--bare', cwd=tmp).returncode
                    and not git('remote', 'add', 'origin', LAW_PY_URL, cwd=tmp).returncode
                    and not git('config', 'remote.origin.promisor', 'true', cwd=tmp).returncode
                    and not git('config', 'remote.origin.partialclonefilter', 'blob:none', cwd=tmp).returncode
                    and not git('fetch', '-q', '--depth', '1', '--filter=blob:none', 'origin', 'main',
                                cwd=tmp).returncode):
                shown = git('show', 'FETCH_HEAD:tools/law.py', cwd=tmp)
                if not shown.returncode:
                    found = tmp / 'law.py'
                    found.write_text(shown.stdout, encoding='utf-8')
        if found is not None:
            try:
                spec = importlib.util.spec_from_file_location('_check_corpus_law', found)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod  # dataclasses look their module up by name
                spec.loader.exec_module(mod)
            except Exception:
                mod = None
    finally:
        if tmp is not None:
            _remove_tree(tmp)
    _LAW.append(mod)
    return mod


def _remove_tree(path: Path) -> None:
    """Delete a temporary folder, read-only git objects included (Windows refuses to delete read-only files, and
    shutil.rmtree(ignore_errors=True) then leaves every pack behind)."""
    import os
    import shutil
    import stat

    def writable(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass
    shutil.rmtree(path, onerror=writable)


def _known_kinds():
    """tools/law.py's kind_of, which says whether readers know a Kind word; None if law.py cannot be read."""
    law = reader()
    return law.kind_of if law else None


def real_day(value: str) -> bool:
    """Whether YYYY-MM-DD is a day of the calendar. law.py takes any NNNN-NN-NN as written, and compares
    dates as text, so 2015-13-45 is in force from after 2015-12-31 and before 2016-01-01."""
    import datetime as dt
    try:
        dt.date.fromisoformat(value[:10])
        return True
    except ValueError:
        return False


def reader_retroactive(block: str) -> bool:
    """Whether readers take a commit's trailer block as Retroactive: yes (law.py _redate, given a version to redate)."""
    law = reader()
    sha = '0' * 40
    data: dict = {'pos': {sha: 0}}
    law._redate(data, [(sha, '', '', '', 'law', '2000-01-01', '', None, None, None)], f'Redates: {sha} 2000-01-01' + chr(10)
                + block)
    return sha in data.get('retroactive', set())


def _redated_targets(repo: Path) -> tuple[set[str], set[str]]:
    """The commits any Redates: line names, as (full hashes, short prefixes): one cheap pass over the trailers."""
    full, short = set(), set()
    for rec in git_records('log', '--format=%x1d%(trailers:key=Redates,valueonly,unfold)', cwd=repo):
        for line in rec.splitlines():
            word = line.strip().split(' ', 1)[0].lower()
            if re.fullmatch(r'[0-9a-f]{4,40}', word):
                (full if len(word) == 40 else short).add(word)
    return full, short


def reader_redates(repo: Path, sparse: bool = False) -> dict[str, list]:
    """Every Redates: line, applied as law.py _extend applies them while it indexes a corpus (all commits of HEAD,
    oldest first, only the maintainer's, each line through _redate): {'applied': [(commit, target, day)],
    'enacted': [(commit, target, day)] for `Redates: <commit> enacted <day>`, 'author', 'malformed', 'target',
    'outside'} with the commits whose lines readers ignore, and why."""
    law = reader()
    out: dict[str, list] = {'applied': [], 'enacted': [], 'author': [], 'malformed': [], 'target': [], 'outside': []}
    # sparse (a huge history): only the commits some Redates: line names get a position and a row, so the index is the
    # size of the corrections, not of the history; _redate looks a target up by its position only.
    full, short = _redated_targets(repo) if sparse else (set(), set())
    lengths = sorted({len(s) for s in short})
    data: dict = {'pos': {}}
    rows: dict | list = {} if sparse else []
    n = 0
    for chunk in git_records('log', '--reverse', '--format=%x1d%H%x1f%an%x1f%(trailers:only,unfold)%x1f%B', cwd=repo):
        sha, author, block, body = chunk.split('\x1f', 3)
        lines = [line for line in block.splitlines() if line.startswith('Redates:')]
        if any(line.strip().startswith('Redates:') and line.strip() not in lines for line in body.splitlines()):
            out['outside'].append(sha)  # in the message, but not in git's trailer block: readers never see it
        if lines and author != law.MAINTAINER:
            out['author'].append(sha)
        elif lines:
            for line in lines:
                m = law.REDATES.match(line)
                if not m:
                    out['malformed'].append(sha)
                    continue
                one: dict = {'pos': data['pos']}
                law._redate(one, rows, line)
                if not one.get('redated') and not one.get('redated_enacted'):
                    out['target'].append(f'{sha[:7]}->{m.group(1)[:7]}')
                for target, (_, day_) in one.get('redated', {}).items():
                    out['applied'].append((sha, target, day_))
                for target, (_, day_) in one.get('redated_enacted', {}).items():
                    out['enacted'].append((sha, target, day_))
        if not sparse:
            data['pos'][sha] = len(rows)
            rows.append((sha, author, '', '', 'law', None, '', None, None, None))
        elif sha in full or any(sha[:k] in short for k in lengths):
            data['pos'][sha] = n
            rows[n] = (sha, author, '', '', 'law', None, '', None, None, None)
        n += 1
    return out


def reader_act_ends(acts_json: str) -> tuple[dict[str, dict], dict[str, dict]]:
    """What law.py act_ends reads from this data/acts.json text: (ends by act folder, rows by act folder). Its own
    code runs on the text, in this check's private copy of law.py, with the corpus lookups it makes pointed here."""
    law = reader()
    saved = law._index, law._at, law.read_object, law._CACHE
    law._index, law._at = (lambda corpus: {'pin': 'check'}), (lambda ix: 'check')
    law.read_object, law._CACHE = (lambda corpus, spec: acts_json), {}
    try:
        ends = law.act_ends('check/acts/json')
        facts = law._CACHE.get(('act-facts', 'check/acts/json@check')) or {}
    finally:
        law._index, law._at, law.read_object, law._CACHE = saved
    return ends, facts


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(['git', *args], cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')


def problems(repo: Path, until: str, pin: str | None = None, corpus_json: dict | None = None,
             legacy: bool = False, in_force_trailer: str | None = None,
             work_in_progress: bool = False) -> tuple[list[str], list[str]]:
    """(fatal, warnings) for a bare or working repo. `pin` is the commit global-law pins now; `legacy` is a corpus
    still on the builder's fallback entry, which is excused from corpus.json until it ships one. `work_in_progress`
    is a wip branch read for global-law's preview: its builder writes REPRODUCE.md and corpus.json last, so their
    absence is a warning there, while dates and order are checked as for main."""
    fatal: list[str] = []
    warn: list[str] = []
    # law.py reads a commit's trailers from git's own trailer block (%(trailers:only,unfold)), not the whole message.
    head = git('rev-parse', '--verify', 'HEAD^{commit}', cwd=repo)
    if head.returncode:
        return [f'not a readable git repo: {head.stderr.strip()[:200]}'], []
    size = commit_count(repo)
    huge = size > HUGE
    # The log is read as it streams (git_records), so a history of any length is checked in bounded memory.
    commits = (r.split('\x1f', 4) for r in git_records(
        'log', '--first-parent', '--reverse', '--format=%x1d%H%x1f%an%x1f%s%x1f%(trailers:only,unfold)%x1f%B', cwd=repo))
    if size <= 1:
        only = next(commits, None)
        if only is None or only[2].endswith(PLACEHOLDER):
            return ['placeholder: sources only, no law yet'], []
        commits = iter([only])

    files = set(git('ls-tree', '--name-only', 'HEAD', cwd=repo).stdout.split())
    if 'REPRODUCE.md' not in files:
        (warn if work_in_progress else fatal).append('no REPRODUCE.md at the root (every repo records how it was made)')
    if corpus_json is None and 'corpus.json' in files:
        try:
            corpus_json = json.loads(git('show', 'HEAD:corpus.json', cwd=repo).stdout)
        except json.JSONDecodeError as e:
            fatal.append(f'corpus.json is not valid JSON: {e}')
            corpus_json = {}
    # A build.py repo describes itself in jurisdiction.json and data/repo.json, and the reader (tools/law.py
    # with_unlisted) takes its name and code from them, with defaults for the rest: a warning, not a failure.
    descriptor = 'jurisdiction.json' in files or git('cat-file', '-e', 'HEAD:data/repo.json', cwd=repo).returncode == 0
    if not corpus_json and descriptor:
        warn.append('no corpus.json: described by jurisdiction.json and data/repo.json, so readers take the name and '
                    'code from them and use defaults for the rest (no language, coverage or record dates, the In-force '
                    'trailer, no citation rule)')
    elif not corpus_json and not legacy:
        (warn if work_in_progress else fatal).append('no corpus.json at the root')
    elif not corpus_json:
        warn.append("no corpus.json: still on the builder's fallback entry, so readers use its defaults")
    cj = corpus_json or {}
    missing = [k for k in REQUIRED if not cj.get(k)]
    if cj and missing:
        (warn if legacy else fatal).append(f"corpus.json lacks {', '.join(missing)}")
    lacking = [k for k in EXPECTED if not cj.get(k)]
    if cj and lacking:
        warn.append(f"corpus.json lacks {', '.join(lacking)} (defaults are used)")
    # 2026-12-02: a place below a subdivision (Zug's cities, ch/zug/baar/acts) has a four-part id, as its path does.
    if cj.get('corpus') and not re.fullmatch(r'(?:[a-z]{2}|eaeu|international)(/[a-z0-9-]+){2,3}', cj['corpus']):
        fatal.append(f"corpus path {cj['corpus']!r} is not <iso>/<level>/<name> or <iso>/<level>/<place>/<name>")
    # The history a corpus declares, in corpus.json or else data/repo.json (the shared builder's descriptor): readers
    # and tools/describe.py take it over anything derived from the commits, so it must be one of the standard's.
    rj = _json_at(repo, 'data/repo.json') if not cj and descriptor else {}
    declared_in = 'corpus.json' if 'history' in cj else 'data/repo.json' if 'history' in rj else None
    history = (cj if declared_in == 'corpus.json' else rj).get('history', 'in-force')
    if history not in HISTORY:
        fatal.append(refused('history', f"{declared_in} history {history!r} is not one of {', '.join(HISTORY)}"))
    if cj and 'citation' not in cj:  # only of a corpus.json that exists: the descriptor warning above covers the rest
        warn.append('corpus.json has no citation rule, so citations of this law are not recognised')
    elif 'citation' in cj:
        warn.extend(citation_problems(cj['citation']))

    # A legacy corpus has no corpus.json, so the builder's fallback entry names its trailer (Germany: In-Kraft).
    trailer = cj.get('in_force_trailer') or in_force_trailer or 'In-force'
    baseline = cj.get('baseline_trailer') or (cj.get('dates') or {}).get('baseline_trailer')
    for field in ('baseline_trailer', 'correction_trailer'):
        key = cj.get(field) or (cj.get('dates') or {}).get(field)
        if key and not re.fullmatch(r'[A-Z][A-Za-z0-9-]*', str(key)):
            warn.append(f'corpus.json {field} {key!r} is not a trailer key (one word, such as Consolidated), so '
                        'readers never find it')
    # Commit lists that are only reported as a count and their first commit are kept as a Tally (bounded memory).
    last, future, dated, early = '', 0, 0, Tally()
    before_act, ancient, not_dates, odd_kinds, no_corrects = Tally(), Tally(), {}, {}, Tally()
    neither: dict[str, Tally] = {}  # a date-or-link trailer that holds neither
    link_only = Tally()  # no in-force day, and a baseline trailer holding a link: readers cannot date it
    days: dict[str, int] = {}
    starting = 0
    known = _known_kinds()
    law = reader()
    new = since_pin(repo, pin)  # None: every commit counts as new (no pin to measure from)
    info = {'in_force_trailer': trailer, 'baseline_trailer': baseline,
            'correction_trailer': cj.get('correction_trailer') or (cj.get('dates') or {}).get('correction_trailer')}
    derived: list[tuple] = []  # each commit as readers index it (law.py _derive), for the publisher checks
    versions = compiled = 0  # dated versions, and those that name the publisher's own compilation (COMPILED_TRAILERS)
    # Redates: as law.py applies them (reader_redates); a version redated `no-date` is a starting text to readers.
    redates = reader_redates(repo, sparse=huge) if law else {}
    no_date = {target for _, target, d in redates.get('applied', []) if d == 'no-date'}
    unreal_redates = [f'{c[:7]}->{target[:7]} {d}' for c, target, d in redates.get('applied', []) + redates.get('enacted', [])
                      if d != 'no-date' and not real_day(d)]
    # Redates: <commit> enacted <day>: the act's own date readers use instead of the commit's Enacted/Adopted/...
    enacted_fix = {target: (None if d == 'no-date' else d) for _, target, d in redates.get('enacted', [])}
    retro_bad = Tally()  # Retroactive: trailers readers do not take as yes
    outside: dict[str, Tally] = {}  # trailer lines readers never see: in the message, not in git's trailer block
    unreal = Tally()  # in-force days that are no day of the calendar
    # A huge history keeps a row only for the commits added since the pin (the publisher checks refuse only those),
    # plus one row per name the corpus gives its starting texts, which is all the publisher audit reads of the rest.
    kept_names: set[tuple[str, str]] = set()
    pinned_rows_skipped = 0
    watched = {trailer, *(k for k in (baseline,) if k), *_LAW_TRAILERS} - {'Redates'}  # Redates: reader_redates
    for sha, author, subject, block, body in commits:
        t = law.trailer_lines(block) if law else dict(re.findall(r'^([A-Z][A-Za-z0-9-]*): (.*)$', block, re.M))
        if law and 'Retroactive' in t and not reader_retroactive(block):
            retro_bad.append(sha)
        if law:
            in_block = {(k, v) for k, vs in law.trailer_values(block).items() for v in vs}
            for line in body.splitlines():
                m = law._TRAILER.match(line)
                if m and m.group(1) in watched and (m.group(1), m.group(2).strip()) not in in_block:
                    outside.setdefault(m.group(1), Tally()).append(sha)
        doc = t.get('Kind', '').lower() == 'documentation' or author == 'Lexifina'
        kind = t.get('Kind', '').strip().lower()
        fresh = new is None or sha in new
        # Date-named trailers hold dates (YYYY-MM-DD); a link belongs in Text-source: or Source: (corpus standard).
        for key in DATE_TRAILERS:
            if key in t and not ISO_DAY.match(t[key]):
                not_dates.setdefault(key, Tally()).append(sha)
        for key in DATE_OR_LINK_TRAILERS:
            if key in t and not ISO_DAY.match(t[key]) and not LINK.match(t[key]):
                neither.setdefault(key, Tally()).append(sha)
        if baseline and not doc and baseline in t and not ISO_DAY.match(t[baseline]) and not t.get(trailer) \
                and not ISO_DAY.match(t.get('Text-as-of', '')):
            link_only.append(sha)
        if not doc and known is not None and kind and known(kind)[1] is not None:
            # a huge history keeps only the new commits' names; a pinned one is counted (None), never refused
            odd_kinds.setdefault(kind, []).append(sha if fresh or not huge else None)
        if law:
            row = law._derive(info, sha, author, '', subject, block)[0]
            if not huge or fresh:
                derived.append(row)
            elif row[4] in ('baseline', 'uncredited') and (row[1], row[4]) not in kept_names:
                kept_names.add((row[1], row[4]))
                derived.append(row[:5] + (None,) + row[6:])  # its name only: no day, so no check counts it
            else:
                pinned_rows_skipped += 1
        if kind == 'correction' and 'Corrects' not in t:
            no_corrects.append(sha)
        when = _in_force(t, trailer) or (t.get(baseline) if baseline and re.match(r'\d{4}-\d{2}-\d{2}', t.get(baseline, '')) else None)
        if when is None:
            continue
        dated += 1
        versions += 0 if doc else 1
        compiled += 1 if not doc and any(k in t for k in COMPILED_TRAILERS) else 0
        if not ISO_DAY.match(when):
            fatal.append(f'{sha[:7]}: {trailer} {when!r} is not YYYY-MM-DD, so readers do not date the commit')
            continue
        if len(when) != 10:
            fatal.append(f'{sha[:7]}: {trailer} {when!r} is not YYYY-MM-DD; readers take its first 10 characters, '
                         f'{when[:10]}')
            when = when[:10]
        if not real_day(when):
            unreal.append(f'{sha[:7]} {when[:10]}')
        if doc:
            continue
        own = next((t[k][:10] for k in ACT_DATES if re.match(r'\d{4}-\d{2}-\d{2}', t.get(k, ''))), None)
        own = enacted_fix[sha][:10] if enacted_fix.get(sha) else (None if sha in enacted_fix else own)
        if own and when[:10] < own and not (law and 'Retroactive' in t and reader_retroactive(block)):
            before_act.append(sha)  # in force before the act itself was made, with no Retroactive: saying why
        elif when[:10] < (cj.get('earliest') or '1500-01-01'):
            ancient.append(sha)
        days[when[:10]] = days.get(when[:10], 0) + 1
        if kind in STARTING_KINDS or 'Text-as-of' in t or sha in no_date:
            starting += 1
        if when < last:
            # An end block: an older act or version found late and appended after later-dated commits (main only
            # grows by fast-forward). Readers resolve each provision by its In-force trailer, not commit order
            # (tools/law.py file_commit), so this is reported, not refused.
            early.append(sha)
        last = max(last, when)
        if when > until:
            future += 1
    if pinned_rows_skipped:
        warn.append(f'a history of {size:,} commits is checked in bounded memory: the publisher audit of the '
                    f'{pinned_rows_skipped:,} commits already pinned (reported only, never refused) was skipped')
    if not dated:
        # A metadata-only corpus holds catalogue entries, not law text: it has nothing to date.
        (warn if history == 'metadata-only' else fatal).append(f'no commit carries the {trailer} trailer')
    if early:
        warn.append(f'{len(early)} commit(s) are in force before a commit above them (end blocks appended after later '
                    f'dates, first {early[0][:7]}); readers order by {trailer}, so this is allowed')
    if future:
        warn.append(f'{future} commit(s) on main are in force after {until}; readers apply each from its {trailer} '
                    'date only, but a future branch keeps main the law in force today')
    if before_act:
        warn.append(f'{len(before_act)} commit(s) are in force before the act itself was made (Enacted/Made/Signed), '
                    f'with no Retroactive: trailer, first {before_act[0][:7]}: a date taken from the wrong field?')
    if ancient:
        warn.append(f"{len(ancient)} commit(s) are in force before {cj.get('earliest') or '1500'}, first {ancient[0][:7]}; "
                    'set corpus.json earliest if the record really reaches that far back')
    total = sum(days.values())
    if total >= 20:
        day_, n = max(days.items(), key=lambda kv: kv[1])
        if n / total >= 0.3 and starting < n:
            warn.append(f'{n} of {total} dated commits ({n * 100 // total}%) take force on one day, {day_}, and are not '
                        'marked as starting texts: if that is the day the text was read, write Text-as-of (and '
                        'In-force-basis: source gives no date), not an in-force date')
    for key, shas in sorted(not_dates.items()):
        warn.append(f'{len(shas)} commit(s) have a {key}: trailer that is not a date (first {shas[0][:7]}); a link '
                    'belongs in Source: or Text-source:')
    for key, shas in sorted(neither.items()):
        warn.append(f'{len(shas)} commit(s) have a {key}: trailer that is neither a date (canonical) nor a link '
                    f'(first {shas[0][:7]})')
    if link_only:
        warn.append(f'{len(link_only)} commit(s) have no {trailer} day and a {baseline}: trailer (the corpus.json '
                    f'baseline_trailer) holding a link, not a date, so readers cannot date them (first '
                    f'{link_only[0][:7]}); write the date there and the link in Source:')
    fatal.extend(standard_problems(repo, odd_kinds, derived, new, pin, history, declared_in, versions, compiled, warn))
    if no_corrects:
        warn.append(f'{len(no_corrects)} correction(s) have no Corrects: trailer, so readers apply each as an ordinary '
                    f'version from its In-force date, first {no_corrects[0][:7]}')

    if unreal:
        warn.append(f'{len(unreal)} {trailer} day(s) are no day of the calendar (first {unreal[0]}); readers date the '
                    'commit by it as written, and compare dates as text')
    # Every message below says what tools/law.py does with the record: its own code produced the answer.
    if law is None:
        warn.append('tools/law.py could not be read (not beside this file, not at $GLOBAL_LAW_PY, and global-law could '
                    'not be fetched), so trailers outside the trailer block, Redates:, Retroactive: and '
                    'data/acts.json were not checked')
    maintainer = law.MAINTAINER if law else 'Lexifina'
    for key, shas in sorted(outside.items()):
        warn.append(f'{len(shas)} commit(s) have a {key}: line outside the trailer block (the closing paragraph of '
                    f'trailer lines, as git reads it), which readers ignore (first {shas[0][:7]}); end the message '
                    'with it, in one paragraph with the other trailers')
    if redates.get('outside'):
        warn.append(f"{len(redates['outside'])} commit(s) have a Redates: line outside the trailer block, which readers "
                    f"ignore (first {redates['outside'][0][:7]}); end the message with it")
    if redates.get('author'):
        warn.append(f"{len(redates['author'])} commit(s) carry Redates: by an author other than {maintainer}, which "
                    f"readers ignore (first {redates['author'][0][:7]}); append them again as {maintainer}")
    if redates.get('malformed'):
        warn.append(f"{len(redates['malformed'])} commit(s) have a Redates: line that is not "
                    f"'Redates: <commit> [enacted] <YYYY-MM-DD>|no-date', which readers ignore (first {redates['malformed'][0][:7]})")
    if redates.get('target'):
        # A warning, not a failure: readers skip it, and an append-only history cannot take it back, only redate again.
        warn.append(f"{len(redates['target'])} Redates: name(s) no commit above them in the history, which readers "
                    f"ignore (first {redates['target'][0]})")
    if unreal_redates:
        warn.append(f'{len(unreal_redates)} Redates: give a day that is no day of the calendar (first '
                    f'{unreal_redates[0]}); readers date the version by it as written, and compare dates as text; '
                    'redate it again')
    if retro_bad:
        warn.append(f"{len(retro_bad)} commit(s) have a Retroactive: trailer that does not start with 'yes', "
                    f"which readers ignore (first {retro_bad[0][:7]}); write 'Retroactive: yes; <provision>'")
    if 'data' in files:
        acts_fatal, acts_warn = acts_problems(repo)
        fatal.extend(acts_fatal)
        warn.extend(acts_warn)

    stale = stale_at_head(repo, trailer, until) if early else []
    if stale:
        warn.append(f'{len(stale)} file(s) hold an older version at HEAD than the one in force on {until} (an older '
                    f'version appended after a newer one, and the newer text not written again), e.g. {stale[0]}: '
                    'readers by date are right, but GitHub and plain git show outdated text; write the in-force text '
                    'again after appending an older version')

    if pin:
        if git('cat-file', '-e', f'{pin}^{{commit}}', cwd=repo).returncode:
            fatal.append(f'history rewritten: the pinned commit {pin[:7]} is no longer in the repo (main must be append-only)')
        elif git('merge-base', '--is-ancestor', pin, 'HEAD', cwd=repo).returncode:
            fatal.append(f'history rewritten: the pinned commit {pin[:7]} is not an ancestor of main (main must be append-only)')
        elif reader() is not None:
            fatal.extend(act_ends_lost(repo, pin))
    back = layout_regressions(repo)
    if back:  # a plain failure, not an advisory refusal: the corpus would hold the same law in two layouts
        fatal.append(f'{len(back)} folder(s) that data/layout-moves.tsv moved into the standard layout are back at HEAD, '
                     f'e.g. {back[0]}: a tool still writes the old layout; write to the new folder and remove these')
    if not STRICT:   # advisory by default: reported, never holding a pin (fast pinning comes first, Alan 2026-11-06)
        warn += [f'record standard (advisory; --strict refuses): {p[len(REFUSED) + 1:]}' for p in fatal if is_refusal(p)]
        fatal = [p for p in fatal if not is_refusal(p)]
    return fatal, warn


def standard_problems(repo: Path, odd_kinds: dict[str, list[str]], derived: list[tuple], new: set[str] | None,
                      pin: str | None, history: str, declared_in: str | None, versions: int, compiled: int,
                      warn: list[str]) -> list[str]:
    """The record standard's refusals (REFUSED): what readers would otherwise have to guess. Commits already pinned
    only warn (`warn` is extended), as an append-only history cannot change them; `new` is the commits since the pin,
    or None when every commit counts."""
    out: list[str] = []
    fresh = (lambda sha: True) if new is None else (lambda sha: sha in new)  # noqa: E731
    where = 'in a history not yet pinned' if new is None else f'added since the pin {pin[:7]}'

    def split(shas: list[str]) -> tuple[list[str], list[str]]:
        return [s for s in shas if fresh(s)], [s for s in shas if not fresh(s)]

    # kind: a Kind: word readers do not know is read as a law (Australia's 20 "Unattributed" compilations, row 77).
    now = {k: split(v)[0] for k, v in odd_kinds.items()}
    old = {k: split(v)[1] for k, v in odd_kinds.items()}
    listed = lambda d: ', '.join(f'{k!r} ({len(v)})' for k, v in sorted(d.items(), key=lambda kv: -len(kv[1]))[:12] if v)  # noqa: E731
    if any(now.values()):
        first = next(v[0] for v in now.values() if v)
        out.append(refused('kind', f'commits {where} have Kind: values readers do not know, so they would read them as '
                                   f'laws: {listed(now)} (first {first[:7]}); write a Kind tools/law.py knows (law, '
                                   'baseline, correction, uncredited, documentation, ...), or add the word to its '
                                   'tables first'))
    if any(old.values()):
        warn.append(f'Kind values readers do not know (read as laws), already pinned: {listed(old)}')

    law = reader()
    if law is not None and derived:
        # publisher: a version read as a law, credited to the name the corpus gives its starting or unexplained
        # texts or to its publisher: readers show it as no law named (law.py _publisher_changes, rows 62 and 77).
        publisher = str(_publisher_of(repo)).strip().lower()
        rows = list(derived)
        law._publisher_changes({'publisher': publisher}, rows)
        to_publisher = [r[0] for r, was in zip(rows, derived) if was[4] == 'law' and r[4] == 'uncredited']
        names = {r[1] for r in derived if r[4] in ('baseline', 'uncredited')}
        now_, old_ = split(to_publisher)
        if now_:
            out.append(refused('publisher', f'{len(now_)} commit(s) {where} read as laws are credited to the publisher '
                                            f'(first {now_[0][:7]}, by {_author(derived, now_[0])!r}): credit each '
                                            'version to the law that made it, or say no law is named (Kind: '
                                            'uncredited) or that it is a starting text (Kind: baseline)'))
        if old_:
            warn.append(f'{len(old_)} commit(s) already pinned read as laws are credited to the publisher (first '
                        f'{old_[0][:7]}); readers show them as changes no law is named for')
        # as-enacted: each law as first published, credited to the law itself; a starting text or the publisher's
        # credit says the opposite (the Indonesian builder's Kind: publisher for each Perda as enacted, row 79).
        if history == 'as-enacted':
            bad = [r[0] for r in derived if r[5] and r[4] != 'documentation' and
                   (r[4] == 'baseline' or r[1] in names or (publisher and r[1].strip().lower() == publisher))]
            now_, old_ = split(bad)
            if now_:
                out.append(refused('as-enacted', f'{len(now_)} commit(s) {where} give a law as a starting text or '
                                                 f'credit it to the publisher (first {now_[0][:7]}, by '
                                                 f'{_author(derived, now_[0])!r}, Kind {_kind(derived, now_[0])!r}), in '
                                                 f'a record whose history is as-enacted ({declared_in}): author each '
                                                 'version as the law it is (its name and number) and write Kind: law'))
            if old_:
                warn.append(f'{len(old_)} commit(s) already pinned give a law as a starting text or credit it to the '
                            f'publisher in an as-enacted record (first {old_[0][:7]})')

    # history: a declaration the commits contradict (Australia's instruments: "replayed", though every commit is the
    # Register's own compilation, Compilation-id:, row 78).
    if history == 'replayed' and versions and compiled == versions:
        out.append(refused('history', f"{declared_in or 'corpus.json'} history is 'replayed' (past versions rebuilt by "
                                      f'applying each amending act), but every one of the {versions} dated versions '
                                      f"names the publisher's own compiled text ({' or '.join(COMPILED_TRAILERS)}): "
                                      "declare history 'in-force'"))

    # path: a listing page's furniture in a folder name changes with each page view, so a rebuild renames the act
    # and breaks every saved path (Lamongan, row 80).
    cluttered = path_furniture(repo)
    if cluttered and new is not None and pin:
        # Folders already pinned keep their names: renaming them would cut each act from its dated history (Lamongan,
        # 6 Nov 2026), so they only warn, as pinned commits do; folders added since the pin are refused.
        at_pin = set(git('ls-tree', '-r', '-d', '--name-only', pin, cwd=repo).stdout.splitlines())
        old = [f for f in cluttered if f in at_pin]
        if old:
            warn.append(f'{len(old)} pinned folder(s) carry a listing page\'s furniture in their names, kept as '
                        f'published (renaming would cut their dated history), e.g. {old[0]!r}')
        cluttered = [f for f in cluttered if f not in at_pin]
    if cluttered:
        out.append(refused('path', f'{len(cluttered)} folder(s) carry a listing page\'s furniture in their names (view or '
                                   f'download counters, posting dates), e.g. {cluttered[0]!r}: a rebuild would rename '
                                   'them. Name each act folder from its number, year and title, and move it once in a '
                                   'documentation commit'))
    return out


def _publisher_of(repo: Path) -> str:
    return _json_at(repo, 'corpus.json').get('publisher') or _json_at(repo, 'data/repo.json').get('publisher') or ''


def _author(rows: list[tuple], sha: str) -> str:
    return next((r[1] for r in rows if r[0] == sha), '')


def _kind(rows: list[tuple], sha: str) -> str:
    return next((r[6] for r in rows if r[0] == sha), '')


def acts_problems(repo: Path) -> tuple[list[str], list[str]]:
    """(fatal, warnings) for data/acts.json at HEAD, which readers use to end a repealed, expired or annulled act's
    files (tools/law.py act_ends). Each row is read by act_ends itself (reader_act_ends), so every warning says what
    readers then do with it: skip it, end the act on another day than written, or not end it at all."""
    shown = git('show', 'HEAD:data/acts.json', cwd=repo)
    if shown.returncode:
        return [], []
    try:
        acts = json.loads(shown.stdout).get('acts')
    except (json.JSONDecodeError, AttributeError):
        acts = None
    if not isinstance(acts, list):
        return ['data/acts.json is not {"acts": [...]} JSON, so readers end no act it records'], []
    if reader() is None:
        return [], []  # problems() has said law.py could not be read
    folders = set(git('ls-tree', '-r', '-d', '--name-only', 'HEAD', cwd=repo).stdout.splitlines())
    status_reading: dict[str, str] = {}

    def reads_status(status: str) -> str:
        """How readers take a status value: 'in force' (a recorded end is ignored), 'ended' (ended, with or without
        a day) or 'none' (as if there were none: ended only by a day)."""
        if status not in status_reading:
            dated = reader_act_ends(json.dumps({'acts': [{'path': 'p', 'status': status, 'repealed': '2000-01-01'}]}))
            bare = reader_act_ends(json.dumps({'acts': [{'path': 'p', 'status': status}]}))
            status_reading[status] = ('in force' if 'p' not in dated[0] else 'ended' if 'p' in bare[0] else 'none')
        return status_reading[status]

    no_path, no_folder, statuses = [], [], {}
    found: dict[tuple[str, str], list[str]] = {}  # (what readers do, field) -> rows
    for i, a in enumerate(acts):
        ends, facts = reader_act_ends(json.dumps({'acts': [a]}))
        if not facts:
            no_path.append(str(i))
            continue
        folder = next(iter(facts))
        end = ends.get(folder)
        if folder not in folders:
            no_folder.append(folder)
        status = a.get('status')
        reading = reads_status(status) if isinstance(status, str) and status else 'none'
        if isinstance(status, str) and status and reading == 'none':
            statuses.setdefault(status, []).append(folder)
        for key in ACT_END_FIELDS:
            d = a.get(key)
            if d in (None, ''):
                continue
            row = f'{folder}: {d!r}'
            if end is None:
                found.setdefault(('kept' if reading == 'in force' else 'ignored', key), []).append(row)
            elif end['how'] != key:
                continue  # an earlier field ended it
            elif end['day'] is None:
                found.setdefault(('no day', key), []).append(row)
            else:
                if end['day'] != d:
                    found.setdefault(('cut', key), []).append(f'{row} -> {end["day"]}')
                if not real_day(end['day']):
                    found.setdefault(('unreal', key), []).append(row)
        d = a.get('in_force')
        if d not in (None, '') and not (isinstance(d, str) and ISO_DAY.fullmatch(d[:10])):
            found.setdefault(('in_force', 'in_force'), []).append(f'{folder}: {d!r}')
    warn = []
    if no_path:
        warn.append(f'data/acts.json: {len(no_path)} entr(ies) have no path, so readers skip them (first index '
                    f'{no_path[0]})')
    if no_folder:
        warn.append(f'data/acts.json: {len(no_folder)} path(s) name no folder at HEAD, so they end no file (first '
                    f'{no_folder[0]!r})')
    what = {'kept': 'end day(s) on acts whose status says in force, which readers ignore: the act is not ended',
            'ignored': '{key} value(s) that are not YYYY-MM-DD, on acts with no ending status: readers do not end '
                       'the act at all',
            'no day': '{key} value(s) that are not YYYY-MM-DD, on acts whose status ends them: readers end the act '
                      'with no day (its text stays, with a note that it ended but not from when)',
            'cut': '{key} value(s) longer than YYYY-MM-DD: readers end the act on the first 10 characters',
            'unreal': '{key} day(s) that are no day of the calendar: readers end the act on it as written, and '
                      'compare dates as text',
            'in_force': 'in_force value(s) that are not YYYY-MM-DD, which readers do not use'}
    for (label, key), rows in sorted(found.items()):
        warn.append(f'data/acts.json: {len(rows)} ' + what[label].format(key=key) + f' (first {rows[0]})')
    if statuses:
        warn.append('data/acts.json: status values readers do not recognise, so they read them as no status (an act '
                    'with a repealed, expired or annulled day is ended on it, one without is not ended): ' +
                    ', '.join(f'{k!r} ({len(v)})' for k, v in sorted(statuses.items(), key=lambda kv: -len(kv[1]))[:12]))
    return [], warn


ACT_ENDS_REVIEWED = 'Act-ends-reviewed'  # the trailer that says why a commit takes act ends away (MCP.md)


def _ends_lost(old: str | None, new: str | None) -> dict[str, str]:
    """Act folder -> how readers lose its end going from one data/acts.json text to another: 'no longer ended' (no
    end at all now: the row, its day or its ending status gone, or a status readers do not know) or 'end day lost'
    (still ended, but no longer from a day). Read with law.py's own act_ends (reader_act_ends)."""
    was, now = reader_act_ends(old or ''), reader_act_ends(new or '')
    out = {}
    for folder, end in was[0].items():
        later = now[0].get(folder)
        if later is None:
            out[folder] = 'no longer ended'
        elif end['day'] and not later['day']:
            out[folder] = 'end day lost'
    return out


def act_ends_lost(repo: Path, pin: str, head: str = 'HEAD') -> list[str]:
    """The pin diff of data/acts.json: fatal when acts that readers end at the pinned commit (repealed, expired or
    annulled, tools/law.py act_ends) are no longer ended at HEAD, or no longer from a day, unless the commit that took
    each away says why in an `Act-ends-reviewed: <why>` trailer. A regenerated acts.json (spain-law d4839ce: 834 acts
    from "expired" to "as captured") would otherwise bring ended acts back into force without anyone deciding so."""
    def text(rev: str) -> str | None:
        shown = git('show', f'{rev}:data/acts.json', cwd=repo)
        return None if shown.returncode else shown.stdout

    at_pin = text(pin)
    if at_pin is None:
        return []
    lost = _ends_lost(at_pin, text(head))
    if not lost:
        return []
    log = git('log', '--format=%H%x1f%(trailers:key=' + ACT_ENDS_REVIEWED + ',valueonly,unfold)%x1e',
              f'{pin}..{head}', '--', 'data/acts.json', cwd=repo).stdout
    for chunk in log.split('\x1e'):
        sha, _, why = chunk.strip().partition('\x1f')
        if sha and why.strip():
            for folder in _ends_lost(text(f'{sha}^'), text(sha)):
                lost.pop(folder, None)
    if not lost:
        return []
    gone = [f for f, how in lost.items() if how == 'no longer ended']
    dayless = [f for f, how in lost.items() if how == 'end day lost']
    parts = ([f'{len(gone)} no longer ended'] if gone else []) + ([f'{len(dayless)} no longer from a day'] if dayless else [])
    return [f'data/acts.json: {len(lost)} act(s) that readers end at the pinned commit {pin[:7]} lose that end at HEAD '
            f'({", ".join(parts)}; e.g. {", ".join(sorted(lost)[:3])}), and no commit since says why: readers would '
            f'show them in force again. Restore their status and day, or if deliberate add a trailer '
            f'"{ACT_ENDS_REVIEWED}: <why>" to the commit that changes data/acts.json (MCP.md)']


def _in_force(t: dict, trailer: str) -> str | None:
    """The in-force value readers take (tools/law.py in_force_of): the corpus's named trailer, else, where the commit
    has none and the corpus names another one, a valid In-force."""
    if trailer in t or trailer == 'In-force':
        return t.get(trailer)
    v = t.get('In-force')
    return v if v and ISO_DAY.match(v) else None


def stale_at_head(repo: Path, trailer: str, until: str) -> list[str]:
    """Files whose last-committed version (what HEAD shows) is not the version in force on `until`: the version with
    the latest in-force date on or before it. Only possible once commits are out of in-force order. The log streams,
    and each file keeps only its last version and its version in force (bounded by the files, not the history)."""
    files: dict[str, list] = {}  # path -> [in force on `until` or None, last version]
    for order, chunk in enumerate(git_records('log', '--reverse', '--raw', '--find-renames=100%', '--no-abbrev',
                                              '--first-parent', '--format=%x1d%an%x1f%(trailers:only,unfold)%x1e',
                                              cwd=repo)):
        head, _, changes = chunk.partition('\x1e')
        author, _, block = head.partition('\x1f')
        t = dict(re.findall(r'^([A-Z][A-Za-z0-9-]*): (.*)$', block, re.M))
        doc = author == 'Lexifina' or t.get('Kind', '').lower() == 'documentation'
        when = (_in_force(t, trailer) or '')[:10]
        for line in changes.splitlines():
            if not line.startswith(':'):
                continue
            meta, *paths = line.split('\t')
            f = meta.split()
            if f[4].startswith('R') and doc:
                files[paths[1]] = files.pop(paths[0], [None, None])
                continue
            v = (order, when, doc, None if f[4].startswith('D') else f[3], t.get('Kind', '').lower())
            st = files.setdefault(paths[-1], [None, None])
            st[1] = v  # orders only grow: the newest version is the last one seen
            if v[1] and not v[2] and v[1] <= until and (st[0] is None or (v[1], v[0]) >= (st[0][1], st[0][0])):
                st[0] = v
    out = []
    for path, (in_force, last) in files.items():
        if in_force is None or last is None:
            continue
        if last[3] != in_force[3] and last[1] and last[1] <= until and not last[2] and last[4] != 'correction':
            out.append(path)
    return out


def citation_problems(rule: object) -> list[str]:
    """A citation rule must work where it is used: `file` is a Python regex with two groups, and `cites` runs in
    `git grep -E`, POSIX extended syntax, which has no lookbehind, lookahead or \\d. A rule git rejects fails
    silently in the MCP server, so it is reported here."""
    if not isinstance(rule, dict) or not isinstance(rule.get('file'), str) or not isinstance(rule.get('cites'), str):
        return ['citation must be {"file": "...", "cites": "..."}']
    out = []
    try:
        if re.compile(rule['file']).groups < 2:
            out.append('citation.file needs two groups: (folder, number)')
    except re.error as e:
        out.append(f'citation.file is not a valid regex: {e}')
    pattern = rule['cites'].replace('{n}', '1')
    # git grep reads bytes: a quantifier after a character of two or more bytes in UTF-8 ("§?", "ß*") applies to its
    # last byte only, so "§?" still needs the first byte and "§3E1.1" never matches (global-law #46). Group it: "(§)?".
    multi = sorted({m.group(0) for m in re.finditer(r'[^\x00-\x7f][?*+{]', rule['cites'])})
    if multi:
        out.append('citation.cites puts a quantifier straight after a non-ASCII character (' + ', '.join(multi) + '): git grep '
                   'reads bytes, so it applies to that character\'s last byte only; put the character in a group, as (§)?')
    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp) / 'sample.txt'
        sample.write_text('Article 1\n', encoding='utf-8')
        done = subprocess.run(['git', 'grep', '-E', '-q', '--no-index', pattern, '--', sample.name], capture_output=True,
                              encoding='utf-8', errors='replace', cwd=tmp)
        if done.returncode not in (0, 1):
            out.append('citation.cites is not valid for git grep -E (POSIX extended: no lookbehind, lookahead or \\d): '
                       + (done.stderr.strip().splitlines() or [''])[-1][:160])
    return out


def previous_pins(url: str = 'https://github.com/lexifina/global-law.git') -> dict[str, str]:
    """The commit global-law currently pins for each corpus, keyed by the corpus repo's name (so renamed paths
    still match). Empty if global-law cannot be read."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        if git('init', '-q', '--bare', cwd=repo).returncode or git('fetch', '-q', '--depth', '1', url, 'main', cwd=repo).returncode:
            return {}
        try:
            manifest = json.loads(git('show', 'FETCH_HEAD:manifest.json', cwd=repo).stdout)
        except json.JSONDecodeError:
            return {}
        links = {}
        for line in git('ls-tree', '-r', 'FETCH_HEAD', cwd=repo).stdout.splitlines():
            mode, kind, sha, path = line.split(None, 3)
            if kind == 'commit':
                links[path] = sha
        pins: dict[str, str] = {}
        for c in manifest.get('corpora', []):
            if c['path'] not in links:
                continue
            old = c['url'].rstrip('/').removesuffix('.git').rsplit('/', 1)[1]
            pins[old] = links[c['path']]
            pins['path:' + c['path']] = links[c['path']]
        return pins


def pin_held_by(repo: Path, pins: dict[str, str]) -> str | None:
    """The global-law pin this repo holds, whatever the repo is called now. A repo renamed since global-law recorded
    its URL (swiss-law → switzerland-law) is found by the pinned commit it contains, so its append-only check is not
    skipped. Only git, no network: the commits are already in the clone."""
    shas = sorted({v for k, v in pins.items() if k.startswith('path:')})
    if not shas:
        return None
    done = subprocess.run(['git', 'cat-file', '--batch-check'], cwd=repo, input='\n'.join(shas) + '\n',
                          capture_output=True, encoding='utf-8', errors='replace')
    held = [line.split()[0] for line in done.stdout.splitlines() if line.endswith(' commit') or ' commit ' in line]
    return held[0] if len(held) == 1 else None


def targets(args: list[str]) -> tuple[list[str], int]:
    """The repos to check: each argument, or for a global-law checkout (a folder holding manifest.json) every corpus
    its manifest lists that is checked out there. Also the number listed but not checked out."""
    out, absent = [], 0
    for a in args:
        manifest = Path(a) / 'manifest.json'
        if re.match(r'https?://|git@', a) or not manifest.is_file():
            out.append(a)
            continue
        for c in json.loads(manifest.read_text(encoding='utf-8')).get('corpora', []):
            if (Path(a) / c['path'] / '.git').exists():
                out.append(str(Path(a) / c['path']))
            else:
                absent += 1
    return out, absent


def check_one(target: str, until: str, pin_arg: str | None, pins: dict[str, str]) -> tuple[list[str], list[str]]:
    """Check one repo folder or URL and print its result; (fatal, warnings)."""
    tmp = tempfile.mkdtemp(prefix='check-corpus-')
    try:
        if re.match(r'https?://|git@', target):
            # Blobless: every check reads commits, trees and a few small files (fetched on demand), so the clone of
            # a corpus of millions of commits (Brazil, India, Turkey) stays a fraction of its size.
            if git('clone', '-q', '--bare', '--filter=blob:none', target, tmp, cwd=Path('.')).returncode:
                print(f'FAIL: cannot clone {target}')
                return [f'cannot clone {target}'], []
            repo = Path(tmp)
            name = target.rstrip('/').removesuffix('.git').rsplit('/', 1)[1]
        else:
            repo = Path(target).resolve()
            url = git('config', '--get', 'remote.origin.url', cwd=repo).stdout.strip()
            name = url.rstrip('/').removesuffix('.git').rsplit('/', 1)[-1] if url else target
        pin = pin_arg or pins.get(name) or pin_held_by(repo, pins)
        fatal, warn = problems(repo, until, pin)
    finally:
        _remove_tree(Path(tmp))  # git packs are read-only on Windows: TemporaryDirectory would leave them behind
    for w in warn:
        print(f'warning: {w}')
    for f in fatal:
        print(f'FAIL: {f}')
    print(f"{name}: {'FAIL' if fatal else 'pass'} ({len(fatal)} problem(s), {len(warn)} warning(s)"
          + (f'; checked against global-law pin {pin[:7]}' if pin else '; not yet pinned by global-law') + ')')
    return fatal, warn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('repo', nargs='+', help='repo folders or URLs, or a global-law checkout (its checked-out corpora)')
    ap.add_argument('--until', default=None, help='the build date (default today)')
    ap.add_argument('--pin', default=None, help='the commit global-law pins now (default: read from global-law); '
                                                'one repo only')
    ap.add_argument('--strict', action='store_true', help='record-standard problems refuse (exit 3) instead of warning')
    a = ap.parse_args()
    global STRICT
    STRICT = STRICT or a.strict
    import datetime as dt
    until = a.until or dt.date.today().isoformat()
    repos, absent = targets(a.repo)
    if a.pin and len(repos) != 1:
        raise SystemExit('--pin is the pin of one repo')
    pins = {} if a.pin else previous_pins()
    results = [check_one(r, until, a.pin, pins) for r in repos]
    if len(results) > 1 or absent:
        failed = sum(1 for f, _ in results if f)
        no_cj = sum(1 for f, w in results if any(x.startswith(NO_CORPUS_JSON) for x in f + w))
        print(f'\n{len(results)} corpora checked: {len(results) - failed} pass, {failed} fail; {no_cj} of '
              f'{len(results)} have no corpus.json'
              + (f'; {absent} listed in manifest.json are not checked out here' if absent else ''))
    # 3: refused by the record standard (REFUSED: the pointer loop must not move the pin); 1: any other failure.
    fatal = [p for f, _ in results for p in f]
    sys.exit(EXIT_REFUSED if any(is_refusal(p) for p in fatal) else EXIT_FAIL if fatal else 0)


if __name__ == '__main__':
    main()
