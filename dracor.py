"""Reading DraCor TEI files (https://dracor.org).

A DraCor file records who speaks where, but not who stands on stage: it has
no <move>, no castList annotation and no milestone spine.  It is read with
one segmentation -- DraCor's own segments -- and its graphs are co-speaking
graphs, which is DraCor's edge rule.  This module holds what differs from a
SkeneGraph file: detection, the segment rule, and the header conventions for
persons, titles and the play id.  The body walk in `parser.py` does the rest.

The segment rule follows dracor-api (`dutil:get-segments` in
modules/util.xqm), so that a network drawn here can be compared with the one
DraCor publishes:

  1. the play's own `refsDecl/citeStructure[@unit="scene"]/@match`;
  2. the corpus-level rule from the corpus's `corpus.xml`, of which only the
     corpora listed in `CORPUS_SEGMENT_RULES` are known here;
  3. otherwise DraCor's heuristic.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional

from lxml import etree

log = logging.getLogger("SkeneGraph-Net.dracor")

NS = {"tei": "http://www.tei-c.org/ns/1.0"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# Corpus-level segment rules, copied from each corpus's corpus.xml
# (refsDecl/citeStructure[@unit="scene"]/@match).  GreekDraCor:
# github.com/dracor-org/greekdracor, corpus.xml, read 2026-11-28.
# Corpora whose segments are the play's structural parts (prologue,
# parodos, episodes, stasima, parabasis): SkeneGraph's large sequences.
# Where such a play has no level above its segments, they are read as
# large-seq; elsewhere DraCor's segments are middle-seq.
PARTS_CORPORA = {"greek"}

CORPUS_SEGMENT_RULES = {
    "greek": (
        "/tei:TEI//tei:body//tei:div[@type='textpart' and @subtype = "
        "('choral', 'episode', 'Agon', 'Choral', 'Episode', 'Exodus', "
        "'Lyric-Scene', 'Parabasis', 'Parodos', 'Prologue')]"
    ),
}

# DraCor's fallback, in dracor-api's order.  lxml evaluates XPath 1.0, so the
# XQuery `//(a | b)` is written as a union of two paths; a union is returned
# in document order, as the XQuery one is.
_HEURISTIC_SCENES = ("//tei:body//tei:div2[@type='scene']"
                     " | //tei:body//tei:div1[tei:sp and not(tei:div2)]")
_HEURISTIC_DIV1 = "//tei:body//tei:div1"
_HEURISTIC_DIV = ("//tei:body//tei:div[tei:sp or "
                  "(@type='scene' and not(.//tei:sp))]")

# XPath 2.0 general comparison with a sequence, `X = ('a', 'b')`, which
# XPath 1.0 lacks.  Rewritten as `(X = 'a' or X = 'b')`.
_SEQ_COMPARISON = re.compile(
    r"(@?[\w:.-]+)\s*=\s*\(\s*((?:'[^']*'|\"[^\"]*\")"
    r"(?:\s*,\s*(?:'[^']*'|\"[^\"]*\"))*)\s*\)")
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"")


def is_dracor(root) -> bool:
    """Whether the file comes from DraCor.

    DraCor's corpora do not mark this uniformly.  Accepted are
    `<TEI type="dracor">`, `<publisher xml:id="dracor">` and a link to the
    play's DraCor entity (`https://dracor.org/entity/...`) in the header or
    the <standOff>; each of the corpora checked has at least one of them.
    """
    if (root.get("type") or "").strip().lower() == "dracor":
        return True
    return bool(root.xpath(
        "boolean(tei:teiHeader//tei:publisher[@xml:id = 'dracor']"
        " | (tei:teiHeader | tei:standOff)"
        "//@*[starts-with(., 'https://dracor.org/entity/')])",
        namespaces=NS))


def file_is_dracor(path) -> bool:
    """`is_dracor` on a file.

    A file that cannot be read is not DraCor here; parsing it reports why.
    """
    try:
        tree = etree.parse(str(path), etree.XMLParser(
            resolve_entities=False, no_network=True))
    except (etree.XMLSyntaxError, OSError):
        return False
    return is_dracor(tree.getroot())


def corpus_of(root) -> str:
    """The corpus name from the DraCor id: `greek000043` -> `greek`."""
    m = re.match(r"[a-z]+", root.get(XML_ID) or "")
    return m.group(0) if m else ""


def _xpath1(match: str) -> str:
    """Bring a citeStructure @match into XPath 1.0 form for lxml."""
    return _SEQ_COMPARISON.sub(
        lambda m: "(" + " or ".join(
            f"{m.group(1)} = {q}" for q in _QUOTED.findall(m.group(2))) + ")",
        match)


def _evaluate(root, match: str) -> Optional[List]:
    """Elements selected by `match`, or None if lxml cannot evaluate it."""
    try:
        found = root.xpath(_xpath1(match), namespaces=NS)
    except etree.XPathError as exc:
        log.warning("segment rule %r cannot be evaluated (%s)", match, exc)
        return None
    if not isinstance(found, list):
        return None
    return [e for e in found if isinstance(e, etree._Element)]


def segment_divs(root) -> List:
    """The elements DraCor treats as the play's segments, in document order."""
    for cs in root.findall(
            ".//tei:encodingDesc/tei:refsDecl/tei:citeStructure", NS):
        if cs.get("unit") == "scene" and cs.get("match"):
            found = _evaluate(root, cs.get("match"))
            if found is not None:
                log.info("DraCor segments: the play's citeStructure (%d)",
                         len(found))
                return found
            break
    corpus = corpus_of(root)
    rule = CORPUS_SEGMENT_RULES.get(corpus)
    if rule:
        found = _evaluate(root, rule)
        if found:
            log.info("DraCor segments: the %s corpus rule (%d)", corpus,
                     len(found))
            return found
        # An older file of the corpus, encoded before the rule (GreekDraCor's
        # div1/div2 Aristophanes of 2019), matches nothing: DraCor's fallback
        # applies, which for these files is the div1 level.
        log.info("DraCor segments: the %s corpus rule matches nothing",
                 corpus)
    body = root.find(".//tei:body", NS)
    if body is None:
        return []
    if not body.findall(".//tei:div", NS) and not body.findall(".//tei:div1", NS):
        log.info("DraCor segments: no divisions, the whole body is one segment")
        return [body]
    if root.xpath("//tei:body//tei:div2[@type='scene']", namespaces=NS):
        xp = _HEURISTIC_SCENES
    elif root.xpath(_HEURISTIC_DIV1, namespaces=NS):
        xp = _HEURISTIC_DIV1
    else:
        xp = _HEURISTIC_DIV
    found = root.xpath(xp, namespaces=NS)
    log.info("DraCor segments: the heuristic %s (%d)", xp, len(found))
    return found


