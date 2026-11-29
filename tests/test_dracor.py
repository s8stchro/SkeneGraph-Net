"""DraCor input: detection, DraCor's segment rule, persons, pipeline.

The files are synthetic, built in the layouts DraCor uses: GreekDraCor's
textpart divs (segments by the corpus rule, metrical sub-divs nested inside),
a play-level citeStructure, and the div1 / div2 levels of the API's fallback.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from parser import parse_play
from segmentation import segment_large_seq, segment_middle_seq

DRACOR_LOGGER = "SkeneGraph-Net"

HEADER = """<teiHeader>
  <fileDesc>
    <titleStmt>
      <title>Δρᾶμα</title>
      <title xml:lang="la">Drama</title>
      <title xml:lang="en">The Play</title>
      <title type="short">Dr.</title>
      <author>
        <persName>Ποιητής</persName>
        <persName xml:lang="en">Poet</persName>
      </author>
    </titleStmt>
    <publicationStmt><publisher>DraCor</publisher></publicationStmt>
    <sourceDesc><p/></sourceDesc>
  </fileDesc>
  {encoding}
  <profileDesc>
    <particDesc>
      <listPerson>
        <person xml:id="a" sex="FEMALE"><persName>Ἄλφα</persName>
          <persName xml:lang="en">Alpha</persName></person>
        <person xml:id="b" sex="MALE"><persName>Βῆτα</persName>
          <persName xml:lang="en">Beta</persName></person>
        <person xml:id="c" sex="MALE"><persName>Γάμμα</persName></person>
        <personGrp xml:id="choros" sex="FEMALE" role="chorus">
          <name>Χορός</name><name type="variant">Χορὸς γυναικῶν</name>
          <name xml:lang="en">Chorus</name></personGrp>
        <personGrp xml:id="paides" sex="MALE" role="filius">
          <name>Παῖδες</name></personGrp>
      </listPerson>
    </particDesc>
  </profileDesc>
