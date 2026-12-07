"""Pub2PDF desktop UI (PySide6): add Publisher files, choose where the PDFs go, convert."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QDesktopServices, QFont, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QFileDialog, QHBoxLayout,
                               QHeaderView, QLabel, QMainWindow, QMessageBox, QProgressDialog,
                               QPushButton, QStyle, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from pub2pdf import APP_NAME, PUBLISHER, __version__, theme
from pub2pdf.convert import ConversionError, Converter, find_edge, output_path, tools_dir

SUPPORT_URL = "https://github.com/AVC-Technology-Ltd/Pub2PDF#support-pub2pdf"
PUB_FILTER = "Publisher files (*.pub);;All files (*)"
DONE = QColor(30, 138, 76)
FAILED = QColor(198, 40, 50)
MUTED = QColor(96, 96, 96)


def plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word if n == 1 else (many or word + 's')}"


def find_pub_files(path: str | Path) -> list[Path]:
    p = Path(path)
    if p.is_dir():
        return sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() == ".pub")
    if p.is_file() and p.suffix.lower() == ".pub":
        return [p]
    return []


# --------------------------------------------------------------------------- worker
class ConvertWorker(QThread):
    fileStarted = Signal(int)
    fileDone = Signal(int, str)
    fileFailed = Signal(int, str)
    fileSkipped = Signal(int, str)

    def __init__(self, jobs: list[tuple[int, str, str]], overwrite: bool):
        super().__init__()
        self.jobs, self.overwrite = jobs, overwrite
        self.cancel_requested = False

    def run(self):
        with Converter() as conv:
            for row, src, pdf in self.jobs:
                if self.cancel_requested:
                    break
                self.fileStarted.emit(row)
                if Path(pdf).exists() and not self.overwrite:
                    self.fileSkipped.emit(row, pdf)
                    continue
                try:
                    conv.convert(src, pdf)
                except ConversionError as e:
                    self.fileFailed.emit(row, str(e))
                except Exception as e:  # shown to the user
                    self.fileFailed.emit(row, f"{type(e).__name__}: {e}")
                else:
                    self.fileDone.emit(row, pdf)


# --------------------------------------------------------------------------- file list
class FileList(QTreeWidget):
    def __init__(self):
        super().__init__()
        self.setColumnCount(3)
        self.setHeaderLabels(["File", "Folder", "Status"])
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        h = self.header()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        h.resizeSection(0, 300)
        h.resizeSection(2, 200)
        h.setStretchLastSection(False)
        self.setStyleSheet("QTreeWidget { border: 1px solid black; }")

    def paths(self) -> list[str]:
        return [self.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) for i in range(self.topLevelItemCount())]

    def add(self, path: Path) -> bool:
        key = str(path.resolve())
        if key.lower() in (p.lower() for p in self.paths()):
            return False
        it = QTreeWidgetItem([path.name, str(path.parent), "Waiting"])
        it.setData(0, Qt.ItemDataRole.UserRole, key)
        it.setToolTip(0, key)
        it.setToolTip(1, str(path.parent))
        self.addTopLevelItem(it)
        return True

    def set_status(self, row: int, text: str, colour: QColor | None = None, pdf: str | None = None,
                   tip: str | None = None):
        it = self.topLevelItem(row)
        if not it:
            return
        it.setText(2, text)
        it.setForeground(2, QBrush(colour) if colour else QBrush())
        f = QFont(it.font(2))
        f.setBold(colour in (DONE, FAILED))
        it.setFont(2, f)
        it.setData(2, Qt.ItemDataRole.UserRole, pdf)
        it.setToolTip(2, tip or text)


# --------------------------------------------------------------------------- main window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings(PUBLISHER, APP_NAME)
        self.worker: ConvertWorker | None = None
        self.out_dir: str | None = self.settings.value("outDir", None) or None
        self.last_pdf_dir: str | None = None

        self.setWindowTitle(APP_NAME)
        self.resize(1180, 720)
        self.setAcceptDrops(True)

        # files window ------------------------------------------------------------------
        self.files = FileList()
        self.files.itemDoubleClicked.connect(self._open_row)
        self.files.itemSelectionChanged.connect(self._update_enabled)
        self.drop_hint = QLabel("Drag Publisher files or folders here, or press <b>1. Add files</b>.")
        self.remove_btn = self._btn("Remove", self.remove_selected)
        self.clear_btn = self._btn("Clear list", self.clear_list)
        self.count_label = QLabel()
        bar = QHBoxLayout()
        bar.addWidget(self.remove_btn)
        bar.addWidget(self.clear_btn)
        bar.addSpacing(10)
        bar.addWidget(self.count_label)
        bar.addStretch(1)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(self.drop_hint)
        lv.addWidget(self.files, 1)
        lv.addLayout(bar)

        self._build_menus()

        # steps panel --------------------------------------------------------------------
        self.add_btn = self._step_btn("1. Add files", self.add_files_dialog, "Choose .pub files to convert (Ctrl+O)")
        self.folder_btn = self._btn("Add a folder...", self.add_folder_dialog)
        self.folder_btn.setToolTip("Add every .pub file in a folder and its subfolders")
        self.beside_box = QCheckBox("Save PDFs next to the originals")
        self.beside_box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.beside_box.setChecked(self.out_dir is None)
        self.beside_box.toggled.connect(self._beside_toggled)
        self.dest_btn = self._btn("2. Choose PDF folder...", self.choose_out_dir)
        self.dest_label = QLabel()
        self.dest_label.setWordWrap(True)
        self.dest_label.setMinimumHeight(40)
        self.dest_label.setStyleSheet("background: white; border: 1px solid black; padding: 5px")
        self.overwrite_box = QCheckBox("Replace PDFs that already exist")
        self.overwrite_box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.overwrite_box.setChecked(self.settings.value("overwrite", False, type=bool))
        self.overwrite_box.toggled.connect(lambda on: self.settings.setValue("overwrite", on))
        self.convert_btn = self._step_btn("3. Convert to PDF", self.convert, "Convert every file in the list (Ctrl+R)")
        self.open_out_btn = self._btn("Open PDF folder", self.open_out_folder)
        help_text = QLabel(
            "<b>How it works</b><br>"
            "Each file is read on this PC and printed to PDF with Microsoft Edge. "
            "Double-click a converted file to open it.<br><br>"
            "Long paragraphs aren't wrapped and some effects are simplified, so <b>check each PDF</b>.")
        help_text.setWordWrap(True)
        help_text.setStyleSheet("color: black; padding: 2px")

        side = QWidget()
        side.setFixedWidth(290)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(8)
        sv.addWidget(self.add_btn)
        sv.addWidget(self.folder_btn)
        sv.addSpacing(6)
        sv.addWidget(self.beside_box)
        sv.addWidget(self.dest_btn)
        sv.addWidget(self.dest_label)
        sv.addWidget(self.overwrite_box)
        sv.addSpacing(6)
        sv.addWidget(self.convert_btn)
        sv.addWidget(self.open_out_btn)
        sv.addSpacing(8)
        sv.addWidget(help_text)
        sv.addStretch(1)
        sv.addWidget(theme.EmbossedLogo(112), 0, Qt.AlignmentFlag.AlignHCenter)
        sv.addSpacing(4)

        self.files_win = theme.GemWindow("Files to convert", left)
        self.side_win = theme.GemWindow(APP_NAME, side)
        central = theme.Desktop()
        ch = QHBoxLayout(central)
        ch.setContentsMargins(8, 8, 8, 8)
        ch.setSpacing(8)
        ch.addWidget(self.files_win, 1)
        ch.addWidget(self.side_win)
        self.setCentralWidget(central)

        self._update_dest()
        self._update_enabled()
        self.statusBar().showMessage("Everything runs on this PC. Files are never uploaded.")

    # -- construction helpers ------------------------------------------------------
    def _step_btn(self, text, slot, tip):
        b = QPushButton(text)
        f = QFont(b.font())
        f.setBold(True)
        f.setPointSize(f.pointSize() + 1)
        b.setFont(f)
        b.setMinimumHeight(38)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        return b

    def _btn(self, text, slot):
        b = QPushButton(text)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(slot)
        return b

    def _build_menus(self):
        m = self.menuBar().addMenu("&File")
        self.add_act = QAction("&Add files...", self, shortcut=QKeySequence.StandardKey.Open,
                               triggered=self.add_files_dialog)
        self.folder_act = QAction("Add a &folder...", self, shortcut="Ctrl+Shift+O", triggered=self.add_folder_dialog)
        self.convert_act = QAction("&Convert to PDF", self, shortcut="Ctrl+R", triggered=self.convert)
        self.clear_act = QAction("C&lear list", self, triggered=self.clear_list)
        for a in (self.add_act, self.folder_act, self.convert_act):
            m.addAction(a)
        m.addSeparator()
        m.addAction(self.clear_act)
        m.addSeparator()
        m.addAction(QAction("E&xit", self, triggered=self.close))
        self.remove_act = QAction("Remove", self, shortcut=QKeySequence.StandardKey.Delete,
                                  triggered=self.remove_selected)
        self.addAction(self.remove_act)
        h = self.menuBar().addMenu("&Help")
        h.addAction(QAction("&Support Pub2PDF...", self, triggered=self.open_support))
        h.addSeparator()
        h.addAction(QAction("&About Pub2PDF", self, triggered=self.about))

    def _update_enabled(self):
        busy = self.worker is not None
        n = self.files.topLevelItemCount()
        for w in (self.add_btn, self.folder_btn, self.add_act, self.folder_act, self.beside_box,
                  self.overwrite_box):
            w.setEnabled(not busy)
        self.dest_btn.setEnabled(not busy and not self.beside_box.isChecked())
        for w in (self.convert_btn, self.convert_act, self.clear_btn, self.clear_act):
            w.setEnabled(not busy and n > 0)
        has_sel = bool(self.files.selectedItems())
        self.remove_btn.setEnabled(not busy and has_sel)
        self.remove_act.setEnabled(not busy and has_sel)
        self.open_out_btn.setEnabled(bool(self.out_dir if not self.beside_box.isChecked() else self.last_pdf_dir))
        self.count_label.setText(plural(n, "file") if n else "")
        self.drop_hint.setVisible(n == 0)
        self.files_win.title.setTitle(f"Files to convert ({n})" if n else "Files to convert")

    def _update_dest(self):
        if self.beside_box.isChecked():
            self.dest_label.setText("Each PDF is saved in the same folder as its .pub file.")
        elif self.out_dir:
            self.dest_label.setText(self.out_dir)
        else:
            self.dest_label.setText("<i>No folder chosen yet.</i>")

    # -- adding files ----------------------------------------------------------------
    def add_paths(self, paths) -> int:
        added = 0
        for p in paths:
            for f in find_pub_files(p):
                added += self.files.add(f)
        self._update_enabled()
        if added:
            self.statusBar().showMessage(f"Added {plural(added, 'file')}.", 4000)
        elif paths:
            self.statusBar().showMessage("No new Publisher (.pub) files found.", 6000)
        return added

    def add_files_dialog(self):
        start = self.settings.value("lastDir", str(Path.home()))
        paths, _ = QFileDialog.getOpenFileNames(self, "Add Publisher files", start, PUB_FILTER)
        if paths:
            self.settings.setValue("lastDir", str(Path(paths[0]).parent))
            self.add_paths(paths)

    def add_folder_dialog(self):
        start = self.settings.value("lastDir", str(Path.home()))
        d = QFileDialog.getExistingDirectory(self, "Add every .pub file in a folder", start)
        if d:
            self.settings.setValue("lastDir", d)
            self.add_paths([d])

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and not self.worker:
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def remove_selected(self):
        for it in self.files.selectedItems():
            self.files.takeTopLevelItem(self.files.indexOfTopLevelItem(it))
        self._update_enabled()

    def clear_list(self):
        self.files.clear()
        self._update_enabled()

    # -- output folder -----------------------------------------------------------------
    def _beside_toggled(self, on: bool):
        if not on and not self.out_dir:
            self.choose_out_dir()
            if not self.out_dir:
                self.beside_box.setChecked(True)
                return
        self.settings.setValue("outDir", "" if on else self.out_dir)
        self._update_dest()
        self._update_enabled()

    def choose_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Save the PDFs in", self.out_dir or str(Path.home()))
        if d:
            self.out_dir = d
            self.settings.setValue("outDir", d)
        self._update_dest()
        self._update_enabled()

    def open_out_folder(self):
        d = self.out_dir if not self.beside_box.isChecked() else self.last_pdf_dir
        if d:
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def _open_row(self, it: QTreeWidgetItem, _col=0):
        pdf = it.data(2, Qt.ItemDataRole.UserRole)
        if pdf and Path(pdf).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(pdf))

    # -- converting ----------------------------------------------------------------------
    def convert(self):
        if self.worker or not self.files.topLevelItemCount():
            return
        try:
            tools_dir()
            find_edge()
        except ConversionError as e:
            QMessageBox.critical(self, APP_NAME, str(e))
            return
        out = None if self.beside_box.isChecked() else self.out_dir
        if not self.beside_box.isChecked() and not out:
            self.choose_out_dir()
            out = self.out_dir
            if not out:
                return
        jobs = []
        for row, src in enumerate(self.files.paths()):
            jobs.append((row, src, str(output_path(src, out))))
            self.files.set_status(row, "Waiting")
        if out:  # same-named files from different folders mustn't overwrite each other's PDF
            used: set[str] = set()
            for i, (row, src, pdf) in enumerate(jobs):
                p, n = Path(pdf), 2
                while str(p).lower() in used:
                    p = Path(out) / f"{Path(src).stem} ({n}).pdf"
                    n += 1
                used.add(str(p).lower())
                jobs[i] = (row, src, str(p))

        dlg = QProgressDialog("Converting...", "Stop", 0, len(jobs), self)
        dlg.setWindowTitle(APP_NAME)
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setMinimumWidth(420)
        w = ConvertWorker(jobs, self.overwrite_box.isChecked())
        self.worker = w
        self._update_enabled()
        counts = {"done": 0, "failed": 0, "skipped": 0}
        done_rows = set()

        def started(row):
            idx = next(i for i, j in enumerate(jobs) if j[0] == row)
            dlg.setValue(idx)
            dlg.setLabelText(f"Converting file {idx + 1} of {len(jobs)}\n{Path(jobs[idx][1]).name}")
            self.files.set_status(row, "Converting...")
            self.files.scrollToItem(self.files.topLevelItem(row))

        def ok(row, pdf):
            counts["done"] += 1
            done_rows.add(row)
            self.last_pdf_dir = str(Path(pdf).parent)
            self.files.set_status(row, "Done", DONE, pdf, f"Saved {pdf}\nDouble-click to open.")

        def failed(row, msg):
            counts["failed"] += 1
            done_rows.add(row)
            self.files.set_status(row, "Failed", FAILED, None, msg)

        def skipped(row, pdf):
            counts["skipped"] += 1
            done_rows.add(row)
            self.last_pdf_dir = str(Path(pdf).parent)
            self.files.set_status(row, "PDF already exists", MUTED, pdf,
                                  f"{pdf} already exists. Tick 'Replace PDFs that already exist' to convert again.")

        def finished():
            dlg.close()
            self.worker = None
            for row, _, _ in jobs:
                if row not in done_rows:
                    self.files.set_status(row, "Stopped", MUTED)
            self._update_enabled()
            parts = [f"{plural(counts['done'], 'file')} converted"]
            if counts["skipped"]:
                parts.append(f"{counts['skipped']} skipped (PDF already exists)")
            if counts["failed"]:
                parts.append(f"{counts['failed']} failed")
            msg = ", ".join(parts) + "."
            self.statusBar().showMessage(msg, 15000)
            if counts["failed"]:
                QMessageBox.warning(self, APP_NAME, msg + "\n\nHover over 'Failed' in the list to see why.")

        def cancel():
            w.cancel_requested = True
            dlg.setLabelText("Stopping after this file...")

        w.fileStarted.connect(started)
        w.fileDone.connect(ok)
        w.fileFailed.connect(failed)
        w.fileSkipped.connect(skipped)
        w.finished.connect(finished)
        dlg.canceled.connect(cancel)
        w.start()

    # -- misc ------------------------------------------------------------------------
    def open_support(self):
        QDesktopServices.openUrl(QUrl(SUPPORT_URL))

    def about(self):
        QMessageBox.about(self, f"About {APP_NAME}",
                          f"<h3>{APP_NAME} {__version__}</h3>"
                          "<p>Free, offline conversion of Microsoft Publisher (.pub) files to PDF.</p>"
                          f"<p>&copy; 2026 {PUBLISHER}. Apache License 2.0.</p>"
                          "<p>Built with libmspub and librevenge (The Document Foundation), Microsoft Edge, "
                          "Pillow and Qt (PySide6).</p>"
                          f"<p>Pub2PDF is free. If it helps you, you can "
                          f"<a href='{SUPPORT_URL}'>support its development</a>.</p>"
                          "<p>Pub2PDF is not affiliated with Microsoft. It is provided as is, without warranty: "
                          "check each PDF before relying on it.</p>")

    def closeEvent(self, e):
        if self.worker:
            QMessageBox.information(self, APP_NAME, "Please wait for the conversion to finish or stop it first.")
            e.ignore()
            return
        e.accept()


def main(argv=None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(PUBLISHER)
    theme.apply(app)
    w = MainWindow()
    w.show()
    if len(argv) > 1:
        w.add_paths([a for a in argv[1:] if os.path.exists(a)])
    return app.exec()
