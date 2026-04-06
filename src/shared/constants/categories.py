"""
Модуль: categories.py
Слой: shared.constants
Назначение: Константы категорий файлов, расширения, MIME-типы, функции категоризации
и форматирования размера/скорости.
ИСПРАВЛЕНО: Добавлены все необходимые словари включая MEDIA_CATEGORIES.
"""
from typing import Dict, Union, FrozenSet
from src.presentation.gui.theme import C

CATEGORY_PHOTO_VIDEO = "Фото и Видео"
CATEGORY_DOCUMENTS = "Документы"
CATEGORY_AUDIO = "Аудио и Музыка"
CATEGORY_ARCHIVES = "Архивы"
CATEGORY_INSTALLERS = "Программы"
CATEGORY_CODE = "Код"
CATEGORY_OTHER = "Прочее"

# ═══════════════════════════════════════════════════════════════
# МЕДИА КАТЕГОРИИ (для специальной обработки)
# ═══════════════════════════════════════════════════════════════
MEDIA_CATEGORIES = {CATEGORY_PHOTO_VIDEO}

# ═══════════════════════════════════════════════════════════════
# РАСШИРЕНИЯ ФАЙЛОВ
# ═══════════════════════════════════════════════════════════════
PHOTO_EXTENSIONS: FrozenSet[str] = frozenset({
    'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'tif', 'webp',
    'heic', 'heif', 'avif', 'ico', 'cr2', 'nef', 'arw', 'raf',
    'psd', 'svg', 'ai', 'eps', 'jp2', 'dng', 'orf', 'rw2', 'pef',
    'srw', 'x3f', 'erf', 'mrw', 'dcr', 'kdc', 'sr2', 'raw'
})

VIDEO_EXTENSIONS: FrozenSet[str] = frozenset({
    'mp4', 'avi', 'mkv', 'mov', 'wmv', 'flv', 'webm', 'm4v',
    '3gp', '3gpp', '3g2', '3gpp2', 'mts', 'm2ts', 'mxf', 'ts',
    'vob', 'mpeg', 'mpg', 'mpe', 'm2v', 'f4v', 'asf', 'rm',
    'rmvb', 'ogv', 'ogm', 'ogg', 'dv', 'swf', 'qt', 'divx',
    'xvid', 'hevc', 'h264', 'h265'
})

DOCUMENT_EXTENSIONS: FrozenSet[str] = frozenset({
    'txt', 'rtf', 'doc', 'docx', 'odt', 'xls', 'xlsx', 'ods',
    'ppt', 'pptx', 'odp', 'pdf', 'epub', 'fb2', 'md', 'csv',
    'xml', 'json', 'yaml', 'yml', 'log', 'wpd', 'wps', 'wri',
    'eml', 'msg', 'vcf', 'ics', 'chm', 'mobi', 'azw', 'azw3'
})

AUDIO_EXTENSIONS: FrozenSet[str] = frozenset({
    'mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a', 'opus', 'ape',
    'tta', 'alac', 'wma', 'ac3', 'dts', 'mp2', 'mp1', 'mpa',
    'ra', 'ram', 'mid', 'midi', 'mod', 's3m', 'xm', 'it', 'wv'
})

ARCHIVE_EXTENSIONS: FrozenSet[str] = frozenset({
    'zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz', 'zst',
    'iso', 'cab', 'arj', 'lz', 'lzma', 'deb', 'rpm', 'pkg',
    'tgz', 'tbz2', 'tlz', 'txz', 'lzh', 'lha', 'ace', 'arc'
})

INSTALLER_EXTENSIONS: FrozenSet[str] = frozenset({
    'exe', 'msi', 'apk', 'deb', 'rpm', 'dmg', 'pkg', 'appimage',
    'run', 'sh', 'bin', 'jar', 'air', 'msu', 'msp', 'crx', 'xpi'
})

CODE_EXTENSIONS: FrozenSet[str] = frozenset({
    'py', 'js', 'ts', 'html', 'css', 'java', 'cpp', 'c', 'h',
    'cs', 'go', 'rs', 'php', 'rb', 'swift', 'kt', 'kts', 'm',
    'mm', 'pl', 'r', 'sql', 'sh', 'bash', 'zsh', 'fish', 'ps1',
    'bat', 'cmd', 'lua', 'jl', 'dart', 'scala', 'clj', 'groovy',
    'vue', 'jsx', 'tsx', 'coffee', 'styl', 'scss', 'sass', 'less', 'ejs'
})

