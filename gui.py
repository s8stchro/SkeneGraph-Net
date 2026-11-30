"""Graphical front end for SkeneGraph-Net.

Run `pythonw gui.py`, or double-click `SkeneGraph-Net.pyw`, to analyse a
play or a corpus from a window, without a console.  Like the guided prompt
(`interactive.py`), the window collects only what the command line takes:
the form is turned into the arguments of `app.py analyze` / `app.py corpus`,
read by the same parser and run by the same handlers, so a run from the
window writes what the command line writes.  The log opens with the
equivalent command.  Network model, aggregation and segmentation tab are
switched in the dashboard, as before.

Each input is labelled with the schema the run will read it by
(`app.file_schema`), so a mixed corpus or a file the run refuses shows
before Run is pressed, and for DraCor input the options that do not apply
to it are withdrawn, as in the dashboard.  The type is detected, not chosen:
the file says which it is.

`app` is imported only once the runtime packages are known to be there, so
that a missing package is reported in a dialog rather than lost: started
with pythonw, the app has no console to print a traceback to.
"""

from __future__ import annotations

import importlib
import logging
import os
import queue
import shlex
import subprocess
import sys
import threading
import tkinter as tk
from collections import Counter
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional, Sequence, Tuple

from version import __version__


APP_DIR = Path(__file__).resolve().parent
# The command line's `output` is relative to the working directory, which a
# double-click or a shortcut may set anywhere; the window names the app's own.
DEFAULT_OUT = APP_DIR / "output"
RUNTIME_PACKAGES = ("lxml", "networkx", "numpy", "scipy")

# Choice descriptions, in the dashboard's wording where it has one.
SEG_DESCRIPTIONS = {
    "all": "all three",
    "sd": "stage directions",
    "large-seq": "",
    "middle-seq": "",
}
MODEL_DESCRIPTIONS = {
    "full": "stage co-presence",
    "p-speaking": "speaking cast on play level",
    "s-speaking": "speaking cast on segment level",
}
WEIGHT_DESCRIPTIONS = {
    "segments": "number of shared segments",
    "words": "words spoken in the shared segments",
}
# For DraCor input the three models coincide; the dashboard names the one
# network so, and the window shows it in the disabled model box.
DRACOR_MODEL_DESCRIPTION = "co-speaking"

# What the window calls each answer of `app.file_schema`.
KIND_LABELS = {"dracor": "DraCor", "skenegraph": "SkeneGraph",
               "": "neither schema", None: "not readable as XML"}
_KIND_ORDER = ("dracor", "skenegraph", "", None)
DRACOR_NOTE = ("DraCor input: DraCor's own segments and the co-speaking "
               "network. There is no stage-direction segmentation, and the "
               "three network models coincide.")

NOTE_COLOUR = "#666"
WARNING_COLOUR = "#9a5b00"

log = logging.getLogger("SkeneGraph-Net.gui")


# ---------------------------------------------------------------------------
# Form to command line (no Tk)
# ---------------------------------------------------------------------------

def missing_packages(names: Sequence[str] = RUNTIME_PACKAGES) -> List[str]:
    """The runtime packages this interpreter cannot import."""
    missing = []
    for name in names:
        try:
            importlib.import_module(name)
        except ImportError:
            missing.append(name)
    return missing


def build_argv(mode: str, paths: Sequence[str], *, out: str, seg: str,
               export_model: str, weight: str, dashboards: bool,
               name: str = "") -> List[str]:
    """The `app.py` arguments for a filled-in form.

    `mode` is "analyze" (exactly one path) or "corpus".  Every option is
    written out, so the logged command states the whole configuration.  The
    paths follow `--`, so a file name beginning with a hyphen is read as a
    path.
    """
    if mode not in ("analyze", "corpus"):
        raise ValueError(f"unknown mode: {mode!r}")
    if mode == "analyze" and len(paths) != 1:
        raise ValueError("analyze takes exactly one file")
    if not paths:
        raise ValueError("no input path")
    argv = [mode, "--seg", seg, "--export-model", export_model,
            "--weight", weight, "--out", out]
    if mode == "corpus" and name:
        argv += ["--name", name]
    if not dashboards:
        argv.append("--no-dashboard")
    return argv + ["--", *paths]