def _text(el) -> str:
    """Normalised text of an element, <note>s left out (as DraCor does)."""
    parts = [el.text or ""]
    for child in el:
        if (not isinstance(child.tag, str)
                or etree.QName(child).localname != "note"):
            parts.append("".join(child.itertext()) if isinstance(child.tag, str)
                         else "")
        parts.append(child.tail or "")
    return " ".join("".join(parts).split())


_DIVISIONS = ("div", "div1", "div2")


def outer_divisions(segments: List) -> List:
    """The level above DraCor's segments, or [] if the play has none.

    A segment's outer unit is the nearest enclosing division (the act of a
    scene); a segment with none is its own outer unit (Terence's prologue
    beside the acts).  The level exists when it groups the segments into
    at least two units and is coarser than they are: a single enclosing
    division (GreekDraCor's `edition`, GerDraCor's one `part`) divides
    nothing, and segments with no enclosing division group nothing.
    """
    members = set(segments)
    outer = []
    for seg in segments:
        parent = next((a for a in seg.iterancestors()
                       if etree.QName(a).localname in _DIVISIONS
                       and a not in members), None)
        unit = parent if parent is not None else seg
        if unit not in outer:
            outer.append(unit)
    return outer if 2 <= len(outer) < len(segments) else []


SEGMENTS_NOTE = "the segments DraCor uses"


def level_notes(play) -> dict:
    """What each SkeneGraph level of a DraCor play holds, for the dashboard:
    {"middle-seq": "the segments DraCor uses", "large-seq": "DraCor: acts"},
    or {"large-seq": "the segments DraCor uses"} for a GreekDraCor play."""
    if not play.middle_seqs:
        return {"large-seq": SEGMENTS_NOTE} if play.large_seqs else {}
    notes = {"middle-seq": SEGMENTS_NOTE}
    types = [d.type for d in play.large_seqs if d.type]
    if play.large_seqs:
        kind = max(set(types), key=types.count).lower() if types else ""
        notes["large-seq"] = ("DraCor: " + kind + ("" if kind.endswith("s") else "s")
                              if kind else "DraCor: the divisions above its segments")
    return notes


