"""tools/check_corpus.py's pin diff of data/acts.json (act_ends_lost), on small corpora built here, and on
spain-law's real history when a clone of it is named in $SPAIN_LAW_GIT.

  python -m unittest tests.test_check_corpus -v
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / 'tools'))
sys.path.insert(0, str(HERE / 'tests'))
try:
    import check_corpus
    from test_law_fixtures import Corpus, run
finally:
    del sys.path[:2]

UNTIL = '2026-11-05'


def acts(*rows: dict) -> str:
    return json.dumps({'acts': list(rows)}, indent=1)


def row(path: str, **kw) -> dict:
    return {'path': path, 'status': 'in force', 'repealed': None, 'expired': None, **kw}


class PinDiff(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix='gl-pin-diff-'))
        self.addCleanup(self.close)
        c = self.c = Corpus(self.d / 'repo')
        (c.path / 'REPRODUCE.md').write_text('x', encoding='utf-8')
        (c.path / 'corpus.json').write_text(json.dumps({
            'corpus': 'xx/national/acts', 'name': 'XX', 'language': 'en', 'history_from': '2000-01-01',
            'record_to': '2026-11-01', 'in_force_trailer': 'In-force'}), encoding='utf-8')
        run('add', '-A', cwd=c.path)
        c.commit('Act 1 of 2000', {'a/s1.md': 'A\n', 'b/s1.md': 'B\n', 'c/s1.md': 'C\n'}, In_force='2000-01-01')
        self.rows = [row('a', status='expired'), row('b', status='repealed', repealed='2010-05-01'), row('c')]
        self.pin = c.commit('Lexifina', {'data/acts.json': acts(*self.rows)}, Kind='documentation')

    def close(self):
        def writable(func, path, _):  # git writes its objects read-only, which Windows will not delete
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(self.d, onerror=writable)

    def fatal(self) -> list[str]:
        return check_corpus.act_ends_lost(self.c.path, self.pin)

    def write(self, *rows: dict, **trailers) -> str:
        return self.c.commit('Lexifina', {'data/acts.json': acts(*rows)}, Kind='documentation', **trailers)

    def test_pin_diff_fails_when_act_ends_are_lost(self):
        # spain-law d4839ce: "expired" (no day) became "as captured", a status readers do not know.
        self.write(row('a', status='as captured', vigencia_agotada='S'), *self.rows[1:])
        fatal = [f for f in check_corpus.problems(self.c.path, UNTIL, self.pin)[0] if 'data/acts.json' in f]
        self.assertEqual(len(fatal), 1, fatal)
        self.assertEqual(fatal, self.fatal())
        self.assertIn('1 act(s) that readers end at the pinned commit', fatal[0])
        self.assertIn('1 no longer ended; e.g. a)', fatal[0])
        self.assertIn('Act-ends-reviewed', fatal[0])
        # Not without a pin, and not at the pin itself.
        self.assertFalse([f for f in check_corpus.problems(self.c.path, UNTIL)[0] if 'data/acts.json' in f])

    def test_a_row_added_passes(self):
        self.write(*self.rows, row('d', status='repealed', repealed='2020-01-01'))
        self.assertEqual(self.fatal(), [])

    def test_a_restored_end_passes(self):
        self.write(row('a', status='as captured'), *self.rows[1:])
        self.write(*self.rows)  # spain-law 645ca52 / 57854db: the status set back
        self.assertEqual(self.fatal(), [])

    def test_a_lost_day_or_a_dropped_row_fails(self):
        self.write(self.rows[0], row('b', status='repealed', repealed=None), self.rows[2])
        fatal = self.fatal()
        self.assertTrue(fatal and '1 no longer from a day; e.g. b)' in fatal[0], fatal)
        self.write(self.rows[2])
        fatal = self.fatal()
        self.assertTrue(fatal and '2 no longer ended' in fatal[0], fatal)

    def test_a_later_end_day_is_not_a_loss(self):
        self.write(self.rows[0], row('b', status='repealed', repealed='2011-05-01'), self.rows[2])
        self.assertEqual(self.fatal(), [])

    def test_the_trailer_excuses_only_its_own_commit(self):
        self.write(row('a'), *self.rows[1:], Act_ends_reviewed='BOE lists act a as in force again (BOE-A-1)')
        self.assertEqual(self.fatal(), [])
        self.write(row('a'), row('b', status='as captured', repealed='2010-05-01'), self.rows[2])
        fatal = self.fatal()  # readers do not know the status, but end b by its day: still ended
        self.assertEqual(fatal, [])
        self.write(row('a'), row('b', status='in force', repealed='2010-05-01'), self.rows[2])
        fatal = self.fatal()  # an in-force status hides the day: b is no longer ended, and nothing says why
        self.assertTrue(fatal and '1 no longer ended; e.g. b)' in fatal[0], fatal)

    def test_the_trailer_must_be_in_the_trailer_block(self):
        self.c.commit('Lexifina', {'data/acts.json': acts(row('a'), *self.rows[1:])},
                      Kind='documentation\n\nAct-ends-reviewed: written in the body, not as a trailer\n\nMore text.')
        self.assertTrue(self.fatal())


SPAIN = os.environ.get('SPAIN_LAW_GIT')


class RecordStandard(unittest.TestCase):
    """The record standard's refusals (audit rows 77-80): what builders write their own way and readers would have to
    guess is refused ("refused (<code>): ...", exit 3), so the pointer loop does not move the pin. Commit checks look
    at the commits added since the pin; what is already pinned only warns, as the history cannot change."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix='gl-standard-'))
        self.addCleanup(self.close)
        # The refusals below are what --strict gives; by default they are warnings (see test_advisory_by_default).
        self.addCleanup(setattr, check_corpus, 'STRICT', check_corpus.STRICT)
        check_corpus.STRICT = True

    def close(self):
        def writable(func, path, _):
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(self.d, onerror=writable)

    def test_advisory_by_default(self):
        # Alan, 6 Nov 2026: fast pinning comes first. Without --strict a record-standard problem is a warning, so the
        # pointer loop (which calls problems() as it is) never holds a pin for one.
        c = self.corpus({'history': 'in-force', 'publisher': 'Register'})
        c.commit('Register', {'a/s1.md': 'two\n'}, In_force='2001-01-01', Kind='Wibble')
        check_corpus.STRICT = False
        fatal, warn = check_corpus.problems(c.path, UNTIL, None)
        self.assertFalse([f for f in fatal if check_corpus.is_refusal(f)], fatal)
        self.assertTrue(any(w.startswith('record standard (advisory') and 'kind' in w for w in warn), warn)

    def test_corpus_id_three_or_four_parts(self):
        # Zug's cities (ch/zug/baar/acts) were refused while four-part paths were already in use (2026-12-02).
        for cid, ok in (('ch/zug/baar/acts', True), ('xx/national/acts', True), ('xx/acts', False),
                        ('international/ohada/acts', True),
                        ('ch/zug/baar/x/acts', False)):
            c = self.corpus({'corpus': cid, 'history': 'in-force'})
            c.commit('Register', {'a/s1.md': 'one\n'}, In_force='2001-01-01')
            fatal, _ = check_corpus.problems(c.path, UNTIL, None)
            self.assertEqual(not any('is not <iso>/<level>' in f for f in fatal), ok, (cid, fatal))

    def corpus(self, corpus_json: dict | None = None, repo_json: dict | None = None) -> Corpus:
        c = Corpus(self.d / f'repo{len(list(self.d.iterdir()))}')
        files = {'REPRODUCE.md': 'x\n'}
        if corpus_json is not None:
            files['corpus.json'] = json.dumps({'corpus': 'xx/national/acts', 'name': 'XX', 'language': 'en',
                                               'history_from': '2000-01-01', 'record_to': '2026-11-01',
                                               'in_force_trailer': 'In-force', 'citation': {
                                                   'file': '([a-z0-9-]+)/s([0-9]+)\\.md', 'cites': 's {n}'},
                                               **corpus_json})
        if repo_json is not None:
            files['data/repo.json'] = json.dumps(repo_json)
            files['jurisdiction.json'] = json.dumps({'name': 'XX', 'code': 'XX'})
        c.commit('Lexifina', files, Kind='documentation')
        return c

    def refusals(self, c: Corpus, pin: str | None = None) -> tuple[list[str], list[str]]:
        fatal, warn = check_corpus.problems(c.path, UNTIL, pin)
        return [f for f in fatal if check_corpus.is_refusal(f)], warn

    # Row 77: an unknown Kind, and a law credited to the publisher, are refused when new; pinned ones only warn.
    def test_kind_and_publisher_refusals(self):
        c = self.corpus({'history': 'in-force', 'publisher': 'Register'})
        c.commit('Act 1 of 2000', {'a/s1.md': 'one\n'}, In_force='2000-01-01', Kind='law')
        pin = c.commit('Register', {'a/s1.md': 'two\n'}, In_force='2001-01-01', Kind='Wibble')
        refused, warn = self.refusals(c)
        self.assertTrue(any(f.startswith('refused (kind):') and "'wibble' (1)" in f for f in refused), refused)
        self.assertTrue(any(f.startswith('refused (publisher):') and "'Register'" in f for f in refused), refused)
        refused, warn = self.refusals(c, pin)  # already pinned: warnings
        self.assertEqual(refused, [])
        self.assertTrue(any('already pinned' in w and 'wibble' in w for w in warn), warn)
        c.commit('Register', {'a/s1.md': 'three\n'}, In_force='2002-01-01', Kind='Amend')
        refused, warn = self.refusals(c, pin)
        self.assertEqual([f.split(':')[0] for f in refused], ['refused (publisher)'], refused)
        self.assertIn(f'added since the pin {pin[:7]}', refused[0])
        # Kinds readers know, credited to laws, pass.
        ok = self.corpus({'history': 'in-force'})
        ok.commit('Act 1 of 2000', {'a/s1.md': 'one\n'}, In_force='2000-01-01', Kind='AsMade')
        ok.commit('Register', {'a/s1.md': 'two\n'}, In_force='2001-01-01', Kind='Unattributed')
        self.assertEqual(self.refusals(ok)[0], [])

    # Row 78: a corpus that says its versions were replayed, though each names the publisher's own compilation.
    def test_history_label_replayed_with_compilations(self):
        c = self.corpus({'history': 'replayed'})
        c.commit('Act 1 of 2000', {'a/s1.md': 'one\n'}, In_force='2000-01-01', Kind='law', Compilation_id='C2000')
        c.commit('Act 2 of 2001', {'a/s1.md': 'two\n'}, In_force='2001-01-01', Kind='law', Compilation_id='C2001')
        refused, _ = self.refusals(c)
        self.assertEqual(len(refused), 1, refused)
        self.assertTrue(refused[0].startswith('refused (history):'))
        self.assertIn("declare history 'in-force'", refused[0])
        c.commit('Act 3 of 2002', {'a/s1.md': 'three\n'}, In_force='2002-01-01', Kind='law')  # one replayed version
        self.assertEqual(self.refusals(c)[0], [])
        bad = self.corpus({'history': 'compiled'})
        bad.commit('Act 1 of 2000', {'a/s1.md': 'one\n'}, In_force='2000-01-01', Kind='law')
        self.assertTrue(any(f.startswith("refused (history): corpus.json history 'compiled'") for f in self.refusals(bad)[0]))

    # Row 79: data/repo.json may declare the history too; in an as-enacted record a law is not the publisher's
    # starting text.
    def test_as_enacted_declared_in_repo_json(self):
        c = self.corpus(repo_json={'name': 'XX', 'publisher': 'JDIH X', 'history': 'as-enacted'})
        pin = c.commit('JDIH X', {'perda-2016-012/pasal-001.md': 'Pasal 1\n'}, In_force='2016-12-05', Kind='publisher')
        refused, _ = self.refusals(c)
        self.assertTrue(any(f.startswith('refused (as-enacted):') and '(data/repo.json)' in f for f in refused), refused)
        self.assertEqual(self.refusals(c, pin)[0], [])
        c.commit('Perda Lamongan 4/2026', {'perda-2026-004/pasal-001.md': 'Pasal 1\n'}, In_force='2026-04-23', Kind='law')
        self.assertEqual(self.refusals(c, pin)[0], [])  # credited to the law itself
        odd = self.corpus(repo_json={'name': 'XX', 'history': 'publisher'})
        odd.commit('Act 1', {'a/s1.md': 'one\n'}, In_force='2000-01-01', Kind='law')
        self.assertTrue(any(f.startswith("refused (history): data/repo.json history 'publisher'")
                            for f in self.refusals(odd)[0]))

    # 2026-12-01: a corpus moved into its standard layout (data/layout-moves.tsv) must not get its old folders back.
    def test_layout_regression(self):
        c = self.corpus({'history': 'in-force'})
        c.commit('Act 1 of 2000', {'title-1/s1.md': 'one\n'}, In_force='2000-01-01', Kind='law')
        c.commit('Lexifina', {'title-1/s1.md': None, 'code/title-1/s1.md': 'one\n',
                              'data/layout-moves.tsv': 'old\tnew\ntitle-1\tcode/title-1\n'}, Kind='documentation')
        fatal, _ = check_corpus.problems(c.path, UNTIL, None)
        self.assertFalse([f for f in fatal if 'layout-moves' in f], fatal)
        c.commit('Act 2 of 2001', {'title-1/s2.md': 'two\n'}, In_force='2001-01-01', Kind='law')
        fatal, _ = check_corpus.problems(c.path, UNTIL, None)
        hits = [f for f in fatal if 'layout-moves' in f]
        self.assertEqual(len(hits), 1, fatal)
        self.assertIn('title-1 (moved to code/title-1)', hits[0])

    # Row 80: a listing page's view and download counters, or its posting date, in an act folder's name.
    def test_path_furniture(self):
        c = self.corpus({'history': 'as-enacted'})
        c.commit('Perda 4/2021', {'perda-2021-004-kawasan-tanpa-rokok-18-april-2022-tahun-2021-137-views-105-downloads/'
                                  'pasal-001.md': 'one\n'}, In_force='2021-01-01', Kind='law')
        pin = c.commit('Perda 14/2015', {'perda-2015-014-pedagang-kaki-lima-6-november-2025-tahun/pasal-001.md': 'x\n'},
                       In_force='2016-03-15', Kind='law')
        refused, _ = self.refusals(c)  # not yet pinned: every cluttered folder is refused
        self.assertEqual([f.split(':')[0] for f in refused], ['refused (path)'], refused)
        self.assertIn('2 folder(s)', refused[0])
        # Already pinned: kept as published, a warning only (renaming would cut the acts' dated history; Lamongan,
        # 6 Nov 2026). A cluttered folder added after the pin is still refused.
        refused, warn = self.refusals(c, pin)
        self.assertEqual(refused, [])
        self.assertTrue(any('2 pinned folder(s)' in w for w in warn), warn)
        c.commit('Perda 1/2022', {'perda-2022-001-x-4-november-2022-tahun-2022-12-views-3-downloads/pasal-001.md': 'y\n'},
                 In_force='2022-02-01', Kind='law')
        refused, _ = self.refusals(c, pin)
        self.assertEqual([f.split(':')[0] for f in refused], ['refused (path)'], refused)
        self.assertIn('1 folder(s)', refused[0])
        for name in ('perda-2019-008-badan-usaha-milik-desa-10-november-2020-tahun-2019-73-views-72',
                     'perda-2021-015-penanggulangan-bencana-21-november', 'x-lihat-unduh'):
            self.assertTrue(check_corpus.PATH_FURNITURE.search(name), name)
        for name in ('perda-2021-004-kawasan-tanpa-rokok', 'ley-de-1-de-enero-de-2000', 'act-1-of-may-2000',
                     'review-of-views-2020', 'BOE-A-1996-4718', 'perda-2026-002-infrastruktur-pasif-telekomunikasi-tahun'):
            self.assertFalse(check_corpus.PATH_FURNITURE.search(name), name)

    def test_exit_code_says_refused(self):
        c = self.corpus({'history': 'replayed'})
        c.commit('Act 1 of 2000', {'a/s1.md': 'one\n'}, In_force='2000-01-01', Kind='law', Compilation_id='C2000')
        pin = c.commit('Lexifina', {'README.md': 'x\n'}, Kind='documentation')
        cmd = [sys.executable, '-X', 'utf8', str(HERE / 'tools' / 'check_corpus.py'), str(c.path), '--pin', pin,
               '--until', UNTIL]
        env = {k: v for k, v in os.environ.items() if k != 'GITLAW_STRICT_RECORD'}
        done = subprocess.run(cmd + ['--strict'], capture_output=True, encoding='utf-8', env=env)
        self.assertEqual(done.returncode, check_corpus.EXIT_REFUSED, done.stdout + done.stderr)
        self.assertIn('FAIL: refused (history):', done.stdout)
        # Without --strict the same problem is a warning and the run passes: the pointer loop is never held by it.
        done = subprocess.run(cmd, capture_output=True, encoding='utf-8', env=env)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn('record standard (advisory', done.stdout)