def command_line(argv: Sequence[str]) -> str:
    """`argv` as a command to type in the app's folder."""
    words = ["python", "app.py", *argv]
    if sys.platform == "win32":
        return subprocess.list2cmdline(words)
    return shlex.join(words)


def run_argv(argv: Sequence[str]) -> Optional[int]:
    """Parse `argv` with the command line's parser and run the subcommand.

    Returns the subcommand's exit code, or None if it raised: the handlers
    catch what they expect (a file that follows neither schema, a failing
    play in a corpus), and anything else is logged here with its traceback,
    since in the window there is no console to show it.
    """
    import app
    try:
        args = app.build_parser().parse_args(list(argv))
    except SystemExit as exc:
        # Not reachable from the form, which offers only the parser's choices.
        log.error("The arguments were refused: %s", " ".join(argv))
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return args.func(args)
    except Exception:
        log.exception("The run stopped with an error")
        return None


def find_play_dir(out_root: Path, xml_path: Path) -> Optional[Path]:
    """The output directory of the play read from `xml_path`, if any.

    Found by the marker `allocate_play_dir` writes beside the output, which
    names the source file, rather than by title: a play whose title collides
    with another's has its directory named after the file as well.  Of
    several matches the one written last is taken.
    """
    from exporter import PROVENANCE_FILE, _recorded_source
    if not out_root.is_dir():
        return None
    matches = [d for d in out_root.iterdir()
               if d.is_dir() and _recorded_source(d) == xml_path.name]
    if not matches:
        return None
    return max(matches, key=lambda d: (d / PROVENANCE_FILE).stat().st_mtime)


def open_path(path: Path) -> None:
    """Open a file or folder with the system's default application."""
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606 -- a path the app wrote
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def _files(n: int) -> str:
    return f"{n} file" if n == 1 else f"{n} files"


def entry_label(kinds: Sequence[Optional[str]], is_dir: bool) -> str:
    """The type column of one corpus entry: a file's schema, or a count of
    the schemas of the .xml files in a folder."""
    if not is_dir:
        return KIND_LABELS[kinds[0]]
    if not kinds:
        return "folder, no .xml files"
    counts = Counter(kinds)
    return "folder: " + ", ".join(f"{counts[k]} {KIND_LABELS[k]}"
                                  for k in _KIND_ORDER if counts[k])


def describe_inputs(kinds: Sequence[Optional[str]],
                    corpus: bool) -> Tuple[str, bool]:
    """A note on the input files, and whether it is a warning.

    `kinds` holds `app.file_schema` for each file the run will read.  The
    note says beforehand what the run does with them: a corpus that mixes
    DraCor files with any others is refused whole (`app.cmd_corpus`), a file
    of neither schema is refused, and one that cannot be read fails.
    """
    counts = Counter(kinds)
    if not kinds:
        return ("No .xml files in the chosen folders.", True) if corpus else ("", False)
    if counts["dracor"] and counts["dracor"] < len(kinds):
        return ("The corpus mixes DraCor files with other files, and the run "
                "refuses it: analyse them as two corpora.", True)
    if counts["dracor"]:
        return DRACOR_NOTE, False
    if not corpus:
        return {
            "skenegraph": ("SkeneGraph input.", False),
            "": ("This file follows neither schema (no DraCor mark, no "
                 "<move>), and the run refuses it.", True),
            None: ("This file cannot be read as XML; the run will report "
                   "why.", True),
        }[kinds[0]]
    notes = []
    if counts["skenegraph"]:
        notes.append(f"SkeneGraph input, {_files(counts['skenegraph'])}.")
    left_out = [f"{_files(counts[k])} {'of neither schema' if k == '' else 'not readable as XML'}"
                for k in ("", None) if counts[k]]
    if left_out:
        notes.append(f"The run leaves out {' and '.join(left_out)}.")
    return " ".join(notes), bool(left_out)