ALL_KNOWN_EXTENSIONS: FrozenSet[str] = frozenset().union(
    PHOTO_EXTENSIONS, VIDEO_EXTENSIONS, DOCUMENT_EXTENSIONS,
    AUDIO_EXTENSIONS, ARCHIVE_EXTENSIONS, INSTALLER_EXTENSIONS,
    CODE_EXTENSIONS
)

# ═══════════════════════════════════════════════════════════════
# MIME-ТИПЫ ДЛЯ КАТЕГОРИЗАЦИИ
# ═══════════════════════════════════════════════════════════════
MIME_TO_CATEGORY: Dict[str, str] = {
    'image/jpeg': CATEGORY_PHOTO_VIDEO,
    'image/png': CATEGORY_PHOTO_VIDEO,
    'image/gif': CATEGORY_PHOTO_VIDEO,
    'image/bmp': CATEGORY_PHOTO_VIDEO,
    'image/tiff': CATEGORY_PHOTO_VIDEO,
    'image/webp': CATEGORY_PHOTO_VIDEO,
    'image/heic': CATEGORY_PHOTO_VIDEO,
    'image/heif': CATEGORY_PHOTO_VIDEO,
    'image/avif': CATEGORY_PHOTO_VIDEO,
    'video/mp4': CATEGORY_PHOTO_VIDEO,
    'video/x-msvideo': CATEGORY_PHOTO_VIDEO,
    'video/x-matroska': CATEGORY_PHOTO_VIDEO,
    'video/quicktime': CATEGORY_PHOTO_VIDEO,
    'video/webm': CATEGORY_PHOTO_VIDEO,
    'text/plain': CATEGORY_DOCUMENTS,
    'text/rtf': CATEGORY_DOCUMENTS,
    'application/msword': CATEGORY_DOCUMENTS,
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': CATEGORY_DOCUMENTS,
    'application/vnd.ms-excel': CATEGORY_DOCUMENTS,
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': CATEGORY_DOCUMENTS,
    'application/vnd.ms-powerpoint': CATEGORY_DOCUMENTS,
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': CATEGORY_DOCUMENTS,
    'application/pdf': CATEGORY_DOCUMENTS,
    'audio/mpeg': CATEGORY_AUDIO,
    'audio/wav': CATEGORY_AUDIO,
    'audio/flac': CATEGORY_AUDIO,
    'audio/aac': CATEGORY_AUDIO,
    'audio/ogg': CATEGORY_AUDIO,
    'application/zip': CATEGORY_ARCHIVES,
    'application/x-rar-compressed': CATEGORY_ARCHIVES,
    'application/x-7z-compressed': CATEGORY_ARCHIVES,
    'application/x-tar': CATEGORY_ARCHIVES,
    'application/gzip': CATEGORY_ARCHIVES,
    'application/vnd.microsoft.portable-executable': CATEGORY_INSTALLERS,
    'application/x-msdownload': CATEGORY_INSTALLERS,
    'application/x-msi': CATEGORY_INSTALLERS,
    'text/x-python': CATEGORY_CODE,
    'text/javascript': CATEGORY_CODE,
    'text/html': CATEGORY_CODE,
    'text/css': CATEGORY_CODE,
}

# ═══════════════════════════════════════════════════════════════
# РАСШИРЕНИЯ ДЛЯ КАТЕГОРИЗАЦИИ (ПО РАСШИРЕНИЮ ФАЙЛА)
# ═══════════════════════════════════════════════════════════════
EXT_TO_CATEGORY: Dict[str, str] = {
    **{ext: CATEGORY_PHOTO_VIDEO for ext in PHOTO_EXTENSIONS},
    **{ext: CATEGORY_PHOTO_VIDEO for ext in VIDEO_EXTENSIONS},
    **{ext: CATEGORY_DOCUMENTS for ext in DOCUMENT_EXTENSIONS},
    **{ext: CATEGORY_AUDIO for ext in AUDIO_EXTENSIONS},
    **{ext: CATEGORY_ARCHIVES for ext in ARCHIVE_EXTENSIONS},
    **{ext: CATEGORY_INSTALLERS for ext in INSTALLER_EXTENSIONS},
    **{ext: CATEGORY_CODE for ext in CODE_EXTENSIONS},
}