</teiHeader>"""


def sp(who: str, words: str = "λόγος") -> str:
    return (f'<sp who="#{who}"><speaker>{who}</speaker>'
            f'<l>{words}</l></sp>')


def dracor_file(tmp_path: Path, body: str, *, xml_id: str = "greek900001",
                encoding: str = "", name: str = "play.xml",
                root_attrs: str = 'type="dracor" xml:lang="grc"',
                header: str = HEADER, after_header: str = "") -> Path:
    text = (f'<TEI xmlns="http://www.tei-c.org/ns/1.0" {root_attrs} '
            f'xml:id="{xml_id}">'
            + header.format(encoding=encoding) + after_header
            + f"<text><body>{body}</body></text></TEI>")
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# A GreekDraCor layout: textpart divs of the structural subtypes are the
# segments; the anapests div nested in the second episode is not one, and
# the speech after it still belongs to the episode.
GREEK_BODY = (
    '<div type="edition">'
    '<div type="textpart" subtype="episode">' + sp("a", "ἓν δύο τρία")
    + sp("b") + '</div>'
    '<div type="textpart" subtype="choral">'
    '<div type="textpart" subtype="strophe">' + sp("choros", "ἓν δύο")
    + '</div></div>'
    '<div type="textpart" subtype="episode">' + sp("a")
    + '<div type="textpart" subtype="anapests">' + sp("choros") + '</div>'
    + sp("c") + '</div>'
    '</div>'
)


@pytest.fixture
def greek_play(tmp_path):
    return parse_play(dracor_file(tmp_path, GREEK_BODY))


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

def test_dracor_file_is_detected(greek_play):
    assert greek_play.is_dracor
    assert greek_play.moves == []


def test_skenegraph_file_is_not_dracor(demo_play):
    assert not demo_play.is_dracor


def test_play_is_identified_by_its_dracor_id(greek_play):
    assert greek_play.play_id == "greek900001"


def test_titles_and_author(greek_play):
    assert greek_play.title_grc == "Δρᾶμα"
    assert greek_play.title_en == "The Play"
    assert greek_play.title_lat == "Drama"
    assert greek_play.author == "Poet"
    assert greek_play.author_grc == "Ποιητής"


def test_persons(greek_play):
    chars = greek_play.characters
    assert set(chars) == {"a", "b", "c", "choros", "paides"}
    assert (chars["a"].name_grc, chars["a"].name_en) == ("Ἄλφα", "Alpha")
    assert chars["c"].display_name == "Γάμμα"
    assert chars["a"].sex_class == "female"
    assert chars["b"].sex_class == "male"
    # the variant name is not the name
    assert chars["choros"].name_grc == "Χορός"
    assert chars["choros"].is_collective and chars["choros"].is_chorus
    assert chars["paides"].is_collective and not chars["paides"].is_chorus
    assert not chars["a"].is_collective


def test_a_person_who_never_speaks_is_mute(greek_play):
    assert greek_play.characters["paides"].is_mute
    assert not greek_play.characters["a"].is_mute


# ---------------------------------------------------------------------------
# Segments
# ---------------------------------------------------------------------------

def test_greek_corpus_rule_selects_the_structural_parts(greek_play):
    segs = segment_large_seq(greek_play)
    assert [s.label for s in segs] == [
        "large-seq-1-episode", "large-seq-2-choral", "large-seq-3-episode"]
    assert [s.characters_present for s in segs] == [
        {"a", "b"}, {"choros"}, {"a", "choros", "c"}]


def test_segment_words_sum_to_the_play_total(greek_play):
    segs = segment_large_seq(greek_play)
    assert [s.word_count for s in segs] == [4, 2, 3]
    assert sum(s.word_count for s in segs) == sum(
        s.attributed_words for s in greek_play.speeches)


def test_play_cite_structure_comes_before_the_corpus_rule(tmp_path):
    encoding = ('<encodingDesc><refsDecl><citeStructure unit="scene" '
                "match=\"/tei:TEI//tei:body//tei:div[@subtype = "
                "('strophe', 'anapests')]\" use=\"position()\"/>"
                '</refsDecl></encodingDesc>')
    play = parse_play(dracor_file(tmp_path, GREEK_BODY, encoding=encoding))
    segs = segment_large_seq(play)
    assert [s.characters_present for s in segs] == [{"choros"}, {"choros"}]


def test_unknown_corpus_falls_back_to_the_div_heuristic(tmp_path):
    # DraCor's last fallback: every div with an <sp> child.  The outer
    # episode qualifies, and so does the nested anapests div.
    play = parse_play(dracor_file(tmp_path, GREEK_BODY, xml_id="xyz000001"))
    segs = segment_middle_seq(play)
    assert [s.characters_present for s in segs] == [
        {"a", "b"}, {"choros"}, {"a", "c"}, {"choros"}]


def test_div2_scenes(tmp_path):
    body = ('<div1 type="act">' + '<div2 type="scene">' + sp("a") + sp("b")
            + '</div2><div2 type="scene">' + sp("c") + '</div2></div1>'
            '<div1 type="act">' + sp("a") + '</div1>')
    play = parse_play(dracor_file(tmp_path, body, xml_id="rom000001"))
    segs = segment_middle_seq(play)
    assert [s.characters_present for s in segs] == [{"a", "b"}, {"c"}, {"a"}]


def test_speech_outside_every_segment_is_reported(tmp_path, caplog):
    body = (sp("c", "ἓν δύο") + '<div type="textpart" subtype="episode">'
            + sp("a") + '</div>')
    with caplog.at_level(logging.WARNING, logger=DRACOR_LOGGER):
        play = parse_play(dracor_file(tmp_path, body))
    segs = segment_large_seq(play)
    assert [s.characters_present for s in segs] == [{"a"}]
    assert "outside every DraCor segment" in caplog.text
    assert "2 words" in caplog.text


def test_nested_segment_is_a_unit_and_the_outer_resumes(tmp_path, caplog):
    body = ('<div type="textpart" subtype="episode">' + sp("a")
            + '<div type="textpart" subtype="Lyric-Scene">' + sp("choros")
            + '</div>' + sp("b") + '</div>')
    with caplog.at_level(logging.WARNING, logger=DRACOR_LOGGER):
        play = parse_play(dracor_file(tmp_path, body))
    segs = segment_large_seq(play)
    assert [s.characters_present for s in segs] == [{"a", "b"}, {"choros"}]
    assert "inside another segment" in caplog.text


def test_no_stage_event_warnings(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger=DRACOR_LOGGER):
        parse_play(dracor_file(tmp_path, GREEK_BODY))
    assert caplog.text == ""


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path):
    from app import analyze_one
    path = dracor_file(tmp_path, GREEK_BODY)
    out = tmp_path / "out"
    summary = analyze_one(xml_path=path, seg_modes=["sd", "large-seq",
                                                    "middle-seq"],
                          out_root=out, export_model="full",
                          edge_weight="segments", make_dashboard=True)
    assert summary is not None
    return out


def _dashboard_data(path):
    text = path.read_text(encoding="utf-8")
    i = text.index("const DATA = ")
    j = text.index("\n", i)
    return json.loads(text[i + len("const DATA = "):j].rstrip().rstrip(";"))


def test_a_greek_play_s_segments_are_its_large_sequences(run):
    """GreekDraCor's segments are the structural parts (prologue, parodos,
    episodes): SkeneGraph's large sequences.  Only that level is written."""
    play_dir = next(run.iterdir())
    assert sorted(p.name for p in play_dir.iterdir() if p.is_dir()) \
        == ["large-seq"]
    data = _dashboard_data(play_dir / "dashboard.html")
    assert data["play"]["dracor_notes"] == {
        "large-seq": "the segments DraCor uses"}


