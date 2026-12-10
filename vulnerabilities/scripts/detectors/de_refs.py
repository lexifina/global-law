"""Shared by the Germany-only detectors (owi_de.py, subref_de.py): whether a citation belongs to another act that is
named after it, which section a list element that starts with 'Absatz N' continues, and where a sentence begins."""
from __future__ import annotations
import re

# one more link of a citation chain: ', § 7 Absatz 2', ' und 9', ' in Verbindung mit § 9 Absatz 1 Nummer 2', ', die §§ 32d'
LINK = re.compile(
    r"\s*,?\s*(?:(?:und|oder|sowie|bis|jeweils|auch|in\s+Verbindung\s+mit|i\.\s?V\.\s?m\.)\s+)*"
    r"(?:(?:des|der|die|den|dem)\s+(?=§))?"
    r"(?:§§?\s*\d+[a-z]?"
    r"|(?:Absatz|Absätze|Abs\.|Satz|Sätze|Nummer|Nummern|Nr\.|Buchstabe|Buchstaben|Buchst\.|Halbsatz|Unterabsatz|Alternative)"
    r"\s+(?:\d+[a-z]?|[a-z])\b"
    r"|(?:Abschnitt|Abschnitte|Kapitel|Teil)\s+(?:[IVXLC]+|\d+[a-z]?)\b"
    r"|\d+[a-z]?\b)")
# what follows a chain and names another act: 'des Gesetzes', 'desselben Gesetzes', 'Apothekengesetz', 'BVerfGG', or an
# earlier version, 'in der Fassung'. After an article the name starts with a capital: 'der zuständigen Behörde' is none.
OTHER_ACT = re.compile(
    r"\s*,?\s*(?:(?:des|der|dem|im|in\s+der|aus\s+dem|nach\s+dem|nach\s+der|desselben|derselben)\s+"
    r"(?=[A-ZÄÖÜ]|(?:\w+\s+)?Fassung\b)(?!(?:Falle?|Fällen|Sinne|Rahmen|Absatz|Absatzes|Absätze|Sätze|Satz|Satzes|Nummer)\b)"
    r"|[A-ZÄÖÜ][\w-]*(?i:gesetz|gesetzes|gesetzbuch|gesetzbuchs|gesetzbuches|ordnung|verordnung)\b"
    r"|[A-ZÄÖÜ][A-Za-zÄÖÜäöüß]*[A-ZÄÖÜ][A-Za-zÄÖÜäöüß]*\b)")
# the mark of a list element, with its indentation: '3. ', '  a) '
MARK = re.compile(r"(\s*)(?:\d+[a-z]?\.|[a-z]{1,2}\))\s*")
SECTION_ABOVE = re.compile(r"§\s*(\d+[a-z]?)\s*$")
# a dot that does not end a sentence: 'Abs. 4', 'Nr. 2', 'Art. 3', 'i. V. m.', 'S. 21'
ABBR = re.compile(r"(?:\b(?:Abs|Nr|Nrn|Art|Buchst|Ziff|Anl|Anh|Bek|Kap|lit|Rn|vgl|bzw|ff|Unterabs|UAbs)|\b[A-Za-z])\.\s$")


def names_other_act(line: str, end: int) -> bool:
    """the citation ending at `end`, with any list it heads, belongs to an act named after it:
    '§ 324, 326, 330 oder 330a des Strafgesetzbuches', '§ 60 Absatz 1 Nummer 2 des Lebensmittel- und Futtermittelgesetzbuches'"""
    while (m := LINK.match(line, end)) and m.end() > end:   # to the end of the list of citations
        end = m.end()
    return bool(OTHER_ACT.match(line, end))


def section_above(lines: list[str], n: int, start: int) -> str | None:
    """the section that the opening words above line `n` end with, if the citation at `start` opens a list element:
    after '3. entgegen § 17', 'e) Absatz 3 nicht dafür sorgt …' is § 17 Absatz 3, not paragraph 3 of the citing section"""
    mark = MARK.fullmatch(lines[n], 0, start)
    if not mark:
        return None
    for line in reversed(lines[:n]):   # the opening words: the nearest line above that is indented less
        if line.strip() and (not (m := MARK.match(line)) or len(m.group(1)) < len(mark.group(1))):
            given = SECTION_ABOVE.search(line)
            return given.group(1) if given else None
    return None


def sentence_start(line: str, i: int) -> int:
    """where the sentence around `i` begins: the last '. ' or '; ' before it that is not an abbreviation's dot, or -1"""
    j = i
    while True:
        k = max(line.rfind(". ", 0, j), line.rfind("; ", 0, j))
        if k < 0 or line[k] == ";" or not ABBR.search(line, 0, k + 2):
            return k
        j = k
