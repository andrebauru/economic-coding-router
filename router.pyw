import os
import queue
import sys
import time
import subprocess
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, QTimer, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout,
                               QLabel, QMenu, QMessageBox, QPushButton, QSystemTrayIcon, QWidget)
from PySide6.QtWidgets import QInputDialog
from storage import DATA, Store, NOTICES
from integration import yaml_config
from resident import rpc
from desktop_tools import AuthorDialog, RulesDialog, UsageDialog, notice

TITLE = "Economic Coding Router"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
COLORS = dict(green="#34d399", yellow="#ffbf24", red="#ff5353", gray="#9ca3af")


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


MESSAGES = dict(invalid_key="Chave inválida", missing_key="Chave ausente", credits="Créditos insuficientes",
                model="Modelo indisponível", rate="Limite de requisições", provider="Provedor indisponível",
                forbidden="Acesso negado", internet="Sem conexão", dns="Falha de DNS", timeout="Tempo esgotado",
                internal="Erro do OpenRouter", unknown="Estado desconhecido", request="Requisição recusada")


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(460)
        self.store = Store()
        self.settings = self.store.value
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
        self.form.setSpacing(14)
        self.label = QLabel()
        self.form.addRow(self.label)
        self.form.addRow(QLabel("Continue.dev  ·  http://127.0.0.1:8000/v1"))
        self.form.addRow(QLabel("Perfis AUTO usam seleção automática. Modelo fixo em CUSTOM ou PREMIUM MANUAL."))
        self.profile = QComboBox()
        self.profile.addItems(self.settings["profiles"])
        self.profile.setCurrentText(self.settings["active"])
        self.form.addRow("Perfil de IA", self.profile)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setMinimumWidth(250)
        self.model.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.form.addRow("Modelo", self.model)
        self.populate(self.catalog.value)
        self.model.setEditText(self.settings["profiles"][self.settings["active"]])
        self.profile.currentTextChanged.connect(self.select)
        self.login = QCheckBox("Iniciar com o Windows")
        self.hidden = QCheckBox("Iniciar minimizado na bandeja")
        self.serve = QCheckBox("Iniciar servidor ao abrir o aplicativo")
        self.hidden.setChecked(self.settings["hidden"])
        self.serve.setChecked(self.settings["serve"])
        self.registry = QSettings("HKEY_CURRENT_USER\\" + RUN, QSettings.NativeFormat)
        self.login.setChecked(self.registry.contains(TITLE))
        self.dirty = False
        self.model.currentTextChanged.connect(self.mark_dirty)
        for check in (self.login, self.hidden, self.serve):
            check.toggled.connect(self.mark_dirty)
            self.form.addRow(check)
        self.button("Salvar configurações", self.save)
        self.button("Autorizar / avaliar modelo selecionado", self.approve)
        self.button("Uso, modelos e projetos…", self.history)
        self.button("Regras do Continue…", self.rules)
        self.button("Perfil de autoria…", self.author)
        self.button("Copiar YAML do Continue", self.copy_yaml)
        self.button("Aplicar no Continue…", self.apply_yaml)
        self.notice_actions = {}
        menu = self.menu.addMenu("Notificações")
        for key, label in zip(NOTICES, ["Servidor", "Conexão", "Chave", "Créditos", "Limites", "Modelo", "Preços", "Configuração", "Erros"]):
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(key in self.settings["notices"])
            action.toggled.connect(self.mark_dirty)
            self.notice_actions[key] = action
        self.menu.addAction("Abrir aplicativo", self.open_window)
        self.state_item = self.menu.addAction("Status do servidor", self.open_window)
        self.active_item = self.menu.addAction("", self.open_window)
        self.active_item.setText("Perfil de IA ativo · " + self.settings["active"])
        profiles = self.menu.addMenu("Alterar perfil")
        for name in self.settings["profiles"]:
            profiles.addAction(name, lambda checked=False, n=name: self.profile.setCurrentText(n))
        self.menu.addSeparator()
        for title, action in [("Consumo de créditos", self.credits),
                              ("Atualizar modelos e preços", self.update_catalog),
                              ("Iniciar servidor", lambda: self.commands.put("start")),
                              ("Parar servidor", lambda: self.commands.put("stop")),
                              ("Reiniciar servidor", lambda: self.commands.put("restart"))]:
            self.menu.addAction(title, action)
            self.button(title, action)
        self.menu.addSeparator()
        self.menu.addAction("Configurações", self.open_window)
        self.menu.addAction("Sair completamente", self.exit_app)
        self.status("Standby", "gray")
        self.tray.show()
        threading.Thread(target=self.poll, daemon=True).start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.receive)
        self.timer.start(500)
        if not self.settings["hidden"] or not QSystemTrayIcon.isSystemTrayAvailable():
            self.show()

    def button(self, title, action):
        btn = QPushButton(title)
        btn.clicked.connect(action)
        self.form.addRow(btn)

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
            return self.alert('Configuração inválida ou alterada externamente')
        self.settings = new
        self.model.blockSignals(True)
        self.model.setEditText(new["profiles"][name])
        self.model.blockSignals(False)
        self.active_item.setText("Perfil de IA ativo · " + name)

    def save(self):
        model = self.model.currentText().strip()
        if not model:
            return self.alert("Informe um modelo.")
        name = self.settings["active"]
        new = dict(self.settings, profiles={**self.settings["profiles"], name: model},
                   hidden=self.hidden.isChecked(), serve=self.serve.isChecked(),
                   notices=[k for k, a in self.notice_actions.items() if a.isChecked()])
        try:
            self.store.save(new)
        except (ValueError, OSError):
            return self.alert('Configuração inválida ou alterada externamente')
        self.settings = new
        if self.login.isChecked():
            command = subprocess.list2cmdline([str(Path(sys.executable).with_name("pythonw.exe")),
                                              str(Path(__file__).resolve())])
            self.registry.setValue(TITLE, command)
        elif self.registry.contains(TITLE):
            self.registry.remove(TITLE)
        self.registry.sync()
        if self.registry.status() != QSettings.NoError:
            self.alert("Falha ao configurar a inicialização do Windows.")
        else:
            self.dirty = False

    def alert(self, message):
        if time.monotonic() - self.recent.get(message, -1000) < 90:
            return
        self.recent[message] = time.monotonic()
        self.tray.showMessage(TITLE, message, QSystemTrayIcon.Warning)

    def status(self, description, color):
        self.current = description, color
        if self.updating:
            description += " · Atualizando catálogo"
            color = "yellow"
        self.label.setText(description)
        self.state_item.setText("Status do servidor · " + description)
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

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, self.hide)

    def poll(self):
        while True:
            try:
                cmd = self.commands.get(timeout=2)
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
                self.status("Supervisor indisponível", "red")
                continue
            state = data["state"]
            self.info = data["info"]
            issue = self.info.get("issue")
            if not issue and self.info.get("eligible") is False:
                issue = "model"
            self.updating = self.info.get("updating", False)
            color = {"STOPPED": "gray", "RUNNING": "green", "ERROR": "red"}.get(state, "yellow")
            if issue in ("invalid_key", "missing_key", "forbidden", "credits"):
                color = "red"
            self.status(state + " · " + (MESSAGES.get(issue) or self.settings["active"]), color)
            for stamp, topic, msg in data["events"]:
                if stamp > self.last_event:
                    self.last_event = stamp
                    if topic == "open":
                        self.open_window()
                    elif self.notice_actions[topic].isChecked():
                        self.alert(MESSAGES.get(msg, msg))
            if self.catalog.refresh():
                self.populate(self.catalog.value)
            if not self.dirty and self.store.refresh():
                self.settings = self.store.value
                self.profile.blockSignals(True)
                self.profile.setCurrentText(self.settings["active"])
                self.profile.blockSignals(False)
                self.model.setEditText(self.settings["profiles"][self.settings["active"]])
                self.active_item.setText("Perfil de IA ativo · " + self.settings["active"])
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
            return self.alert("Selecione um modelo específico do catálogo.")
        rates = self.catalog.value[name]["pricing"]
        scoped = "Econômico e equivalentes (pode cobrar)"
        options = ["Bloquear", "Econômico (pode cobrar)", "Premium apenas manual"]
        if any(rates.values()):
            options.append(scoped)
        choice, ok = QInputDialog.getItem(self, TITLE, "Autorização para " + name,
                                          options, 0, False)
        if not ok:
            return
        if choice == scoped and QMessageBox.question(
                self, TITLE, "Autorizar também modelos atuais e futuros por até as tarifas usuais "
                f"deste modelo? Entrada US$ {rates['prompt'] * 1e6:g}/M, "
                f"saída US$ {rates['completion'] * 1e6:g}/M. A seleção automática pode gerar cobranças."
        ) != QMessageBox.Yes:
            return
        updated = dict(self.settings)
        updated["economic_rates"] = {key: value for key, value in self.settings.get("economic_rates", {}).items()
                                     if key != name}
        if choice == scoped:
            updated["economic_rates"][name] = rates.copy()
        for field in ["blocked", "approved", "premium"]:
            updated[field] = [m for m in updated[field] if m != name]
        if choice == "Bloquear":
            updated["blocked"].append(name)
        else:
            tech, ok = QInputDialog.getInt(self, TITLE, "Técnica (0 desconhecida)", 0, 0, 5)
            if not ok:
                return
            visual, ok = QInputDialog.getInt(self, TITLE, "Criatividade (0 desconhecida)", 0, 0, 5)
            if not ok:
                return
            updated["premium" if choice.startswith("Premium") else "approved"].append(name)
            updated["ratings"] = {**updated["ratings"], name: [tech, visual]}
        self.settings = updated
        self.dirty = True
        self.save()

    def copy_yaml(self):
        QApplication.clipboard().setText(yaml_config())

    def apply_yaml(self):
        if QMessageBox.question(self, TITLE, "Criar backup e aplicar o roteador em ~/.continue/config.yaml?") == QMessageBox.Yes:
            try:
                yaml_config(True)
                self.alert("Continue configurado")
            except Exception:
                self.alert("Falha ao aplicar o YAML")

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
        unknown = "desconhecido"
        spending = unknown if used is None else f"US$ {used:.4f}"
        remaining = unknown if balance is None else f"US$ {balance:.4f}"
        QMessageBox.information(self, TITLE, f"Consumo da conta {spending} · saldo {remaining}")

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
                          str(Path(__file__).with_name("resident.py"))], creationflags=subprocess.CREATE_NO_WINDOW)
        return
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = Window()
    app.exec()


if __name__ == "__main__":
    main()
