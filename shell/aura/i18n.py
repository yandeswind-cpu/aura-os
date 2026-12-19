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
PANEL_POSITIONS = ("top", "bottom", "left", "right")
DEFAULT_PANEL_POSITION = "top"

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
    "settings_panel": {
        "ru": "Панель",
        "en": "Panel",
        "de": "Leiste",
        "fr": "Barre",
    },
    "settings_panel_desc": {
        "ru": "Расположение панели задач на экране.",
        "en": "Position of the taskbar on the screen.",
        "de": "Position der Taskleiste auf dem Bildschirm.",
        "fr": "Position de la barre des tâches à l'écran.",
    },
    "panel_pos_top": {"ru": "Вверху", "en": "Top", "de": "Oben", "fr": "En haut"},
    "panel_pos_bottom": {"ru": "Внизу", "en": "Bottom", "de": "Unten", "fr": "En bas"},
    "panel_pos_left": {"ru": "Слева", "en": "Left", "de": "Links", "fr": "À gauche"},
    "panel_pos_right": {"ru": "Справа", "en": "Right", "de": "Rechts", "fr": "À droite"},
    "panel_pos_saved": {
        "ru": "Панель перемещена: %s",
        "en": "Panel moved: %s",
        "de": "Leiste verschoben: %s",
        "fr": "Barre déplacée : %s",
    },
    "panel_pos_note": {
        "ru": "Панель меняет положение сразу и запоминает выбор после перезапуска.",
        "en": "The panel moves at once and remembers the choice after a restart.",
        "de": "Die Leiste wechselt sofort die Position und merkt sich die Wahl nach einem Neustart.",
        "fr": "La barre change de place tout de suite et garde ce choix après un redémarrage.",
    },
    "files_title": {"ru": "Файлы", "en": "Files", "de": "Dateien", "fr": "Fichiers"},
    "files_subtitle": {
        "ru": "Файловый менеджер Aura",
        "en": "Aura file manager",
        "de": "Aura-Dateimanager",
        "fr": "Gestionnaire de fichiers Aura",
    },
    "files_back": {"ru": "Назад", "en": "Back", "de": "Zurück", "fr": "Retour"},
    "files_up": {
        "ru": "На уровень выше",
        "en": "Parent folder",
        "de": "Übergeordneter Ordner",
        "fr": "Dossier parent",
    },
    "files_home": {
        "ru": "Домашняя папка",
        "en": "Home folder",
        "de": "Persönlicher Ordner",
        "fr": "Dossier personnel",
    },
    "files_path_placeholder": {
        "ru": "Путь к папке",
        "en": "Folder path",
        "de": "Ordnerpfad",
        "fr": "Chemin du dossier",
    },
    "files_new_folder": {
        "ru": "Новая папка",
        "en": "New folder",
        "de": "Neuer Ordner",
        "fr": "Nouveau dossier",
    },
    "files_copy": {"ru": "Копировать", "en": "Copy", "de": "Kopieren", "fr": "Copier"},
    "files_move": {"ru": "Переместить", "en": "Move", "de": "Verschieben", "fr": "Déplacer"},
    "files_paste": {"ru": "Вставить", "en": "Paste", "de": "Einfügen", "fr": "Coller"},
    "files_delete": {"ru": "Удалить", "en": "Delete", "de": "Löschen", "fr": "Supprimer"},
    "files_close": {"ru": "Закрыть", "en": "Close", "de": "Schließen", "fr": "Fermer"},
    "files_cancel": {"ru": "Отмена", "en": "Cancel", "de": "Abbrechen", "fr": "Annuler"},
    "files_empty": {
        "ru": "Папка пуста",
        "en": "This folder is empty",
        "de": "Dieser Ordner ist leer",
        "fr": "Ce dossier est vide",
    },
    "files_items": {
        "ru": "Элементов: %d",
        "en": "Items: %d",
        "de": "Einträge: %d",
        "fr": "Éléments : %d",
    },
    "files_hint": {
        "ru": "Двойной клик — открыть · Ctrl+C/X/V — копировать/переместить/вставить · Del — удалить",
        "en": "Double click — open · Ctrl+C/X/V — copy/move/paste · Del — delete",
        "de": "Doppelklick — öffnen · Strg+C/X/V — kopieren/verschieben/einfügen · Entf — löschen",
        "fr": "Double-clic — ouvrir · Ctrl+C/X/V — copier/déplacer/coller · Suppr — supprimer",
    },
    "files_kind_dir": {"ru": "Папка", "en": "Folder", "de": "Ordner", "fr": "Dossier"},
    "files_kind_text": {"ru": "Текст", "en": "Text", "de": "Text", "fr": "Texte"},
    "files_kind_image": {
        "ru": "Изображение",
        "en": "Image",
        "de": "Bild",
        "fr": "Image",
    },
    "files_kind_file": {"ru": "Файл", "en": "File", "de": "Datei", "fr": "Fichier"},
    "files_copy_ready": {
        "ru": "Копировать: %s — откройте папку и нажмите «Вставить»",
        "en": "Copy: %s — open the folder and press “Paste”",
        "de": "Kopieren: %s — Ordner öffnen und „Einfügen“ drücken",
        "fr": "Copier : %s — ouvrez le dossier et appuyez sur « Coller »",
    },
    "files_move_ready": {
        "ru": "Переместить: %s — откройте папку и нажмите «Вставить»",
        "en": "Move: %s — open the folder and press “Paste”",
        "de": "Verschieben: %s — Ordner öffnen und „Einfügen“ drücken",
        "fr": "Déplacer : %s — ouvrez le dossier et appuyez sur « Coller »",
    },
    "files_copied": {
        "ru": "Скопировано: %s",
        "en": "Copied: %s",
        "de": "Kopiert: %s",
        "fr": "Copié : %s",
    },
    "files_moved": {
        "ru": "Перемещено: %s",
        "en": "Moved: %s",
        "de": "Verschoben: %s",
        "fr": "Déplacé : %s",
    },
    "files_deleted": {
        "ru": "Удалено: %s",
        "en": "Deleted: %s",
        "de": "Gelöscht: %s",
        "fr": "Supprimé : %s",
    },
    "files_created": {
        "ru": "Создана папка: %s",
        "en": "Folder created: %s",
        "de": "Ordner erstellt: %s",
        "fr": "Dossier créé : %s",
    },
    "files_create_title": {
        "ru": "Новая папка",
        "en": "New folder",
        "de": "Neuer Ordner",
        "fr": "Nouveau dossier",
    },
    "files_create_hint": {
        "ru": "Имя папки",
        "en": "Folder name",
        "de": "Ordnername",
        "fr": "Nom du dossier",
    },
    "files_create_confirm": {
        "ru": "Создать",
        "en": "Create",
        "de": "Erstellen",
        "fr": "Créer",
    },
    "files_new_folder_default": {
        "ru": "Новая папка",
        "en": "New folder",
        "de": "Neuer Ordner",
        "fr": "Nouveau dossier",
    },
    "files_delete_title": {
        "ru": "Удалить «%s»?",
        "en": "Delete “%s”?",
        "de": "„%s“ löschen?",
        "fr": "Supprimer « %s » ?",
    },
    "files_delete_body_dir": {
        "ru": "Папка и всё её содержимое будут удалены без возможности возврата.",
        "en": "The folder and everything in it will be deleted permanently.",
        "de": "Der Ordner und sein gesamter Inhalt werden endgültig gelöscht.",
        "fr": "Le dossier et tout son contenu seront supprimés définitivement.",
    },
    "files_delete_body_file": {
        "ru": "Файл будет удалён без возможности возврата.",
        "en": "The file will be deleted permanently.",
        "de": "Die Datei wird endgültig gelöscht.",
        "fr": "Le fichier sera supprimé définitivement.",
    },
    "files_image_viewer_title": {
        "ru": "%s — просмотр",
        "en": "%s — image viewer",
        "de": "%s — Bildbetrachter",
        "fr": "%s — visionneuse",
    },
    "files_no_dir": {
        "ru": "Папка не найдена: %s",
        "en": "Folder not found: %s",
        "de": "Ordner nicht gefunden: %s",
        "fr": "Dossier introuvable : %s",
    },
    "files_open_fail": {
        "ru": "Не удалось открыть: %s",
        "en": "Could not open: %s",
        "de": "Konnte nicht öffnen: %s",
        "fr": "Impossible d'ouvrir : %s",
    },
    "files_err_select": {
        "ru": "Сначала выберите файл или папку.",
        "en": "Select a file or folder first.",
        "de": "Wählen Sie zuerst eine Datei oder einen Ordner.",
        "fr": "Choisissez d'abord un fichier ou un dossier.",
    },
    "files_err_clipboard": {
        "ru": "Буфер пуст: сначала нажмите «Копировать» или «Переместить».",
        "en": "Clipboard is empty: press “Copy” or “Move” first.",
        "de": "Zwischenablage ist leer: zuerst „Kopieren“ oder „Verschieben“ drücken.",
        "fr": "Le presse-papiers est vide : appuyez d'abord sur « Copier » ou « Déplacer ».",
    },
    "files_err_exists": {
        "ru": "Уже существует: %s",
        "en": "Already exists: %s",
        "de": "Existiert bereits: %s",
        "fr": "Existe déjà : %s",
    },
    "files_err_name": {
        "ru": "Недопустимое имя: %s",
        "en": "Invalid name: %s",
        "de": "Ungültiger Name: %s",
        "fr": "Nom invalide : %s",
    },
    "files_err_same": {
        "ru": "Источник и назначение совпадают: %s",
        "en": "Source and destination are the same: %s",
        "de": "Quelle und Ziel sind gleich: %s",
        "fr": "La source et la destination sont les mêmes : %s",
    },
    "files_err_inside": {
        "ru": "Нельзя поместить папку внутрь самой себя: %s",
        "en": "Cannot put a folder inside itself: %s",
        "de": "Ein Ordner kann nicht in sich selbst verschoben werden: %s",
        "fr": "Impossible de placer un dossier dans lui-même : %s",
    },
    "files_err_missing": {
        "ru": "Не найдено: %s",
        "en": "Not found: %s",
        "de": "Nicht gefunden: %s",
        "fr": "Introuvable : %s",
    },
    "files_err_os": {
        "ru": "Ошибка файловой системы: %s",
        "en": "File system error: %s",
        "de": "Dateisystemfehler: %s",
        "fr": "Erreur du système de fichiers : %s",
    },
    "welcome_step": {
        "ru": "Шаг %d из %d",
        "en": "Step %d of %d",
        "de": "Schritt %d von %d",
        "fr": "Étape %d sur %d",
    },
    "welcome_done_step": {
        "ru": "Готово",
        "en": "Done",
        "de": "Fertig",
        "fr": "Terminé",
    },
    "welcome_lang_title": {
        "ru": "Добро пожаловать в Aura OS",
        "en": "Welcome to Aura OS",
        "de": "Willkommen bei Aura OS",
        "fr": "Bienvenue dans Aura OS",
    },
    "welcome_lang_desc": {
        "ru": "Выберите язык системы. Его можно изменить позже в «Настройках».",
        "en": "Choose the system language. You can change it later in Settings.",
        "de": "Wählen Sie die Systemsprache. Sie können sie später in den Einstellungen ändern.",
        "fr": "Choisissez la langue du système. Vous pourrez la changer plus tard dans les Paramètres.",
    },
    "welcome_user_title": {
        "ru": "Как вас зовут?",
        "en": "What is your name?",
        "de": "Wie heißen Sie?",
        "fr": "Comment vous appelez-vous ?",
    },
    "welcome_user_desc": {
        "ru": "Введите имя пользователя. Оно нужно для входа в систему.",
        "en": "Enter a user name. You need it to log in to the system.",
        "de": "Geben Sie einen Benutzernamen ein. Sie brauchen ihn für die Anmeldung.",
        "fr": "Saisissez un nom d'utilisateur. Il sert à vous connecter au système.",
    },
    "welcome_user_label": {
        "ru": "Имя пользователя",
        "en": "User name",
        "de": "Benutzername",
        "fr": "Nom d'utilisateur",
    },
    "welcome_user_placeholder": {
        "ru": "Например, anna",
        "en": "For example, anna",
        "de": "Zum Beispiel anna",
        "fr": "Par exemple, anna",
    },
    "welcome_user_hint": {
        "ru": "Латинские буквы, цифры, «_» и «-».",
        "en": "Latin letters, digits, “_” and “-”.",
        "de": "Lateinische Buchstaben, Ziffern, „_“ und „-“.",
        "fr": "Lettres latines, chiffres, « _ » et « - ».",
    },
    "welcome_home_preview": {
        "ru": "Домашняя папка: /home/%s",
        "en": "Home folder: /home/%s",
        "de": "Persönlicher Ordner: /home/%s",
        "fr": "Dossier personnel : /home/%s",
    },
    "welcome_password_title": {
        "ru": "Придумайте пароль",
        "en": "Create a password",
        "de": "Passwort erstellen",
        "fr": "Créez un mot de passe",
    },
    "welcome_password_desc": {
        "ru": "Пароль нужен для входа в систему и для команд с правами администратора.",
        "en": "You need the password to log in and for administrator commands.",
        "de": "Das Passwort brauchen Sie für die Anmeldung und für Administratorbefehle.",
        "fr": "Le mot de passe sert à vous connecter et pour les commandes d'administration.",
    },
    "welcome_password_label": {
        "ru": "Пароль",
        "en": "Password",
        "de": "Passwort",
        "fr": "Mot de passe",
    },
    "welcome_password_repeat": {
        "ru": "Повторите пароль",
        "en": "Repeat password",
        "de": "Passwort wiederholen",
        "fr": "Répétez le mot de passe",
    },
    "welcome_password_hint": {
        "ru": "Не короче 4 символов.",
        "en": "At least 4 characters.",
        "de": "Mindestens 4 Zeichen.",
        "fr": "Au moins 4 caractères.",
    },
    "welcome_back": {"ru": "Назад", "en": "Back", "de": "Zurück", "fr": "Retour"},
    "welcome_next": {"ru": "Далее", "en": "Next", "de": "Weiter", "fr": "Suivant"},
    "welcome_finish": {
        "ru": "Создать пользователя",
        "en": "Create user",
        "de": "Benutzer erstellen",
        "fr": "Créer l'utilisateur",
    },
    "welcome_applying": {
        "ru": "Сохраняем настройки…",
        "en": "Saving settings…",
        "de": "Einstellungen werden gespeichert…",
        "fr": "Enregistrement des paramètres…",
    },
    "welcome_enter": {
        "ru": "Войти в Aura",
        "en": "Enter Aura",
        "de": "Aura starten",
        "fr": "Entrer dans Aura",
    },
    "welcome_done_title": {
        "ru": "Всё готово, %s!",
        "en": "All set, %s!",
        "de": "Alles bereit, %s!",
        "fr": "Tout est prêt, %s !",
    },
    "welcome_done_desc": {
        "ru": "Имя пользователя: %s\nЯзык: %s\nПароль сохранён. Сейчас откроется рабочий стол Aura.",
        "en": "User name: %s\nLanguage: %s\nPassword saved. The Aura desktop will open now.",
        "de": "Benutzername: %s\nSprache: %s\nPasswort gespeichert. Der Aura-Desktop wird jetzt geöffnet.",
        "fr": "Nom d'utilisateur : %s\nLangue : %s\nMot de passe enregistré. Le bureau Aura va s'ouvrir.",
    },
    "welcome_done_note": {
        "ru": "Пароль и имя пользователя уже действуют в системе.",
        "en": "Your password and user name are now active in the system.",
        "de": "Passwort und Benutzername sind jetzt im System aktiv.",
        "fr": "Votre mot de passe et votre nom d'utilisateur sont maintenant actifs dans le système.",
    },
    "welcome_err_name": {
        "ru": "Имя может содержать только латинские буквы, цифры, «_» и «-» и начинаться с буквы или «_».",
        "en": "The name can contain only Latin letters, digits, “_” and “-” and must start with a letter or “_”.",
        "de": "Der Name darf nur lateinische Buchstaben, Ziffern, „_“ und „-“ enthalten und muss mit einem Buchstaben oder „_“ beginnen.",
        "fr": "Le nom ne peut contenir que des lettres latines, des chiffres, « _ » et « - » et doit commencer par une lettre ou « _ ».",
    },
    "welcome_err_name_taken": {
        "ru": "Это имя уже занято. Выберите другое.",
        "en": "This name is already taken. Choose another one.",
        "de": "Dieser Name ist schon vergeben. Wählen Sie einen anderen.",
        "fr": "Ce nom est déjà pris. Choisissez-en un autre.",
    },
    "welcome_err_password_short": {
        "ru": "Пароль слишком короткий: нужно не меньше 4 символов.",
        "en": "The password is too short: use at least 4 characters.",
        "de": "Das Passwort ist zu kurz: mindestens 4 Zeichen.",
        "fr": "Le mot de passe est trop court : au moins 4 caractères.",
    },
    "welcome_err_password_mismatch": {
        "ru": "Пароли не совпадают.",
        "en": "The passwords do not match.",
        "de": "Die Passwörter stimmen nicht überein.",
        "fr": "Les mots de passe ne correspondent pas.",
    },
    "welcome_apply_fail": {
        "ru": "Не удалось сохранить настройки: %s",
        "en": "Could not save the settings: %s",
        "de": "Einstellungen konnten nicht gespeichert werden: %s",
        "fr": "Impossible d'enregistrer les paramètres : %s",
    },
    "welcome_err_setup_done": {
        "ru": "Настройка уже выполнена. Перезагрузите систему.",
        "en": "Setup is already complete. Restart the system.",
        "de": "Die Einrichtung ist schon abgeschlossen. Starten Sie das System neu.",
        "fr": "La configuration est déjà terminée. Redémarrez le système.",
    },
    "welcome_err_unknown": {
        "ru": "неизвестная ошибка",
        "en": "unknown error",
        "de": "unbekannter Fehler",
        "fr": "erreur inconnue",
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


def normalize_panel_position(position: str | None) -> str:
    return position if position in PANEL_POSITIONS else DEFAULT_PANEL_POSITION


def current_panel_position() -> str:
    return normalize_panel_position(load_settings().get("panel_position"))


def set_panel_position(position: str) -> str:
    position = normalize_panel_position(position)
    data = load_settings()
    data["panel_position"] = position
    save_settings(data)
    return position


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


def clock_short_text(now: datetime) -> str:
    return f"{now:%H:%M}"
