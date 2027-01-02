"""tools/describe.py's description of a corpus with no corpus.json, from the files its build publishes, read here from
a dictionary instead of GitHub.

  python -m unittest tests.test_describe -v
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / 'tools'))
try:
    import describe
finally:
    del sys.path[0]

COMMITS = ('day,kind,law,acts,files,branch\n'
           '2015-03-10,start,,perda-2015-001-prasarana,39,main\n'
           '2016-12-05,start,,perda-2016-012-retribusi,5,main\n')
README = ('# Lamongan\n\n**Each Perda as enacted, not yet a history of amendments.** JDIH publishes each Perda as its '
          'signed copy; there is no consolidated text. ... its amendments are not applied to the Perda it amends, and '
          'a repeal is not applied.\n')


class HistoryDerivation(unittest.TestCase):
    """Audit row 79: the Indonesian builder writes each Perda as enacted as the publisher's starting text (Kind:
    publisher, commits.csv kind start, no law), which the rows alone read as current text only. A history the corpus
    declares in data/repo.json is kept as declared; undeclared, the README's as-enacted statement decides."""

    def describe_with(self, files: dict[str, str]) -> dict:
        saved = describe.fetch_text, describe.remote_heads
        describe.fetch_text = lambda repo, sha, name: files.get(name, '')
        describe.remote_heads = lambda repo: set()
        try:
            return describe.describe('indonesia/east-java/lamongan-regency/acts', 'a' * 40, 'lexifina/x')[0]
        finally:
            describe.fetch_text, describe.remote_heads = saved

    def test_declared_history_is_kept(self):
        repo = {'country': 'ID-JI-LAMONGAN', 'name': 'Lamongan', 'publisher': 'JDIH', 'history': 'as-enacted'}
        entry = self.describe_with({'data/repo.json': json.dumps(repo), 'data/commits.csv': COMMITS})
        self.assertEqual(entry['history'], 'as-enacted')
        self.assertNotIn('history', entry['derived'])
        self.assertIn('each act as enacted, later changes not applied', entry['coverage'])
        # Declared over what the rows alone would say, whatever the README says.
        repo['history'] = 'current-only'
        entry = self.describe_with({'data/repo.json': json.dumps(repo), 'data/commits.csv': COMMITS, 'README.md': README})
        self.assertEqual(entry['history'], 'current-only')

    def test_readme_as_enacted_over_publisher_rows(self):
        repo = {'country': 'ID-JI-LAMONGAN', 'name': 'Lamongan', 'publisher': 'JDIH'}
        entry = self.describe_with({'data/repo.json': json.dumps(repo), 'data/commits.csv': COMMITS, 'README.md': README})
        self.assertEqual(entry['history'], 'as-enacted')
        self.assertIn('history', entry['derived'])
        entry = self.describe_with({'data/repo.json': json.dumps(repo), 'data/commits.csv': COMMITS})
        self.assertEqual(entry['history'], 'current-only')  # nothing says otherwise
        # An act with several versions is in force, whatever the README says.
        several = COMMITS + '2018-01-01,law,Perda 2/2018,perda-2016-012-retribusi,5,main\n'
        entry = self.describe_with({'data/repo.json': json.dumps(repo), 'data/commits.csv': several, 'README.md': README})
        self.assertEqual(entry['history'], 'in-force')


class InheritCodes(unittest.TestCase):
    """A corpus with no code takes its place's: a state's code for its courts, the country's for a national court."""

    def test_codes_come_from_the_place(self):
        corpora = [{'path': 'united-states/alabama/acts', 'code': 'US-AL'},
                   {'path': 'united-states/alabama/appellate/caselaw'},
                   {'path': 'netherlands/hoge-raad/caselaw'},
                   {'path': 'switzerland/schwyz/caselaw'},
                   {'path': 'switzerland/uri/caselaw', 'iso_path': 'ch/ur/caselaw'},
                   {'path': 'nowhere/court/caselaw'}]
        folders = {'switzerland/schwyz': {'code': 'CH-SZ'}, 'netherlands': {'code': 'NL'},
                   'switzerland': {'code': 'CH'}, 'switzerland/uri': {'level': 'subdivision'}}
        describe.inherit_codes(corpora, folders, lambda p: folders.get(p.split('/')[0], {}).get('code', ''))
        self.assertEqual([c.get('code') for c in corpora], ['US-AL', 'US-AL', 'NL', 'CH-SZ', 'CH-UR', None])


class FolderIds(unittest.TestCase):
    """A folder's id has the form its corpora's ids have; its ISO 3166-2 code is `code`."""

    def test_folder_ids(self):
        corpora = [{'path': 'argentina/buenos-aires/acts', 'iso_path': 'ar/buenos-aires/acts'},
                   {'path': 'argentina/chaco/city/acts', 'iso_path': 'ar/chaco/city/acts'},
                   {'path': 'united-kingdom/uk/legislation', 'iso_path': 'gb/uk/legislation'}]
        for folder, code, want in (('argentina', 'AR', 'ar'), ('argentina/buenos-aires', 'AR', 'ar/buenos-aires'),
                                   ('argentina/chaco', 'AR', 'ar/chaco'), ('united-kingdom/uk', 'GB', 'gb/uk'),
                                   ('spain/national', 'ES', 'es/national'), ('international', 'INT', 'international')):
            self.assertEqual(describe.folder_id(folder, corpora, code), want)


class RemoteHeads(unittest.TestCase):
    def test_a_slow_answer_is_a_fetch_error(self):
        """A git call that runs out of time is tried again, then reported as unread; it once ended the run."""
        def slow(*args, **kwargs):
            raise describe.subprocess.TimeoutExpired('git', 120)
        saved = describe.subprocess.run, describe.time.sleep
        describe.subprocess.run, describe.time.sleep = slow, lambda s: None
        try:
            with self.assertRaises(describe.FetchError):
                describe.remote_heads('lexifina/x')
        finally:
            describe.subprocess.run, describe.time.sleep = saved


if __name__ == '__main__':
    unittest.main()
