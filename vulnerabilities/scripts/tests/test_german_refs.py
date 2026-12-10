"""Offline tests for detectors/de_refs.py, which owi_de.py and subref_de.py share: no corpus needed.
python -m unittest discover -s tests   (from vulnerabilities/scripts)"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "detectors"))
from de_refs import names_other_act, section_above, sentence_start  # noqa: E402


def after(line: str, cite: str) -> bool:
    return names_other_act(line, line.index(cite) + len(cite))


class OtherAct(unittest.TestCase):
    def test_name_of_several_words(self):
        self.assertTrue(after("handelt nach § 60 Absatz 1 Nummer 2 des Lebensmittel- und Futtermittelgesetzbuches ordnungswidrig.", "§ 60 Absatz 1"))
        self.assertTrue(after("über eine Prüfung nach § 16 Abs. 1 oder 2 der Makler- und Bauträgerverordnung falsch berichtet", "§ 16 Abs. 1"))

    def test_name_at_the_end_of_a_list(self):
        self.assertTrue(after("wenn die Tat nach § 324, 326, 330 oder 330a des Strafgesetzbuches mit Strafe bedroht ist.", "§ 324"))
        self.assertTrue(after("7. § 99 Absatz 6, § 132 Absatz 5 und § 260 Absatz 4 des Aktiengesetzes,", "§ 99 Absatz 6"))

    def test_name_without_an_article(self):
        self.assertTrue(after("nach § 14 Absatz 8 Apothekengesetz", "§ 14 Absatz 8"))
        self.assertTrue(after("nach § 73 Abs. 1a Nr. 24 IfSG", "§ 73 Abs. 1a"))

    def test_own_act(self):
        for line in ("entgegen § 12 Absatz 2 Satz 1 eine Anzeige nicht erstattet,", "nach § 12 Absatz 2 dieses Gesetzes,",
                     "nach § 12 Absatz 2 im Falle des Absatzes 3,",
                     "entgegen § 12 Absatz 2 der zuständigen Behörde eine Anzeige nicht erstattet,"):
            self.assertFalse(after(line, "§ 12 Absatz 2"), line)


class ListElement(unittest.TestCase):
    LINES = ["(1) Ordnungswidrig handelt, wer", "3. entgegen § 17", "  a) Absatz 3 nicht dafür sorgt, dass eine Person unterwiesen wird,",
             "  b) Absatz 7 einen Hinweis nicht gibt,", "4. entgegen Absatz 2 eine Meldung nicht macht."]

    def test_element_continues_the_section_above(self):
        self.assertEqual(section_above(self.LINES, 2, self.LINES[2].index("Absatz")), "17")
        self.assertEqual(section_above(self.LINES, 3, self.LINES[3].index("Absatz")), "17")

    def test_citation_inside_an_element_is_the_citing_sections(self):
        self.assertIsNone(section_above(self.LINES, 4, self.LINES[4].index("Absatz")))

    def test_opening_words_without_a_section(self):
        lines = ["(1) Ordnungswidrig handelt, wer entgegen", "1. Absatz 2 eine Meldung nicht macht."]
        self.assertIsNone(section_above(lines, 1, lines[1].index("Absatz")))


class Sentence(unittest.TestCase):
    def test_abbreviation_does_not_end_it(self):
        line = "Satz 1 gilt nicht. Die Frist nach § 17 Abs. 1 Satz 2, Absatz 3 beginnt mit der Zustellung."
        self.assertEqual(line[sentence_start(line, line.index("Absatz 3")) + 2:][:9], "Die Frist")
        line = "Die Pflichten nach Art. 5 Nr. 2, Absatz 3 bleiben unberührt."
        self.assertEqual(sentence_start(line, line.index("Absatz 3")), -1)

    def test_semicolon_ends_it(self):
        line = "§ 4 Abs. 2 gilt entsprechend; Absatz 3 bleibt unberührt."
        self.assertEqual(line[sentence_start(line, line.index("Absatz 3")) + 2:][:8], "Absatz 3")


if __name__ == "__main__":
    unittest.main()
