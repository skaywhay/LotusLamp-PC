from __future__ import annotations

from .protocol import BUILTIN_EFFECTS, MR_STAR_EFFECTS

LANGUAGES: dict[str, str] = {
    "ru": "Русский",
    "en": "English",
}

STRINGS: dict[str, dict[str, str]] = {
    "ru": {
        # Brand & Navigation
        "brand_sub": "Пульт ленты · v{version}",
        "nav_color": "Цвет",
        "nav_effects": "Эффекты",
        "nav_screen": "Экран",
        "nav_music": "Музыка",
        "nav_settings": "Настройки",
        # Sidebar BLE dock
        "ble_device": "Устройство BLE",
        "status_disconnected": "Не подключено",
        "btn_scan": "Поиск",
        "btn_connect": "Подключить",
        "btn_connecting": "Подключение",
        "btn_disconnect": "Отключить",
        # Top LED bar
        "power_on": "Включена",
        "power_off": "Выключена",
        "mode_color": "Цвет",
        "mode_ambilight": "Ambilight",
        "mode_music": "Музыка",
        "mode_off": "Выкл",
        # Color page
        "page_color": "Цвет",
        "color_studio": "Палитра",
        "white_temp": "Температура белого",
        "kelvin_2700": "2700K",
        "kelvin_4000": "4000K",
        "kelvin_6500": "6500K",
        "hex_label": "HEX",
        "copy_hex_tip": "Скопировать HEX",
        "copied_hex_tip": "Скопировано",
        "user_presets": "Мои пресеты",
        "btn_save_preset": "Сохранить",
        "preset_empty_hint": "Сохраните текущий цвет для быстрого доступа",
        "remove_preset_tip": "Удалить пресет",
        "quick_colors": "Быстрые цвета",
        "btn_palette": "Палитра",
        "color_dialog_title": "Выбор цвета",
        "channels_brightness": "Каналы и яркость",
        "red": "Красный",
        "green": "Зелёный",
        "blue": "Синий",
        "brightness": "Яркость",
        "preset_red": "Красный",
        "preset_orange": "Оранжевый",
        "preset_amber": "Янтарный",
        "preset_green": "Зелёный",
        "preset_cyan": "Бирюзовый",
        "preset_blue": "Синий",
        "preset_purple": "Фиолетовый",
        "preset_pink": "Розовый",
        "preset_warm_white": "Тёплый белый",
        "preset_cool_white": "Холодный белый",
        # Effects page
        "page_effects": "Эффекты",
        "anim_speed": "Скорость анимации",
        "speed": "Скорость",
        "builtin_modes": "Встроенные режимы",
        # Ambilight page
        "page_screen": "Экран",
        "screen_capture": "Захват экрана",
        "monitor": "Монитор",
        "monitor_fmt": "Монитор {index} ({width}x{height})",
        "monitor_fallback": "Монитор 1",
        "refresh_monitors_tip": "Обновить список мониторов",
        "capture_zone": "Зона захвата",
        "zone_edges": "Края экрана (классический Ambilight)",
        "zone_full": "Весь экран (без панели задач)",
        "zone_center": "Центр экрана (для фильмов и игр)",
        "start_ambilight": "Запустить Ambilight",
        "stop_ambilight": "Остановить Ambilight",
        "color_params": "Параметры цветопередачи",
        "fps": "Частота",
        "smoothing": "Плавность",
        "saturation": "Насыщенность",
        "min_brightness": "Мин. яркость",
        # Music page
        "page_music": "Музыка",
        "audio_capture": "Захват звука (окно или система)",
        "source": "Источник",
        "refresh_audio_tip": "Обновить список окон и аудиоустройств",
        "source_window_prefix": "Окно: {label}",
        "source_system_default": "Вся система (по умолчанию)",
        "source_system_prefix": "Система: {name}",
        "mode": "Режим",
        "audio_mode_kick_flash": "Ударный бит",
        "audio_mode_beat_color": "Смена цвета на бит",
        "audio_mode_bass_pulse": "Плавный бас",
        "audio_mode_spectrum": "Спектр RGB (Бас / Средние / Верха)",
        "audio_mode_club_strobe": "Клубный драйв (Кик + Хай-хэт)",
        "sensitivity": "Чувствительность",
        "reactivity": "Резкость",
        "fixed_brightness": "Постоянная яркость (не зависит от громкости)",
        "start_audio": "Запустить цветомузыку",
        "stop_audio": "Остановить цветомузыку",
        "analyzer": "Анализатор",
        "beat": "Бит",
        "bass": "Бас",
        "mid": "Средние",
        "treble": "Верха",
        # Settings page
        "page_settings": "Настройки",
        "conn_and_sys": "Подключение и система",
        "language": "Язык",
        "strip_protocol": "Протокол ленты",
        "proto_auto": "Автоопределение",
        "proto_lotus": "LotusLamp X / ELK-BLEDOM (7E…EF)",
        "proto_mr_star": "MR. Star / GATT--DEMO (BC…55)",
        "color_order": "Порядок цветов",
        "color_order_std": "{code} (стандарт)",
        "test_red_tip": "Проверить красный (255, 0, 0)",
        "test_green_tip": "Проверить зелёный (0, 255, 0)",
        "test_blue_tip": "Проверить синий (0, 0, 255)",
        "power_cmd": "Команда питания",
        "power_std": "Стандарт (7E 04 04)",
        "power_alt": "Альтернативный (7E 07 04)",
        "chk_auto_connect": "Автоподключение к последней ленте при запуске",
        "chk_tray": "Сворачивать в трей при закрытии окна",
        "chk_autostart": "Запускать вместе с Windows",
        "chk_updates": "Проверять обновления при запуске",
        "updates_card": "Обновления",
        "current_version": "Текущая версия: v{version}",
        "checking_updates": "Проверка обновлений…",
        "update_available_status": "Доступна v{latest} (установлена v{current})",
        "update_available_banner": "Доступно обновление LotusLamp X v{latest}",
        "update_up_to_date": "Версия v{version} — актуальна",
        "update_check_error": "Ошибка проверки: {err}",
        "btn_check": "Проверить",
        "btn_update": "Обновить",
        "btn_downloading": "Загрузка…",
        "btn_later": "Позже",
        "hotkeys_card": "Горячие клавиши",
        "hk_power": "Включить или выключить ленту",
        "hk_ambilight": "Запустить или остановить Ambilight",
        "hk_audio": "Запустить или остановить цветомузыку",
        "ble_note": (
            "Контроллер BLE поддерживает одно активное подключение одновременно. "
            "Перед подключением с ПК закройте приложение ленты на телефоне."
        ),
        # Tray & dialogs
        "tray_open": "Открыть окно",
        "tray_power": "Вкл / Выкл ленту",
        "tray_ambilight": "Ambilight",
        "tray_audio": "Цветомузыка",
        "tray_quit": "Выход",
        "tray_minimized_msg": "Свернуто в трей. Горячие клавиши продолжают работать.",
        "no_device_title": "Нет устройства",
        "no_device_msg": "Нажмите «Поиск» и выберите контроллер ленты в списке.",
    },
    "en": {
        # Brand & Navigation
        "brand_sub": "Strip Remote · v{version}",
        "nav_color": "Color",
        "nav_effects": "Effects",
        "nav_screen": "Screen",
        "nav_music": "Music",
        "nav_settings": "Settings",
        # Sidebar BLE dock
        "ble_device": "BLE device",
        "status_disconnected": "Disconnected",
        "btn_scan": "Scan",
        "btn_connect": "Connect",
        "btn_connecting": "Connecting",
        "btn_disconnect": "Disconnect",
        # Top LED bar
        "power_on": "On",
        "power_off": "Off",
        "mode_color": "Color",
        "mode_ambilight": "Ambilight",
        "mode_music": "Music",
        "mode_off": "Off",
        # Color page
        "page_color": "Color",
        "color_studio": "Color pad",
        "white_temp": "White temperature",
        "kelvin_2700": "2700K",
        "kelvin_4000": "4000K",
        "kelvin_6500": "6500K",
        "hex_label": "HEX",
        "copy_hex_tip": "Copy HEX",
        "copied_hex_tip": "Copied",
        "user_presets": "Saved presets",
        "btn_save_preset": "Save",
        "preset_empty_hint": "Save the current color for quick access",
        "remove_preset_tip": "Remove preset",
        "quick_colors": "Quick colors",
        "btn_palette": "Palette",
        "color_dialog_title": "Select color",
        "channels_brightness": "Channels & brightness",
        "red": "Red",
        "green": "Green",
        "blue": "Blue",
        "brightness": "Brightness",
        "preset_red": "Red",
        "preset_orange": "Orange",
        "preset_amber": "Amber",
        "preset_green": "Green",
        "preset_cyan": "Cyan",
        "preset_blue": "Blue",
        "preset_purple": "Purple",
        "preset_pink": "Pink",
        "preset_warm_white": "Warm white",
        "preset_cool_white": "Cool white",
        # Effects page
        "page_effects": "Effects",
        "anim_speed": "Animation speed",
        "speed": "Speed",
        "builtin_modes": "Built-in modes",
        # Ambilight page
        "page_screen": "Screen",
        "screen_capture": "Screen capture",
        "monitor": "Monitor",
        "monitor_fmt": "Monitor {index} ({width}x{height})",
        "monitor_fallback": "Monitor 1",
        "refresh_monitors_tip": "Refresh monitor list",
        "capture_zone": "Capture zone",
        "zone_edges": "Screen edges (classic Ambilight)",
        "zone_full": "Full screen (excluding taskbar)",
        "zone_center": "Screen center (movies & games)",
        "start_ambilight": "Start Ambilight",
        "stop_ambilight": "Stop Ambilight",
        "color_params": "Color tuning",
        "fps": "Frame rate",
        "smoothing": "Smoothing",
        "saturation": "Saturation",
        "min_brightness": "Min. brightness",
        # Music page
        "page_music": "Music",
        "audio_capture": "Audio capture (window or system)",
        "source": "Source",
        "refresh_audio_tip": "Refresh windows and audio devices",
        "source_window_prefix": "Window: {label}",
        "source_system_default": "Entire system (default)",
        "source_system_prefix": "System: {name}",
        "mode": "Mode",
        "audio_mode_kick_flash": "Beat flash",
        "audio_mode_beat_color": "Beat color switch",
        "audio_mode_bass_pulse": "Smooth bass",
        "audio_mode_spectrum": "RGB spectrum (Bass / Mid / Treble)",
        "audio_mode_club_strobe": "Club drive (Kick + Hi-Hat)",
        "sensitivity": "Sensitivity",
        "reactivity": "Reactivity",
        "fixed_brightness": "Fixed brightness (independent of volume)",
        "start_audio": "Start music sync",
        "stop_audio": "Stop music sync",
        "analyzer": "Analyzer",
        "beat": "Beat",
        "bass": "Bass",
        "mid": "Mid",
        "treble": "Treble",
        # Settings page
        "page_settings": "Settings",
        "conn_and_sys": "Connection & system",
        "language": "Language",
        "strip_protocol": "Strip protocol",
        "proto_auto": "Auto-detect",
        "proto_lotus": "LotusLamp X / ELK-BLEDOM (7E…EF)",
        "proto_mr_star": "MR. Star / GATT--DEMO (BC…55)",
        "color_order": "Color order",
        "color_order_std": "{code} (default)",
        "test_red_tip": "Test red (255, 0, 0)",
        "test_green_tip": "Test green (0, 255, 0)",
        "test_blue_tip": "Test blue (0, 0, 255)",
        "power_cmd": "Power command",
        "power_std": "Standard (7E 04 04)",
        "power_alt": "Alternative (7E 07 04)",
        "chk_auto_connect": "Auto-connect to last strip on startup",
        "chk_tray": "Minimize to tray when closing window",
        "chk_autostart": "Launch with Windows",
        "chk_updates": "Check for updates on startup",
        "updates_card": "Updates",
        "current_version": "Current version: v{version}",
        "checking_updates": "Checking for updates…",
        "update_available_status": "v{latest} available (installed v{current})",
        "update_available_banner": "LotusLamp X v{latest} update is available",
        "update_up_to_date": "v{version} is up to date",
        "update_check_error": "Check failed: {err}",
        "btn_check": "Check",
        "btn_update": "Update",
        "btn_downloading": "Downloading…",
        "btn_later": "Later",
        "hotkeys_card": "Global hotkeys",
        "hk_power": "Turn strip on or off",
        "hk_ambilight": "Start or stop Ambilight",
        "hk_audio": "Start or stop music sync",
        "ble_note": (
            "BLE controllers support only one active connection at a time. "
            "Close the strip's mobile app on your phone before connecting from PC."
        ),
        # Tray & dialogs
        "tray_open": "Open window",
        "tray_power": "Toggle strip power",
        "tray_ambilight": "Ambilight",
        "tray_audio": "Music sync",
        "tray_quit": "Quit",
        "tray_minimized_msg": "Minimized to tray. Global hotkeys remain active.",
        "no_device_title": "No device",
        "no_device_msg": "Click Scan and select your LED strip controller from the list.",
    },
}

