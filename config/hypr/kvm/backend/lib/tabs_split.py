"""Select and launch one NVIDIA virtual function from the Windows preset."""

import shlex
import time

from PyQt6.QtCore import QSignalBlocker, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QMessageBox,
                             QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from activity import supervisor_active
from ui_language import tr_ui
import split_gpu
import virtual_gpu


class SplitGPUTab(QScrollArea):
    changed = pyqtSignal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.run = split_gpu.current_run() if cfg.profile == "windows" else {}
        self._submitting = False
        self._submission_deadline = 0
        self._auto_open = False
        self._last_output = None
        self.before_launch = lambda: True
        self.run_operation = lambda work: work()
        self.setWidgetResizable(True)
        page = QWidget()
        self.setWidget(page)
        layout = QVBoxLayout(page)
        self.devices = QGroupBox(tr_ui("Shared NVIDIA GPU"))
        form = QFormLayout(self.devices)
        intro = QLabel(tr_ui("Linux keeps its display GPU. Windows gets a virtual function on the same card "
                             "and the video memory provided by the selected NVIDIA profile."))
        intro.setWordWrap(True)
        form.addRow(intro)
        self.card = QComboBox()
        self.refresh = QPushButton(tr_ui("Refresh devices"))
        row = QHBoxLayout()
        row.addWidget(self.card, 1)
        row.addWidget(self.refresh)
        form.addRow(tr_ui("Host GPU"), row)
        self.function = QComboBox()
        self.profile = QComboBox()
        form.addRow(tr_ui("Windows virtual function"), self.function)
        form.addRow(tr_ui("vGPU profile"), self.profile)
        self.device_state = QLabel()
        self.device_state.setWordWrap(True)
        form.addRow(self.device_state)
        layout.addWidget(self.devices)

        launch = QGroupBox(tr_ui("Launch"))
        body = QVBoxLayout(launch)
        note = QLabel(tr_ui("This mode uses the current Windows disks, CPU, memory, firmware and TPM. "
                            "SPICE or VNC shows the setup display configured on the Virtual GPU page. "
                            "For accelerated apps, install and license the matching NVIDIA vGPU driver "
                            "in Windows and select the NVIDIA adapter in Windows graphics settings."))
        note.setWordWrap(True)
        body.addWidget(note)
        buttons = QHBoxLayout()
        self.btn_launch = QPushButton(tr_ui("Launch with Split GPU"))
        self.btn_launch.setMinimumHeight(38)
        self.btn_launch.setStyleSheet("QPushButton:enabled { background: #24774e; color: white; }"
                                      "QPushButton:hover:enabled { background: #296b4d; }")
        self.btn_launch.clicked.connect(self._launch)
        buttons.addWidget(self.btn_launch)
        for title, callback in (("Preflight check", self._preflight), ("Preview command", self._preview)):
            button = QPushButton(tr_ui(title))
            button.clicked.connect(callback)
            buttons.addWidget(button)
        buttons.addStretch()
        body.addLayout(buttons)
        controls = QHBoxLayout()
        self.console = QPushButton(tr_ui("Open console"))
        self.console.clicked.connect(self._open_console)
        self.shutdown = QPushButton(tr_ui("Shut down guest"))
        self.shutdown.clicked.connect(lambda: self._control("system_powerdown"))
        self.force_off = QPushButton(tr_ui("Force off…"))
        self.force_off.clicked.connect(lambda: self._control("quit"))
        controls.addWidget(self.console)
        controls.addWidget(self.shutdown)
        controls.addWidget(self.force_off)
        self.state = QLabel()
        self.state.setWordWrap(True)
        controls.addWidget(self.state, 1)
        body.addLayout(controls)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText(tr_ui("Device checks and launch output appear here."))
        body.addWidget(self.log)
        layout.addWidget(launch)
        layout.addStretch()

        self.refresh.clicked.connect(self.refresh_gpus)
        self.card.currentIndexChanged.connect(self._card_changed)
        self.function.currentIndexChanged.connect(self._function_changed)
        self.profile.currentIndexChanged.connect(self._save)
        self.refresh_gpus()
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._poll)
        self.timer.start()

    def refresh_gpus(self):
        self.cards = split_gpu.discover() if self.cfg.profile == "windows" else {}
        saved = self.cfg.data.get("split_gpu") or {}
        with QSignalBlocker(self.card):
            self.card.clear()
            self.card.addItem(tr_ui("Choose a host GPU…"), "")
            for pf, (label, _) in self.cards.items():
                self.card.addItem(f"{label} · {pf}", pf)
            preferred = saved.get("pf") or (next(iter(self.cards)) if len(self.cards) == 1 else "")
            self.card.setCurrentIndex(max(0, self.card.findData(preferred)))
        self._fill_functions(saved.get("vf"))
        fn = self._selected_function()
        self._fill_profiles(saved.get("profile") if fn and fn.identity == saved.get("identity") else None)
        self._update_device_state()
        self._poll()

    def _fill_functions(self, preferred=None):
        functions = self.cards.get(self.card.currentData(), ("", {}))[1]
        with QSignalBlocker(self.function):
            self.function.clear()
            self.function.addItem(tr_ui("Choose a virtual function…"), "")
            for vf in sorted(functions):
                self.function.addItem(vf, vf)
            self.function.setCurrentIndex(max(0, self.function.findData(preferred)))
        self.function.setEnabled(bool(functions))

    def _selected_function(self):
        card = self.cards.get(self.card.currentData())
        return card[1].get(self.function.currentData()) if card else None

    def _fill_profiles(self, preferred=None, choose_only=False):
        fn = self._selected_function()
        choices = fn.profiles if fn and not fn.issue else {}
        with QSignalBlocker(self.profile):
            self.profile.clear()
            self.profile.addItem(tr_ui("Choose a vGPU profile…"), None)
            for number, label in sorted(choices.items()):
                self.profile.addItem(f"{label} · {number}", number)
            if choose_only and len(choices) == 1:
                preferred = next(iter(choices))
            self.profile.setCurrentIndex(max(0, self.profile.findData(preferred)))
        self.profile.setEnabled(bool(choices))

    def _card_changed(self):
        self._fill_functions()
        self._function_changed()

    def _function_changed(self):
        self._fill_profiles(choose_only=True)
        self._save()

    def _save(self):
        fn = self._selected_function()
        self.cfg.data["split_gpu"] = (fn.selection(self.profile.currentData()) if fn else
                                      dict(pf=self.card.currentData(), vf="", profile=None))
        self._update_device_state()
        self._poll()
        self.changed.emit()

    def _update_device_state(self):
        saved = self.cfg.data.get("split_gpu") or {}
        card = self.cards.get(self.card.currentData())
        fn = self._selected_function()
        if not self.cards:
            message = "No NVIDIA display GPU was detected."
        elif saved.get("vf") and (not fn or fn.identity != saved.get("identity")):
            message = "The saved virtual function is unavailable or has changed. Select a function and profile again."
        elif card and not card[1]:
            message = ("This GPU exposes no NVIDIA SR-IOV virtual functions. A host configured for "
                       "NVIDIA vGPU with SR-IOV and IOMMU enabled is required.")
        elif fn and fn.issue:
            message = fn.issue
        elif saved.get("profile") and fn and saved["profile"] not in fn.profiles:
            message = "The saved profile is unavailable. Select an available vGPU profile."
        elif fn and self.profile.currentData():
            message = ("This function will use its configured profile." if fn.current else
                       "The selected profile will be assigned for this VM session.")
        else:
            message = "Select the host GPU, virtual function and profile for Windows."
        self.device_state.setText(tr_ui(message))

    def _preview(self):
        try:
            plan = split_gpu.prepare(self.cfg)
            self.log.setPlainText(shlex.join(plan["argv"]))
        except (OSError, ValueError, RuntimeError) as error:
            self.log.setPlainText(str(error))

    def _preflight(self):
        try:
            checks = self.run_operation(lambda: split_gpu.preflight(split_gpu.prepare(self.cfg)))
        except Exception as error:
            checks = [("error", str(error))]
        self.log.setPlainText("\n".join(f"[{level.upper()}] {message}" for level, message in checks))
        return all(level != "error" for level, _ in checks)

    def _launch(self):
        if self._submitting or not self.btn_launch.isEnabled():
            return
        try:
            split_gpu.selected(self.cfg.data.get("split_gpu"))
            if not self.before_launch():
                return
            self._submitting = True
            self.btn_launch.setEnabled(False)
            if self._preflight():
                self.run = self.run_operation(lambda: split_gpu.launch(self.cfg))
                self._auto_open = self.run["options"]["auto_open"]
                self._last_output = None
                self._submission_deadline = time.monotonic() + 20
        except Exception as error:
            self.log.setPlainText(str(error))
        finally:
            self._submitting = False
            self._poll()

    def _open_console(self):
        try:
            opts = self.run["options"]
            virtual_gpu.open_viewer(opts, remember_size=opts["remember_console_size"])
        except Exception as error:
            self.log.appendPlainText(str(error))

    def _control(self, command):
        if command == "quit" and QMessageBox.warning(self, tr_ui("Force off guest"),
                tr_ui("Cut power to the Windows guest? Unsaved work may be lost."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        try:
            virtual_gpu.control(self.run, command)
        except Exception as error:
            self.log.appendPlainText(str(error))

    def _poll(self):
        if self._submitting:
            return
        status = virtual_gpu.status(self.run) if self.run else {}
        state = status.get("state")
        if state and state != "pending":
            self._submission_deadline = 0
        active = supervisor_active(status)
        pending = state == "pending" or time.monotonic() < self._submission_deadline
        running = active and state == "running"
        self.devices.setEnabled(not (active or pending))
        self.btn_launch.setEnabled(bool(self.profile.currentData()) and not (active or pending))
        self.console.setEnabled(running)
        self.shutdown.setEnabled(running)
        self.force_off.setEnabled(running)
        if status:
            message = status.get("message", "")
            if state in ("starting", "running", "stopping") and not active:
                message = tr_ui("The VM supervisor exited. Check the launch output.")
            self.state.setText(message)
            output = virtual_gpu.read_log(self.run)
            if output != self._last_output:
                self.log.setPlainText(output)
                self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
                self._last_output = output
        if running and self._auto_open:
            self._auto_open = False
            self._open_console()