def test_graph_is_the_co_speaking_graph(run):
    metrics = json.loads(next(run.rglob("metrics.json")).read_text("utf-8"))
    # Segments {a,b}, {choros}, {a,choros,c}: edges ab, a-choros, ac,
    # c-choros.  The silent paides are no node.
    assert metrics["size"] == 4
    assert metrics["numEdges"] == 4
    assert metrics["num_segments"] == 3
    assert {n["id"]: n["degree"] for n in metrics["nodes"]} == {
        "a": 3, "b": 1, "c": 2, "choros": 2}


def test_the_three_models_coincide(run):
    data = _dashboard_data(next(run.rglob("dashboard.html")))
    assert data["play"]["is_dracor"] is True
    r = data["segmentations"]["large-seq"]
    full = r["metrics"]
    for key in ("p-speaking:", "s-speaking:"):
        m = r["variants"][key]["metrics"]
        assert (m["size"], m["numEdges"], m["density"]) == (
            full["size"], full["numEdges"], full["density"])


def test_skenegraph_dashboard_has_no_dracor_flag(demo_path, tmp_path):
    from app import analyze_one
    analyze_one(xml_path=demo_path, seg_modes=["large-seq"],
                out_root=tmp_path, export_model="full",
                edge_weight="segments", make_dashboard=True)
    data = _dashboard_data(next(tmp_path.rglob("dashboard.html")))
    assert "is_dracor" not in data["play"]


def test_corpus_of_dracor_files_is_flagged(tmp_path):
    from app import build_parser
    d = tmp_path / "corpus"
    d.mkdir()
    dracor_file(d, GREEK_BODY)
    out = tmp_path / "out"
    args = build_parser().parse_args(["corpus", str(d), "--out", str(out)])
    assert args.func(args) == 0
    html = (out / "corpus_dashboard.html").read_text(encoding="utf-8")
    i = html.index("const DATA = ")
    data = json.loads(html[i + len("const DATA = "):html.index("\n", i)]
                      .rstrip().rstrip(";"))
    assert data["is_dracor"] is True


def test_mixed_corpus_is_refused(tmp_path, demo_path, caplog):
    from app import build_parser
    d = tmp_path / "corpus"
    d.mkdir()
    dracor_file(d, GREEK_BODY, name="dracor.xml")
    (d / "skenegraph.xml").write_bytes(demo_path.read_bytes())
    out = tmp_path / "out"
    args = build_parser().parse_args(["corpus", str(d), "--out", str(out)])
    with caplog.at_level(logging.ERROR):
        assert args.func(args) == 1
    assert "mixes DraCor files (dracor.xml)" in caplog.text
    assert not (out / "corpus_dashboard.html").exists()


# ---------------------------------------------------------------------------
# Other DraCor corpora: detection without the root attribute, headers in
# other languages, segment titles from <head>
# ---------------------------------------------------------------------------

PLAIN_HEADER = """<teiHeader><fileDesc>
  <titleStmt><title>Henry VI, Part 1</title>
    <author><persName><forename>William</forename>
      <surname>Shakespeare</surname></persName></author></titleStmt>
  <publicationStmt>{publisher}</publicationStmt>
  <sourceDesc><p/></sourceDesc></fileDesc>
  <profileDesc><particDesc><listPerson>
    <person xml:id="talbot" sex="MALE"><persName>Talbot</persName></person>
    <personGrp xml:id="soldiers" sex="UNKNOWN"><name>Soldiers</name></personGrp>
  </listPerson></particDesc></profileDesc>
</teiHeader>"""

