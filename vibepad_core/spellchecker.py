"""Fast offline spell checker with Damerau-Levenshtein suggestions and custom dictionary."""

import os
import re
from typing import Dict, List, Set, Tuple

_CORE_WORDS_RAW = """
a about above across act action active actual actually add added adding addition additional
address admin after again against age ago agree ahead air all allow allowed allowing almost
alone along already also although always am among amount an and angle animal another answer
any anyone anything appear apple application apply approach appropriate area argue arm around
arrange array arrive art article as ask assist assistant at attach attack attempt attend
attention attitude audio author auto automatic automatically available average avoid aware away
back background backup bad balance ball band bank bar base basic basis be bear beat beautiful
became because become bed been before began begin beginning behind being believe below beside
best better between beyond big bill binary bit black block blue board boat body book border
both bottom box branch break bridge brief bright bring broad broke brother brought brown build
building built burn bus business busy but buy by
call called came can cannot capability capable capacity capital car card care careful carry
case cat catch category cause cell center central century certain certainly chair chance change
changed character charge chart check checked checking child children choice choose chose
church circle city claim class clean clear clearly client clipboard clock close closed closer
cloud code coffee cold collect college color column combine come command comment common
community company compare complete completely component computer condition config configuration
confirm connect connection consider consist constant construct contact contain content context
continue control convert copy copyright core corner correct cost could count country course
cover create created creating creation critical cross current currently cursor custom cut
dark data database date day dead deal dear death debate decide decision deep default defense
define definition degree deliver demand department depend describe description design desktop
detail detect detected detection determine develop developer development device did die
difference different difficult difficulty dinner direct direction directly directory discover
discuss discussion display distance divide do document documentation does dog done door double
down draw dream drive driver drop due during
each early earth east easy eat edge edit editor education effect effective effort either
element else email embed embedded empty enable enabled end energy engine enjoy enough enter
entire environment equal equipment error escape especially essential establish even evening
event ever every everyone everything evidence exact exactly example except exchange excite
execute executive exercise exist existing exit expect experience experiment explain express
extend extension extra eye
face fact factor fail failure fair fall family famous far farm fast father favor fear feature
feed feel feet fell felt field fight figure file fill final finally find fine finger finish
fire first fish fit five fix fixed flat floor flow fly focus follow following food foot for
force foreign forest forget form format former forward found four free freedom friend from
front full function fundamental further future
game garden gas gather gave general generally generate get girl give given glad glass go god
gold gone good got government grand grass gray great green ground group grow growth guess guide
had hair half hand handle hang happen happy hard has have he head health hear heard heart heat
heavy held help helpful her here high highlight highlighted highlighter highly him himself his
history hit hold home hope horse hospital hot hotel hour house how however huge human hundred
husband
i idea identify if image imagine immediate immediately impact implement important improve
in include including increase indeed independent index individual industry information initial
input insert inside install instance instead instruction instrument interest interesting
internal international internet into introduce invention invest investigate involve is island
issue it item its itself
job join joy judge jump just
keep kept key keyboard kick kid kill kind king kitchen knew know knowledge
labor lady laid lake land language large largely last late later laugh law lay lead leader
learn least leave led left leg legal less let letter level library license lie life lift light
like likely limit line link list listen little live local locate location long look lose loss
lost lot love low
machine made main maintain maintainer major majority make man manage management manager many
map mark market marriage marry master match material matter may maybe me meal mean meaning
measure media medical meet meeting member memory mention menu message method middle might
mile military million mind mine minute miss missing mistake mix mode model modern moment money
month more morning most mother motion mountain mouse mouth move movement movie much music must
my myself
name nation national nature near nearly necessary need network never new news next nice night
no none nor normal north not note nothing notice notification notify now number
object observe obtain obvious obviously occasion occur ocean of off offer office officer
official often oh oil ok okay old on once one only open operate operation operator opinion
opportunity option or order organization organize other otherwise our out outside over own
owner
package page pain paint pair paper paragraph parent park part particular particularly party
pass past paste path pattern pay peace people per percent perform perhaps period person
personal phone photo pick picture piece place plan plane plant play please plus point police
policy political poor popular population position positive possible post power practice
prepare present president press pressure pretty prevent price pride primary print private
probably problem procedure process produce product production professional program programming
project promise proper properly property protect prove provide public pull purpose push put
quality question quick quickly quiet quite
race radio raise ran range rate rather reach read ready real reality realize really reason
receive recent recently recognize record red reduce refer reflect region regular relation
relationship release remain remember remove repeat replace reply report represent require
research resource respect respond response responsibility rest result return reveal review
rich right ring rise risk river road rock role room round rule run running
safe safety said same save saw say scale scene school science scientist score screen sea
search season seat second secret section security see seek seem seen select selection self
sell send sense sentence separate series serious serve service set setting settle seven
several shake shall shape share sharp she sheet ship shoot shop short should shoulder show
shown side sight sign significant similar simple simply since sing single sister sit site
situation size skill skin sleep smooth snow so social society soft software soil sold soldier
solid solution solve some somebody someone something sometimes son song soon sort sound source
south space speak special specific speech speed spell spellcheck spend spent sport spread
spring square staff stage stand standard star start state statement station stay step stick
still stock stone stop store story straight strange street strength strong structure student
study stuff style subject succeed success successful such sudden suddenly suffer suggest
suit summer sun support suppose sure surface syntax system
table take taken talk tall task tax teach teacher team technology tell ten tend term test text
than thank that the their them themselves then theory there therefore these they thick thin
thing think third this those though thought thousand threat three through throughout throw
thus tie time title to today together told tomorrow tonight too took tool top total touch
toward town track trade tradition train training travel treat tree trip trouble true truth
try turn twelve twenty two type typical
under understand union unit unite universal university unless until up upon us use used user
usual usually
value various version very view village visit voice vote
wait walk wall want war warm was watch water way we wear weather week weight well went were
west western what whatever when where whether which while white who whole whom whose why wide
wife wild will win wind window wish with within without woman women wonder word work worker
working world worry would write writer writing written wrong wrote
yard yeah year yellow yes yet you young your yourself
vibepad python tkinter linux ubuntu kubuntu debian fedora rhel windows macos github json yaml
toml ini xml html css javascript typescript bash powershell dockerfile makefile sql regex utf
rtf png jpeg gif bmp webp clipboard toolbar statusbar shortcut undo redo
"""

WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z']{1,30}\b")
URL_OR_EMAIL_RE = re.compile(r"(https?://\S+|www\.\S+|\S+@\S+\.\S+)")


class SpellChecker:
    """Offline spell checker with Damerau-Levenshtein correction candidates."""

    def __init__(self, custom_dict_path: str):
        self.custom_dict_path = custom_dict_path
        self.dictionary: Set[str] = set()
        self.session_ignored: Set[str] = set()
        self._suggestion_cache: Dict[str, List[str]] = {}
        self._load_dictionaries()

    def _load_dictionaries(self) -> None:
        for line in _CORE_WORDS_RAW.splitlines():
            for token in line.strip().split():
                self.dictionary.add(token.lower())

        for sys_dict in ("/usr/share/dict/words", "/usr/share/dict/american-english"):
            if os.path.isfile(sys_dict):
                try:
                    with open(sys_dict, "r", encoding="utf-8", errors="ignore") as f:
                        for w in f:
                            w = w.strip().lower()
                            if w.isalpha() and 2 <= len(w) <= 24:
                                self.dictionary.add(w)
                    break
                except OSError:
                    pass

        if os.path.isfile(self.custom_dict_path):
            try:
                with open(self.custom_dict_path, "r", encoding="utf-8") as f:
                    for w in f:
                        w = w.strip().lower()
                        if w:
                            self.dictionary.add(w)
            except OSError:
                pass

    def add_to_dictionary(self, word: str) -> None:
        clean = word.strip().lower()
        if not clean:
            return
        self.dictionary.add(clean)
        self._suggestion_cache.clear()
        try:
            os.makedirs(os.path.dirname(self.custom_dict_path), exist_ok=True)
            with open(self.custom_dict_path, "a", encoding="utf-8") as f:
                f.write(clean + "\n")
        except OSError:
            pass

    def ignore_word(self, word: str) -> None:
        self.session_ignored.add(word.strip().lower())

    def is_correct(self, word: str) -> bool:
        if not word or len(word) <= 1:
            return True
        if word.isupper() and len(word) <= 8:
            return True
        low = word.lower()
        if low in self.dictionary or low in self.session_ignored:
            return True
        if low.endswith("'s") and low[:-2] in self.dictionary:
            return True
        return False

    def find_misspelled_spans(self, text: str) -> List[Tuple[int, int, str]]:
        if not text:
            return []
        ignored_ranges: List[Tuple[int, int]] = [
            (m.start(), m.end()) for m in URL_OR_EMAIL_RE.finditer(text)
        ]

        def in_ignored(s: int, e: int) -> bool:
            for a, b in ignored_ranges:
                if s >= a and e <= b:
                    return True
            return False

        results: List[Tuple[int, int, str]] = []
        for match in WORD_RE.finditer(text):
            s, e = match.start(), match.end()
            if in_ignored(s, e):
                continue
            if (s > 0 and text[s - 1] == "_") or (e < len(text) and text[e] == "_"):
                continue
            word = match.group(0)
            if any(c.isupper() for c in word[1:]) and not word.isupper():
                continue
            if not self.is_correct(word):
                results.append((s, e, word))
        return results

    def suggest(self, word: str, max_suggestions: int = 5) -> List[str]:
        low = word.lower()
        if low in self._suggestion_cache:
            return self._suggestion_cache[low]

        edits1 = self._edits1(low)
        known1 = sorted(w for w in edits1 if w in self.dictionary)
        candidates = list(known1)

        if len(candidates) < max_suggestions:
            known2 = set()
            for e1 in list(edits1)[:120]:
                for e2 in self._edits1(e1):
                    if e2 in self.dictionary and e2 not in candidates:
                        known2.add(e2)
            candidates.extend(
                sorted(
                    known2,
                    key=lambda w: (abs(len(w) - len(low)), w[0] != low[0], w),
                )
            )

        if word[0].isupper():
            candidates = [c.capitalize() for c in candidates]

        result = candidates[:max_suggestions]
        self._suggestion_cache[low] = result
        return result

    @staticmethod
    def _edits1(word: str) -> Set[str]:
        letters = "abcdefghijklmnopqrstuvwxyz"
        splits = [(word[:i], word[i:]) for i in range(len(word) + 1)]
        deletes = [L + R[1:] for L, R in splits if R]
        transposes = [L + R[1] + R[0] + R[2:] for L, R in splits if len(R) > 1]
        replaces = [L + c + R[1:] for L, R in splits if R for c in letters]
        inserts = [L + c + R for L, R in splits for c in letters]
        return set(deletes + transposes + replaces + inserts)