def segment_title(el) -> Optional[str]:
    """The segment's title.

    DraCor's title first: every <head> of each enclosing <div> and of the
    segment itself, joined by " | " ("ACT 1 | Scene 1").  A segment with no
    head of its own -- in GerDraCor a `location` div, named only by the stage
    direction it opens with -- adds that opening <stage>, so that the
    segments under one heading can be told apart.  A segment without any
    head (GreekDraCor) is named by its type and line range ("episode,
    ll. 1-95").  None when there is nothing to give.
    """
    heads = [_text(h) for div in reversed(list(el.iterancestors(
                 "{%s}div" % NS["tei"])))
             for h in div.findall("tei:head", NS)]
    own = el.findall("tei:head", NS)
    heads += [_text(h) for h in own]
    if not own:
        first = next((c for c in el if isinstance(c.tag, str)), None)
        if first is not None and etree.QName(first).localname == "stage":
            heads.append(_text(first))
    heads = [h for h in heads if h]
    if not heads:
        # GreekDraCor's segments have no heads: name the part and its lines.
        name = el.get("subtype") or el.get("type")
        # A range only where both ends are numbered: older files number
        # every fifth line, and the nearest numbered line is not the end.
        lines = list(el.iter("{%s}l" % NS["tei"]))
        first, last = ((lines[0].get("n"), lines[-1].get("n")) if lines
                       else (None, None))
        if name and first and last:
            return f"{name}, ll. {first}–{last}"
        return name
    return " | ".join(heads)


def _names(el, tag: str, play_lang: str):
    """(name in the play's language, English name) of a <person>/<personGrp>.

    DraCor gives the name in the play's own language without @xml:lang and
    the English one with xml:lang="en"; a `type="variant"` name is skipped.
    """
    own = en = ""
    for n in el.findall(f"tei:{tag}", NS):
        if n.get("type"):
            continue
        txt = " ".join("".join(n.itertext()).split())
        lang = n.get(XML_LANG)
        if lang == "en":
            en = en or txt
        elif lang in (None, play_lang):
            own = own or txt
    return own, en


def _name_from_id(cid: str) -> str:
    """A display name from a Folger id, for a person ShakeDraCor names with a
    cast-group heading or the bare id: `MESSENGERS.ENGLISH.1_1H6` ->
    `Messengers (English 1)`, `GravediggersCompanion_Ham` ->
    `Gravediggers Companion`."""
    base = cid.rsplit("_", 1)[0] if "_" in cid else cid
    parts = [p for p in base.split(".") if p]
    if not parts:
        return cid
    def word(p: str) -> str:
        if p.isdigit():
            return p
        if p.isupper():
            return p.capitalize()
        # CamelCase as Folger writes it: GravediggersCompanion.
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", p)
    rest = " ".join(word(p) for p in parts[1:])
    return word(parts[0]) + (f" ({rest})" if rest else "")


def _id_qualifier(cid: str, label: str) -> str:
    """The parts of a Folger id that tell same-labelled persons apart:
    `SOLDIERS.FRENCH.PUCELLE.0.1_1H6` -> `French Pucelle`.  The group noun,
    numbers, Folger's `0` / `X` placeholders and words of the label itself
    are left out."""
    base = cid.rsplit("_", 1)[0] if "_" in cid else cid
    label_words = {w.lower() for w in label.split()}
    out = []
    for p in [p for p in base.split(".") if p][1:]:
        if p.isdigit() or p == "X":
            continue
        w = p.capitalize() if p.isupper() else p
        if w.lower() not in label_words:
            out.append(w)
    return " ".join(out)


def _names_from_speakers(root, play, cids) -> None:
    """Name the persons in `cids` from the <speaker> label they most often
    speak under ("FIRST SERVINGMAN" -> "First Servingman").  Where a label
    is shared, the id's distinguishing parts are added ("Soldier (French
    Pucelle)"), and where these are shared too, a number in order of first
    speech ("Messenger (English 2)").  A person who never speaks under a
    label other than "All" keeps the name derived from the id."""
    counts, first = {}, {}
    for i, sp in enumerate(root.iter("{%s}sp" % NS["tei"])):
        who = (sp.get("who") or "").split()
        if len(who) != 1:
            continue
        cid = who[0].lstrip("#")
        if cid not in cids:
            continue
        spk = sp.find("tei:speaker", NS)
        label = _text(spk) if spk is not None else ""
        label = label.rstrip(".").strip()
        # "ALL" is said by whoever is on stage; it names no one.
        if not label or label.lower() == "all":
            continue
        if label.isupper():
            label = label.title()
        counts.setdefault(cid, {})
        counts[cid][label] = counts[cid].get(label, 0) + 1
        first.setdefault(cid, i)
    if not counts:
        return
    # Most frequent label; ties go to the first one used.
    label = {cid: max(c, key=c.get) for cid, c in counts.items()}
    others = {ch.display_name for cid, ch in play.characters.items()
              if cid not in label}

    def taken(name, cid, names):
        return name in others or any(
            n == name for c, n in names.items() if c != cid)

    names = dict(label)
    for cid in names:
        if taken(names[cid], cid, label):
            q = _id_qualifier(cid, label[cid])
            if q:
                names[cid] = f"{label[cid]} ({q})"
    clashes = {}
    for cid, n in names.items():
        if taken(n, cid, names):
            clashes.setdefault(n, []).append(cid)
    for n, group in clashes.items():
        for k, cid in enumerate(sorted(group, key=first.get), 1):
            names[cid] = (n[:-1] + f" {k})") if n.endswith(")") \
                else f"{n} ({k})"
    for cid, n in names.items():
        ch = play.characters[cid]
        if ch.name_grc and not ch.name_en:
            ch.name_grc = n
        else:
            ch.name_en = n