ACTS_BODY = ('<div type="act" n="1"><head>ACT 1</head>'
             '<div type="scene" n="1"><head>Scene 1</head>' + sp("talbot")
             + sp("soldiers") + '</div>'
             '<div type="scene" n="2"><head>Scene 2</head>' + sp("talbot")
             + '</div></div>')


def test_dracor_publisher_marks_a_dracor_file(tmp_path):
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>')
    play = parse_play(dracor_file(tmp_path, ACTS_BODY, xml_id="ger900001",
                                  root_attrs='xml:lang="de"', header=header))
    assert play.is_dracor


def test_a_file_of_neither_schema_is_refused(tmp_path):
    """No DraCor mark and no <move>: neither a DraCor nor a SkeneGraph
    file, so nothing is analysed."""
    from app import UnrecognisedFile, analyze_one
    header = PLAIN_HEADER.replace("{publisher}", "<publisher>Folger</publisher>")
    path = dracor_file(tmp_path, ACTS_BODY, xml_id="x900001",
                       root_attrs="", header=header)
    with pytest.raises(UnrecognisedFile):
        analyze_one(xml_path=path, seg_modes=["sd"], out_root=tmp_path / "out",
                    export_model="full", edge_weight="segments",
                    make_dashboard=False)
    assert not (tmp_path / "out").exists()


def test_moves_and_segment_milestones_in_a_dracor_file_are_not_read(tmp_path):
    """A DraCor file is read for speech and DraCor's segments only."""
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>')
    body = ACTS_BODY.replace(
        '<div type="scene" n="1"><head>Scene 1</head>',
        '<div type="scene" n="1"><head>Scene 1</head>'
        '<stage><move who="#mute" type="entrance"/></stage>'
        '<milestone unit="middle-seq"/>', 1)
    play = parse_play(dracor_file(tmp_path, body, xml_id="shake900001",
                                  root_attrs="", header=header))
    assert play.moves == []
    assert len(play.middle_seqs) == 2


def test_dracor_entity_link_in_stand_off_marks_a_dracor_file(tmp_path):
    from dracor import file_is_dracor
    header = PLAIN_HEADER.replace("{publisher}", "<publisher>Folger</publisher>")
    stand_off = ('<standOff><listRelation><relation name="wikidata" '
                 'active="https://dracor.org/entity/shake900001" '
                 'passive="http://www.wikidata.org/entity/Q1"/>'
                 '</listRelation></standOff>')
    path = dracor_file(tmp_path, ACTS_BODY, xml_id="shake900001",
                       root_attrs="", header=header, after_header=stand_off)
    assert file_is_dracor(path)
    play = parse_play(path)
    assert play.is_dracor
    assert play.title_en == "Henry VI, Part 1"
    assert play.title_grc == ""
    assert play.author == "William Shakespeare"
    assert play.characters["talbot"].display_name == "Talbot"
    assert play.characters["soldiers"].is_collective


def test_skenegraph_corpus_is_not_dracor():
    from conftest import APP_DIR
    from dracor import file_is_dracor
    assert not file_is_dracor(APP_DIR / "examples" / "Ar-07-Lys.xml")


def test_segment_title_is_built_from_the_heads(tmp_path):
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>')
    play = parse_play(dracor_file(tmp_path, ACTS_BODY, xml_id="shake900001",
                                  root_attrs="", header=header))
    segs = segment_middle_seq(play)
    assert [s.label for s in segs] == ["middle-seq-1-ACT 1 | Scene 1",
                                       "middle-seq-2-ACT 1 | Scene 2"]
    assert [s.characters_present for s in segs] == [{"talbot", "soldiers"},
                                                    {"talbot"}]


# GerDraCor's layout (ger000561): a part with two heads, and location divs
# with no head, each opening with the stage direction that names the place.
PART_BODY = (
    '<div type="part"><head>Doktor Fausts Leben und Tod</head>'
    '<head>Erster Teil</head>'
    '<div type="location"><stage>Ingolstadt.</stage>' + sp("faust") + '</div>'
    '<div type="location"><stage>Fausts <hi>Studierstube</hi>.</stage>'
    + sp("wagner") + '</div>'
    '</div>'
)


