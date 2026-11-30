"""The window (`gui.py`): the form's command line, and finding its output.

The window promises to write what the command line writes, because it hands
the parser the command line's own arguments.  These tests hold it to that:
the form's arguments parse to the namespace the bare command gives, a run
from the window writes the same bytes as a run of `app.py`, and the window
finds the play's directory even when a title collision has renamed it.
Everything but the last test runs without a display.
"""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

import pytest

import app
import gui
from exporter import allocate_play_dir
from test_dracor import ACTS_BODY, GREEK_BODY, PLAIN_HEADER, dracor_file

APP_DIR = Path(__file__).resolve().parent.parent


def neither_file(d: Path, name: str = "neither.xml") -> Path:
    """TEI with no DraCor mark and no <move>."""
    header = PLAIN_HEADER.replace("{publisher}", "<publisher>Folger</publisher>")
    return dracor_file(d, ACTS_BODY, xml_id="x900001", root_attrs="",
                       header=header, name=name)


def _argv(mode="analyze", paths=("play.xml",), **kw):
    opts = dict(out="out", seg="all", export_model="full", weight="segments",
                dashboards=True)
    opts.update(kw)
    return gui.build_argv(mode, list(paths), **opts)


def _parse(argv):
    ns = vars(app.build_parser().parse_args(argv))
    ns.pop("func")
    return ns


# ---------------------------------------------------------------------------
# The form's command line
# ---------------------------------------------------------------------------

def test_every_option_is_written_out():
    assert _argv(seg="sd", export_model="p-speaking", weight="words") == [
        "analyze", "--seg", "sd", "--export-model", "p-speaking",
        "--weight", "words", "--out", "out", "--", "play.xml"]


def test_form_defaults_parse_to_the_bare_command():
    """A form left at the parser's defaults is the command typed bare."""
    bare = _parse(["analyze", "play.xml", "--out", "out"])
    d = app.build_parser().parse_args(["analyze", "play.xml"])
    form = _parse(_argv(seg=d.seg, export_model=d.export_model,
                        weight=d.weight, dashboards=not d.no_dashboard))
    assert form == bare


def test_corpus_name_is_passed_only_when_given():
    paths = ["comedy", "tragedy/So-01.xml"]
    assert "--name" not in _argv("corpus", paths)
    ns = _parse(_argv("corpus", paths, name="Mixed"))
    assert ns["name"] == "Mixed"
    assert ns["paths"] == paths


def test_unticked_dashboards_is_no_dashboard():
    assert _parse(_argv(dashboards=False))["no_dashboard"] is True
    assert _parse(_argv(dashboards=True))["no_dashboard"] is False


def test_a_path_beginning_with_a_hyphen_is_a_path():
    assert _parse(_argv(paths=["-odd.xml"]))["file"] == "-odd.xml"


@pytest.mark.parametrize("mode, paths", [
    ("analyze", ["a.xml", "b.xml"]),
    ("analyze", []),
    ("corpus", []),
    ("export", ["a.xml"]),
])
def test_incomplete_forms_are_refused(mode, paths):
    with pytest.raises(ValueError):
        _argv(mode, paths)


def test_logged_command_quotes_a_path_with_spaces():
    cmd = gui.command_line(_argv("corpus", ["my plays", "b.xml"]))
    assert cmd.startswith("python app.py corpus --seg all")
    assert '"my plays"' in cmd or "'my plays'" in cmd


# ---------------------------------------------------------------------------
# Choices and their wording
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("descriptions, choices", [
    (gui.SEG_DESCRIPTIONS, app.SEGMENTATIONS),
    (gui.MODEL_DESCRIPTIONS, app.EXPORT_MODELS),
    (gui.WEIGHT_DESCRIPTIONS, app.EDGE_WEIGHTS),
])
def test_every_choice_has_an_entry(descriptions, choices):
    assert set(descriptions) == set(choices)


def test_model_wording_is_the_dashboards():
    source = (APP_DIR / "dashboard.py").read_text(encoding="utf-8")
    for label in gui.MODEL_DESCRIPTIONS.values():
        assert f'label: "{label}"' in source, label


def test_default_choice_is_listed_first():
    entries = gui._labelled(app.EXPORT_MODELS, gui.MODEL_DESCRIPTIONS, "full")
    assert list(entries.values())[0] == "full"
    assert sorted(entries.values()) == sorted(app.EXPORT_MODELS)


def test_dracor_model_wording_is_the_dashboards():
    source = (APP_DIR / "dashboard.py").read_text(encoding="utf-8")
    assert f'label: "{gui.DRACOR_MODEL_DESCRIPTION}"' in source


# ---------------------------------------------------------------------------
# Input types
# ---------------------------------------------------------------------------