def extract_characters(root, play, character_cls) -> None:
    """Persons and groups from <particDesc>/<listPerson>.

    `@sex` carries the sex (MALE / FEMALE / UNKNOWN), `@role` the chorus:
    a group whose role names `chorus` is the chorus.  A name in a language
    other than Greek or English stands in as the display name when no
    English one is given.
    """
    play_lang = root.get(XML_LANG) or ""
    # ShakeDraCor copies the heading of a Folger cast-list group ("Heralds,
    # Attendants, three Messengers, ...") into the name of every person in
    # it, and names some persons with their bare id (`PLAYERS.1_Ham`).
    # Neither is a name; it is taken from the speaker labels (see
    # `_names_from_speakers`), else derived from the id.
    renamed = set()
    group_heads = {_text(h) for h in root.findall(
        ".//tei:castList//tei:castGroup/tei:head", NS)}
    for el in root.findall(".//tei:particDesc//tei:listPerson/*", NS):
        local = etree.QName(el).localname
        if local not in ("person", "personGrp"):
            continue
        cid = el.get(XML_ID)
        if not cid:
            continue
        own, en = _names(el, "persName" if local == "person" else "name",
                         play_lang)
        if local == "personGrp" and not (own or en):
            own, en = _names(el, "persName", play_lang)
        if own in group_heads or own == cid:
            own = _name_from_id(cid)
            renamed.add(cid)
        if en in group_heads or en == cid:
            en = ""
        roles = (el.get("role") or "").lower().split()
        ch = character_cls(
            id=cid,
            name_grc=own if play_lang == "grc" else "",
            name_en=en or ("" if play_lang == "grc" else own),
            sex=(el.get("sex") or None),
            is_collective=(local == "personGrp"),
            is_chorus=any("chorus" in r for r in roles),
        )
        play.characters[cid] = ch
    if renamed:
        _names_from_speakers(root, play, renamed)


def _by_language(elements, play_lang: str):
    """(own, en, la) texts from repeated title / name elements.

    DraCor gives the form in the play's own language without @xml:lang (or
    with the play's language), the English and Latin ones with `en` / `la`.
    """
    own = en = la = ""
    for el in elements:
        if el.get("type") in ("sub", "short", "variant"):
            continue
        txt = " ".join("".join(el.itertext()).split())
        if not txt:
            continue
        lang = el.get(XML_LANG)
        if lang == "en":
            en = en or txt
        elif lang in ("la", "lat"):
            la = la or txt
        elif lang in (None, play_lang):
            own = own or txt
    return own, en, la


def extract_metadata(root, play) -> None:
    """Titles, author and id where DraCor's header differs from ours.

    The forms in the play's own language carry no @xml:lang, an author's
    name sits in <persName> children (or <forename>/<surname> inside one),
    the Latin forms use `la`, and the play is identified by its DraCor id
    (`greek000043`).  For a play not in Greek, the own-language title and
    author stand in where no English form is given.
    """
    play_lang = root.get(XML_LANG) or ""
    greek = play_lang == "grc"
    own, en, la = _by_language(
        root.findall(".//tei:titleStmt/tei:title", NS), play_lang)
    play.title_grc = own if greek else ""
    play.title_lat = la
    play.title_en = en or ("" if greek else own) or la or own
    author = root.find(".//tei:titleStmt/tei:author", NS)
    if author is not None:
        names = author.findall("tei:persName", NS) or [author]
        own, en, la = _by_language(names, play_lang)
        play.author_grc = own if greek else ""
        play.author_lat = la
        play.author_en = en or ("" if greek else own)
        play.author = play.author_en or la or own
    dracor_id = root.get(XML_ID)
    if dracor_id:
        play.play_id = dracor_id


__all__ = ["is_dracor", "file_is_dracor", "corpus_of", "segment_divs",
           "extract_characters", "extract_metadata", "segment_title",
           "outer_divisions", "level_notes", "PARTS_CORPORA",
           "CORPUS_SEGMENT_RULES"]