def test_untitled_segments_are_told_apart_by_their_opening_stage(tmp_path):
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>')
    play = parse_play(dracor_file(tmp_path, PART_BODY, xml_id="ger900001",
                                  root_attrs='xml:lang="ger"', header=header))
    segs = segment_middle_seq(play)
    assert [s.label for s in segs] == [
        "middle-seq-1-Doktor Fausts Leben und Tod | Erster Teil | Ingolstadt.",
        "middle-seq-2-Doktor Fausts Leben und Tod | Erster Teil | "
        "Fausts Studierstube."]
    assert [d.type for d in play.middle_seqs] == ["location", "location"]
    assert play.large_seqs == []     # one part: no level above the segments


def test_greek_segments_are_named_by_part_and_lines(tmp_path):
    body = ('<div type="edition">'
            '<div type="textpart" subtype="episode">'
            '<sp who="#a"><l n="1">ἓν</l><l n="2">δύο</l></sp></div>'
            '<div type="textpart" subtype="choral">'
            '<sp who="#choros"><l n="3">ἓν</l><l>δύο</l></sp></div>'
            '</div>')
    play = parse_play(dracor_file(tmp_path, body))
    assert [s.label for s in segment_large_seq(play)] == [
        "large-seq-1-episode, ll. 1–2", "large-seq-2-choral"]


def test_an_older_greek_file_falls_back_to_div1(tmp_path):
    """GreekDraCor's 2019 div1/div2 files match none of the corpus rule's
    textpart divs; DraCor's fallback takes the div1 level."""
    body = ('<div1 type="Prologue">' + sp("a") + sp("b") + '</div1>'
            '<div1 type="Parodos"><div2 type="trochees">' + sp("choros")
            + '</div2></div1>')
    play = parse_play(dracor_file(tmp_path, body))
    segs = segment_large_seq(play)
    assert [s.label for s in segs] == ["large-seq-1-Prologue", "large-seq-2-Parodos"]
    assert [s.characters_present for s in segs] == [{"a", "b"}, {"choros"}]


# ---------------------------------------------------------------------------
# Two levels: the acts above DraCor's segments
# ---------------------------------------------------------------------------

TWO_ACTS_BODY = (ACTS_BODY
                 + '<div type="act" n="2"><head>ACT 2</head>'
                 '<div type="scene" n="1"><head>Scene 1</head>'
                 + sp("soldiers") + '</div></div>')


def _shake_play(tmp_path, body):
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>')
    return dracor_file(tmp_path, body, xml_id="shake900001", root_attrs="",
                       header=header)


def test_acts_are_the_large_seq_level(tmp_path):
    play = parse_play(_shake_play(tmp_path, TWO_ACTS_BODY))
    acts = segment_large_seq(play)
    scenes = segment_middle_seq(play)
    assert [s.label for s in acts] == ["large-seq-1-ACT 1",
                                       "large-seq-2-ACT 2"]
    assert [s.characters_present for s in acts] == [{"talbot", "soldiers"},
                                                    {"soldiers"}]
    assert [s.label for s in scenes] == ["middle-seq-1-ACT 1 | Scene 1",
                                         "middle-seq-2-ACT 1 | Scene 2",
                                         "middle-seq-3-ACT 2 | Scene 1"]
    assert [s.large_seq_type for s in scenes] == ["act", "act", "act"]


def test_a_segment_outside_the_acts_is_its_own_unit(tmp_path):
    """Terence's prologue stands beside the acts: an act of its own."""
    body = ('<div type="prologue"><head>Prologus</head>' + sp("talbot")
            + '</div>' + ACTS_BODY)
    play = parse_play(_shake_play(tmp_path, body))
    assert [s.label for s in segment_large_seq(play)] == [
        "large-seq-1-Prologus", "large-seq-2-ACT 1"]
    assert len(segment_middle_seq(play)) == 3


def test_one_act_gives_no_level_above(tmp_path):
    play = parse_play(_shake_play(tmp_path, ACTS_BODY))
    assert play.large_seqs == []
    assert len(segment_middle_seq(play)) == 2


def test_both_levels_are_written_with_what_dracor_puts_there(tmp_path):
    from app import analyze_one
    out = tmp_path / "out"
    analyze_one(xml_path=_shake_play(tmp_path, TWO_ACTS_BODY),
                seg_modes=["sd", "large-seq", "middle-seq"], out_root=out,
                export_model="full", edge_weight="segments",
                make_dashboard=True)
    play_dir = next(out.iterdir())
    assert sorted(p.name for p in play_dir.iterdir() if p.is_dir())         == ["large-seq", "middle-seq"]
    data = _dashboard_data(play_dir / "dashboard.html")
    assert data["play"]["dracor_notes"] == {
        "middle-seq": "the segments DraCor uses", "large-seq": "DraCor: acts"}