def test_file_schema(tmp_path, demo_path):
    bad = tmp_path / "bad.xml"
    bad.write_text("<TEI><unclosed></TEI>", encoding="utf-8")
    cases = {
        dracor_file(tmp_path, GREEK_BODY): "dracor",
        demo_path: "skenegraph",
        neither_file(tmp_path): "",
        bad: None,
        tmp_path / "missing.xml": None,
    }
    for path, schema in cases.items():
        assert app.file_schema(path) == schema, path.name
        # The run's gate is the same answer: only "neither" is refused.
        assert app.follows_a_schema(path) is (schema != ""), path.name


@pytest.mark.parametrize("kinds, corpus, start, warning", [
    (["skenegraph"], False, "SkeneGraph input.", False),
    (["dracor"], False, "DraCor input:", False),
    ([""], False, "This file follows neither schema", True),
    ([None], False, "This file cannot be read as XML", True),
    (["dracor", "dracor"], True, "DraCor input:", False),
    (["skenegraph"] * 11, True, "SkeneGraph input, 11 files.", False),
    (["dracor", "skenegraph"], True, "The corpus mixes DraCor files", True),
    # cmd_corpus counts every file without DraCor's mark as the other kind.
    (["dracor", ""], True, "The corpus mixes DraCor files", True),
    (["dracor", None], True, "The corpus mixes DraCor files", True),
    (["skenegraph", "skenegraph", ""], True,
     "SkeneGraph input, 2 files. The run leaves out 1 file of neither schema.",
     True),
    (["skenegraph", "", "", None], True,
     "SkeneGraph input, 1 file. The run leaves out 2 files of neither schema "
     "and 1 file not readable as XML.", True),
    ([], True, "No .xml files", True),
    ([], False, "", False),
])
def test_describe_inputs(kinds, corpus, start, warning):
    note, warn = gui.describe_inputs(kinds, corpus)
    assert note.startswith(start)
    assert warn is warning


@pytest.mark.parametrize("kinds, is_dir, label", [
    (["skenegraph"], False, "SkeneGraph"),
    ([None], False, "not readable as XML"),
    (["skenegraph"] * 11, True, "folder: 11 SkeneGraph"),
    (["", "dracor", "dracor"], True, "folder: 2 DraCor, 1 neither schema"),
    ([], True, "folder, no .xml files"),
])
def test_entry_label(kinds, is_dir, label):
    assert gui.entry_label(kinds, is_dir) == label


def test_a_corpus_called_mixed_is_refused_by_the_run(tmp_path, caplog):
    """The window's warning and the run agree: DraCor files beside a file
    without DraCor's mark are refused together."""
    d = tmp_path / "corpus"
    d.mkdir()
    dracor_file(d, GREEK_BODY, name="dracor.xml")
    neither_file(d)
    kinds = [app.file_schema(f) for f in app._resolve_corpus_paths([str(d)], "*.xml")]
    assert gui.describe_inputs(kinds, corpus=True)[1] is True
    with caplog.at_level(logging.ERROR, logger="SkeneGraph-Net"):
        assert gui.run_argv(_argv("corpus", [str(d)],
                                  out=str(tmp_path / "out"))) == 1
    assert "mixes DraCor files" in caplog.text


def test_missing_packages_names_only_the_missing():
    assert gui.missing_packages(["json", "no_such_module_skg"]) == [
        "no_such_module_skg"]


# ---------------------------------------------------------------------------
# Running and the result
# ---------------------------------------------------------------------------

def test_run_returns_the_subcommands_exit_code(monkeypatch):
    monkeypatch.setattr(app, "cmd_analyze", lambda args: 1)
    assert gui.run_argv(_argv()) == 1


def test_an_uncaught_error_is_logged_with_its_traceback(monkeypatch, caplog):
    """With no console, a traceback that is not logged is lost."""
    def boom(args):
        raise RuntimeError("boom")
    monkeypatch.setattr(app, "cmd_analyze", boom)
    with caplog.at_level(logging.ERROR, logger="SkeneGraph-Net"):
        assert gui.run_argv(_argv()) is None
    assert "The run stopped with an error" in caplog.text
    assert "RuntimeError: boom" in caplog.text


def test_play_directory_is_found_by_its_marker(tmp_path):
    """Two plays called Electra, analysed in separate runs into one folder:
    the second's directory is named after its file, and the window must
    open that one, not the first play's."""
    out = tmp_path / "out"
    first = allocate_play_dir(out, "Electra", tmp_path / "a" / "El-1.xml")
    second = allocate_play_dir(out, "Electra", tmp_path / "b" / "El-2.xml")
    assert first != second
    assert gui.find_play_dir(out, Path("x/El-1.xml")) == first
    assert gui.find_play_dir(out, Path("x/El-2.xml")) == second
    assert gui.find_play_dir(out, Path("x/El-3.xml")) is None
    assert gui.find_play_dir(tmp_path / "missing", Path("El-1.xml")) is None


