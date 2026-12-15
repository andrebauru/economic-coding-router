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
        self.button("Solicitações e classificação", self.history)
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
        import sqlite3
        from contextlib import closing
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QTabWidget, QTableWidget, QTableWidgetItem
        from routing import local_results, metrics, evidence_rank

        dialog = QDialog(self)
        dialog.setWindowTitle("Decisões do roteador")
        dialog.resize(1050, 520)
        tabs = QTabWidget()
        layout = QVBoxLayout(dialog)
        layout.addWidget(tabs)
        layout.addWidget(QLabel("— sem confirmação  ·  Confiança por volume de amostras, sem garantia estatística"))

        def table(title, headers, rows):
            view = QTableWidget(len(rows), len(headers))
            view.setHorizontalHeaderLabels(headers)
            view.setEditTriggers(QTableWidget.NoEditTriggers)
            for i, row in enumerate(rows):
                for j, value in enumerate(row):
                    text = "—" if value is None else f"{value:.8f}" if isinstance(value, float) else str(value)
                    item = QTableWidgetItem(text)
                    item.setToolTip(text)
                    view.setItem(i, j, item)
            view.resizeColumnsToContents()
            for col in range(len(headers)):
                width = max([view.columnWidth(col)] + [
                    view.fontMetrics().horizontalAdvance(view.item(i, col).text()) + 24
                    for i in range(min(200, len(rows)))])
                view.setColumnWidth(col, width)
            tabs.addTab(view, title)

        rows = []
        if (DATA / "usage.db").exists():
            try:
                with closing(sqlite3.connect(DATA / "usage.db", timeout=.2)) as db:
                    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    details = "d.category,d.complexity,d.reason" if "decisions_v1" in tables else "NULL,NULL,NULL"
                    join = " LEFT JOIN decisions_v1 d ON d.usage_id=u.rowid" if "decisions_v1" in tables else ""
                    if "response_stats" in tables:
                        rows = db.execute(f"""SELECT datetime(at,'unixepoch','localtime'),model,profile,
                            {details},language,estimated,confirmed,input_tokens,output_tokens,elapsed_ms,finish,served
                            FROM usage u LEFT JOIN response_stats s ON s.usage_id=u.rowid {join}
                            ORDER BY u.rowid DESC""").fetchall()
            except sqlite3.Error:
                layout.addWidget(QLabel("Histórico indisponível"))
        table("Solicitações", ["Data", "Modelo", "Perfil", "Categoria", "Complexidade", "Motivo",
              "Linguagem", "Est. USD", "Real USD", "Entrada", "Saída", "ms", "Fim", "Servido"], rows)
        samples = local_results()
        ranking = []
        for name, tasks in samples.items():
            if not isinstance(tasks, dict):
                continue
            for key, sample in tasks.items():
                try:
                    m = metrics(sample)
                    score = evidence_rank(samples, name, key, 0)[0]
                    ranking.append((key, -score, name, m))
                except (KeyError, AttributeError, TypeError, ValueError, OverflowError):
                    continue
        table("Evidências por categoria", ["Categoria", "Modelo", "Sinal", "N", "Confiança", "Sucesso",
              "USD/sucesso", "Disponível", "Tempo médio", "Correções/tarefa"],
              [(key, name, f"{-neg:.3f}", m["n"], m["confidence"], f"{m['rate']:.0%}", m["unit"],
                f"{m['availability']:.0%}", f"{m['seconds']:.2f}s", f"{m['repairs']:.2f}")
               for key, neg, name, m in sorted(ranking, key=lambda r: (
                   r[0], not r[3]["wins"], r[1], r[2]))])
        dialog.exec()

    def credits(self):
        used, balance = self.info.get("used"), self.info.get("balance")
        if used is None:
            self.commands.put("refresh")
        text = "Consumo indisponível. Atualização solicitada." if used is None else f"Conta US$ {used:.4f} · saldo US$ {balance:.4f}"
        import sqlite3
        from contextlib import closing
        if (DATA / "usage.db").exists():
            try:
                with closing(sqlite3.connect(DATA / "usage.db", timeout=0.2)) as db:
                    for name, est, actual in db.execute("SELECT model,sum(estimated),sum(confirmed) FROM usage GROUP BY model"):
                        text += f"\n{name} · estimado US$ {est:.6f} · confirmado {actual if actual is not None else '?'}"
            except sqlite3.Error:
                text += " · SQLite indisponível"
        QMessageBox.information(self, TITLE, text)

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