@unittest.skipUnless(SPAIN, 'set SPAIN_LAW_GIT to a clone of lexifina/spain-law (blob-less is enough)')
class SpainHistory(unittest.TestCase):
    """The regression that motivated the check, on the real commits: the gate must have held d4839ce."""

    def ends_lost(self, pin: str, head: str) -> list[str]:
        sha = lambda c: run('rev-parse', f'{c}^{{commit}}', cwd=SPAIN)
        return check_corpus.act_ends_lost(Path(SPAIN), sha(pin), sha(head))

    def test_d4839ce_fails(self):
        lost = self.ends_lost('ee54e80', 'd4839ce')
        self.assertTrue(lost and '834 act(s)' in lost[0], lost)

    def test_the_fixes_pass(self):
        self.assertEqual(self.ends_lost('d4839ce', '4d77ced'), [])
        self.assertEqual(self.ends_lost('4cc99eb', '57854db'), [])
        self.assertEqual(self.ends_lost('ee54e80', '57854db'), [])

    def test_the_live_pin_step_still_lost_418(self):
        lost = self.ends_lost('ee54e80', '4cc99eb')
        self.assertTrue(lost and '418 act(s)' in lost[0], lost)


if __name__ == '__main__':
    unittest.main()


class CitationRule(unittest.TestCase):
    """A declared citation rule that git grep reads differently from how it looks is reported (global-law #46)."""

    def test_quantifier_after_a_multibyte_character(self):
        bad = check_corpus.citation_problems({'file': '(chapter-[0-9]/part-[a-z])/([0-9][A-Z][0-9]+\\.[0-9]+)\\.md',
                                              'cites': '(USSG|§§?|section) ?§? ?{n}([^0-9]|$)'})
        self.assertTrue(any('non-ASCII' in p for p in bad), bad)
        good = check_corpus.citation_problems({'file': '()chapter-[0-9]/part-[a-z]/(?P<n>[0-9][A-Z][0-9]+\\.[0-9]+)\\.md',
                                               'cites': '(USSG|§|section) ?(§ ?)?{n}([^0-9]|$)'})
        self.assertEqual(good, [])


