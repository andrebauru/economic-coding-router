"""Native desktop views for the optional reporting and configuration tools."""
import json
import os
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog, QFormLayout, QGridLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import author_profile as author
from model_intelligence import SPECIALTIES, review_rows
from routing import local_results
from rule_manager import NAMES, Rules, continue_installation, safe_file
from storage import DATA, ROOT, atomic
from usage import (date_bounds, display, export, grouped, project_action, projects, read_usage,
                   scope, summarize)


PORTUGUESE = {
    "Usage & Analytics": "Uso e análise", "Model Intelligence": "Informações sobre modelos",
    "Project Usage": "Uso por projeto", "History · latest 500": "Histórico · 500 mais recentes",
    "Rules Manager": "Gerenciador de regras", "Author Profile": "Perfil de autoria",
    "Today": "Hoje", "Yesterday": "Ontem", "Last 7 days": "Últimos 7 dias",
    "Last 30 days": "Últimos 30 dias", "Current month": "Mês atual", "All time": "Todo o período",
    "Custom": "Personalizado", "Local dates": "Datas locais", "From": "De", "Through": "Até",
    "Model ID": "ID do modelo", "Profile": "Perfil", "Project": "Projeto",
    "Client session ID": "ID da sessão do cliente", "All projects and sessions": "Todos os projetos e sessões",
    "Unassigned": "Sem projeto", "Apply filters / Refresh": "Aplicar filtros / Atualizar",
    "Confirmed cost over time": "Custo confirmado por dia",
    "Estimated cost over time": "Custo estimado por dia", "Tokens over time": "Tokens por dia",
    "Tokens by model": "Tokens por modelo", "Request outcomes": "Resultados das solicitações",
    "Free and paid": "Gratuitas e pagas", "Average latency over time": "Latência média por dia",
    "Errors over time": "Erros por dia", "All specialties": "Todas as especialidades",
    "General coding": "Programação geral", "Frontend": "Frontend", "Backend": "Backend",
    "Creative design": "Design criativo", "Reasoning": "Raciocínio", "Security": "Segurança",
    "Refactoring": "Refatoração", "Autocomplete": "Autocompletar",
    "Start": "Iniciar", "Pause": "Pausar", "Resume": "Retomar", "End": "Encerrar",
    "Copy session ID": "Copiar ID da sessão", "Copy report": "Copiar relatório",
    "Copy usage": "Copiar uso", "Copy model statistics": "Copiar estatísticas dos modelos",
    "Export": "Exportar", "Install all": "Instalar todas", "Install": "Instalar", "Enable": "Ativar",
    "Disable": "Desativar", "Update": "Atualizar", "Restore": "Restaurar padrões",
    "Restore backup": "Restaurar backup", "Edit": "Editar", "Import": "Importar",
    "Copy content": "Copiar conteúdo", "Save": "Salvar", "Close": "Fechar", "Cancel": "Cancelar",
    "Name": "Nome", "Title": "Título", "Brand": "Marca", "Website": "Site",
    "License": "Licença", "Language": "Idioma", "Visibility": "Visibilidade",
    "Public": "Público", "Private": "Privado", "Save private profile": "Salvar perfil privado",
    "Private profile saved.": "Perfil privado salvo.",
    "Preview README sections": "Prévia das seções do README",
    "Review / apply license…": "Revisar / aplicar licença…",
    "Inspect local Git destination": "Verificar destino Git local",
    "Loading local records…": "Carregando registros locais…", "Active filters": "Filtros aplicados",
    "Date": "Data", "Model": "Modelo", "Served": "Modelo servido", "Provider": "Provedor",
    "Input Tokens": "Tokens de entrada", "Output Tokens": "Tokens de saída",
    "Total Tokens": "Total de tokens", "Confirmed Usd": "USD confirmado", "Estimated Usd": "USD estimado",
    "Elapsed Ms": "Duração (ms)", "Status": "Estado", "Reason": "Motivo", "State": "Estado",
    "Wall Seconds": "Tempo corrido (s)", "Models": "Modelos", "Profiles": "Perfis",
    "Requests": "Solicitações", "Unknown Confirmed": "Custo confirmado desconhecido",
    "Unknown Cost": "Custo desconhecido", "Error": "Erros", "Rejected": "Recusadas",
    "Inference Ms": "Tempo de inferência (ms)", "Context": "Contexto", "Availability": "Disponibilidade",
    "Manufacturer": "Fabricante", "Modalities": "Modalidades", "Public Evidence": "Evidência pública",
    "Usd Per Completed": "USD por tarefa concluída", "Selection Reason": "Motivo da seleção",
    "None": "Nenhum", "Unknown": "Desconhecido",
    "Catalog candidate": "Candidato do catálogo", "Outside automatic catalog": "Fora do catálogo automático",
    "Historical only": "Somente histórico", "No measurements for this filter": "Sem medições para este filtro",
    "Filter model, provider, availability or evidence": "Filtrar modelo, provedor, disponibilidade ou evidência",
    "Maximum input USD / 1M": "USD máximo de entrada / 1 mi",
    "Maximum output USD / 1M": "USD máximo de saída / 1 mi",
    "Minimum verified success %": "Sucesso verificado mínimo (%)",
    "Maximum average latency (ms)": "Latência média máxima (ms)",
    "Maximum USD / completed task": "USD máximo / tarefa concluída",
    "Only models with relevant evidence": "Somente modelos com evidência relevante",
    "No numeric filter": "Sem filtro numérico", "Threshold": "Valor de referência",
    "Charts show up to 10 recorded dates or 10 models.": "Os gráficos exibem até 10 datas registradas ou 10 modelos.",
    "Send the project ID as x-session-id from an isolated client profile. "
    "In Continue, set requestOptions.headers on that profile's model. "
    "Traffic without a matching active project stays outside project totals.":
        "Envie o ID do projeto no cabeçalho x-session-id de um perfil de cliente isolado. "
        "No Continue, defina requestOptions.headers no modelo desse perfil. "
        "Somente sessões vinculadas e ativas entram nos totais do projeto.",
    "Average Ms": "Latência média (ms)", "Cache Read": "Tokens lidos do cache",
    "Cache Write": "Tokens gravados no cache",
    "Estimated Only Usd": "USD somente estimado", "Duplicate Generations": "Gerações duplicadas",
    "Delivered": "Entregues", "Other": "Outras", "Free": "Gratuitas", "Paid": "Pagas",
    "Unknown Rate": "Tarifa desconhecida", "Active": "Ativo", "Paused": "Pausado", "Ended": "Encerrado",
}


