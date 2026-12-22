import os
import queue
import sys
import time
import subprocess
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import httpx

import i18n
from i18n import tr
from PySide6.QtCore import QDateTime, QEvent, QLocale, QSettings, QTimer, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QGridLayout,
                               QLabel, QMenu, QMessageBox, QPushButton, QSystemTrayIcon, QWidget)
from PySide6.QtWidgets import QDialog, QInputDialog, QLineEdit, QSpinBox
from storage import ROOT, SOURCE, DATA, Store, NOTICES, save_upstream_key, upstream_key
from integration import Connection, ConfigurationError, managed, validate as validate_continue
from resident import rpc
from desktop_tools import AuthorDialog, RulesDialog, UsageDialog, WorkDialog, notice

TITLE = "Economic Coding Router"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
COLORS = dict(green="#34d399", yellow="#ffbf24", red="#ff5353", gray="#9ca3af", blue="#38bdf8")


def icon(color):
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor("#122038"))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(1, 1, 62, 62, 15, 15)
    painter.setPen(QPen(QColor(COLORS[color]), 6))
    for y in (16, 48):
        painter.drawLine(16, 32, 45, y)
        painter.drawEllipse(40, y-5, 10, 10)
    painter.drawEllipse(11, 27, 10, 10)
    painter.end()
    return QIcon(pix)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(490)
        self.store = Store()
        self.settings = self.store.value
        i18n.set_language(self.settings.get("language") or i18n.initial_language(None))
        self.translations = []
        self.catalog = Store("models")
        self.last_event = 0
        self.recent = {}
        self.info = {}
        self.inbox = queue.Queue()
        self.commands = queue.Queue()
        self.tray = QSystemTrayIcon(self)
        self.menu = QMenu(self)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.clicked)
        self.updating = False
        self.icons = {c: icon(c) for c in COLORS}
        self.form = QFormLayout(self)
        self.form.setContentsMargins(24, 24, 24, 24)
        self.form.setSpacing(12)
        self.label = QLabel()
        status_font = self.label.font()
        status_font.setBold(True)
        status_font.setPointSize(status_font.pointSize() + 3)
        self.label.setFont(status_font)
        self.form.addRow(self.label)
        self.form.addRow(QLabel("Continue.dev  ·  http://127.0.0.1:8000/v1"))
        guidance = QLabel()
        guidance.setWordWrap(True)
        self.bind_text(guidance.setText, "dashboard.routing")
        self.form.addRow(guidance)
        self.language = QComboBox()
        for locale, name in i18n.LANGUAGES.items():
            self.language.addItem(name, locale)
        self.language.setCurrentIndex(self.language.findData(i18n.language))
        self.add_field("language.selector", self.language)
        self.language.currentIndexChanged.connect(self.change_language)
        self.profile = QComboBox()
        self.profile.addItems(self.settings["profiles"])
        self.profile.setCurrentText(self.settings["active"])
        self.add_field("dashboard.profile", self.profile)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setMinimumWidth(250)
        self.model.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.add_field("dashboard.model", self.model)
        self.populate(self.catalog.value)
        self.model.setEditText(self.settings["profiles"][self.settings["active"]])
        self.profile.currentTextChanged.connect(self.select)
        self.login = QCheckBox("dashboard.login")
        self.hidden = QCheckBox("dashboard.hidden")
        self.serve = QCheckBox("dashboard.serve")
        self.hidden.setChecked(self.settings["hidden"])
        self.serve.setChecked(self.settings["serve"])
        self.registry = QSettings("HKEY_CURRENT_USER\\" + RUN, QSettings.NativeFormat)
        self.login.setChecked(self.registry.contains(TITLE))
        self.dirty = False
        self.model.currentTextChanged.connect(self.mark_dirty)
        for check in (self.login, self.hidden, self.serve):
            self.bind_text(check.setText, check.text())
            check.toggled.connect(self.mark_dirty)
            self.form.addRow(check)
        self.form.addRow(self.button("dashboard.save", self.save))
        self.add_actions((
            ("dashboard.approve", self.approve), ("dashboard.usage", self.history),
            ("dashboard.rules", self.rules), ("dashboard.author", self.author),
            ("credentials.title", self.credentials), ("connection.title", self.connections),
            ("storage.title", self.storage_manager), ("system_health.title", self.system_health),
        ))
        self.notice_actions = {}
        menu = self.menu.addMenu("")
        self.bind_text(menu.setTitle, "tray.notifications")
        for key in NOTICES:
            action = self.menu_action("notice." + key, menu=menu)
            action.setCheckable(True)
            action.setChecked(key in self.settings["notices"])
            action.toggled.connect(self.mark_dirty)
            self.notice_actions[key] = action
        self.menu_action("tray.open", self.open_window)
        connection_menu = self.menu.addMenu("")
        self.bind_text(connection_menu.setTitle, "connection.title")
        self.mode_item = connection_menu.addAction("")
        self.mode_item.setEnabled(False)
        for action in ("router", "direct", "original"):
            self.menu_action("connection." + action, lambda checked=False, a=action: self.connections(a), menu=connection_menu)
        self.menu_action("connection.last_error", self.last_request_error, menu=connection_menu)
        self.menu_action("connection.copy", self.copy_diagnostics, menu=connection_menu)
        self.menu_action("connection.check", self.update_catalog, menu=connection_menu)
        self.connection = Connection()
        self.connection_mode = self.configuration_status()

        self.state_item = self.menu.addAction("", self.open_window)
        self.active_item = self.menu.addAction("", self.open_window)
        self.active_item.setText(tr("tray.active") + self.settings["active"])
        profiles = self.menu.addMenu("")
        self.bind_text(profiles.setTitle, "tray.profiles")
        for name in self.settings["profiles"]:
            profiles.addAction(name, lambda checked=False, n=name: self.profile.setCurrentText(n))
        self.menu.addSeparator()
        service_actions = (
            ("tray.credits", self.credits),
            ("tray.refresh", self.update_catalog),
            ("tray.start", lambda: self.commands.put("start")),
            ("tray.stop", lambda: self.commands.put("stop")),
            ("tray.restart", lambda: self.commands.put("restart")),
        )
        for title, action in service_actions:
            self.menu_action(title, action)
        self.add_actions(service_actions)
        self.menu.addSeparator()
        self.menu_action("tray.settings", self.open_window)
        self.menu_action("tray.quit", self.exit_app)
        self.status("status.standby", "gray")
        self.tray.show()
        threading.Thread(target=self.poll, daemon=True).start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.receive)
        self.timer.start(500)
        self.catalog_check = 0
        self.health_snapshot = {}
        self.poll_interval = 2
        if not self.settings["hidden"] or not QSystemTrayIcon.isSystemTrayAvailable():
            self.show()
        else:
            self.poll_interval = 8
            self.timer.setInterval(2000)

    def button(self, title, action):
        btn = QPushButton()
        self.bind_text(btn.setText, title)
        btn.clicked.connect(action)
        return btn

    def add_actions(self, actions):
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        for index, (key, callback) in enumerate(actions):
            grid.addWidget(self.button(key, callback), index // 2, index % 2)
        self.form.addRow(grid)

    def bind_text(self, setter, key):
        self.translations.append((setter, key))
        setter(tr(key))

    def add_field(self, key, widget):
        caption = QLabel()
        caption.setBuddy(widget)
        self.bind_text(caption.setText, key)
        self.form.addRow(caption, widget)

    def menu_action(self, key, callback=None, menu=None):
        action = (self.menu if menu is None else menu).addAction("")
        self.bind_text(action.setText, key)
        if callback is not None:
            action.triggered.connect(callback)
        return action

    def change_language(self):
        locale = self.language.currentData()
        try:
            self.store.save(dict(self.store.value, language=locale))
        except (ValueError, OSError):
            self.language.blockSignals(True)
            self.language.setCurrentIndex(self.language.findData(i18n.language))
            self.language.blockSignals(False)
            return self.alert("error.settings")
        self.settings = dict(self.settings, language=locale)
        i18n.set_language(locale)
        self.setLocale(QLocale())
        for setter, key in self.translations:
            setter(tr(key))
        for name in ("usage_dialog", "author_dialog"):
            dialog = getattr(self, name, None)
            if dialog is not None:
                dialog.deleteLater()
                delattr(self, name)
        self.active_item.setText(tr("tray.active") + self.settings["active"])
        self.status(*self.current)
        self.adjustSize()

    def mark_dirty(self, *_):
        self.dirty = True

    def select(self, name):
        profiles = self.settings["profiles"].copy()
        previous = self.model.currentText().strip()
        if previous:
            profiles[self.settings["active"]] = previous
        new = dict(self.settings, active=name, profiles=profiles)
        try:
            self.store.save(new)
        except (ValueError, OSError):
            self.profile.blockSignals(True)
            self.profile.setCurrentText(self.settings["active"])
            self.profile.blockSignals(False)
            return self.alert("error.settings")
        self.settings = new
        self.model.blockSignals(True)
        self.model.setEditText(new["profiles"][name])
        self.model.blockSignals(False)
        self.active_item.setText(tr("tray.active") + name)

    def save(self):
        model = self.model.currentText().strip()
        if not model:
            return self.alert("error.model_required")
        name = self.settings["active"]
        new = dict(self.settings, profiles={**self.settings["profiles"], name: model},
                   hidden=self.hidden.isChecked(), serve=self.serve.isChecked(),
                   notices=[k for k, a in self.notice_actions.items() if a.isChecked()])
        try:
            self.store.save(new)
        except (ValueError, OSError):
            return self.alert("error.settings")
        self.settings = new
        if self.login.isChecked():
            command = subprocess.list2cmdline([str(Path(sys.executable).with_name("pythonw.exe")),
                                              str(Path(__file__).resolve())])
            self.registry.setValue(TITLE, command)
        elif self.registry.contains(TITLE):
            self.registry.remove(TITLE)
        self.registry.sync()
        if self.registry.status() != QSettings.NoError:
            self.alert("error.startup")
        else:
            self.dirty = False

    def alert(self, message):
        if time.monotonic() - self.recent.get(message, -1000) < 90:
            return
        self.recent[message] = time.monotonic()
        self.tray.showMessage(TITLE, tr(message), QSystemTrayIcon.Warning)

    def status(self, description, color, detail=None):
        self.current = description, color, detail
        description = tr(description)
        if detail is not None:
            description += " · " + tr(detail)
        if self.updating:
            description += tr("status.updating")
            if color == "green":
                color = "blue"
        self.label.setText(description)
        self.state_item.setText(tr("tray.status") + " · " + description)
        self.tray.setToolTip(TITLE + "\n" + description)
        self.tray.setIcon(self.icons[color])
        self.setWindowIcon(self.icons[color])

    def clicked(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_window()

    def open_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "timer"):
            self.timer.setInterval(500)
            self.poll_interval = 2
            self.commands.put("ui_active")

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "timer"):
            self.timer.setInterval(2000)
            self.poll_interval = 8
            self.commands.put("ui_idle")

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, self.hide)

    def poll(self):
        while True:
            try:
                cmd = self.commands.get(timeout=getattr(self, "poll_interval", 2))
            except queue.Empty:
                cmd = "status"
            try:
                self.inbox.put(rpc(cmd))
                if cmd == "quit":
                    self.inbox.put("quit")
                    return
            except Exception:
                self.inbox.put(None)

    def receive(self):
        while not self.inbox.empty():
            data = self.inbox.get()
            if data == "quit":
                self.tray.hide()
                QApplication.quit()
                return
            if not data:
                self.supervisor_state = "offline"
                self.status("status.supervisor", "red")
                continue
            self.health_snapshot = data
            state = self.supervisor_state = data["state"]
            self.info = data["info"]
            warning = self.info.get("workspace_status")
            if warning in ("workspace_external", "workspace_router") and self.notice_actions["error"].isChecked():
                self.alert("system_health." + warning)
            issue = self.info.get("issue")
            if not issue and self.info.get("eligible") is False:
                issue = "model"
            self.updating = self.info.get("updating", False)
            color = {"STOPPED": "gray", "RUNNING": "green", "ERROR": "red"}.get(state, "yellow")
            if issue in ("invalid_key", "missing_key", "forbidden", "credits"):
                color = "red"
            label = "status." + state.lower()
            if state == "RUNNING" and self.info.get("active_requests"):
                label, color = "connection.processing", "blue"
            if self.connection_mode == "direct" and state in ("RUNNING", "STOPPED") and color != "blue":
                label, color = "connection.mode.direct", "gray"
            detail = "issue." + issue if issue else self.settings["active"]
            if not issue and self.info.get("last_error"):
                detail = "connection.last_error"
            self.mode_item.setText(tr("connection.mode." + self.connection_mode))
            self.status(label, color, detail)
            for stamp, topic, msg in data["events"]:
                if stamp > self.last_event:
                    self.last_event = stamp
                    if topic == "open":
                        self.open_window()
                    elif self.notice_actions[topic].isChecked():
                        self.alert("issue." + msg if "issue." + msg in i18n.catalog(i18n.DEFAULT) else msg)
            now = time.monotonic()
            if now >= self.catalog_check:
                self.catalog_check = now + (2 if self.isVisible() else 10)
                self.connection_mode = self.configuration_status()
                if self.catalog.refresh():
                    self.populate(self.catalog.value)
            if not self.dirty and self.store.refresh():
                self.settings = self.store.value
                self.profile.blockSignals(True)
                self.profile.setCurrentText(self.settings["active"])
                self.profile.blockSignals(False)
                self.model.setEditText(self.settings["profiles"][self.settings["active"]])
                self.active_item.setText(tr("tray.active") + self.settings["active"])
                self.hidden.setChecked(self.settings["hidden"])
                self.serve.setChecked(self.settings["serve"])
                for key, action in self.notice_actions.items():
                    action.setChecked(key in self.settings["notices"])
                self.dirty = False

    def exit_app(self):
        if self.dirty:
            self.save()
        self.commands.put("quit")

    def approve(self):
        name = self.model.currentText().strip()
        if name not in self.catalog.value or name.startswith("openrouter/"):
            return self.alert("error.catalog_selection")
        rates = self.catalog.value[name]["pricing"]
        scoped = "approval.scope"
        options = ["approval.block", "approval.economic", "approval.premium"]
        if any(rates.values()):
            options.append(scoped)
        choices = {tr(key): key for key in options}
        choice, ok = QInputDialog.getItem(self, TITLE, tr("approval.model").format(model=name),
                                          list(choices), 0, False)
        if not ok:
            return
        choice = choices[choice]
        locale = QLocale()
        confirmation = tr("approval.confirm").format(
            input=locale.toString(rates["prompt"] * 1e6, "g", 6),
            output=locale.toString(rates["completion"] * 1e6, "g", 6),
        )
        if choice == scoped and QMessageBox.question(self, TITLE, confirmation) != QMessageBox.Yes:
            return
        updated = dict(self.settings)
        updated["economic_rates"] = {key: value for key, value in self.settings.get("economic_rates", {}).items()
                                     if key != name}
        if choice == scoped:
            updated["economic_rates"][name] = rates.copy()
        for field in ["blocked", "approved", "premium"]:
            updated[field] = [m for m in updated[field] if m != name]
        if choice == "approval.block":
            updated["blocked"].append(name)
        else:
            tech, ok = QInputDialog.getInt(self, TITLE, tr("approval.tech"), 0, 0, 5)
            if not ok:
                return
            visual, ok = QInputDialog.getInt(self, TITLE, tr("approval.visual"), 0, 0, 5)
            if not ok:
                return
            updated["premium" if choice == "approval.premium" else "approved"].append(name)
            updated["ratings"] = {**updated["ratings"], name: [tech, visual]}
        self.settings = updated
        self.dirty = True
        self.save()

    def credentials(self):
        if "OPENROUTER_API_KEY" in os.environ or os.getenv("ECR_UPSTREAM_FROM_ENV") == "1":
            QMessageBox.information(self, TITLE, tr("credentials.env"))
            return
        dialog = WorkDialog(self, tr("credentials.title"))
        form = QFormLayout(dialog)
        entry = QLineEdit()
        entry.setEchoMode(QLineEdit.Password)
        form.addRow(tr("credentials.prompt"), entry)
        status = QLabel(tr("credentials.existing" if upstream_key() else "credentials.unset"))
        status.setWordWrap(True)
        form.addRow(status)
        verify = QPushButton(tr("Save"))
        form.addRow(verify)
        close = QPushButton(tr("Close"))
        form.addRow(close)
        close.clicked.connect(dialog.reject)

        def submit():
            key = entry.text().strip()
            if not key:
                return
            entry.clear()
            entry.setEnabled(False)
            verify.setEnabled(False)
            close.setEnabled(False)

            def verify_and_save():
                try:
                    with httpx.Client(timeout=8, trust_env=False) as client:
                        response = client.get("https://openrouter.ai/api/v1/key",
                                              headers={"Authorization": "Bearer " + key})
                        if response.status_code != 200 or not isinstance(response.json().get("data"), dict):
                            return "credentials.invalid"
                except (httpx.HTTPError, ValueError, AttributeError):
                    return "credentials.invalid"
                try:
                    save_upstream_key(key)
                except Exception:
                    return "credentials.failed"
                return "credentials.saved"

            def finish(result):
                status.setText(tr(result))
                entry.setEnabled(True)
                verify.setEnabled(True)
                close.setEnabled(True)

            dialog.work(verify_and_save, finish, lambda _: finish("credentials.failed"))

        verify.clicked.connect(submit)
        dialog.exec()
        dialog.deleteLater()

    def configuration_status(self):
        try:
            return self.connection.inspect()
        except Exception:
            return "unknown"

    def connections(self, selected=None):
        self.connection_mode = self.configuration_status()
        dialog = WorkDialog(self, tr("connection.title"))
        layout = QFormLayout(dialog)
        layout.addRow(QLabel(tr("connection.mode." + self.connection_mode)))
        guidance = QLabel(tr("connection.select_profile"))
        guidance.setWordWrap(True)
        layout.addRow(guidance)
        model = QComboBox(dialog)
        model.addItems(sorted(self.catalog.value))
        layout.addRow(tr("connection.model_label"), model)
        operation = QComboBox(dialog)
        for name in ("router", "direct", "original", "previous", "backup", "legacy"):
            operation.addItem(tr("connection." + name), name)
        operation.setCurrentIndex(max(0, operation.findData(selected)))
        layout.addRow(operation)
        backup = QComboBox(dialog)
        for path in self.connection.legacy_backups():
            backup.addItem(path.name, path)
        layout.addRow(tr("connection.legacy"), backup)
        preview = QLabel()
        preview.setTextFormat(Qt.PlainText)
        preview.setWordWrap(True)
        layout.addRow(preview)
        pending = None

        def reset():
            nonlocal pending
            pending = None
            preview.clear()
            preview.setMinimumHeight(0)
            for widget, mode in ((model, "direct"), (backup, "legacy")):
                visible = operation.currentData() == mode
                label = layout.labelForField(widget)
                widget.setVisible(visible)
                if label is not None:
                    label.setVisible(visible)
            apply.setEnabled(False)

        def prepare():
            nonlocal pending
            action = operation.currentData()
            try:
                pending = self.connection.plan(action, model.currentText(), self.catalog.value, backup.currentData())
                summary = tr("connection." + action)
                current, replacement, _ = pending
                after = validate_continue(replacement)
                try:
                    before = validate_continue(current)
                except ConfigurationError:
                    before = {}
                previous_models = before.get("models", [])
                next_models = after.get("models", [])
                changed_sections = sum(before.get(key) != after.get(key)
                                       for key in before.keys() | after.keys() if key != "models")
                summary += "\n" + tr("connection.changes").format(
                    before=len(previous_models), after=len(next_models), sections=changed_sections)
                managed_models = [item["model"] for item in next_models if managed(item)]
                if managed_models:
                    summary += "\n" + ", ".join(managed_models)
                if action == "direct":
                    summary += "\n" + tr("connection.warning")
                if pending[2]:
                    summary += "\n" + tr("connection.conflict")
                preview.setText(summary)
                preview.setMinimumHeight(max(0, preview.heightForWidth(preview.width())))
                dialog.adjustSize()
                apply.setEnabled(True)
            except ConfigurationError as exc:
                preview.setText(tr(str(exc)))
            except Exception:
                preview.setText(tr("integration.failed"))

        def commit():
            if pending is None:
                return
            action = operation.currentData()
            warning = tr("connection.confirm") + "\n" + tr("connection." + action)
            if action == "direct":
                warning += "\n" + model.currentText() + "\n" + tr("connection.warning")
            if pending[2]:
                warning += "\n" + tr("connection.conflict")
            if self.info.get("active_requests"):
                warning += "\n" + tr("connection.in_flight")
            if QMessageBox.question(dialog, TITLE, warning) != QMessageBox.Yes:
                return
            try:
                self.connection.apply(pending)
                self.connection_mode = self.configuration_status()
                dialog.accept()
            except ConfigurationError as exc:
                reset()
                preview.setText(tr(str(exc)))
            except Exception:
                reset()
                preview.setText(tr("integration.failed"))

        def check():
            try:
                validate_continue(self.connection.read())
                preview.setText(tr("connection.valid"))
            except ConfigurationError as exc:
                preview.setText(tr(str(exc)))
            except Exception:
                preview.setText(tr("integration.failed"))

        for key, callback in (("preview", prepare), ("apply", commit), ("validate", check),
                              ("location", lambda: QDesktopServices.openUrl(
                                  QUrl.fromLocalFile(str(self.connection.path.parent)))),
                              ("copy", self.copy_diagnostics), ("last_error", self.last_request_error)):
            button = QPushButton(tr("connection." + key), dialog)
            button.clicked.connect(callback)
            layout.addRow(button)
            if key == "apply":
                apply = button
        reset()
        operation.currentIndexChanged.connect(reset)
        model.currentIndexChanged.connect(reset)
        backup.currentIndexChanged.connect(reset)
        dialog.exec()
        dialog.deleteLater()

    def request_category(self, category):
        for prefix in ("error.", "issue."):
            key = prefix + category
            if key in i18n.catalog(i18n.DEFAULT):
                return tr(key)
        return tr("error.invalid_request")

    def last_request_error(self):
        report = self.info.get("last_error")
        message = tr("connection.no_error")
        if report:
            category = report["category"]
            message = f'HTTP {report["status"]} · {self.request_category(category)}\n{report["request_id"]}'
            for reason in report.get("incompatibilities", []):
                if reason != category:
                    message += "\n" + self.request_category(reason)
        QMessageBox.information(self, TITLE, message)

    def copy_diagnostics(self):
        report = self.info.get("last_error") or {}
        rows = {
            "app": TITLE + " ? 2026-12-21 preview",
            "supervisor": tr("status." + getattr(self, "supervisor_state", "offline").lower()),
            "mode": tr("connection.mode." + self.configuration_status()),
            "continue": ", ".join(self.connection.versions),
            "api": str(self.info.get("ready")),
            "validation": tr("connection.valid") if self.configuration_status() != "unknown" else tr("connection.invalid"),
            "actions": tr("connection.preview") + " / " + tr("connection.validate") + " / " + tr("connection.previous"),
        }
        for key, value in report.items():
            rows[key] = self.request_category(value) if key == "category" else value
        QApplication.clipboard().setText("\n".join(f"{tr('diagnostic.' + key)} · {value}" for key, value in rows.items()))
        self.alert("connection.copied")

    def system_health(self):
        from storage_management import RuntimeStorage

        dialog = WorkDialog(self, tr("system_health.title"))
        layout = QFormLayout(dialog)
        status = QLabel()
        status.setWordWrap(True)
        layout.addRow(status)
        snapshot = self.health_snapshot
        resources = snapshot.get("resources", {})
        unknown = tr("Unknown")
        last = snapshot.get("last_health")
        values = {
            "service": tr("status." + getattr(self, "supervisor_state", "offline").lower()),
            "supervisor": tr("system_health.online") if snapshot and getattr(self, "supervisor_state", None) != "offline" else tr("status.offline"),
            "uptime": str(snapshot.get("uptime", unknown)),
            "cpu": str(resources.get("cpu", unknown)),
            "ram": QLocale().formattedDataSize(resources["rss"]) if "rss" in resources else unknown,
            "processes": str(resources.get("processes", unknown)),
            "api": str(snapshot.get("info", {}).get("ready", unknown)),
            "last_check": QLocale().toString(QDateTime.fromSecsSinceEpoch(int(last))) if last else unknown,
            "idle": tr("system_health.idle") if snapshot.get("idle") else tr("system_health.active"),
            "workspace": tr("system_health." + self.info.get("workspace_status", "workspace_unknown")),
        }
        report = self.info.get("last_error")
        if report:
            values["error"] = self.request_category(report["category"])
        def render(rows):
            values["storage"] = QLocale().formattedDataSize(sum(size for _, size in rows.values()))
            status.setText("\n".join(f"{tr('system_health.' + key)}  {value}" if key != "workspace" else value
                                     for key, value in values.items()))
        status.setText(tr("system_health.title"))
        dialog.work(RuntimeStorage(DATA).inventory, render)
        dialog.exec()

    def storage_manager(self):
        from dataclasses import asdict
        from storage_management import ARCHIVE_NAME, Retention, RuntimeStorage

        manager = RuntimeStorage(DATA)
        dialog = WorkDialog(self, tr("storage.title"))
        layout = QFormLayout(dialog)
        status = QLabel()
        status.setWordWrap(True)
        layout.addRow(status)

        def display():
            def show(rows):
                count = sum(count for count, _ in rows.values())
                size = sum(size for _, size in rows.values())
                lines = [tr("storage.total").format(count=count, size=QLocale().formattedDataSize(size))]
                lines.extend(f"{tr('storage.' + name)}  {count} / {QLocale().formattedDataSize(size)}"
                             for name, (count, size) in rows.items())
                last = manager.last_cleanup()
                if last:
                    lines.append(tr("storage.last").format(value=QLocale().toString(QDateTime.fromSecsSinceEpoch(last))))
                policy = manager.settings()
                lines.append(tr("storage.policy").format(**asdict(policy)))
                scheduled = self.health_snapshot.get("maintenance_at")
                if scheduled and policy.auto_delete:
                    value = QLocale().toString(QDateTime.fromSecsSinceEpoch(int(scheduled)))
                else:
                    value = tr("storage.manual")
                lines.append(tr("storage.next").format(value=value))
                status.setText("\n".join(lines))
            dialog.work(manager.inventory, show)

        def archive():
            plan = manager.preview()
            summary = tr("storage.archive_confirm").format(count=len(plan))
            if plan and QMessageBox.question(dialog, TITLE, summary) == QMessageBox.Yes:
                dialog.work(lambda: manager.archive(plan), lambda _: display())

        def cleanup(archives=False):
            plan = manager.cleanup_preview(archives=archives)
            summary = tr("storage.cleanup_confirm").format(
                count=len(plan), size=QLocale().formattedDataSize(sum(size for _, size, _ in plan)))
            if plan:
                summary += "\n\n" + "\n".join(str(path.relative_to(manager.data)) for path, _, _ in plan)
            if plan and QMessageBox.question(dialog, TITLE, summary) == QMessageBox.Yes:
                dialog.work(lambda: manager.cleanup(plan, archives=archives), lambda _: display())
            elif not plan:
                QMessageBox.information(dialog, TITLE, summary)

        def restore():
            path = manager.directory(manager.archives)
            names = sorted(file.name for file in path.glob("*.gz") if ARCHIVE_NAME.fullmatch(file.name))
            if names:
                name, ok = QInputDialog.getItem(dialog, TITLE, tr("storage.restore"), names, editable=False)
                if ok:
                    dialog.work(lambda: manager.restore(name), lambda _: display())

        def configure():
            current = manager.settings()
            editor = QDialog(dialog)
            editor.setWindowTitle(tr("storage.configure"))
            form = QFormLayout(editor)
            fields = {}
            for name, (low, high) in {
                "log_mib": (1, 100), "log_copies": (1, 10), "metric_days": (1, 30),
                "archive_days": (1, 365), "temporary_hours": (1, 720),
                "active_seconds": (15, 300), "idle_seconds": (30, 1800),
            }.items():
                field = QSpinBox()
                field.setRange(low, high)
                field.setValue(getattr(current, name))
                fields[name] = field
                form.addRow(tr("storage." + name), field)
            automatic = QCheckBox(tr("storage.auto_delete"))
            automatic.setChecked(current.auto_delete)
            form.addRow(automatic)
            save = QPushButton(tr("dashboard.save"))
            save.clicked.connect(editor.accept)
            form.addRow(save)
            if editor.exec() != QDialog.Accepted:
                return
            try:
                policy = Retention(**{key: field.value() for key, field in fields.items()},
                                   auto_delete=automatic.isChecked())
                if policy.auto_delete and not current.auto_delete and QMessageBox.question(
                        dialog, TITLE, tr("storage.confirm_auto")) != QMessageBox.Yes:
                    return
                manager.save_settings(policy)
                display()
            except (OSError, ValueError):
                QMessageBox.warning(dialog, TITLE, tr("storage.invalid_settings"))

        actions = [("analyze", display), ("archive", archive), ("preview_cleanup", lambda: cleanup(True)),
                   ("cleanup", lambda: cleanup()), ("restore", restore), ("configure", configure)]
        for name, directory in (("logs", manager.logs), ("metrics", manager.metrics), ("archives", manager.archives)):
            actions.append(("open_" + name, lambda checked=False, target=directory: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(manager.directory(target))))))
        for key, callback in actions:
            button = QPushButton(tr("storage." + key))
            button.clicked.connect(callback)
            layout.addRow(button)
        display()
        dialog.exec()

    def history(self):
        dialog = getattr(self, "usage_dialog", None)
        if dialog is None:
            self.usage_dialog = dialog = UsageDialog(self)
        else:
            dialog.refresh()
        dialog.exec()

    def rules(self):
        dialog = RulesDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def author(self):
        try:
            if not hasattr(self, "author_dialog"):
                self.author_dialog = AuthorDialog(self)
            self.author_dialog.exec()
        except (OSError, ValueError) as exc:
            notice(self, exc)

    def credits(self):
        used, balance = self.info.get("used"), self.info.get("balance")
        if used is None:
            self.commands.put("refresh")
        locale = QLocale()
        unknown = tr("Unknown")
        spending = unknown if used is None else locale.toCurrencyString(float(used), "USD ", 4)
        remaining = unknown if balance is None else locale.toCurrencyString(float(balance), "USD ", 4)
        QMessageBox.information(self, TITLE, tr("credits.summary").format(spending=spending, remaining=remaining))

    def populate(self, entries):
        previous = self.model.currentText()
        self.model.blockSignals(True)
        self.model.clear()
        for name, price in sorted(entries.items()):
            self.model.addItem(name)
            self.model.setItemData(self.model.count()-1, "USD · " + str(price["pricing"]), Qt.ToolTipRole)
        self.model.setEditText(previous)
        self.model.blockSignals(False)

    def update_catalog(self):
        self.commands.put("refresh")


def main():
    if os.getenv("ECR_INSTANCE") != "gui":
        subprocess.Popen([str(Path(sys.executable).with_name("pythonw.exe")),
                          str(SOURCE / "resident.py")], creationflags=subprocess.CREATE_NO_WINDOW)
        return
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = Window()
    app.exec()


if __name__ == "__main__":
    main()