# ═══════════════════════════════════════════════════════════════
# ПОДКАТЕГОРИИ
# ═══════════════════════════════════════════════════════════════
SUBCATEGORY_MAPPING: Dict[str, str] = {
    'image/jpeg': 'Фотографии',
    'image/png': 'Фотографии',
    'image/gif': 'Фотографии',
    'image/heic': 'Фотографии',
    'video/mp4': 'Видео',
    'video/x-msvideo': 'Видео',
    'text/plain': 'Текстовые документы',
    'application/msword': 'Текстовые документы',
    'application/vnd.ms-excel': 'Таблицы',
    'application/vnd.ms-powerpoint': 'Презентации',
    'application/pdf': 'PDF',
    'audio/mpeg': 'Музыка',
    'audio/wav': 'Музыка',
    'application/zip': 'Архивы',
    'application/x-rar-compressed': 'Архивы',
    'txt': 'Текстовые документы',
    'doc': 'Текстовые документы',
    'docx': 'Текстовые документы',
    'xls': 'Таблицы',
    'xlsx': 'Таблицы',
    'ppt': 'Презентации',
    'pptx': 'Презентации',
    'pdf': 'PDF',
    'jpg': 'Фотографии',
    'jpeg': 'Фотографии',
    'png': 'Фотографии',
    'mp4': 'Видео',
    'avi': 'Видео',
    'mkv': 'Видео',
    'mp3': 'Музыка',
    'wav': 'Музыка',
    'flac': 'Музыка',
    'zip': 'Архивы',
    'rar': 'Архивы',
    '7z': 'Архивы',
    'py': 'Исходный код',
    'js': 'Исходный код',
    'html': 'Веб',
    'css': 'Стили',
}

# ═══════════════════════════════════════════════════════════════
# ОБЪЕДИНЁННЫЙ МАППИНГ КАТЕГОРИЙ
# ═══════════════════════════════════════════════════════════════
CATEGORY_MAPPING: Dict[str, str] = {**MIME_TO_CATEGORY, **EXT_TO_CATEGORY}

# ═══════════════════════════════════════════════════════════════
# КАТЕГОРИИ С МЕТАДАННЫМИ
# ═══════════════════════════════════════════════════════════════
CATEGORIES = {
    CATEGORY_PHOTO_VIDEO: {
        "exts": PHOTO_EXTENSIONS.union(VIDEO_EXTENSIONS),
        "icon": "🖼",
        "color": C.LED_AMBER,
        "folder": "Фото и Видео",
        "desc": "Изображения и видео"
    },
    CATEGORY_DOCUMENTS: {
        "exts": DOCUMENT_EXTENSIONS,
        "icon": "📄",
        "color": C.LED_BLUE,
        "folder": "Документы",
        "desc": "Текст, таблицы, презентации"
    },
    CATEGORY_AUDIO: {
        "exts": AUDIO_EXTENSIONS,
        "icon": "🎵",
        "color": C.LED_PURPLE,
        "folder": "Аудио и Музыка",
        "desc": "Аудио всех форматов"
    },
    CATEGORY_ARCHIVES: {
        "exts": ARCHIVE_EXTENSIONS,
        "icon": "📦",
        "color": C.CU_BRIGHT,
        "folder": "Архивы",
        "desc": "Сжатые данные"
    },
    CATEGORY_INSTALLERS: {
        "exts": INSTALLER_EXTENSIONS,
        "icon": "⚙",
        "color": C.LED_LIME,
        "folder": "Программы",
        "desc": "Инсталляторы, скрипты"
    },
    CATEGORY_CODE: {
        "exts": CODE_EXTENSIONS,
        "icon": "💻",
        "color": C.LED_TEAL,
        "folder": "Код",
        "desc": "Исходный код, веб"
    },
    CATEGORY_OTHER: {
        "exts": set(),
        "icon": "📁",
        "color": C.TXT_DIM,
        "folder": "Прочее",
        "desc": "Нераспознанные файлы"
    },
}

# ═══════════════════════════════════════════════════════════════
# ФУНКЦИИ КАТЕГОРИЗАЦИИ
# ═══════════════════════════════════════════════════════════════
def categorize(ext: str) -> str:
    """Определяет категорию файла по расширению."""
    e = ext.lower().lstrip('.')
    if e in EXT_TO_CATEGORY:
        return EXT_TO_CATEGORY[e]
    for name, info in CATEGORIES.items():
        if e in info["exts"]:
            return name
    return CATEGORY_OTHER

def human_size(b: int) -> str:
    """Форматирует размер в человекочитаемый вид."""
    if b < 1024:
        return f"{b} Б"
    if b < 1024**2:
        return f"{b/1024:.1f} КБ"
    if b < 1024**3:
        return f"{b/1024**2:.0f} МБ"
    return f"{b/1024**3:.2f} ГБ"

def human_speed(bps: float) -> str:
    """Форматирует скорость в человекочитаемый вид."""
    if bps < 1024:
        return f"{bps:.0f} Б/с"
    if bps < 1024**2:
        return f"{bps/1024:.0f} КБ/с"
    return f"{bps/1024**2:.1f} МБ/с"