@pytest.mark.slow
def test_window_run_writes_what_the_command_line_writes(demo_path, tmp_path):
    cli, win = tmp_path / "cli", tmp_path / "gui"
    proc = subprocess.run(
        [sys.executable, "app.py", "corpus", str(demo_path),
         "--seg", "middle-seq", "--out", str(cli)],
        cwd=str(APP_DIR), capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert gui.run_argv(_argv("corpus", [str(demo_path)], out=str(win),
                              seg="middle-seq")) == 0

    files = sorted(p.relative_to(cli) for p in cli.rglob("*") if p.is_file())
    assert files == sorted(p.relative_to(win) for p in win.rglob("*")
                           if p.is_file())
    assert Path("corpus_dashboard.html") in files
    for rel in files:
        assert (cli / rel).read_bytes() == (win / rel).read_bytes(), rel

    play_dir = gui.find_play_dir(win, demo_path)
    assert play_dir is not None and (play_dir / "dashboard.html").is_file()


# ---------------------------------------------------------------------------
# The window itself (skipped without a display)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def tk_root():
    """One Tk interpreter for all window tests: creating several in one
    process fails now and then on Windows (`tcl_findLibrary`)."""
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture()
def window(tk_root):
    import tkinter as tk
    top = tk.Toplevel(tk_root)
    top.withdraw()
    logger = logging.getLogger("SkeneGraph-Net")
    level = logger.level
    win = gui.MainWindow(top)
    try:
        yield win
    finally:
        logger.removeHandler(win.handler)
        logger.setLevel(level)
        if top.winfo_exists():
            top.destroy()


def _defaults():
    return app.build_parser().parse_args(["analyze", "play.xml"])


def test_window_starts_from_the_parser_defaults(window, demo_path):
    window.play_path.set(f'"{demo_path}"')   # as Explorer's "Copy as path"
    d = _defaults()
    assert window.form_argv() == gui.build_argv(
        "analyze", [str(demo_path)], out=str(gui.DEFAULT_OUT),
        seg=d.seg, export_model=d.export_model, weight=d.weight,
        dashboards=not d.no_dashboard)
    assert window.kind_note.get() == "SkeneGraph input."


def test_window_closes_its_log_handler(window):
    window.close()
    assert window.handler not in logging.getLogger("SkeneGraph-Net").handlers


def _seg_keys(window):
    return [window.seg_entries[v] for v in window.seg_box.cget("values")]


def test_dracor_input_withdraws_what_does_not_apply(window, tmp_path, demo_path):
    window.seg.set(next(e for e, k in window.seg_entries.items() if k == "sd"))
    window.model.set(next(e for e, k in window.model_entries.items()
                          if k == "s-speaking"))
    window.play_path.set(str(dracor_file(tmp_path, GREEK_BODY)))
    assert "sd" not in _seg_keys(window)
    assert window.seg_entries[window.seg.get()] == _defaults().seg
    assert str(window.model_box.cget("state")) == "disabled"
    assert window.model.get().endswith(gui.DRACOR_MODEL_DESCRIPTION)
    argv = window.form_argv()
    assert argv[argv.index("--export-model") + 1] == _defaults().export_model
    assert window.kind_note.get() == gui.DRACOR_NOTE

    # Back to a SkeneGraph file: everything is offered again.
    window.play_path.set(str(demo_path))
    assert "sd" in _seg_keys(window)
    assert str(window.model_box.cget("state")) == "readonly"
    assert window.model_entries[window.model.get()] == _defaults().export_model


def test_corpus_entries_show_their_types(window, tmp_path, demo_path):
    d = tmp_path / "my plays"
    d.mkdir()
    dracor_file(d, GREEK_BODY, name="dracor.xml")
    (d / "skenegraph.xml").write_bytes(demo_path.read_bytes())
    empty = tmp_path / "empty"
    empty.mkdir()
    window.mode.set("corpus")
    window._show_mode()
    window._add_paths([str(d), str(demo_path), str(empty)])
    rows = {window.paths.item(i, "text"): window.paths.item(i, "values")[0]
            for i in window.paths.get_children()}
    assert rows == {str(d): "folder: 1 DraCor, 1 SkeneGraph",
                    str(demo_path): "SkeneGraph",
                    str(empty): "folder, no .xml files"}
    assert window.corpus_entries() == [str(d), str(demo_path), str(empty)]
    assert window.kind_note.get().startswith("The corpus mixes DraCor files")
    assert str(window.note_label.cget("foreground")) == gui.WARNING_COLOUR
    # The resolver's warning about the empty folder stays out of the log:
    # nothing has run yet.
    assert window.events.empty()

    # Without the mixed folder the corpus is the one SkeneGraph file; the
    # empty folder adds none.
    window.paths.selection_set(window.paths.get_children()[0])
    window._remove_paths()
    assert window.kind_note.get() == "SkeneGraph input, 1 file."
    assert str(window.note_label.cget("foreground")) == gui.NOTE_COLOUR