class BoundedMemory(unittest.TestCase):
    """A history past check_corpus.HUGE is read as it streams, with only new commits' rows and redated commits indexed:
    the verdicts must match the ordinary read's (what is already pinned may only lose its publisher audit warning)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix='gl-bounded-'))
        self.addCleanup(lambda: check_corpus._remove_tree(self.d))
        c = self.c = Corpus(self.d / 'repo')
        (c.path / 'REPRODUCE.md').write_text('x', encoding='utf-8')
        (c.path / 'corpus.json').write_text(json.dumps({
            'corpus': 'xx/national/acts', 'name': 'XX', 'language': 'en', 'history_from': '2000-01-01',
            'record_to': '2026-11-01', 'in_force_trailer': 'In-force', 'publisher': 'XX Gazette'}), encoding='utf-8')
        run('add', '-A', cwd=c.path)
        c.commit('XX Gazette', {'a/s1.md': 'A0\n'}, In_force='2000-01-01', Kind='baseline')
        self.typo = c.commit('Act 2 of 2005', {'a/s1.md': 'A1\n'}, In_force='0205-03-01', Enacted='2005-02-01')
        c.commit('XX Gazette', {'b/s1.md': 'B1\n'}, In_force='2006-01-01')  # read as the publisher's change
        c.commit('Act 9 of 2010', {'a/s1.md': 'A2\n'}, In_force='2010-01-01')
        c.commit('Act 3 of 2004', {'c/s1.md': 'C1\n', 'a/s1.md': 'A1b\n'}, In_force='2004-06-01')  # end block, stale
        c.commit('Act 4 of 2011', {'d/s1.md': 'D\n'}, In_force='1 March 2011', Kind='correction')
        self.head = c.commit('Lexifina', {'README.md': 'r\n'}, Kind='documentation',
                             Redates=[f'{self.typo[:9]} 2005-03-01'])

    def both(self, pin):
        saved = check_corpus.HUGE
        try:
            check_corpus.HUGE = 10 ** 9
            plain = check_corpus.problems(self.c.path, UNTIL, pin)
            check_corpus.HUGE = 0
            bounded = check_corpus.problems(self.c.path, UNTIL, pin)
        finally:
            check_corpus.HUGE = saved
        return plain, bounded

    def test_unpinned_history_reads_the_same(self):
        plain, bounded = self.both(None)
        self.assertEqual(plain, bounded)
        self.assertTrue(any('end blocks' in w for w in plain[1]), plain[1])
        self.assertTrue(any('older version at HEAD' in w for w in plain[1]), plain[1])

    def test_pinned_history_differs_only_in_the_publisher_audit(self):
        plain, bounded = self.both(self.head)
        self.assertEqual(plain[0], bounded[0])
        keep = lambda ws: [w for w in ws if 'credited to the publisher' not in w and 'bounded memory' not in w]  # noqa: E731
        self.assertEqual(keep(plain[1]), keep(bounded[1]))
        self.assertTrue(any('bounded memory' in w for w in bounded[1]), bounded[1])

    def test_sparse_redates_index_matches(self):
        self.assertEqual(check_corpus.reader_redates(self.c.path), check_corpus.reader_redates(self.c.path, sparse=True))
        self.assertEqual(check_corpus.reader_redates(self.c.path)['applied'][0][1], self.typo)

    def test_records_stream_like_split(self):
        out = subprocess.run(['git', 'log', '--format=%x1d%H%x1f%s'], cwd=self.c.path, capture_output=True,
                             encoding='utf-8').stdout
        self.assertEqual(list(check_corpus.git_records('log', '--format=%x1d%H%x1f%s', cwd=self.c.path)),
                         out.split('\x1d')[1:])