def label(value):
    if os.environ.get("ECR_UI_LANGUAGE", "pt-BR").lower().startswith("pt"):
        return PORTUGUESE.get(value, value)
    return value


def combo(items, current=None):
    widget = QComboBox()
    for item in items:
        widget.addItem(label(item), item)
    if current is not None:
        widget.setCurrentIndex(max(0, widget.findData(current)))
    return widget


def button(layout, title, callback):
    widget = QPushButton(label(title))
    widget.clicked.connect(callback)
    layout.addWidget(widget)
    return widget


def confirm(parent, message):
    return QMessageBox.question(parent, parent.windowTitle(), message,
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes


def notice(parent, error):
    QMessageBox.warning(parent, parent.windowTitle(), str(error))


def document(parent, heading, content="", editable=False):
    dialog = QDialog(parent)
    dialog.setWindowTitle(heading)
    dialog.resize(760, 470)
    layout = QVBoxLayout(dialog)
    editor = QPlainTextEdit(content)
    editor.setReadOnly(not editable)
    layout.addWidget(editor)
    button(layout, "Save" if editable else "Close", dialog.accept)
    if editable:
        button(layout, "Cancel", dialog.reject)
    return editor.toPlainText() if dialog.exec() else None


def save_export(parent, filename, content):
    directory = DATA / "exports"
    directory.mkdir(parents=True, exist_ok=True)
    path, _ = QFileDialog.getSaveFileName(parent, "Save export", str(directory / filename))
    if path:
        destination = Path(path)
        if destination.parent.resolve() == ROOT:
            raise ValueError("Choose an export directory outside the router repository root.")
        atomic(safe_file(destination), content.encode("utf-8"))


class WorkDialog(QDialog):
    finished = Signal(object, object, object)

    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.finished.connect(self.deliver)
        self.running = False

    def work(self, operation, callback, failure=None):
        if self.running:
            return False
        self.running = True

        def run():
            try:
                result = operation()
            except Exception as exc:
                self.finished.emit(failure, None, exc)
            else:
                self.finished.emit(callback, result, None)

        threading.Thread(target=run, daemon=True).start()
        return True

    def deliver(self, callback, result, error):
        self.running = False
        if callback:
            callback(error if error else result)
        elif error and self.isVisible():
            notice(self, error)


def fill(table, headers, rows):
    table.setSortingEnabled(False)
    table.clear()
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels([label(title) for title in headers])
    table.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                item = QTableWidgetItem()
                item.setData(Qt.DisplayRole, value)
            else:
                item = QTableWidgetItem(label(display(value)))
            item.setToolTip(label(display(value)))
            table.setItem(i, j, item)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    for col, title in enumerate(headers):
        table.setColumnWidth(col, min(230, max(110, len(title) * 8 + 25)))
    table.setSortingEnabled(True)


class Bars(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setMinimumHeight(260)

    def show_values(self, values):
        self.values = values[:10]
        self.setAccessibleDescription("\n".join(
            f"{title}: {label(display(value))}" for title, value in self.values))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(self.palette().text().color())
        if not self.values:
            painter.drawText(self.rect(), Qt.AlignCenter, label("No measurements for this filter"))
            return
        maximum = max((float(value or 0) for _, value in self.values), default=0)
        for i, (title, value) in enumerate(self.values):
            y = 22 + i * 24
            width = int(max(0, self.width() - 275) * float(value or 0) / maximum) if maximum else 0
            painter.drawText(5, y, painter.fontMetrics().elidedText(title, Qt.ElideRight, 172))
            if width:
                painter.fillRect(182, y - 12, width, 13, QColor("#318476"))
            painter.drawText(188 + width, y, label(display(value)))


class UsageDialog(WorkDialog):
    CHARTS = ("Confirmed cost over time", "Estimated cost over time", "Tokens over time",
              "Tokens by model", "Request outcomes", "Free and paid", "Average latency over time",
              "Errors over time")

    def __init__(self, parent):
        super().__init__(parent, label("Usage & Analytics"))
        self.resize(1150, 660)
        self.path = DATA / "usage.db"
        self.rows, self.session_rows, self.model_rows = [], [], []
        self.daily, self.by_model, self.totals = {}, {}, {}
        self.filters = []
        self.applied_project = ""
        layout = QVBoxLayout(self)
        filters = QGridLayout()
        layout.addLayout(filters)
        self.period = combo(["Today", "Yesterday", "Last 7 days", "Last 30 days",
                             "Current month", "All time", "Custom"], current="Last 7 days")
        self.start = QDateEdit(QDate.currentDate().addDays(-6))
        self.end = QDateEdit(QDate.currentDate())
        self.model = QLineEdit()
        self.profile = combo(["", *parent.settings["profiles"]])
        self.binding = QLineEdit()
        self.project = QComboBox()
        self.project.addItem(label("All projects and sessions"))
        self.project.addItem(label("Unassigned"), "Unassigned")
        for i, (title, widget) in enumerate((
            ("Local dates", self.period), ("From", self.start), ("Through", self.end),
            ("Model ID", self.model), ("Profile", self.profile), ("Project", self.project),
            ("Client session ID", self.binding),
        )):
            filters.addWidget(QLabel(label(title)), i // 4 * 2, i % 4)
            filters.addWidget(widget, i // 4 * 2 + 1, i % 4)
        for editor in (self.start, self.end):
            editor.setDisplayFormat("yyyy-MM-dd")
            editor.setCalendarPopup(True)
        self.period.currentIndexChanged.connect(self.enable_custom_dates)
        self.start.setEnabled(False)
        self.end.setEnabled(False)
        self.refresh_button = button(layout, "Apply filters / Refresh", self.refresh)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        overview = QWidget()
        summary_layout = QVBoxLayout(overview)
        self.chart_kind = combo(self.CHARTS)
        self.bars = Bars()
        self.bars.setToolTip(label("Charts show up to 10 recorded dates or 10 models."))
        self.chart_kind.currentIndexChanged.connect(self.chart)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        summary_layout.addWidget(self.summary)
        summary_layout.addWidget(self.chart_kind)
        summary_layout.addWidget(self.bars, 1)
        self.tabs.addTab(overview, label("Usage & Analytics"))
        model_page = QWidget()
        model_layout = QVBoxLayout(model_page)
        model_filters = QHBoxLayout()
        model_layout.addLayout(model_filters)
        self.specialty = combo(["All specialties", *SPECIALTIES])
        self.model_search = QLineEdit(placeholderText=label("Filter model, provider, availability or evidence"))
        model_filters.addWidget(self.specialty)
        model_filters.addWidget(self.model_search)
        self.specialty.currentIndexChanged.connect(self.refresh)
        self.model_search.textChanged.connect(self.render_models)
        self.metrics = {
            "Maximum input USD / 1M": ("input_usd", False),
            "Maximum output USD / 1M": ("output_usd", False),
            "Minimum verified success %": ("verified_rate_pct", True),
            "Maximum average latency (ms)": ("latency_ms", False),
            "Maximum USD / completed task": ("usd_per_completed", False),
        }
        metric_filters = QHBoxLayout()
        model_layout.addLayout(metric_filters)
        self.metric_filter = combo(["No numeric filter", *self.metrics])
        self.threshold = QLineEdit(placeholderText=label("Threshold"))
        self.metric_filter.currentIndexChanged.connect(self.render_models)
        self.threshold.textChanged.connect(self.render_models)
        metric_filters.addWidget(self.metric_filter)
        metric_filters.addWidget(self.threshold)
        self.evidence_only = QCheckBox(label("Only models with relevant evidence"))
        self.evidence_only.toggled.connect(self.render_models)
        metric_filters.addWidget(self.evidence_only)
        self.models = QTableWidget()
        model_layout.addWidget(self.models)
        self.tabs.addTab(model_page, label("Model Intelligence"))
        project_page = QWidget()
        project_layout = QVBoxLayout(project_page)
        help_text = QLabel(label("Send the project ID as x-session-id from an isolated client profile. "
                                 "In Continue, set requestOptions.headers on that profile's model. "
                                 "Traffic without a matching active project stays outside project totals."))
        help_text.setWordWrap(True)
        project_layout.addWidget(help_text)
        actions = QHBoxLayout()
        project_layout.addLayout(actions)
        for action in ("Start", "Pause", "Resume", "End"):
            button(actions, action, lambda checked=False, value=action: self.project_change(value))
        button(actions, "Copy session ID", self.copy_binding)
        self.projects = QTableWidget()
        self.projects.setSelectionBehavior(QTableWidget.SelectRows)
        project_layout.addWidget(self.projects)
        self.tabs.addTab(project_page, label("Project Usage"))
        self.history = QTableWidget()
        self.tabs.addTab(self.history, label("History · latest 500"))
        outputs = QHBoxLayout()
        layout.addLayout(outputs)
        button(outputs, "Copy report", lambda: self.copy("Markdown"))
        button(outputs, "Copy usage", lambda: self.copy("CSV"))
        button(outputs, "Copy model statistics", self.copy_models)
        self.format = combo(["CSV", "JSON", "Markdown"])
        outputs.addWidget(self.format)
        button(outputs, "Export", self.save)
        self.refresh()

    def enable_custom_dates(self):
        for editor in (self.start, self.end):
            editor.setEnabled(self.period.currentData() == "Custom")

    def refresh(self):
        if self.running:
            return
        try:
            dates = date_bounds(self.period.currentData(), self.start.date().toPython(), self.end.date().toPython())
            model, profile = self.model.text().strip(), self.profile.currentText()
            project = self.project.currentData() or ""
            client = self.binding.text().strip()
            if client:
                fingerprint = scope(client)
                if fingerprint is None:
                    raise ValueError("Use a client session ID of 1–128 letters, digits, dots, dashes or underscores.")
            else:
                fingerprint = None
        except ValueError as exc:
            notice(self, exc)
            return
        filters = [self.period.currentData()]
        if self.period.currentData() == "Custom":
            filters.append(f"{self.start.date().toString(Qt.ISODate)} – {self.end.date().toString(Qt.ISODate)}")
        filters += [model or "All models", profile or "All profiles", self.project.currentText()]
        if client:
            filters.append("Client session filter")
        specialty = self.specialty.currentData()
        catalog = self.parent().catalog.value
        catalog_file = self.parent().catalog.path

        def collect():
            stamp = catalog_file.stat().st_mtime if catalog_file.is_file() else None
            rows = read_usage(self.path, dates, model, profile, project, fingerprint=fingerprint)
            sessions = []
            by_project = grouped([r for r in rows if r["project"]], lambda r: r["project"])
            now = int(time.time())
            for identifier, name, start, end, paused, active, resumed in projects(self.path):
                totals = by_project.get(identifier, {})
                sessions.append(dict(id=identifier, name=name, start=datetime.fromtimestamp(start).isoformat(),
                                     end=datetime.fromtimestamp(end).isoformat() if end else None,
                                     wall_seconds=(end or now) - start,
                                     active_seconds=active + (now - resumed if not (paused or end) else 0),
                                     state="Ended" if end else "Paused" if paused else "Active", **totals))
            intelligence = [item for item in review_rows(catalog, local_results(), rows, stamp, specialty)
                            if not model or item["model"] == model]
            return (rows, sessions, intelligence, filters, project, summarize(rows),
                    grouped(rows, lambda row: row["date"][:10]),
                    grouped([row for row in rows if row["served"] or row["model"]],
                            lambda row: row["served"] or row["model"]))
        self.refresh_button.setEnabled(False)
        self.specialty.setEnabled(False)
        self.status.setText(label("Loading local records…"))
        self.work(collect, self.render, self.failed)

    def failed(self, error):
        self.status.setText("Local data unavailable. The last loaded report is retained.")
        self.refresh_button.setEnabled(True)
        self.specialty.setEnabled(True)
        if self.isVisible():
            notice(self, error)

    def render(self, result):
        (self.rows, self.session_rows, self.model_rows, self.filters, self.applied_project, self.totals,
         self.daily, self.by_model) = result
        self.refresh_button.setEnabled(True)
        self.specialty.setEnabled(True)
        self.status.setText(label("Active filters") + " · " + " · ".join(map(label, self.filters)))
        selected = self.project.currentData()
        self.project.clear()
        self.project.addItem(label("All projects and sessions"))
        self.project.addItem(label("Unassigned"), "Unassigned")
        for s in self.session_rows:
            self.project.addItem(f"{s['name']} · {s['id'][:8]}", s["id"])
        self.project.setCurrentIndex(max(0, self.project.findData(selected)))
        balance = self.parent().info.get("balance")
        keys = ("requests", "input_tokens", "output_tokens", "total_tokens", "cache_read",
                "cache_write", "reasoning", "confirmed_usd", "estimated_usd", "estimated_only_usd",
                "unknown_confirmed", "unknown_cost", "duplicate_generations", "average_ms")
        segments = []
        for key in keys:
            coverage = self.totals.get(f"{key}_reported")
            suffix = f" ({coverage}/{len(self.rows)} reported)" if coverage is not None else ""
            segments.append(f"{label(key.replace('_', ' ').title())} {label(display(self.totals[key]))}{suffix}")
        self.summary.setText("  ·  ".join(segments) + f"\nOpenRouter balance USD {display(balance)}")
        fields = ("date", "model", "served", "provider", "profile", "project", "total_tokens", "confirmed_usd",
                  "estimated_usd", "elapsed_ms", "status", "reason")
        fill(self.history, [key.replace("_", " ").title() for key in fields],
             [tuple(row[key] for key in fields) for row in self.rows[:500]])
        fields = ("id", "name", "state", "start", "end", "wall_seconds", "models", "profiles", "requests",
                  "input_tokens", "output_tokens", "total_tokens", "confirmed_usd", "estimated_usd",
                  "unknown_confirmed", "unknown_cost", "error", "rejected", "inference_ms")
        fill(self.projects, [key.replace("_", " ").title() for key in fields],
             [tuple(row.get(key) for key in fields) for row in self.session_rows
              if not self.applied_project or self.applied_project == row["id"]])
        self.render_models()
        self.chart()

    def chart(self):
        measure = self.chart_kind.currentData()
        key = {
            self.CHARTS[0]: "confirmed_usd", self.CHARTS[1]: "estimated_usd",
            self.CHARTS[2]: "total_tokens", self.CHARTS[3]: "total_tokens",
            self.CHARTS[6]: "average_ms", self.CHARTS[7]: "error",
        }.get(measure)
        if measure == self.CHARTS[4]:
            values = [(k.title(), self.totals.get(k)) for k in ("delivered", "rejected", "error", "other")]
        elif measure == self.CHARTS[5]:
            values = [(k.replace("_", " ").title(), self.totals.get(k)) for k in ("free", "paid", "unknown_rate")]
        elif measure == self.CHARTS[3]:
            values = sorted(((name, value[key]) for name, value in self.by_model.items()),
                            key=lambda item: item[1] or 0, reverse=True)
        else:
            values = [(day, data[key]) for day, data in list(self.daily.items())[-10:]]
        self.bars.show_values([(label(title), value) for title, value in values])

    def visible_models(self):
        query = self.model_search.text().casefold().split()
        rows = [row for row in self.model_rows if all(
            term in " ".join(label(str(value)) + " " + str(value) for value in row.values()).casefold()
            for term in query)]
        if self.evidence_only.isChecked():
            rows = [row for row in rows if row["reviewed"] or row["public_evidence"]]
        metric = self.metrics.get(self.metric_filter.currentData())
        if not metric or not self.threshold.text().strip():
            return rows
        try:
            cutoff = float(self.threshold.text().replace(",", "."))
        except ValueError:
            return []
        field, minimum = metric
        return [row for row in rows if row[field] is not None
                and (row[field] >= cutoff if minimum else row[field] <= cutoff)]

    def render_models(self):
        if self.model_rows:
            fill(self.models, [key.replace("_", " ").title() for key in self.model_rows[0]],
                 [tuple(row.values()) for row in self.visible_models()])
        else:
            self.models.setRowCount(0)

    def selected_id(self):
        item = self.projects.item(self.projects.currentRow(), 0)
        return item.text() if item else None

    def copy_binding(self):
        if self.selected_id():
            QApplication.clipboard().setText(self.selected_id())

    def project_change(self, action):
        if self.running:
            return
        identifier, name = self.selected_id(), None
        if action == "Start":
            name, accepted = QInputDialog.getText(self, "Start project", "Project name")
            if not accepted:
                return
        elif identifier is None:
            notice(self, "Select a project session.")
            return

        def done(result):
            if action == "Start":
                QApplication.clipboard().setText(result)
                QMessageBox.information(self, "Project started", "Session ID copied. Configure the client to "
                                        "send it as x-session-id for this project.")
            self.refresh()
        self.work(lambda: project_action(self.path, action.lower(), identifier, name), done)

    def report(self, kind):
        if not self.filters:
            raise ValueError("Load a report first.")
        relevant = {row["project"] for row in self.rows}
        relevant.add(self.applied_project)
        sessions = [session for session in self.session_rows if session["id"] in relevant]
        return export(self.rows, kind, self.filters, sessions)

    def copy(self, kind):
        self.work(lambda: self.report(kind), QApplication.clipboard().setText)

    def copy_models(self):
        QApplication.clipboard().setText(json.dumps(self.visible_models(), ensure_ascii=False, indent=2))

    def save(self):
        kind = self.format.currentText()
        suffix = {"Markdown": "md", "CSV": "csv", "JSON": "json"}[kind]
        def write(content):
            try:
                save_export(self, f"usage.{suffix}", content)
            except (OSError, ValueError) as exc:
                notice(self, exc)
        self.work(lambda: self.report(kind), write)


class RulesDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(label("Rules Manager"))
        self.resize(795, 540)
        directory, versions = continue_installation()
        self.rules = Rules(directory)
        self.compatible = versions == ["2.0.0"] and ".continue" in directory.parent.parts
        layout = QVBoxLayout(self)
        info = QLabel(f"Continue {', '.join(versions) or 'version unknown'} · {directory}\n"
                      "Rules included in model context can consume input tokens. "
                      "Activation depends on the Continue profile, mode and context.")
        info.setWordWrap(True)
        info.setTextFormat(Qt.PlainText)
        layout.addWidget(info)
        if not self.compatible:
            message = QLabel("Installation requires the verified Continue 2.0.0 loader and a .continue directory "
                             "layout that supports these rules’ scope. Preview and export remain available.")
            message.setWordWrap(True)
            layout.addWidget(message)
        self.selection = combo(NAMES)
        layout.addWidget(self.selection)
        self.state = QLabel()
        self.state.setTextFormat(Qt.PlainText)
        layout.addWidget(self.state)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)
        self.selection.currentTextChanged.connect(self.refresh)
        for actions in (("Install all", "Install", "Enable", "Disable", "Update", "Restore"),
                        ("Edit", "Import", "Restore backup", "Copy content", "Export")):
            row = QHBoxLayout()
            layout.addLayout(row)
            for action in actions:
                control = button(row, action, lambda checked=False, value=action: self.act(value))
                control.setEnabled(self.compatible or action in ("Copy content", "Export"))
        self.refresh()

    def refresh(self):
        name = self.selection.currentText()
        try:
            self.state.setText(self.rules.status(name))
            self.preview.setPlainText(self.rules.preview(name).decode("utf-8-sig"))
        except Exception as exc:
            self.preview.clear()
            self.state.setText(str(exc))

    def act(self, action):
        name = self.selection.currentText()
        try:
            if action == "Copy content":
                QApplication.clipboard().setText(self.preview.toPlainText())
                return
            if action == "Export":
                save_export(self, name + ".md", self.preview.toPlainText())
                return
            if action == "Install all":
                available = [item for item in NAMES if self.rules.status(item) == "Available"]
                if available and confirm(self, "Install these missing rules?\n" + ", ".join(available)):
                    for item in available:
                        self.rules.change(item, "install", lambda message: message == f"Install {item}.md in Continue?")
                if not available:
                    QMessageBox.information(self, self.windowTitle(), "All bundle names are already in use.")
                return
            content = None
            if action == "Edit":
                text = document(self, name, self.preview.toPlainText(), editable=True)
                if text is None:
                    return
                content = text.encode()
            if action in ("Import", "Restore backup"):
                folder = str(self.rules.backups) if action == "Restore backup" else ""
                pattern = f"{name}-*.md" if action == "Restore backup" else "*.md"
                path, _ = QFileDialog.getOpenFileName(self, label(action), folder, f"Markdown ({pattern})")
                if not path:
                    return
                with open(path, "rb") as file:
                    content = file.read(65537)
            operation = "import" if action == "Restore backup" else action.lower()
            self.rules.change(name, operation, lambda message: confirm(self, message), content)
        except Exception as exc:
            notice(self, exc)
        finally:
            self.refresh()


class AuthorDialog(WorkDialog):
    def __init__(self, parent):
        super().__init__(parent, label("Author Profile"))
        self.resize(610, 490)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.fields = {}
        profile = author.load_profile()
        for key in author.FIELDS:
            options = {"license": ["", *author.LICENSES], "language": ["", "EN", "PT-BR"],
                       "visibility": ["", "Public", "Private"]}.get(key)
            field = combo(options) if options else QLineEdit()
            if options:
                field.setCurrentIndex(max(0, field.findData(profile.get(key, ""))))
            else:
                field.setText(profile.get(key, ""))
            form.addRow(label(key.title()), field)
            self.fields[key] = field
        self.terms = QLabel()
        self.terms.setWordWrap(True)
        layout.addWidget(self.terms)
        self.fields["license"].currentIndexChanged.connect(self.license_hint)
        self.license_hint()
        button(layout, "Save private profile", self.save)
        button(layout, "Preview README sections", self.readme)
        button(layout, "Review / apply license…", self.license)
        button(layout, "Inspect local Git destination", self.git)

    def license_hint(self):
        identifier = self.fields["license"].currentData()
        self.terms.setText(author.LICENSES.get(identifier, "Choose a preferred license for future drafts."))

    def profile(self):
        return {key: field.currentData() if isinstance(field, QComboBox) else field.text()
                for key, field in self.fields.items()}

    def save(self):
        try:
            author.save_profile(self.profile())
            QMessageBox.information(self, self.windowTitle(), label("Private profile saved."))
        except (OSError, ValueError) as exc:
            notice(self, exc)

    def readme(self):
        profile = self.profile()
        value = author.readme_sections(profile, profile["license"])
        text = document(self, "README draft", value, editable=True)
        if text is not None and confirm(self, "Export this draft with the profile information shown?"):
            try:
                save_export(self, "readme-sections.md", text)
            except (OSError, ValueError) as exc:
                notice(self, exc)

    def license(self):
        identifier = self.fields["license"].currentData()
        if identifier in ("Custom", "Proprietary"):
            self.review_terms(identifier, "")
        elif identifier:
            def download():
                with httpx.Client(timeout=8) as client:
                    return author.license_text(identifier, client)
            self.work(download, lambda text: self.review_terms(identifier, text))

    def review_terms(self, identifier, text):
        standard = identifier not in ("Custom", "Proprietary")
        if identifier in ("MIT", "BSD-2-Clause", "BSD-3-Clause") and "<year>" in text:
            year, ok = QInputDialog.getText(self, "Copyright notice", "Copyright year or range")
            if not ok:
                return
            holder, ok = QInputDialog.getText(self, "Copyright notice", "Copyright holder")
            if not ok:
                return
            try:
                text = author.copyright_notice(text, year.strip(), holder.strip())
            except ValueError as exc:
                notice(self, exc)
                return
        reviewed = document(self, f"{identifier} license text", text, editable=not standard)
        approved_text = text if standard else reviewed
        if reviewed is None or not approved_text or not approved_text.strip():
            return
        folder = QFileDialog.getExistingDirectory(self, "Choose repository root")
        if not folder:
            return
        try:
            detail = author.git_details(folder)
            root = Path(folder).resolve()
            if Path(detail["root"]).resolve() != root:
                raise ValueError("Choose the Git repository root.")
            existing = detail["license_files"]
            if any(name.upper() != "LICENSE" for name in existing):
                raise ValueError("The repository already has a license file under another name. "
                                 "Review and resolve it before applying a new license.")
            target = safe_file(root / "LICENSE")
            expected = {"LICENSE": target.read_bytes() if target.exists() else None}
            updates = {"LICENSE": approved_text}
            if confirm(self, "Include a license section and badge in README.md?"):
                readme = safe_file(root / "README.md")
                expected["README.md"] = readme.read_bytes() if readme.exists() else None
                current = expected["README.md"].decode("utf-8-sig") if expected["README.md"] else ""
                # Profile information is exported separately after its own confirmation.
                profile = {"language": self.profile()["language"]}
                updates["README.md"] = author.license_readme(current, profile, identifier)
            requirements = root / "requirements.txt"
            warnings = author.dependency_notes(identifier, requirements) if requirements.is_file() else []
            if confirm(self, f"Apply {identifier} to {root}?\n"
                             f"Files: {', '.join(updates)}\n" + "\n".join(warnings)):
                author.apply_license(root, expected, updates)
        except Exception as exc:
            notice(self, exc)

    def git(self):
        def show(detail):
            document(self, "Git destination",
                     "\n".join(f"{key.replace('_', ' ').capitalize()} · {display(value)}"
                               for key, value in detail.items()))
        self.work(lambda: author.git_details(ROOT), show)