LOTUS_EFFECTS_EN: dict[int, str] = {
    0x87: "3-Color Jump",
    0x88: "7-Color Jump",
    0x89: "3-Color Fade",
    0x8A: "7-Color Fade",
    0x8B: "Red Fade",
    0x8C: "Green Fade",
    0x8D: "Blue Fade",
    0x8E: "Yellow Fade",
    0x8F: "Cyan Fade",
    0x90: "Purple Fade",
    0x91: "White Fade",
    0x92: "Red-Green Crossfade",
    0x93: "Red-Blue Crossfade",
    0x94: "Green-Blue Crossfade",
    0x95: "7-Color Strobe",
    0x96: "Red Strobe",
    0x97: "Green Strobe",
    0x98: "Blue Strobe",
}

MR_STAR_EFFECTS_EN: dict[int, str] = {
    1: "Auto Cycle",
    2: "Symphony",
    3: "Color Energy",
    4: "Color Jump",
    7: "Rainbow Strobe",
    10: "Rainbow Gradient",
    26: "Flutter",
    29: "Color Shift",
    35: "Rainbow Open",
    45: "Rainbow Fade",
    46: "RGB Fade",
    48: "Red Fade",
    49: "Green Fade",
    50: "Blue Fade",
    53: "Purple Fade",
    54: "White Fade",
    55: "Running Rainbow",
    56: "Running RGB",
    76: "Rainbow Trail",
    84: "Running Red",
    86: "Running Blue",
    91: "Rainbow Lights",
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = STRINGS.get(lang, STRINGS["ru"])
    text = table.get(key, STRINGS["ru"].get(key, key))
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def get_localized_effects(proto: str, lang: str) -> list[tuple[str, int]]:
    base = MR_STAR_EFFECTS if proto == "mr_star" else BUILTIN_EFFECTS
    if lang != "en":
        return list(base.items())
    en_map = MR_STAR_EFFECTS_EN if proto == "mr_star" else LOTUS_EFFECTS_EN
    return [(en_map.get(mode_id, name), mode_id) for name, mode_id in base.items()]


def translate_ble_message(message: str, lang: str) -> str:
    if lang != "en" or not message:
        return message

    exact = {
        "Не подключено": "Disconnected",
        "Отключено": "Disconnected",
        "Сканирование Bluetooth LE...": "Scanning Bluetooth LE...",
        "Ошибка сканирования": "Scan error",
        "Соединение потеряно, переподключение...": "Connection lost, reconnecting...",
        "Отключено (не удалось переподключиться)": "Disconnected (reconnect failed)",
        "Несовместимое устройство": "Incompatible device",
        "Открыта страница релиза в браузере": "Opened release page in browser",
    }
    if message in exact:
        return exact[message]

    prefixes = [
        ("Подключено: ", "Connected: "),
        ("Найдено устройств: ", "Devices found: "),
        ("Ошибка сканирования BLE: ", "BLE scan error: "),
        ("Переподключение к ", "Reconnecting to "),
        ("Повтор подключения к ", "Retrying connection to "),
        ("Подключение к ", "Connecting to "),
        ("Не удалось подключиться к ", "Failed to connect to "),
        ("Ошибка захвата окна ", "Window capture error "),
        ("Ошибка захвата звука (WASAPI): ", "Audio capture error (WASAPI): "),
        ("Не удалось открыть браузер: ", "Failed to open browser: "),
    ]
    out = message
    for ru_p, en_p in prefixes:
        if out.startswith(ru_p):
            out = en_p + out[len(ru_p) :]
            break

    replacements = [
        ("лента не найдена в эфире (проверьте питание или закройте приложение на телефоне)", "strip not found (check power or close mobile app)"),
        ("таймаут ответа Bluetooth (возможно, лента занята телефоном)", "Bluetooth timeout (strip may be held by phone)"),
        ("Bluetooth на ПК выключен или недоступен", "PC Bluetooth is off or unavailable"),
    ]
    for ru_s, en_s in replacements:
        out = out.replace(ru_s, en_s)
    return out
