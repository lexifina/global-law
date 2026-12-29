#!/usr/bin/env python3
"""Write data/future-pins.tsv: for each pinned corpus with a future branch, the branch tip that tools/law.py may read
beside the pinned main commit. Standard library only.

Many corpora keep laws whose in-force day is still to come on a branch of their own (future, zukunft, futuro, ...),
not on main. tools/law.py reads main at the pin, plus the commits pin..future_sha when this file has a row for the
corpus, so a law becomes readable on its in-force day without any corpus repo being changed or repinned.

  python tools/future_pins.py                                   every pinned corpus, pins from HEAD
  python tools/future_pins.py --today 2026-11-04 --report r.json
  python tools/future_pins.py --pins fresh-pins.tsv             pins from a tsv (path<TAB>sha) instead of the tree
  python tools/future_pins.py --only sweden/national/acts --out -
  python tools/future_pins.py --print-tags                      the tag pushes that would protect the recorded shas

It is meant to be run by the repoint loop, before it commits, so that the gitlinks and the future pins move together
in the same root commit and a reading stays reproducible.

For every pinned corpus it asks the remote for its branches (git ls-remote), and for each corpus with a future branch
fetches main and that branch without blobs into a bare clone kept in the tree's git folder
(global-law-cache/future-clones/<path with / as ~>.git), shared and reused across runs. Each is then classed:

  linear    the future tip descends from the pinned main commit
  forked    it does not, but every law commit of main after the fork, up to the pin, is held on the branch (same
            author line with its raw date, same message, and main's blob at each path main's commit changes), and
            every main commit there that is not held on it only changes documentation: it deletes no file and
            touches no file the branch's own commits touch
  behind    neither: the branch has not caught up with the pin (or main moved or withdrew files the branch's own
            commits rely on); law.py then reads only those of its own commits made on the text main holds at the
            pin (or on text an earlier such commit left), and names the others already in force in a note
  diverged  not behind, but a branch commit has the author line, raw date and message of a main commit after the
            fork and other text at a path that commit changes: read beside main it would undo main's change;
            law.py then reads main alone
  unrelated, pin-missing, no-future-branch, ls-remote-failed, fetch-failed

Linear, forked and behind corpora get a row. A corpus of the tree's file (--tree-ref) that is pinned still and now
fails to class (diverged, fetch-failed, ...) keeps its old row, for its old main pin, so that law.py names its laws
in force that are not read rather than show older text with nothing said (audit row 60); the summary lists it under
kept. future_own counts the branch's own commits (not replays of main, nor its own earlier builds of laws main has
since published), due those whose In-force trailer is on or before --today, and due_unread the due ones law.py does
not read (made on text main has changed since).

A recorded future sha must stay reachable, because full rebuilds rewrite future branches: protect it with a tag
refs/tags/global-law/future-pinned-<sha> on the corpus repo (--print-tags lists them). This script never pushes or
writes to any remote.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FUTURE_NAMES = ('future', 'zukunft', 'futuro', 'futur', 'fremtidig', 'mellon', 'mishiko', 'avenir', 'framtid',
                'toekomst', 'e-ardhme', 'badeshte')
LOCAL_BRANCH = 'future-branch'
HEADER = '# corpus\tbranch\tfuture_sha\tmain_pin'
RECORDED = ('linear', 'forked', 'behind')


def run(args: list[str], cwd: Path | str | None = None, timeout: float | None = None) -> subprocess.CompletedProcess:
    """A git command that never prompts (the repoint loop runs it with no console); one that runs past `timeout`
    seconds counts as failed (exit 124)."""
    env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'never'}
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, b'', b'timed out')


def git(*args: str, cwd: Path | str = ROOT, check: bool = True) -> str:
    done = run(['git', *args], cwd)
    if check and done.returncode:
        raise RuntimeError(f"git {' '.join(args[:4])}: {done.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return done.stdout.decode('utf-8', 'replace')


def ok(*args: str, cwd: Path | str) -> bool:
    return run(['git', *args], cwd).returncode == 0


# ---- inputs -------------------------------------------------------------------------------------------------------

def read_pins(tree_ref: str, pins_tsv: str | None) -> dict[str, str]:
    if pins_tsv:
        pins = {}
        for line in Path(pins_tsv).read_text(encoding='utf-8').splitlines():
            if line.strip() and not line.startswith('#'):
                path, sha = line.split('\t')[:2]
                pins[path.strip()] = sha.strip()
        return pins
    pins = {}
    for line in git('ls-tree', '-r', '-d', tree_ref).splitlines():
        meta, path = line.split('\t', 1)
        mode, kind, sha = meta.split()
        if mode == '160000' and kind == 'commit' and not path.startswith('lean-proofs/'):  # not law (law.NOT_LAW_PINS)
            pins[path] = sha
    return pins


def read_urls(tree_ref: str) -> dict[str, str]:
    """path -> url, from .gitmodules at the tree ref (falling back to the working file)."""
    paths, urls = {}, {}
    done = subprocess.run(['git', 'config', '--blob', f'{tree_ref}:.gitmodules', '--get-regexp',
                           r'^submodule\..*\.(path|url)$'], cwd=ROOT, capture_output=True)
    if done.returncode:
        done = subprocess.run(['git', 'config', '-f', '.gitmodules', '--get-regexp', r'^submodule\..*\.(path|url)$'],
                              cwd=ROOT, capture_output=True)
    for line in done.stdout.decode('utf-8', 'replace').splitlines():
        key, _, value = line.partition(' ')
        name, _, field = key[len('submodule.'):].rpartition('.')
        (paths if field == 'path' else urls)[name] = value.strip()
    return {paths.get(name, name): url for name, url in urls.items()}


def previous_rows(tree_ref: str) -> dict[str, tuple[str, str, str]]:
    """{corpus: (branch, future_sha, main_pin)} of data/future-pins.tsv at the tree ref (none without the file)."""
    done = run(['git', 'show', f'{tree_ref}:data/future-pins.tsv'], ROOT)
    out = {}
    for line in (done.stdout.decode('utf-8', 'replace') if done.returncode == 0 else '').splitlines():
        parts = line.rstrip('\r').split('\t')
        if not line.startswith('#') and len(parts) == 4 and all(re.fullmatch(r'[0-9a-f]{40}', x) for x in parts[2:]):
            out[parts[0]] = (parts[1], parts[2], parts[3])
    return out


def manifest_branches() -> dict[str, str]:
    try:
        manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    out = {}

    def walk(node):
        if isinstance(node, dict):
            if node.get('path') and (node.get('future_branch') or node.get('future_branch_unread')):
                # the branch read now, or the one that exists but is not read yet (tools/describe.py)
                out[node['path']] = node.get('future_branch') or node['future_branch_unread']
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(manifest)
    return out


# ---- network ------------------------------------------------------------------------------------------------------

def ls_remote(url: str) -> list[str] | None:
    for _ in range(2):
        done = run(['git', 'ls-remote', '--heads', url], timeout=45)
        if done.returncode == 0:
            return [line.split('\trefs/heads/', 1)[1] for line in done.stdout.decode().splitlines() if '\t' in line]
    return None


def pick_branch(heads: list[str], preferred: str | None) -> str | None:
    if preferred and preferred in heads:
        return preferred
    for name in FUTURE_NAMES:
        if name in heads:
            return name
    return None


def fetch(repo: Path, url: str, branch: str, pin: str) -> str | None:
    """Fetch main and the branch blob-less into the bare clone; make sure the pin is there. Returns an error state."""
    if not (repo / 'HEAD').exists():
        repo.mkdir(parents=True, exist_ok=True)
        git('init', '--bare', '-q', str(repo), cwd=repo)
    refspecs = ['+refs/heads/main:refs/heads/main', f'+refs/heads/{branch}:refs/heads/{LOCAL_BRANCH}']
    done = None
    for _ in range(2):
        done = run(['git', 'fetch', '-q', '--filter=blob:none', '--no-tags', url, *refspecs], repo, timeout=300)
        if done.returncode == 0:
            break
    if done.returncode:
        return 'fetch-failed'
    if not ok('cat-file', '-e', pin + '^{commit}', cwd=repo):
        run(['git', 'fetch', '-q', '--filter=blob:none', '--no-tags', url, pin], repo, timeout=300)
        if not ok('cat-file', '-e', pin + '^{commit}', cwd=repo):
            return 'pin-missing'
    return None


# ---- classification -----------------------------------------------------------------------------------------------

def commits(repo: Path, *rng: str) -> dict[str, dict]:
    raw = git('log', '--first-parent', '--no-merges', '--date=raw',
              '--format=%x1d%H%x1f%an <%ae> %ad%x1f%(trailers:key=Kind,valueonly,separator=)'
              '%x1f%(trailers:key=In-force,valueonly,separator=)%x1f%B', *rng, cwd=repo)
    out = {}
    for chunk in raw.split('\x1d')[1:]:
        sha, author, kind, in_force, body = chunk.split('\x1f', 4)
        # CRLF as LF, as tools/law.py reads git's output (text mode): a message written with CRLF is its LF twin
        out[sha] = {'key': (author, body.replace('\r\n', '\n').strip()), 'kind': kind.strip(),
                    'in_force': in_force.strip()[:10],
                    'law': not author.startswith('Lexifina <') or kind.strip() == 'correction'}
    return out


def changes(repo: Path, sha: str) -> list[tuple[str, str]]:
    """(status, path) of a commit against its first parent."""
    out = git('diff-tree', '-r', '-m', '--first-parent', '--no-renames', '--no-commit-id', '--name-status', '--root',
              sha, cwd=repo)
    rows = []
    for line in out.splitlines():
        status, _, path = line.partition('\t')
        if path:
            rows.append((status[:1], path))
    return rows


def tree_changes(repo: Path, shas: list[str]) -> dict[str, frozenset]:
    """Each commit's changes against its first parent as (path, mode, blob id) after it (a zero id where it deletes
    the path), from one `git diff-tree --stdin` (trees only: works in the blob-less clones)."""
    shas = list(dict.fromkeys(shas))
    if not shas:
        return {}
    done = subprocess.run(['git', 'diff-tree', '--stdin', '-r', '-m', '--first-parent', '--no-renames', '--root',
                           '--no-abbrev'], cwd=repo, input=''.join(s + '\n' for s in shas).encode(),
                          capture_output=True)
    if done.returncode:
        raise RuntimeError(f"git diff-tree --stdin: {done.stderr.decode('utf-8', 'replace').strip()[:300]}")
    out: dict[str, set] = {s: set() for s in shas}
    sha = None
    for line in done.stdout.decode('utf-8', 'replace').splitlines():
        if line.startswith(':'):
            meta, _, path = line.partition('\t')
            parts = meta.split()
            if sha is not None and len(parts) >= 5:
                out[sha].add((path, parts[1], parts[3]))
        elif line.strip():
            sha = line.split()[0]
            out.setdefault(sha, set())
    return {s: frozenset(v) for s, v in out.items()}


ZERO_SHA = '0' * 40


def holds(repo: Path, sha: str, change: frozenset) -> bool:
    """Whether a commit's tree has each path of `change` (another commit's tree_changes) at that commit's blob, or
    lacks it where that commit deletes it. Trees only (git ls-tree): works in the blob-less clones."""
    want = {path: blob for path, _, blob in change}
    have: dict[str, str] = {}
    paths = sorted(want)
    for i in range(0, len(paths), 200):  # keep the command line short
        done = run(['git', '--literal-pathspecs', 'ls-tree', '-r', '-z', '--full-tree', sha, '--', *paths[i:i + 200]],
                   repo)
        if done.returncode:
            return False
        for entry in done.stdout.decode('utf-8', 'replace').split('\0'):
            meta, _, path = entry.partition('\t')
            if path:
                have[path] = meta.split()[2]
    return all(have.get(path, ZERO_SHA) == blob for path, blob in want.items())


LAYOUT_MAP = 'data/paths.json'  # as tools/law.py


def names_at_pin(repo: Path, pin: str, fork: str):
    """As tools/law.py _names_at_pin: path -> its name at the pin, for a file a documentation commit of main moved
    (unchanged) after the fork."""
    step: dict[str, str] = {}
    raw = git('-c', 'core.quotePath=false', 'log', '--first-parent', '--no-merges', '--reverse', '--raw', '--no-abbrev',
              '--find-renames=100%', '--diff-filter=R', '--format=%x1d%(trailers:key=Kind,valueonly,separator=)', pin,
              f'^{fork}', cwd=repo)
    try:
        folders = json.loads(git('show', f'{pin}:{LAYOUT_MAP}', cwd=repo)).get('paths') or {}
    except Exception:  # no map, or not one this reads: git's own pairing
        folders = {}

    def mapped(old: str) -> str | None:
        parts = old.split('/')
        return next((f"{folders['/'.join(parts[:i])]}/" + '/'.join(parts[i:]) for i in range(len(parts) - 1, 0, -1)
                     if isinstance(folders.get('/'.join(parts[:i])), str)), None)
    for chunk in raw.split('\x1d')[1:]:
        kind, *lines = chunk.split('\n')
        if kind.strip() == 'documentation':
            pairs = [line.split('\t')[1:3] for line in lines if line.startswith(':') and line.count('\t') == 2]
            news = {new for _, new in pairs}
            for old, new in pairs:  # git pairs files of the same text as it likes: the map says which folder each went to
                want = mapped(old)
                step[old] = want if want in news else new

    def now(path: str) -> str:
        seen = {path}
        while path in step and step[path] not in seen:
            path = step[path]
            seen.add(path)
        return path
    return now


def published_own(repo: Path, pin: str, main_after: dict, own: dict, now=str) -> set[str]:
    """The branch's own commits (another message than any main commit) that main has since published: every path one
    changes is at its blob in the pin's tree (absent, for a deletion), and a main commit after the fork makes that
    very change with the same In-force day (audit row 59: Czechia's branch built a repeal before main published it).
    As tools/law.py _published: not the branch's own, and not read beside main (main's commit is)."""
    dated = {s: c['in_force'] for s, c in own.items() if re.fullmatch(r'\d{4}-\d{2}-\d{2}', c['in_force'])}
    if not dated or not main_after:
        return set()
    made: dict[tuple, set] = {}
    for sha, ch in tree_changes(repo, list(main_after)).items():
        for path, _, blob in ch:
            made.setdefault((now(path), blob), set()).add(main_after[sha]['in_force'])
    changed = {sha: frozenset((now(path), mode, blob) for path, mode, blob in ch)
               for sha, ch in tree_changes(repo, list(dated)).items()}
    return {sha for sha, ch in changed.items()
            if ch and all(dated[sha] in made.get((path, blob), ()) for path, _, blob in ch) and holds(repo, pin, ch)}


def unread_commits(repo: Path, pin: str, fut: str, skip: set, now=str) -> list[str]:
    """As tools/law.py _unread: the commits of pin..fut (less `skip`, the copies of main's) that law.py does not read,
    because at a path one changes it starts from text that is neither main's at the pin nor one that an earlier read
    commit left (the branch is behind main there), and the text it leaves is neither either. Trees only: works in the
    blob-less clones."""
    raw = git('-c', 'core.quotePath=false', 'log', '--first-parent', '--no-merges', '--reverse', '--raw', '--no-renames',
              '--no-abbrev', '--format=%x1d%H', f'{pin}..{fut}', cwd=repo)
    seq = []
    for chunk in raw.split('\x1d')[1:]:
        sha, *lines = chunk.strip().split('\n')
        ch = []
        for line in lines:
            if line.startswith(':') and '\t' in line:
                meta, _, path = line.partition('\t')
                f = meta.split()
                if path != LAYOUT_MAP:
                    ch.append((now(path), f[2], f[3]))
        if len({p for p, _, _ in ch}) < len(ch):  # a file moved to the name the pin has: one change, from text to text
            one: dict[str, list] = {}
            for p, old, new in ch:
                was = one.setdefault(p, [ZERO_SHA, ZERO_SHA])
                was[0] = old if old != ZERO_SHA else was[0]
                was[1] = new if new != ZERO_SHA else was[1]
            ch = [(p, old, new) for p, (old, new) in one.items() if old != new]
        seq.append((sha.strip(), ch))
    want = sorted({p for sha, ch in seq if sha not in skip for p, _, _ in ch})
    at_pin: dict[str, str] = {}
    for i in range(0, len(want), 200):  # keep the command line short
        done = run(['git', '--literal-pathspecs', 'ls-tree', '-r', '-z', '--full-tree', pin, '--', *want[i:i + 200]],
                   repo)
        if done.returncode:  # never a guess: the corpus is reported as an error, and its old row kept
            raise RuntimeError(f"git ls-tree {pin[:10]}: {done.stderr.decode('utf-8', 'replace').strip()[:200]}")
        for entry in done.stdout.decode('utf-8', 'replace').split('\0'):
            meta, _, path = entry.partition('\t')
            if path:
                at_pin[path] = meta.split()[2]
    allowed = {p: {at_pin.get(p, ZERO_SHA)} for p in want}
    unread = []
    for sha, ch in seq:
        if sha in skip:
            continue
        if all(old in allowed[p] or new in allowed[p] for p, old, new in ch):
            for p, _, new in ch:
                allowed[p].add(new)
        else:
            unread.append(sha)
    return unread


def classify(repo: Path, pin: str, fut: str, today: str) -> dict:
    linear = ok('merge-base', '--is-ancestor', pin, fut, cwd=repo)
    fork = git('merge-base', pin, fut, cwd=repo, check=False).strip()
    if not fork:
        return {'state': 'unrelated', 'reason': 'no merge base between the pin and the branch'}
    main_after = commits(repo, pin, f'^{fork}')
    main_law = {c['key'] for c in main_after.values() if c['law']}
    fut_rows = commits(repo, fut, f'^{pin}')
    held = {c['key'] for c in fut_rows.values()}
    main_keys = {c['key'] for c in main_after.values()}
    own = {s: c for s, c in fut_rows.items() if c['key'] not in main_keys}
    now = str if linear else names_at_pin(repo, pin, fork)
    published = set() if linear else published_own(repo, pin, main_after, own, now)
    own = {s: c for s, c in own.items() if s not in published}

    def is_due(c: dict) -> bool:
        return bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', c['in_force'])) and c['in_force'] <= today
    result = {'future_own': len(own), 'due': sum(1 for c in own.values() if is_due(c))}
    if linear:
        return {'state': 'linear', 'reason': '', **result}
    missing = main_law - held
    if missing:
        # law.py reads of it only its own commits made on main's text at the pin (unread_commits)
        unread = unread_commits(repo, pin, fut, published | {s for s, c in fut_rows.items() if c['key'] in main_keys}, now)
        return {'state': 'behind', 'reason': f'{len(missing)} law commit(s) of main after the fork not on the branch',
                **result, 'due_unread': sum(1 for s in unread if s in own and is_due(own[s]))}
    # A commit counts as a copy of main's only if its tree also holds main's blob at each path main's commit changes
    # (the same change, or text the branch had already): one with main's author line, date and message but other
    # text there would, read beside main, undo main's change. One diff-tree for all, ls-tree only where they differ.
    on_main: dict[tuple, list[str]] = {}
    for sha, c in main_after.items():
        on_main.setdefault(c['key'], []).append(sha)
    candidates = {sha: on_main[c['key']] for sha, c in fut_rows.items() if c['key'] in on_main}
    changed = tree_changes(repo, [*candidates, *(m for ms in candidates.values() for m in ms)])
    copies = {sha for sha, ms in candidates.items()
              if any(changed.get(sha) == changed.get(m) for m in ms)
              or any(holds(repo, sha, changed.get(m, frozenset())) for m in ms)}
    # One followed on the branch by a true copy of the same main commit is superseded, as tools/law.py _replays
    # reads it: the branch's earlier version of a law main published later, then replayed by append_future.py.
    diverged = [sha for sha, ms in candidates.items() if sha not in copies
                and not any(c != sha and set(candidates[c]) & set(ms)
                            and ok('merge-base', '--is-ancestor', sha, c, cwd=repo) for c in copies)]
    if diverged:
        return {'state': 'diverged', 'reason': f"{len(diverged)} commit(s) on the branch carry the author, date and "
                f"message of a main commit but other text at a path it changes: "
                f"{', '.join(s[:10] for s in diverged[:5])}"
                + (f' (+{len(diverged) - 5} more)' if len(diverged) > 5 else ''), **result}
    own_paths: set[str] = set()
    for sha in own:
        own_paths.update(path for _, path in changes(repo, sha))
    bad = []
    for sha, c in main_after.items():
        if c['key'] in held:
            continue
        rows = changes(repo, sha)
        deleted = [p for s, p in rows if s == 'D']
        overlap = [p for _, p in rows if p in own_paths]
        if deleted or overlap:
            bad.append(f"{sha[:10]} ({len(deleted)} deleted, {len(overlap)} touched by the branch's own commits"
                       f"{': ' + ', '.join((deleted + overlap)[:3]) if deleted or overlap else ''})")
    unread = unread_commits(repo, pin, fut, published | set(candidates), now)
    result['due_unread'] = sum(1 for s in unread if s in own and is_due(own[s]))
    if bad:
        return {'state': 'behind', 'reason': 'docs commit(s) of main not on the branch delete or overlap: '
                + '; '.join(bad[:5]) + (f' (+{len(bad) - 5} more)' if len(bad) > 5 else ''), **result}
    return {'state': 'forked', 'reason': '', **result}


def work(path: str, url: str, branch: str, pin: str, cache: Path, today: str) -> dict:
    repo = cache / (path.replace('/', '~') + '.git')
    row = {'corpus': path, 'url': url, 'branch': branch, 'pin': pin, 'fut': None}
    try:
        error = fetch(repo, url, branch, pin)
        fut = git('rev-parse', f'refs/heads/{LOCAL_BRANCH}', cwd=repo, check=False).strip() or None
        row['fut'] = fut
        if error:
            return {**row, 'state': error, 'reason': ''}
        return {**row, **classify(repo, pin, fut, today)}
    except Exception as exc:  # noqa: BLE001 - one corpus failing must not stop the run
        return {**row, 'state': 'error', 'reason': str(exc)[:300]}


# ---- main ---------------------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--cache', help='folder of bare clones (default: <git dir>/global-law-cache/future-clones)')
    ap.add_argument('--jobs', type=int, default=16)
    ap.add_argument('--today', default=dt.date.today().isoformat())
    ap.add_argument('--only', nargs='+', metavar='PATH', help='only these corpora (rows of others are dropped)')
    ap.add_argument('--out', default='data/future-pins.tsv', help="tsv to write, relative to the tree; '-' = stdout")
    ap.add_argument('--report', help='write every corpus checked, with its state, as JSON')
    ap.add_argument('--pins', help='tsv path<TAB>sha to use instead of the tree gitlinks')
    ap.add_argument('--tree-ref', default='HEAD', help='tree revision to read gitlinks and .gitmodules from')
    ap.add_argument('--print-tags', action='store_true',
                    help='print "<url> <future_sha> refs/tags/global-law/future-pinned-<future_sha>" per recorded row')
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8')

    cache = Path(a.cache) if a.cache else \
        (ROOT / git('rev-parse', '--git-path', 'global-law-cache').strip()).resolve() / 'future-clones'
    cache.mkdir(parents=True, exist_ok=True)
    pins = read_pins(a.tree_ref, a.pins)
    urls = read_urls(a.tree_ref)
    preferred = manifest_branches()
    if a.only:
        pins = {p: s for p, s in pins.items() if p in set(a.only)}

    report: list[dict] = []
    todo = []
    with ThreadPoolExecutor(a.jobs) as pool:
        listed = dict(zip(pins, pool.map(lambda p: ls_remote(urls[p]) if p in urls else None, pins)))
    for path, pin in sorted(pins.items()):
        heads = listed[path]
        if path not in urls:
            report.append({'corpus': path, 'pin': pin, 'state': 'no-url', 'reason': 'not in .gitmodules'})
        elif heads is None:
            report.append({'corpus': path, 'url': urls[path], 'pin': pin, 'state': 'ls-remote-failed', 'reason': ''})
        elif (branch := pick_branch(heads, preferred.get(path))) is None:
            report.append({'corpus': path, 'url': urls[path], 'pin': pin, 'state': 'no-future-branch',
                           'reason': f"manifest names {preferred[path]!r}, not on the remote"
                           if path in preferred else ''})
        else:
            todo.append((path, urls[path], branch, pin))
    with ThreadPoolExecutor(a.jobs) as pool:
        report += list(pool.map(lambda t: work(*t, cache, a.today), todo))
    report.sort(key=lambda r: r['corpus'])

    rows = [r for r in report if r['state'] in RECORDED]
    # A pinned corpus whose row the tree's file has, and which fails to class this time (diverged, a fetch that
    # failed, ...), keeps that row: law.py then reads main alone and names the branch's laws in force that it does
    # not read, where dropping the row would show older text with nothing said (audit row 60).
    recorded = {r['corpus'] for r in rows}
    kept = []
    for path, (branch, fut, old_pin) in sorted(previous_rows(a.tree_ref).items()):
        if path in pins and path not in recorded:
            kept.append(path)
            rows.append({'corpus': path, 'url': urls.get(path, ''), 'branch': branch, 'fut': fut, 'pin': old_pin})
    rows.sort(key=lambda r: r['corpus'])
    tsv = HEADER + '\n' + ''.join(f"{r['corpus']}\t{r['branch']}\t{r['fut']}\t{r['pin']}\n" for r in rows)
    if a.out == '-':
        sys.stdout.write(tsv)
    else:
        out = ROOT / a.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(tsv.encode('utf-8'))
    if a.print_tags:
        for r in rows:
            print(f"{r['url']} {r['fut']} refs/tags/global-law/future-pinned-{r['fut']}")
    if a.report:
        Path(a.report).write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8',
                                  newline='\n')

    counts: dict[str, int] = {}
    for r in report:
        counts[r['state']] = counts.get(r['state'], 0) + 1
    notable = [r for r in report if r.get('due') or (r['state'] not in RECORDED and r['state'] != 'no-future-branch')]
    summary = {
        'today': a.today,
        'pinned': len(pins),
        'states': dict(sorted(counts.items())),
        'recorded': len(rows),
        'corpora_with_due': sum(1 for r in report if r.get('due')),
        'due_total': sum(r.get('due', 0) for r in report),
        'due_visible': sum(r.get('due', 0) - r.get('due_unread', 0) for r in report if r['state'] in RECORDED),
        'due_unread': sum(r.get('due_unread', 0) for r in report if r['state'] in RECORDED),
        'kept': kept,
        'corpora': [{k: r.get(k) for k in ('corpus', 'branch', 'state', 'future_own', 'due', 'due_unread', 'reason')}
                    for r in notable],
    }
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
