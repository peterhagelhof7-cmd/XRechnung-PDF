"""Fensteroberfläche (tkinter): Dateien/Ordner wählen, umwandeln, Ergebnis öffnen."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __url__, __version__
from .convert import OUTPUT_SUFFIX, convert
from .load import InvoiceError

APP_NAME = "XRechnung-PDF"
SETTINGS_FILE = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME / "einstellungen.json"
FILETYPES = [("XRechnung / ZUGFeRD", "*.xml *.pdf"), ("XML-Dateien", "*.xml"), ("PDF-Dateien", "*.pdf"),
             ("Alle Dateien", "*.*")]


@dataclass
class Job:
    path: Path
    from_folder: bool          # aus Ordner-Scan → unpassende Dateien nur "übersprungen"
    status: str = "wartet"
    message: str = ""
    result: Path | None = None


def _load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_settings(data: dict) -> None:
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def _resource(name: str) -> Path:
    """Mitgelieferte Datei – in der EXE aus dem Entpackordner, sonst aus dem Projektordner."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / name


def _open_text(path: Path) -> None:
    try:
        subprocess.Popen(["notepad.exe", str(path)])
    except OSError as e:
        messagebox.showerror(APP_NAME, f"Konnte nicht geöffnet werden:\n{path}\n\n{e}")


def _open(path: Path) -> None:
    try:
        os.startfile(str(path))  # type: ignore[attr-defined]  # nur Windows
    except (OSError, AttributeError) as e:
        messagebox.showerror(APP_NAME, f"Konnte nicht geöffnet werden:\n{path}\n\n{e}")


