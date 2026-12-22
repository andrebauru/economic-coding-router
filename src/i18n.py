"""Shared desktop translation catalog and locale preference."""
import json
import os
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

LANGUAGES = {"en-US": "English", "ja-JP": "日本語", "pt-BR": "Português (Brasil)"}
DEFAULT = "en-US"
from storage import ROOT

RESOURCE = ROOT / "resources" / "i18n"
language = DEFAULT
qt_translator = None


def supported(value):
    prefix = value.lower().replace("_", "-").split("-")[0]
    return next((locale for locale in LANGUAGES if locale.lower().startswith(prefix + "-")), DEFAULT)


def set_language(value):
    global language, qt_translator
    language = supported(value)
    locale = QLocale(language.replace("-", "_"))
    QLocale.setDefault(locale)
    app = QCoreApplication.instance()
    if app is None:
        return
    if qt_translator is not None:
        app.removeTranslator(qt_translator)
        qt_translator.deleteLater()
    qt_translator = QTranslator(app)
    directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if qt_translator.load(locale, "qtbase", "_", directory):
        app.installTranslator(qt_translator)


def initial_language(preference):
    return supported(preference or os.getenv("ECR_UI_LANGUAGE") or QLocale.system().name())


@lru_cache
def catalog(locale):
    try:
        return json.loads((RESOURCE / locale / "desktop.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tr(key):
    return catalog(language).get(key, catalog(DEFAULT).get(key, key))