def _labelled(choices: Sequence[str], descriptions: Dict[str, str],
              default: str) -> Dict[str, str]:
    """Combobox entries -> choice key, with the default first."""
    ordered = [default] + [c for c in choices if c != default]
    out = {}
    for key in ordered:
        desc = descriptions.get(key, "")
        out[f"{key} — {desc}" if desc else key] = key
    return out


# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------

class _ToQueue(logging.Handler):
    """Hands log lines from the worker thread to the window (Tk is not
    thread-safe, so the worker never touches a widget)."""

    def __init__(self, events: "queue.Queue[tuple]") -> None:
        super().__init__()
        self.events = events

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.events.put(("log", record.levelno, self.format(record)))
        except Exception:
            self.handleError(record)


class MainWindow:
    POLL_MS = 100

    def __init__(self, root: "tk.Tk | tk.Toplevel") -> None:
        import app

        self.root = root
        root.title(f"SkeneGraph-Net {__version__}")
        root.minsize(640, 560)

        # The form starts from the command line's own defaults.
        defaults = app.build_parser().parse_args(["analyze", "play.xml"])
        self.seg_entries = _labelled(app.SEGMENTATIONS, SEG_DESCRIPTIONS,
                                     defaults.seg)
        self.model_entries = _labelled(app.EXPORT_MODELS, MODEL_DESCRIPTIONS,
                                       defaults.export_model)
        self.weight_entries = _labelled(app.EDGE_WEIGHTS, WEIGHT_DESCRIPTIONS,
                                        defaults.weight)
        # Shown, disabled, for DraCor input; it runs the default model.
        self.dracor_model_entry = (f"{defaults.export_model} — "
                                   f"{DRACOR_MODEL_DESCRIPTION}")
        self.model_lookup = {**self.model_entries,
                             self.dracor_model_entry: defaults.export_model}

        self.mode = tk.StringVar(value="analyze")
        self.play_path = tk.StringVar()
        self.corpus_name = tk.StringVar()
        self.seg = tk.StringVar(value=next(iter(self.seg_entries)))
        self.model = tk.StringVar(value=next(iter(self.model_entries)))
        self.weight = tk.StringVar(value=next(iter(self.weight_entries)))
        self.dashboards = tk.BooleanVar(value=not defaults.no_dashboard)
        self.out = tk.StringVar(value=str(DEFAULT_OUT))
        self.status = tk.StringVar(value="Ready.")
        self.kind_note = tk.StringVar()
        # app.file_schema per (resolved path, mtime): typing a path or adding
        # a folder again does not parse the same files twice.
        self.kind_cache: Dict[Tuple[str, int], Optional[str]] = {}
        # The files each corpus entry resolves to, as the run resolves them.
        self.entry_files: Dict[str, List[Path]] = {}

        self.events: "queue.Queue[tuple]" = queue.Queue()
        self.handler = _ToQueue(self.events)
        self.handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        # The log is the run's: resolving a folder for the type column would
        # otherwise put the resolver's warnings there before Run is pressed.
        self.handler.addFilter(
            lambda record: self.worker is not None or record.name == log.name)
        self.logger = logging.getLogger("SkeneGraph-Net")
        self.logger.addHandler(self.handler)
        self.logger.setLevel(logging.INFO)

        self.worker: Optional[threading.Thread] = None
        self.result_dashboard: Optional[Path] = None
        self.result_folder: Optional[Path] = None

        self._build()
        self._show_mode()
        self.play_path.trace_add("write", lambda *_: self._refresh_kinds())
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(self.POLL_MS, self._poll)

    # -- layout ------------------------------------------------------------

    def _build(self) -> None:
        pad = {"padx": 8, "pady": 4}
        frame = ttk.Frame(self.root, padding=10)
        frame.grid(sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        # Input
        inp = ttk.LabelFrame(frame, text="Input")
        inp.grid(row=0, column=0, sticky="ew", **pad)
        inp.columnconfigure(0, weight=1)
        modes = ttk.Frame(inp)
        modes.grid(row=0, column=0, sticky="w", **pad)
        ttk.Radiobutton(modes, text="Single play", value="analyze",
                        variable=self.mode, command=self._show_mode
                        ).pack(side="left", padx=(0, 16))
        ttk.Radiobutton(modes, text="Corpus", value="corpus",
                        variable=self.mode, command=self._show_mode
                        ).pack(side="left")

        self.single = ttk.Frame(inp)
        self.single.grid(row=1, column=0, sticky="ew", **pad)
        self.single.columnconfigure(1, weight=1)
        ttk.Label(self.single, text="TEI/XML file:").grid(row=0, column=0, sticky="w")
        ttk.Entry(self.single, textvariable=self.play_path
                  ).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(self.single, text="Browse…", command=self._browse_play
                   ).grid(row=0, column=2)

        self.corpus = ttk.Frame(inp)
        self.corpus.grid(row=1, column=0, sticky="ew", **pad)
        self.corpus.columnconfigure(0, weight=1)
        self.paths = ttk.Treeview(self.corpus, columns=("kind",), height=5,
                                  selectmode="extended")
        self.paths.heading("#0", text="File or folder", anchor="w")
        self.paths.heading("kind", text="Type", anchor="w")
        self.paths.column("#0", stretch=True, width=330)
        self.paths.column("kind", stretch=False, width=220)
        self.paths.grid(row=0, column=0, rowspan=3, sticky="ew")
        for row, (text, cmd) in enumerate((
                ("Add files…", self._add_files),
                ("Add folder…", self._add_folder),
                ("Remove", self._remove_paths))):
            ttk.Button(self.corpus, text=text, command=cmd
                       ).grid(row=row, column=1, sticky="ew", padx=(6, 0), pady=1)
        name_row = ttk.Frame(self.corpus)
        name_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        name_row.columnconfigure(1, weight=1)
        ttk.Label(name_row, text="Corpus name:").grid(row=0, column=0, sticky="w")
        ttk.Entry(name_row, textvariable=self.corpus_name
                  ).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Label(name_row, foreground="#666",
                  text="Blank: the folder's name if one folder is given, "
                       "otherwise ‘Custom corpus (N plays)’."
                  ).grid(row=1, column=1, sticky="w", padx=6)

        # What the input files are, as the run will read them.
        self.note_label = ttk.Label(inp, textvariable=self.kind_note,
                                    foreground=NOTE_COLOUR, wraplength=560,
                                    justify="left")
        self.note_label.grid(row=2, column=0, sticky="w", **pad)

        # Options
        opts = ttk.LabelFrame(frame, text="Options")
        opts.grid(row=1, column=0, sticky="ew", **pad)
        boxes = []
        for row, (label, var, entries) in enumerate((
                ("Segmentation:", self.seg, self.seg_entries),
                ("Export model:", self.model, self.model_entries),
                ("Edge weight:", self.weight, self.weight_entries))):
            ttk.Label(opts, text=label).grid(row=row, column=0, sticky="w", **pad)
            box = ttk.Combobox(opts, textvariable=var, values=list(entries),
                               state="readonly", width=44)
            box.grid(row=row, column=1, sticky="w", **pad)
            boxes.append(box)
        self.seg_box, self.model_box, _ = boxes
        ttk.Checkbutton(opts, text="Write dashboards", variable=self.dashboards
                        ).grid(row=3, column=0, columnspan=2, sticky="w", **pad)
        ttk.Label(opts, foreground="#666",
                  text="The export model selects the network written to the "
                       "files; the dashboards carry all three."
                  ).grid(row=4, column=0, columnspan=2, sticky="w", **pad)

        # Output
        outf = ttk.LabelFrame(frame, text="Output folder")
        outf.grid(row=2, column=0, sticky="ew", **pad)
        outf.columnconfigure(0, weight=1)
        ttk.Entry(outf, textvariable=self.out).grid(row=0, column=0, sticky="ew", **pad)
        ttk.Button(outf, text="Browse…", command=self._browse_out
                   ).grid(row=0, column=1, **pad)

        # Actions
        actions = ttk.Frame(frame)
        actions.grid(row=3, column=0, sticky="ew", **pad)
        actions.columnconfigure(3, weight=1)
        self.run_button = ttk.Button(actions, text="Run", command=self.start_run)
        self.run_button.grid(row=0, column=0)
        self.dash_button = ttk.Button(actions, text="Open dashboard",
                                      command=self._open_dashboard, state="disabled")
        self.dash_button.grid(row=0, column=1, padx=(6, 0))
        self.folder_button = ttk.Button(actions, text="Open output folder",
                                        command=self._open_folder, state="disabled")
        self.folder_button.grid(row=0, column=2, padx=(6, 0))
        ttk.Label(actions, textvariable=self.status, anchor="e"
                  ).grid(row=0, column=3, sticky="ew", padx=(12, 0))

        # Log
        logf = ttk.LabelFrame(frame, text="Log")
        logf.grid(row=4, column=0, sticky="nsew", **pad)
        frame.rowconfigure(4, weight=1)
        logf.columnconfigure(0, weight=1)
        logf.rowconfigure(0, weight=1)
        self.log_text = tk.Text(logf, height=12, wrap="none", state="disabled",
                                font=("Consolas", 9) if sys.platform == "win32"
                                else "TkFixedFont")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        yscroll = ttk.Scrollbar(logf, orient="vertical", command=self.log_text.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll = ttk.Scrollbar(logf, orient="horizontal", command=self.log_text.xview)
        xscroll.grid(row=1, column=0, sticky="ew")
        self.log_text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.log_text.tag_configure("warning", foreground="#9a5b00")
        self.log_text.tag_configure("error", foreground="#b00020")

    def _show_mode(self) -> None:
        if self.mode.get() == "analyze":
            self.corpus.grid_remove()
            self.single.grid()
        else:
            self.single.grid_remove()
            self.corpus.grid()
        self._refresh_kinds()

    # -- input types -------------------------------------------------------

    def _kind(self, path: Path) -> Optional[str]:
        import app
        try:
            key = (str(path.resolve()), path.stat().st_mtime_ns)
        except OSError:
            return None
        if key not in self.kind_cache:
            self.kind_cache[key] = app.file_schema(path)
        return self.kind_cache[key]

    def input_kinds(self) -> Tuple[List[Optional[str]], bool]:
        """The schema of every file the run will read, and whether any
        input has been given at all."""
        if self.mode.get() == "analyze":
            raw = self.play_path.get().strip().strip('"')
            path = Path(raw)
            return ([self._kind(path)] if raw and path.is_file() else []), False
        entries = self.corpus_entries()
        seen, kinds = set(), []
        for entry in entries:
            for f in self.entry_files.get(entry, []):
                key = f.resolve()
                if key not in seen:
                    seen.add(key)
                    kinds.append(self._kind(f))
        return kinds, bool(entries)

    def _refresh_kinds(self) -> None:
        kinds, any_entry = self.input_kinds()
        corpus = self.mode.get() == "corpus"
        note, warning = (describe_inputs(kinds, corpus)
                         if kinds or any_entry else ("", False))
        self.kind_note.set(note)
        self.note_label.configure(
            foreground=WARNING_COLOUR if warning else NOTE_COLOUR)
        self._adapt_options(bool(kinds) and all(k == "dracor" for k in kinds))

    def _adapt_options(self, dracor: bool) -> None:
        """Offer for DraCor input only what applies to it, as the dashboard
        does: no stage-direction segmentation, and one network model."""
        seg_values = [e for e, key in self.seg_entries.items()
                      if not (dracor and key == "sd")]
        if self.seg.get() not in seg_values:
            self.seg.set(seg_values[0])
        self.seg_box.configure(values=seg_values)
        if dracor:
            self.model.set(self.dracor_model_entry)
            self.model_box.configure(state="disabled")
        else:
            if self.model.get() == self.dracor_model_entry:
                self.model.set(next(iter(self.model_entries)))
            self.model_box.configure(state="readonly")

    # -- input -------------------------------------------------------------

    def _browse_play(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="TEI/XML file",
            filetypes=[("TEI/XML", "*.xml"), ("All files", "*.*")])
        if path:
            self.play_path.set(str(Path(path)))

    def corpus_entries(self) -> List[str]:
        return [self.paths.item(i, "text") for i in self.paths.get_children()]

    def _add_paths(self, new: Sequence[str]) -> None:
        import app
        present = set(self.corpus_entries())
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            for p in new:
                p = str(Path(p))
                if p in present:
                    continue
                # The run's own resolver, so the window counts the files
                # the run will read (a folder by `*.xml`, as the window runs).
                files = app._resolve_corpus_paths([p], "*.xml")
                self.entry_files[p] = files
                label = entry_label([self._kind(f) for f in files],
                                    Path(p).is_dir())
                self.paths.insert("", "end", text=p, values=(label,))
                present.add(p)
        finally:
            self.root.configure(cursor="")
        self._refresh_kinds()

    def _add_files(self) -> None:
        self._add_paths(filedialog.askopenfilenames(
            parent=self.root, title="TEI/XML files",
            filetypes=[("TEI/XML", "*.xml"), ("All files", "*.*")]))

    def _add_folder(self) -> None:
        path = filedialog.askdirectory(parent=self.root, title="Folder of TEI/XML files",
                                       mustexist=True)
        if path:
            self._add_paths([path])

    def _remove_paths(self) -> None:
        for item in self.paths.selection():
            self.entry_files.pop(self.paths.item(item, "text"), None)
            self.paths.delete(item)
        self._refresh_kinds()

    def _browse_out(self) -> None:
        path = filedialog.askdirectory(parent=self.root, title="Output folder",
                                       initialdir=self.out.get() or str(APP_DIR))
        if path:
            self.out.set(str(Path(path)))

    # -- running -----------------------------------------------------------

    def form_argv(self) -> Optional[List[str]]:
        """The form as `app.py` arguments, or None (with a message) if it
        is incomplete."""
        mode = self.mode.get()
        if mode == "analyze":
            play = self.play_path.get().strip().strip('"')
            if not play:
                messagebox.showwarning("SkeneGraph-Net", "Choose a TEI/XML file.",
                                       parent=self.root)
                return None
            if not Path(play).is_file():
                messagebox.showwarning("SkeneGraph-Net", f"File not found:\n{play}",
                                       parent=self.root)
                return None
            paths = [play]
        else:
            paths = self.corpus_entries()
            if not paths:
                messagebox.showwarning("SkeneGraph-Net",
                                       "Add at least one file or folder.",
                                       parent=self.root)
                return None
        out = self.out.get().strip().strip('"')
        if not out:
            messagebox.showwarning("SkeneGraph-Net", "Choose an output folder.",
                                   parent=self.root)
            return None
        out = str(Path(out))
        return build_argv(
            mode, paths, out=out,
            seg=self.seg_entries[self.seg.get()],
            export_model=self.model_lookup[self.model.get()],
            weight=self.weight_entries[self.weight.get()],
            dashboards=self.dashboards.get(),
            name=self.corpus_name.get().strip())

    def start_run(self) -> None:
        if self.worker is not None:
            return
        argv = self.form_argv()
        if argv is None:
            return
        self._clear_log()
        self.result_dashboard = self.result_folder = None
        self.dash_button.configure(state="disabled")
        self.folder_button.configure(state="disabled")
        self.run_button.configure(state="disabled")
        self.status.set("Running…")
        log.info("Command line: %s", command_line(argv))
        self.worker = threading.Thread(target=self._work, args=(argv,), daemon=True)
        self.worker.start()

    def _work(self, argv: List[str]) -> None:
        self.events.put(("done", run_argv(argv), argv))

    def _poll(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "log":
                    self._append_log(event[1], event[2])
                else:
                    self._finish(event[1], event[2])
        except queue.Empty:
            pass
        self.root.after(self.POLL_MS, self._poll)

    def _finish(self, code: Optional[int], argv: List[str]) -> None:
        self.worker = None
        self.run_button.configure(state="normal")
        # Read from the arguments, not the form, which may have changed since.
        out_root = Path(argv[argv.index("--out") + 1])
        if argv[0] == "corpus":
            folder: Optional[Path] = out_root
            dashboard: Optional[Path] = out_root / "corpus_dashboard.html"
        else:
            folder = find_play_dir(out_root, Path(argv[-1]))
            dashboard = folder / "dashboard.html" if folder else None
        if folder is not None and folder.is_dir():
            self.result_folder = folder
            self.folder_button.configure(state="normal")
        # A dashboard left from an earlier run is not offered as this run's.
        wrote_dashboards = "--no-dashboard" not in argv[:argv.index("--")]
        if (code in (0, 2) and wrote_dashboards
                and dashboard is not None and dashboard.is_file()):
            self.result_dashboard = dashboard
            self.dash_button.configure(state="normal")

        if code == 0:
            self.status.set("Done.")
        elif code == 2:
            self.status.set("Done; some plays failed (see the log).")
        elif code is None:
            self.status.set("Stopped with an error (see the log).")
            messagebox.showerror("SkeneGraph-Net",
                                 "The run stopped with an error. The log "
                                 "shows the details.", parent=self.root)
        else:
            self.status.set("Nothing was analysed (see the log).")

    # -- log ---------------------------------------------------------------

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _append_log(self, level: int, text: str) -> None:
        tag = ("error" if level >= logging.ERROR
               else "warning" if level >= logging.WARNING else "")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n", tag)
        self.log_text.configure(state="disabled")
        self.log_text.see("end")

    # -- results and closing ----------------------------------------------

    def _open_dashboard(self) -> None:
        if self.result_dashboard is not None:
            open_path(self.result_dashboard)

    def _open_folder(self) -> None:
        if self.result_folder is not None:
            open_path(self.result_folder)

    def close(self) -> None:
        if self.worker is not None and not messagebox.askyesno(
                "SkeneGraph-Net",
                "A run is in progress, and its output would be incomplete. "
                "Quit anyway?", parent=self.root):
            return
        self.logger.removeHandler(self.handler)
        self.root.destroy()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _set_dpi_awareness() -> None:
    """Without it, Windows scales the window up as a bitmap and blurs it."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def _pip_command() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        exe = exe.with_name("python.exe")
    return (f'"{exe}" -m pip install -r '
            f'"{APP_DIR / "requirements.txt"}"')


def main() -> int:
    _set_dpi_awareness()
    root = tk.Tk()
    missing = missing_packages()
    if missing:
        root.withdraw()
        messagebox.showerror(
            "SkeneGraph-Net",
            f"This Python cannot import {', '.join(missing)}:\n\n"
            f"{sys.executable}\n\n"
            f"Install the requirements into it:\n\n{_pip_command()}")
        root.destroy()
        return 1
    MainWindow(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