class App:
    def __init__(self, root: tk.Tk, initial: list[Path]):
        self.root = root
        self.jobs: dict[str, Job] = {}
        self.queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        settings = _load_settings()

        root.title(f"XRechnung → PDF  ·  Version {__version__}")
        root.geometry("900x560")
        root.minsize(720, 420)
        self._set_icon()

        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("Big.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 6))
        style.configure("Hint.TLabel", foreground="#5b6472")

        outer = ttk.Frame(root, padding=12)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="XRechnung (UBL/CII) und ZUGFeRD/Factur-X-PDFs in lesbare PDF-Rechnungen umwandeln. "
                              "Die Original-XML und alle Anlagen werden ins PDF eingebettet.",
                  style="Hint.TLabel", wraplength=860).pack(anchor="w", pady=(0, 8))

        bar = ttk.Frame(outer)
        bar.pack(fill="x")
        ttk.Button(bar, text="Dateien hinzufügen …", command=self.add_files).pack(side="left")
        ttk.Button(bar, text="Ordner hinzufügen …", command=self.add_folder).pack(side="left", padx=6)
        ttk.Button(bar, text="Auswahl entfernen", command=self.remove_selected).pack(side="left")
        ttk.Button(bar, text="Liste leeren", command=self.clear).pack(side="left", padx=6)
        ttk.Button(bar, text="Info", command=self.show_about).pack(side="right")

        tree_frame = ttk.Frame(outer)
        tree_frame.pack(fill="both", expand=True, pady=8)
        self.tree = ttk.Treeview(tree_frame, columns=("datei", "status", "meldung"), show="headings",
                                 selectmode="extended")
        self.tree.heading("datei", text="Datei")
        self.tree.heading("status", text="Status")
        self.tree.heading("meldung", text="Ergebnis / Meldung")
        self.tree.column("datei", width=300, anchor="w")
        self.tree.column("status", width=110, anchor="w", stretch=False)
        self.tree.column("meldung", width=430, anchor="w")
        self.tree.tag_configure("ok", foreground="#1b6e3a")
        self.tree.tag_configure("fehler", foreground="#b42318")
        self.tree.tag_configure("skip", foreground="#7a7f87")
        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.on_double_click)
        self.tree.bind("<Delete>", lambda e: self.remove_selected())

        opts = ttk.LabelFrame(outer, text="Speicherort", padding=8)
        opts.pack(fill="x")
        self.out_mode = tk.StringVar(value=settings.get("out_mode", "source"))
        self.out_dir = tk.StringVar(value=settings.get("out_dir", ""))
        ttk.Radiobutton(opts, text=f"Neben der Quelldatei  (Name: <Datei>{OUTPUT_SUFFIX}.pdf)",
                        variable=self.out_mode, value="source", command=self._update_out).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(opts, text="In diesen Ordner:", variable=self.out_mode, value="folder",
                        command=self._update_out).grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.out_entry = ttk.Entry(opts, textvariable=self.out_dir)
        self.out_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=(4, 0))
        self.out_btn = ttk.Button(opts, text="Durchsuchen …", command=self.choose_out_dir)
        self.out_btn.grid(row=1, column=2, pady=(4, 0))
        opts.columnconfigure(1, weight=1)

        bottom = ttk.Frame(outer)
        bottom.pack(fill="x", pady=(10, 0))
        self.open_after = tk.BooleanVar(value=settings.get("open_after", True))
        ttk.Checkbutton(bottom, text="Ergebnis danach öffnen", variable=self.open_after).pack(side="left")
        self.convert_btn = ttk.Button(bottom, text="Umwandeln", style="Big.TButton", command=self.start)
        self.convert_btn.pack(side="right")
        self.progress = ttk.Progressbar(bottom, mode="determinate", length=200)
        self.progress.pack(side="right", padx=10)
        self.status = ttk.Label(bottom, text="", style="Hint.TLabel")
        self.status.pack(side="right")

        self._update_out()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        if initial:
            self._add_paths(initial, from_folder=False)
            # Per "Öffnen mit" oder Ziehen auf die EXE gestartet → gleich umwandeln
            root.after(200, self.start)
        else:
            self._update_status()

    # ------------------------------------------------------------ Hilfen
    def _set_icon(self) -> None:
        ico = _resource("assets/xrechnung-pdf.ico")
        if ico.exists():
            try:
                self.root.iconbitmap(default=str(ico))
            except tk.TclError:
                pass

    def _update_out(self) -> None:
        state = "normal" if self.out_mode.get() == "folder" else "disabled"
        self.out_entry.configure(state=state)
        self.out_btn.configure(state=state)

    def _update_status(self, text: str | None = None) -> None:
        if text is None:
            n = len(self.jobs)
            text = "Keine Dateien ausgewählt" if n == 0 else f"{n} Datei(en) in der Liste"
        self.status.configure(text=text)

    def _busy(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def _set_row(self, iid: str) -> None:
        job = self.jobs[iid]
        tag = {"fertig": "ok", "Fehler": "fehler", "übersprungen": "skip"}.get(job.status, "")
        self.tree.item(iid, values=(job.path.name, job.status, job.message), tags=(tag,) if tag else ())

    # ------------------------------------------------------------ Liste
    def _add_paths(self, paths: list[Path], from_folder: bool) -> None:
        known = {str(j.path).lower() for j in self.jobs.values()}
        for pth in paths:
            pth = Path(pth)
            if not pth.is_file() or str(pth).lower() in known:
                continue
            known.add(str(pth).lower())
            iid = self.tree.insert("", "end", values=(pth.name, "wartet", str(pth.parent)))
            self.jobs[iid] = Job(pth, from_folder, message=str(pth.parent))
        self._update_status()

    def add_files(self) -> None:
        if self._busy():
            return
        files = filedialog.askopenfilenames(title="XRechnung- oder ZUGFeRD-Dateien wählen", filetypes=FILETYPES)
        self._add_paths([Path(f) for f in files], from_folder=False)

    def add_folder(self) -> None:
        if self._busy():
            return
        folder = filedialog.askdirectory(title="Ordner mit Rechnungen wählen (inkl. Unterordner)")
        if not folder:
            return
        found = []
        for dirpath, _dirs, files in os.walk(folder):
            for fn in files:
                low = fn.lower()
                if low.endswith(".xml") or (low.endswith(".pdf") and not low.endswith(OUTPUT_SUFFIX.lower() + ".pdf")):
                    found.append(Path(dirpath) / fn)
        found.sort()
        if not found:
            messagebox.showinfo(APP_NAME, "Im Ordner wurden keine XML- oder PDF-Dateien gefunden.")
            return
        self._add_paths(found, from_folder=True)

    def remove_selected(self) -> None:
        if self._busy():
            return
        for iid in self.tree.selection():
            self.tree.delete(iid)
            self.jobs.pop(iid, None)
        self._update_status()

    def clear(self) -> None:
        if self._busy():
            return
        self.tree.delete(*self.tree.get_children())
        self.jobs.clear()
        self._update_status()

    def choose_out_dir(self) -> None:
        d = filedialog.askdirectory(title="Zielordner für die PDFs wählen")
        if d:
            self.out_dir.set(d)

    def on_double_click(self, event) -> None:
        iid = self.tree.identify_row(event.y)
        job = self.jobs.get(iid)
        if job and job.result:
            _open(job.result)
        elif job and job.status in ("Fehler", "übersprungen") and job.message:
            messagebox.showinfo(APP_NAME, f"{job.path}\n\n{job.message}")

    # ------------------------------------------------------------ Umwandeln
    def start(self) -> None:
        if self._busy():
            return
        todo = [iid for iid, j in self.jobs.items() if j.status != "fertig"]
        if not todo:
            if not self.jobs:
                messagebox.showinfo(APP_NAME, "Bitte zuerst Dateien oder einen Ordner hinzufügen.")
            else:
                messagebox.showinfo(APP_NAME, "Alle Dateien sind bereits umgewandelt.")
            return
        out_dir = None
        if self.out_mode.get() == "folder":
            d = self.out_dir.get().strip()
            if not d:
                messagebox.showwarning(APP_NAME, "Bitte einen Zielordner wählen.")
                return
            out_dir = Path(d)
        self._persist()
        for iid in todo:
            self.jobs[iid].status, self.jobs[iid].message = "wartet", ""
            self._set_row(iid)
        self.progress.configure(maximum=len(todo), value=0)
        self.convert_btn.configure(state="disabled")
        self._update_status("Wandle um …")
        work = [(iid, self.jobs[iid].path, self.jobs[iid].from_folder) for iid in todo]
        self.worker = threading.Thread(target=self._run, args=(work, out_dir), daemon=True)
        self.worker.start()
        self.root.after(80, self._poll)

    def _run(self, work, out_dir: Path | None) -> None:
        """Läuft im Hintergrund-Thread – fasst Tk nicht an, meldet nur über die Queue."""
        for iid, path, from_folder in work:
            self.queue.put(("start", iid, None, ""))
            try:
                target = convert(path, out_dir)
                self.queue.put(("fertig", iid, target, f"→ {target.name}"))
            except InvoiceError as e:
                self.queue.put(("übersprungen" if from_folder else "Fehler", iid, None, str(e)))
            except Exception as e:  # unerwartet – trotzdem weitermachen
                self.queue.put(("Fehler", iid, None, f"Interner Fehler: {type(e).__name__}: {e}"))
        self.queue.put(("done", "", None, ""))

    def _poll(self) -> None:
        finished = False
        try:
            while True:
                kind, iid, target, msg = self.queue.get_nowait()
                if kind == "done":
                    finished = True
                    break
                job = self.jobs.get(iid)
                if job is None:
                    continue
                if kind == "start":
                    job.status, job.message = "läuft …", ""
                    self.tree.see(iid)
                else:
                    job.status, job.message, job.result = kind, msg, target
                    # nicht step(): ttk springt beim Erreichen des Maximums auf 0 zurück
                    self.progress.configure(value=float(self.progress.cget("value")) + 1)
                self._set_row(iid)
        except queue.Empty:
            pass
        if finished:
            self._finish()
        else:
            self.root.after(80, self._poll)

    def _finish(self) -> None:
        self.convert_btn.configure(state="normal")
        done = [j for j in self.jobs.values() if j.status == "fertig" and j.result]
        errors = sum(1 for j in self.jobs.values() if j.status == "Fehler")
        skipped = sum(1 for j in self.jobs.values() if j.status == "übersprungen")
        parts = [f"{len(done)} umgewandelt"]
        if errors:
            parts.append(f"{errors} Fehler")
        if skipped:
            parts.append(f"{skipped} übersprungen")
        self._update_status(", ".join(parts) + "  ·  Doppelklick: PDF öffnen bzw. Meldung anzeigen")
        if self.open_after.get() and done:
            if len(done) == 1:
                _open(done[0].result)
            else:
                folders = {j.result.parent for j in done}
                if len(folders) == 1:
                    _open(folders.pop())

    # ------------------------------------------------------------ Info
    def show_about(self) -> None:
        win = tk.Toplevel(self.root)
        win.title(f"Über {APP_NAME}")
        win.resizable(False, False)
        win.transient(self.root)
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=f"{APP_NAME} {__version__}", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(frm, justify="left", wraplength=440, text=(
            "Wandelt XRechnung (UBL/CII) und ZUGFeRD/Factur-X in lesbare PDF-Rechnungen um.\n\n"
            "Copyright © 2026 Peter Hagelhof\n\n"
            "Dieses Programm ist freie Software: Sie können es unter den Bedingungen der "
            "GNU General Public License Version 3 weitergeben und/oder verändern. "
            "Es wird OHNE JEDE GEWÄHRLEISTUNG bereitgestellt – siehe Lizenztext."
        )).pack(anchor="w", pady=(6, 10))
        link = ttk.Label(frm, text=__url__, foreground="#1e3a5f", cursor="hand2")
        link.pack(anchor="w")
        link.bind("<Button-1>", lambda e: webbrowser.open(__url__))
        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(14, 0))
        ttk.Button(btns, text="Lizenz (GPL-3.0)", command=lambda: _open_text(_resource("LICENSE"))).pack(side="left")
        ttk.Button(btns, text="Drittlizenzen", command=lambda: _open_text(_resource("THIRD-PARTY-LICENSES.txt"))).pack(
            side="left", padx=6)
        ttk.Button(btns, text="Schließen", command=win.destroy).pack(side="right")
        win.grab_set()

    # ------------------------------------------------------------ Ende
    def _persist(self) -> None:
        _save_settings({"out_mode": self.out_mode.get(), "out_dir": self.out_dir.get(),
                        "open_after": bool(self.open_after.get())})

    def on_close(self) -> None:
        if self._busy() and not messagebox.askyesno(APP_NAME, "Die Umwandlung läuft noch. Trotzdem beenden?"):
            return
        self._persist()
        self.root.destroy()


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if sys.platform == "win32":
        try:  # scharfe Darstellung auf HiDPI-Bildschirmen
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    App(root, [Path(a) for a in argv if Path(a).is_file()])
    root.mainloop()