# ---------------------------------------------------------------------------
# ShakeDraCor names
# ---------------------------------------------------------------------------

def test_names_from_folger_ids():
    from dracor import _name_from_id
    assert _name_from_id("MESSENGERS.ENGLISH.1_1H6") == "Messengers (English 1)"
    assert _name_from_id("WATCHMEN.2_1H6") == "Watchmen (2)"
    assert _name_from_id("Crab_TGV") == "Crab"
    assert (_name_from_id("GravediggersCompanion_Ham")
            == "Gravediggers Companion")


def test_a_cast_group_heading_or_an_id_is_no_name(tmp_path):
    """ShakeDraCor gives each member of a Folger cast group the group's
    heading as its name, and some persons their bare id."""
    heading = "Heralds, Attendants, three Messengers, Officers"
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>'
    ).replace("</listPerson>",
              f'<personGrp xml:id="MESSENGERS.ENGLISH.1_1H6"><name>{heading}'
              '</name></personGrp>'
              f'<personGrp xml:id="OFFICERS_1H6"><name>{heading}</name>'
              '</personGrp>'
              '<personGrp xml:id="PLAYERS.1_Ham"><name>PLAYERS.1_Ham</name>'
              '</personGrp></listPerson>')
    # The cast list, which in the file stands in <front>.
    cast = (f'<castList><castGroup><head>{heading}</head>'
            '<castItem/></castGroup></castList>')
    play = parse_play(dracor_file(
        tmp_path, ACTS_BODY, xml_id="shake900001", root_attrs="",
        header=header, after_header=cast))
    names = {cid: play.characters[cid].name_en for cid in
             ("MESSENGERS.ENGLISH.1_1H6", "OFFICERS_1H6", "PLAYERS.1_Ham")}
    assert names == {"MESSENGERS.ENGLISH.1_1H6": "Messengers (English 1)",
                     "OFFICERS_1H6": "Officers",
                     "PLAYERS.1_Ham": "Players (1)"}


def test_a_group_member_is_named_from_its_speaker_label(tmp_path):
    """A person whose listed name is a cast-group heading takes the label it
    speaks under; a shared label adds the id's distinguishing parts, then a
    number in order of first speech.  "ALL" names no one."""
    heading = "Messengers, Soldiers, Attendants"
    ids = ["MESSENGERS.ENGLISH.1_1H6", "MESSENGERS.ENGLISH.X.1_1H6",
           "MESSENGERS.FRENCH.1_1H6", "SOLDIERS.ENGLISH.0.1_1H6",
           "SERVANTS.1_1H6", "ATTENDANTS_1H6"]
    header = PLAIN_HEADER.replace(
        "{publisher}", '<publisher xml:id="dracor">DraCor</publisher>'
    ).replace("</listPerson>", "".join(
        f'<personGrp xml:id="{i}"><name>{heading}</name></personGrp>'
        for i in ids) + "</listPerson>")
    cast = (f'<castList><castGroup><head>{heading}</head>'
            '<castItem/></castGroup></castList>')

    def say(who, label):
        return (f'<sp who="#{who}"><speaker>{label}</speaker>'
                '<l>words</l></sp>')
    body = ('<div type="act" n="1"><div type="scene" n="1">'
            + say(ids[0], "MESSENGER") + say(ids[2], "MESSENGER")
            + say(ids[1], "MESSENGER") + say(ids[3], "SOLDIER")
            + say(ids[4], "FIRST SERVINGMAN") + say(ids[4], "SERVINGMAN")
            + say(ids[4], "FIRST SERVINGMAN") + say(ids[5], "ALL")
            + '</div></div>')
    play = parse_play(dracor_file(
        tmp_path, body, xml_id="shake900001", root_attrs="",
        header=header, after_header=cast))
    assert {i: play.characters[i].name_en for i in ids} == {
        "MESSENGERS.ENGLISH.1_1H6": "Messenger (English 1)",
        "MESSENGERS.ENGLISH.X.1_1H6": "Messenger (English 2)",
        "MESSENGERS.FRENCH.1_1H6": "Messenger (French)",
        "SOLDIERS.ENGLISH.0.1_1H6": "Soldier",
        "SERVANTS.1_1H6": "First Servingman",
        "ATTENDANTS_1H6": "Attendants",
    }
