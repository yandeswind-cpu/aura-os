"""Aura shell languages and user settings storage.

No GTK imports here: the panel, the menu and the settings window all read the
language from ~/.config/aura/settings.json through this module.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

DEFAULT_LANGUAGE = "ru"

# (code, native name, system locale)
LANGUAGES: tuple[tuple[str, str, str], ...] = (
    ("ru", "Русский", "ru_RU.UTF-8"),
    ("en", "English", "en_US.UTF-8"),
    ("de", "Deutsch", "de_DE.UTF-8"),
    ("fr", "Français", "fr_FR.UTF-8"),
)

LANGUAGE_CODES = tuple(code for code, _name, _locale in LANGUAGES)
LOCALES = {code: locale for code, _name, locale in LANGUAGES}

WEEKDAYS = {
    "ru": ("пн", "вт", "ср", "чт", "пт", "сб", "вс"),
    "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
    "de": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
    "fr": ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."),
}

MONTHS = {
    "ru": ("янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "de": ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
    "fr": ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."),
}

STRINGS: dict[str, dict[str, str]] = {
    "app_menu_tooltip": {
        "ru": "Меню приложений (Super или Super+Space)",
        "en": "Application menu (Super or Super+Space)",
        "de": "Anwendungsmenü (Super oder Super+Space)",
        "fr": "Menu des applications (Super ou Super+Espace)",
    },
    "panel_settings_tooltip": {
        "ru": "Настройки",
        "en": "Settings",
        "de": "Einstellungen",
        "fr": "Paramètres",
    },
    "panel_power_tooltip": {
        "ru": "Питание",
        "en": "Power",
        "de": "Energie",
        "fr": "Alimentation",
    },
    "power_off": {
        "ru": "Выключить",
        "en": "Power off",
        "de": "Ausschalten",
        "fr": "Éteindre",
    },
    "power_reboot": {
        "ru": "Перезагрузить",
        "en": "Reboot",
        "de": "Neu starten",
        "fr": "Redémarrer",
    },
    "net_wifi": {"ru": "Wi-Fi", "en": "Wi-Fi", "de": "Wi-Fi", "fr": "Wi-Fi"},
    "net_wired": {
        "ru": "Сеть",
        "en": "Network",
        "de": "Netzwerk",
        "fr": "Réseau",
    },
    "net_none": {
        "ru": "Нет сети",
        "en": "No network",
        "de": "Kein Netzwerk",
        "fr": "Pas de réseau",
    },
    "battery": {
        "ru": "Батарея %d%%",
        "en": "Battery %d%%",
        "de": "Akku %d%%",
        "fr": "Batterie %d%%",
    },
    "battery_charging": {
        "ru": "Батарея %d%% (зарядка)",
        "en": "Battery %d%% (charging)",
        "de": "Akku %d%% (lädt)",
        "fr": "Batterie %d%% (en charge)",
    },
    "pinned_tooltip": {
        "ru": "Запустить: %s",
        "en": "Open: %s",
        "de": "Öffnen: %s",
        "fr": "Ouvrir : %s",
    },
    "tray_sound_tooltip": {
        "ru": "Звук",
        "en": "Sound",
        "de": "Ton",
        "fr": "Son",
    },
    "tray_brightness_tooltip": {
        "ru": "Яркость",
        "en": "Brightness",
        "de": "Helligkeit",
        "fr": "Luminosité",
    },
    "tray_network_tooltip": {
        "ru": "Сеть: %s",
        "en": "Network: %s",
        "de": "Netzwerk: %s",
        "fr": "Réseau : %s",
    },
    "task_window": {
        "ru": "Окно",
        "en": "Window",
        "de": "Fenster",
        "fr": "Fenêtre",
    },
    "task_close_hint": {
        "ru": "Средняя кнопка — закрыть окно",
        "en": "Middle click — close window",
        "de": "Mittlere Taste — Fenster schließen",
        "fr": "Clic du milieu — fermer la fenêtre",
    },
    "menu_search_placeholder": {
        "ru": "Поиск приложений…",
        "en": "Search apps…",
        "de": "Anwendungen suchen…",
        "fr": "Rechercher des applications…",
    },
    "menu_hint": {
        "ru": "↑↓←→ — выбор · Enter — открыть · Esc — закрыть",
        "en": "↑↓←→ — select · Enter — open · Esc — close",
        "de": "↑↓←→ — wählen · Enter — öffnen · Esc — schließen",
        "fr": "↑↓←→ — choisir · Entrée — ouvrir · Échap — fermer",
    },
    "menu_empty": {
        "ru": "Ничего не найдено",
        "en": "Nothing found",
        "de": "Nichts gefunden",
        "fr": "Aucun résultat",
    },
    "settings_title": {
        "ru": "Настройки",
        "en": "Settings",
        "de": "Einstellungen",
        "fr": "Paramètres",
    },
    "settings_sound": {"ru": "Звук", "en": "Sound", "de": "Ton", "fr": "Son"},
    "settings_brightness": {
        "ru": "Яркость",
        "en": "Brightness",
        "de": "Helligkeit",
        "fr": "Luminosité",
    },
    "settings_wifi": {"ru": "Wi-Fi", "en": "Wi-Fi", "de": "Wi-Fi", "fr": "Wi-Fi"},
    "settings_language": {
        "ru": "Язык",
        "en": "Language",
        "de": "Sprache",
        "fr": "Langue",
    },
    "settings_sound_desc": {
        "ru": "Громкость и выключение звука.",
        "en": "Volume and mute.",
        "de": "Lautstärke und Stummschaltung.",
        "fr": "Volume et coupure du son.",
    },
    "sound_volume": {"ru": "Громкость", "en": "Volume", "de": "Lautstärke", "fr": "Volume"},
    "sound_mute": {
        "ru": "Выключить звук",
        "en": "Mute",
        "de": "Stummschalten",
        "fr": "Couper le son",
    },
    "sound_no_card": {
        "ru": "Звуковая карта не найдена. Звук в этой системе недоступен.",
        "en": "No sound card found. Sound is not available on this system.",
        "de": "Keine Soundkarte gefunden. Ton ist auf diesem System nicht verfügbar.",
        "fr": "Aucune carte son trouvée. Le son n'est pas disponible sur ce système.",
    },
    "sound_backend": {
        "ru": "Драйвер: %s",
        "en": "Driver: %s",
        "de": "Treiber: %s",
        "fr": "Pilote : %s",
    },
    "sound_fail": {
        "ru": "Не удалось изменить звук: %s",
        "en": "Could not change the sound: %s",
        "de": "Ton konnte nicht geändert werden: %s",
        "fr": "Impossible de modifier le son : %s",
    },
    "settings_bright_desc": {
        "ru": "Яркость экрана.",
        "en": "Screen brightness.",
        "de": "Bildschirmhelligkeit.",
        "fr": "Luminosité de l'écran.",
    },
    "bright_level": {"ru": "Уровень", "en": "Level", "de": "Stufe", "fr": "Niveau"},
    "bright_no_device": {
        "ru": "Яркость недоступна: в этой системе нет подсветки экрана (например, в QEMU или на внешнем мониторе).",
        "en": "Brightness is not available: this system has no screen backlight (for example in QEMU or on an external monitor).",
        "de": "Helligkeit ist nicht verfügbar: Dieses System hat keine Bildschirmhintergrundbeleuchtung (z. B. in QEMU oder an einem externen Monitor).",
        "fr": "La luminosité n'est pas disponible : ce système n'a pas de rétroéclairage d'écran (par exemple dans QEMU ou sur un écran externe).",
    },
    "bright_fail": {
        "ru": "Не удалось изменить яркость: %s",
        "en": "Could not change the brightness: %s",
        "de": "Helligkeit konnte nicht geändert werden: %s",
        "fr": "Impossible de modifier la luminosité : %s",
    },
    "settings_wifi_desc": {
        "ru": "Выбор сети Wi-Fi и подключение к ней.",
        "en": "Pick a Wi-Fi network and connect to it.",
        "de": "Wi-Fi-Netzwerk wählen und verbinden.",
        "fr": "Choisir un réseau Wi-Fi et s'y connecter.",
    },
    "wifi_refresh": {
        "ru": "Обновить",
        "en": "Refresh",
        "de": "Aktualisieren",
        "fr": "Actualiser",
    },
    "wifi_scanning": {
        "ru": "Поиск сетей…",
        "en": "Scanning networks…",
        "de": "Netzwerke werden gesucht…",
        "fr": "Recherche de réseaux…",
    },
    "wifi_no_nmcli": {
        "ru": "NetworkManager (nmcli) не установлен. Настройка Wi-Fi недоступна.",
        "en": "NetworkManager (nmcli) is not installed. Wi-Fi setup is not available.",
        "de": "NetworkManager (nmcli) ist nicht installiert. Wi-Fi-Einrichtung ist nicht verfügbar.",
        "fr": "NetworkManager (nmcli) n'est pas installé. La configuration Wi-Fi n'est pas disponible.",
    },
    "wifi_no_adapter": {
        "ru": "Wi-Fi-адаптер не найден.",
        "en": "No Wi-Fi adapter found.",
        "de": "Kein Wi-Fi-Adapter gefunden.",
        "fr": "Aucun adaptateur Wi-Fi trouvé.",
    },
    "wifi_radio_off": {
        "ru": "Wi-Fi выключен. Включите его, чтобы увидеть сети.",
        "en": "Wi-Fi is turned off. Turn it on to see networks.",
        "de": "Wi-Fi ist ausgeschaltet. Schalten Sie es ein, um Netzwerke zu sehen.",
        "fr": "Le Wi-Fi est désactivé. Activez-le pour voir les réseaux.",
    },
    "wifi_no_networks": {
        "ru": "Сети не найдены.",
        "en": "No networks found.",
        "de": "Keine Netzwerke gefunden.",
        "fr": "Aucun réseau trouvé.",
    },
    "wifi_scan_fail": {
        "ru": "Не удалось получить список сетей: %s",
        "en": "Could not get the network list: %s",
        "de": "Netzwerkliste konnte nicht abgerufen werden: %s",
        "fr": "Impossible d'obtenir la liste des réseaux : %s",
    },
    "wifi_connected": {
        "ru": "Подключено",
        "en": "Connected",
        "de": "Verbunden",
        "fr": "Connecté",
    },
    "wifi_signal": {
        "ru": "Сигнал %d%%",
        "en": "Signal %d%%",
        "de": "Signal %d%%",
        "fr": "Signal %d%%",
    },
    "wifi_open": {
        "ru": "Открытая сеть",
        "en": "Open network",
        "de": "Offenes Netzwerk",
        "fr": "Réseau ouvert",
    },
    "wifi_password_title": {
        "ru": "Сеть «%s»",
        "en": "Network “%s”",
        "de": "Netzwerk „%s“",
        "fr": "Réseau « %s »",
    },
    "wifi_password": {
        "ru": "Пароль",
        "en": "Password",
        "de": "Passwort",
        "fr": "Mot de passe",
    },
    "wifi_cancel": {
        "ru": "Отмена",
        "en": "Cancel",
        "de": "Abbrechen",
        "fr": "Annuler",
    },
    "wifi_connect": {
        "ru": "Подключиться",
        "en": "Connect",
        "de": "Verbinden",
        "fr": "Se connecter",
    },
    "wifi_connecting": {
        "ru": "Подключение к «%s»…",
        "en": "Connecting to “%s”…",
        "de": "Verbinden mit „%s“…",
        "fr": "Connexion à « %s »…",
    },
    "wifi_connect_ok": {
        "ru": "Подключено к «%s»",
        "en": "Connected to “%s”",
        "de": "Mit „%s“ verbunden",
        "fr": "Connecté à « %s »",
    },
    "wifi_connect_fail": {
        "ru": "Не удалось подключиться: %s",
        "en": "Could not connect: %s",
        "de": "Verbindung fehlgeschlagen: %s",
        "fr": "Échec de la connexion : %s",
    },
    "settings_lang_desc": {
        "ru": "Язык оболочки Aura и локаль системы.",
        "en": "Language of the Aura shell and the system locale.",
        "de": "Sprache der Aura-Oberfläche und System-Locale.",
        "fr": "Langue de l'interface Aura et locale du système.",
    },
    "lang_shell": {
        "ru": "Язык оболочки: %s",
        "en": "Shell language: %s",
        "de": "Sprache der Oberfläche: %s",
        "fr": "Langue de l'interface : %s",
    },
    "lang_system_locale": {
        "ru": "Локаль системы: %s",
        "en": "System locale: %s",
        "de": "System-Locale: %s",
        "fr": "Locale du système : %s",
    },
    "lang_note": {
        "ru": "Язык оболочки меняется сразу. Новую локаль программы получат после выхода из сеанса и входа снова.",
        "en": "The shell language changes at once. Programs get the new locale after you log out and log in again.",
        "de": "Die Sprache der Oberfläche ändert sich sofort. Programme erhalten die neue Locale nach dem Ab- und Anmelden.",
        "fr": "La langue de l'interface change tout de suite. Les programmes reçoivent la nouvelle locale après une déconnexion et une reconnexion.",
    },
    "lang_saved": {
        "ru": "Язык сохранён: %s · локаль системы: %s",
        "en": "Language saved: %s · system locale: %s",
        "de": "Sprache gespeichert: %s · System-Locale: %s",
        "fr": "Langue enregistrée : %s · locale du système : %s",
    },
    "lang_fail": {
        "ru": "Не удалось изменить локаль системы: %s",
        "en": "Could not change the system locale: %s",
        "de": "System-Locale konnte nicht geändert werden: %s",
        "fr": "Impossible de modifier la locale du système : %s",
    },
    "os_tagline": {
        "ru": "Aura OS %s",
        "en": "Aura OS %s",
        "de": "Aura OS %s",
        "fr": "Aura OS %s",
    },
}


def settings_path() -> Path:
    base = (
        os.environ.get("AURA_CONFIG_DIR")
        or os.environ.get("XDG_CONFIG_HOME")
        or str(Path.home() / ".config")
    )
    return Path(base) / "aura" / "settings.json"


def load_settings() -> dict:
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(data: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def normalize_language(code: str | None) -> str:
    return code if code in LANGUAGE_CODES else DEFAULT_LANGUAGE


def current_lang() -> str:
    return normalize_language(load_settings().get("language"))


def set_language(code: str) -> str:
    code = normalize_language(code)
    data = load_settings()
    data["language"] = code
    save_settings(data)
    return code


def language_name(code: str) -> str:
    for item_code, name, _locale in LANGUAGES:
        if item_code == code:
            return name
    return code


def locale_for(code: str) -> str:
    return LOCALES.get(normalize_language(code), LOCALES[DEFAULT_LANGUAGE])


def settings_mtime() -> float:
    try:
        return settings_path().stat().st_mtime
    except OSError:
        return 0.0


def t(key: str, lang: str | None = None, *args) -> str:
    """Translate a key. Extra args are applied with % formatting."""
    lang = normalize_language(lang if lang is not None else current_lang())
    entry = STRINGS.get(key)
    if entry is None:
        text = key
    else:
        text = entry.get(lang) or entry.get(DEFAULT_LANGUAGE) or key
    if args:
        try:
            return text % args
        except (TypeError, ValueError):
            return text
    return text


def clock_text(now: datetime, lang: str | None = None) -> str:
    lang = normalize_language(lang if lang is not None else current_lang())
    weekdays = WEEKDAYS.get(lang, WEEKDAYS[DEFAULT_LANGUAGE])
    months = MONTHS.get(lang, MONTHS[DEFAULT_LANGUAGE])
    return f"{weekdays[now.weekday()]}, {now.day} {months[now.month - 1]}  {now:%H:%M}"
