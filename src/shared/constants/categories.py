"""
Модуль: categories.py
Слой: shared.constants
Назначение: Константы категорий файлов, расширения, MIME-типы, правила редких и
           составных форматов, подкатегории и утилиты форматирования.
"""
from typing import Dict, FrozenSet, List, Tuple

CATEGORY_PHOTO_VIDEO = "Фото и Видео"
CATEGORY_DOCUMENTS = "Документы"
CATEGORY_AUDIO = "Аудио и Музыка"
CATEGORY_ARCHIVES = "Архивы"
CATEGORY_INSTALLERS = "Программы"
CATEGORY_CODE = "Код"
CATEGORY_OTHER = "Прочее"

MEDIA_CATEGORIES: FrozenSet[str] = frozenset({CATEGORY_PHOTO_VIDEO})

# ═══════════════════════════════════════════════════════════════
# ФОТО, ВИДЕО, ДОКУМЕНТЫ, 3D/CAD, ДИЗАЙН, АУДИО, АРХИВЫ, КОД
# ═══════════════════════════════════════════════════════════════
_RASTER_PHOTO_EXTS: FrozenSet[str] = frozenset({
    'jpg', 'jpeg', 'jpe', 'jfif', 'png', 'apng', 'gif', 'bmp', 'dib',
    'tiff', 'tif', 'webp', 'heic', 'heif', 'avif', 'jxl', 'ico', 'icns',
    'cur', 'ani', 'qoi', 'bpg', 'flif', 'fpx', 'jp2', 'j2k', 'jpx',
    'tga', 'pcx', 'dds', 'hdr', 'exr', 'pbm', 'pgm', 'ppm', 'pnm',
})

_RAW_PHOTO_EXTS: FrozenSet[str] = frozenset({
    'cr2', 'cr3', 'crw', 'nef', 'nrw', 'arw', 'srf', 'sr2', 'raf', 'raw',
    'rw2', 'rwl', 'dng', 'orf', 'x3f', 'erf', 'pef', 'srw', 'mrw', 'dcr',
    'kdc', '3fr', 'mos', 'iiq',
})

_VECTOR_LIGHT_EXTS: FrozenSet[str] = frozenset({
    'psd', 'psb', 'xcf', 'svg', 'svgz', 'ai', 'eps', 'cdr', 'sketch', 'wmf', 'emf',
})

PHOTO_EXTENSIONS: FrozenSet[str] = _RASTER_PHOTO_EXTS | _RAW_PHOTO_EXTS | _VECTOR_LIGHT_EXTS

VIDEO_EXTENSIONS: FrozenSet[str] = frozenset({
    'mp4', 'm4v', 'mp4v', 'avi', 'mkv', 'mk3d', 'mov', 'qt', 'wmv',
    'flv', 'f4v', 'webm', '3gp', '3gpp', '3g2', '3gpp2', 'mts', 'm2ts',
    'm2t', 'mxf', 'ts', 'vob', 'mpeg', 'mpg', 'mpe', 'm1v', 'm2v',
    'asf', 'rm', 'rmvb', 'ogv', 'ogm', 'dv', 'swf', 'divx', 'xvid',
    'hevc', 'h264', 'h265', 'av1', 'tod', 'mjpeg', 'mjpg',
    'braw', 'r3d', 'ari', 'prores', 'gifv', 'insv', 'insp', 'lrf',
    'wtv', 'dvr-ms', 'y4m', 'ivf', 'nut', 'ifo', 'bup',
})

_TEXT_DOC_EXTS: FrozenSet[str] = frozenset({
    'txt', 'text', 'rtf', 'doc', 'docx', 'docm', 'dot', 'dotx', 'odt', 'fodt',
    'pages', 'md', 'markdown', 'rst', 'adoc', 'tex', 'latex', 'bib',
    'wpd', 'wps', 'wri', 'abw', 'sxw', 'one', 'onetoc2', 'pub', 'eml', 'msg',
    'vcf', 'ics', 'chm', 'log', 'ini', 'cfg', 'conf',
})
_TABLE_EXTS: FrozenSet[str] = frozenset({
    'xls', 'xlsx', 'xlsm', 'xlsb', 'ods', 'fods', 'sxc', 'numbers', 'csv', 'tsv',
})
_PRESENTATION_EXTS: FrozenSet[str] = frozenset({
    'ppt', 'pptx', 'pptm', 'pps', 'ppsx', 'odp', 'fodp', 'sxi', 'odg', 'odf', 'key',
    'vsd', 'vsdx', 'mpp',
})
_PDF_EBOOK_EXTS: FrozenSet[str] = frozenset({
    'pdf', 'xps', 'oxps', 'djvu', 'epub', 'fb2', 'fb2.zip', 'mobi', 'azw',
    'azw3', 'azw4', 'kfx', 'cbr', 'cbz', 'cb7', 'cbt', 'lit', 'pdb', 'opf', 'ncx', 'acsm',
})
_DESIGN_EXTS: FrozenSet[str] = frozenset({
    'fig', 'xd', 'afphoto', 'afdesign', 'afpub', 'kra', 'clip', 'procreate',
    'ase', 'aseprite', 'indd', 'idml',
})
_3D_CAD_EXTS: FrozenSet[str] = frozenset({
    'blend', 'blend1', 'fbx', 'obj', 'mtl', 'stl', '3ds', 'dae', 'gltf', 'glb',
    'usd', 'usda', 'usdc', 'usdz', 'abc', 'ply', 'step', 'stp', 'iges', 'igs',
    'dwg', 'dxf', 'skp', 'c4d', 'max', 'ma', 'mb', 'zpr', 'ztl', '3mf',
    'fcstd', 'sldprt', 'sldasm',
})
_FONT_EXTS: FrozenSet[str] = frozenset({'ttf', 'otf', 'woff', 'woff2', 'fon', 'eot'})
_DB_EXTS: FrozenSet[str] = frozenset({
    'sqlite', 'sqlite3', 'db', 'mdb', 'accdb', 'dbf', 'parquet', 'feather', 'avro', 'sav', 'dta',
})
_SUBTITLE_EXTS: FrozenSet[str] = frozenset({'srt', 'ass', 'ssa', 'vtt', 'sub', 'idx'})
_PROJECT_EXTS: FrozenSet[str] = frozenset({'prproj', 'aep', 'drp', 'veg', 'kdenlive'})
_SECURITY_OTHER_DOC_EXTS: FrozenSet[str] = frozenset({
    'xml', 'json', 'yaml', 'yml', 'toml', 'p7s', 'sig', 'cer', 'crt', 'pem', 'pfx', 'p12', 'torrent',
})

DOCUMENT_EXTENSIONS: FrozenSet[str] = (
    _TEXT_DOC_EXTS | _TABLE_EXTS | _PRESENTATION_EXTS | _PDF_EBOOK_EXTS
    | _DESIGN_EXTS | _3D_CAD_EXTS | _FONT_EXTS | _DB_EXTS
    | _SUBTITLE_EXTS | _PROJECT_EXTS | _SECURITY_OTHER_DOC_EXTS
)

_MUSIC_AUDIO_EXTS: FrozenSet[str] = frozenset({
    'mp3', 'wav', 'flac', 'aac', 'ogg', 'oga', 'm4a', 'm4b', 'm4p',
    'm4r', 'opus', 'ape', 'tta', 'alac', 'wma', 'ac3', 'eac3', 'dts', 'ac4',
    'mp2', 'mp1', 'mpa', 'ra', 'ram', 'wv', 'aiff', 'aif', 'aifc', 'caf', 'au',
    'snd', 'spx', 'tak', 'shn', 'dsf', 'dff', 'mka', 'weba', 'amr', 'awb',
    'gsm', 'voc', '8svx', 'mpc', 'ofr', 'ofs',
})
_DAW_MIDI_EXTS: FrozenSet[str] = frozenset({
    'mid', 'midi', 'rmi', 'kar', 'mod', 's3m', 'xm', 'it',
    'flp', 'als', 'logicx', 'ptx', 'rpp', 'cpr', 'aup', 'aup3',
    'sf2', 'sfz', 'nki', 'vst', 'vst3', 'gp', 'gp5', 'gpx', 'musicxml', 'mxl',
    'm3u', 'm3u8', 'pls', 'cue',
})
AUDIO_EXTENSIONS: FrozenSet[str] = _MUSIC_AUDIO_EXTS | _DAW_MIDI_EXTS

_DISK_IMAGE_EXTS: FrozenSet[str] = frozenset({
    'iso', 'img', 'nrg', 'mdf', 'mds', 'ccd', 'isz', 'daa', 'uif',
    'vhd', 'vhdx', 'vmdk', 'vdi', 'qcow2', 'ova', 'ovf', 'wim', 'esd',
})
ARCHIVE_EXTENSIONS: FrozenSet[str] = _DISK_IMAGE_EXTS | frozenset({
    'zip', 'zipx', 'rar', 'rar5', 'r00', 'r01', 'z01', '7z', 'tar',
    'gz', 'bz2', 'bz', 'tbz', 'taz', 'xz', 'zst', 'lz4', 'br',
    'cab', 'arj', 'lz', 'lzma', 'lzo', 'cpio',
    'tgz', 'tbz2', 'tlz', 'txz', 'tzst', 'tar.gz', 'tar.bz2', 'tar.xz', 'tar.zst',
    'lzh', 'lha', 'ace', 'arc', 'zoo', 'nupkg', 'whl', 'egg', 'gem', 'vsix',
})

_ROM_FW_EXTS: FrozenSet[str] = frozenset({
    'hex', 'elf', 'uf2', 'rom', 'nes', 'sfc', 'smc', 'gba', 'nds',
    'nsp', 'xci', 'cia', 'wad', 'pk3', 'pak', 'vpk',
})
INSTALLER_EXTENSIONS: FrozenSet[str] = _ROM_FW_EXTS | frozenset({
    'exe', 'msi', 'apk', 'aab', 'xapk', 'ipa', 'deb', 'rpm', 'dmg',
    'pkg', 'appimage', 'snap', 'flatpak', 'run', 'jar', 'war', 'air',
    'msu', 'msp', 'msix', 'appx', 'crx', 'xpi', 'sys', 'dll',
    'scr', 'cpl', 'ocx', 'drv', 'so', 'dylib', 'lib', 'lnk', 'url',
})

_WEB_EXTS: FrozenSet[str] = frozenset({
    'html', 'htm', 'xhtml', 'vue', 'svelte', 'astro', 'ejs', 'twig', 'pug',
})
_STYLE_EXTS: FrozenSet[str] = frozenset({'css', 'scss', 'sass', 'less', 'styl', 'qss'})
_CONFIG_CODE_EXTS: FrozenSet[str] = frozenset({
    'env', 'gitignore', 'dockerignore', 'editorconfig', 'lock',
    'cmake', 'mk', 'ninja', 'bzl', 'bazel', 'ui', 'qrc', 'resx',
    'csproj', 'sln', 'vcxproj', 'pbxproj', 'plist', 'reg', 'inf', 'desktop', 'service',
})
CODE_EXTENSIONS: FrozenSet[str] = _WEB_EXTS | _STYLE_EXTS | _CONFIG_CODE_EXTS | frozenset({
    'py', 'pyw', 'pyi', 'pyx', 'js', 'mjs', 'cjs', 'ts', 'tsx', 'jsx', 'd.ts',
    'java', 'cpp', 'cc', 'cxx', 'c', 'h', 'hpp', 'hxx', 'cs', 'go',
    'rs', 'php', 'phtml', 'rb', 'swift', 'kt', 'kts', 'm', 'mm', 'pl',
    'pm', 'r', 'rmd', 'sql', 'sh', 'bash', 'zsh', 'fish', 'ps1', 'psm1',
    'psd1', 'bat', 'cmd', 'vbs', 'lua', 'jl', 'dart', 'scala', 'clj',
    'cljs', 'ex', 'exs', 'erl', 'hrl', 'fs', 'fsx', 'nim', 'zig',
    'groovy', 'gradle', 'coffee', 'tf', 'hcl', 'proto', 'graphql', 'gql',
    'nix', 'glsl', 'hlsl', 'wgsl', 'vert', 'frag', 'sol', 'vy',
    'asm', 's', 'f90', 'f95', 'cob', 'pas', 'dpr', 'vb', 'bas', 'awk', 'sed',
    'ipynb', 'qmd',
})

ALL_KNOWN_EXTENSIONS: FrozenSet[str] = frozenset().union(
    PHOTO_EXTENSIONS, VIDEO_EXTENSIONS, DOCUMENT_EXTENSIONS,
    AUDIO_EXTENSIONS, ARCHIVE_EXTENSIONS, INSTALLER_EXTENSIONS,
    CODE_EXTENSIONS,
)

# Известные файлы без расширения (регистронезависимо)
SPECIAL_FILENAMES_TO_CATEGORY: Dict[str, Tuple[str, str]] = {
    'dockerfile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'makefile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'gnumakefile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'cmakelists.txt': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'gemfile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'rakefile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'procfile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'vagrantfile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'jenkinsfile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'justfile': (CATEGORY_CODE, 'Конфигурация и сборка'),
    '.gitignore': (CATEGORY_CODE, 'Конфигурация и сборка'),
    '.dockerignore': (CATEGORY_CODE, 'Конфигурация и сборка'),
    '.editorconfig': (CATEGORY_CODE, 'Конфигурация и сборка'),
    '.env': (CATEGORY_CODE, 'Конфигурация и сборка'),
    'readme': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'license': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'licence': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'copying': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'changelog': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'authors': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'contributing': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
    'hosts': (CATEGORY_DOCUMENTS, 'Конфиги и логи'),
}

# ═══════════════════════════════════════════════════════════════
# MIME-ТИПЫ И ПРЕФИКСНЫЕ ФОЛЛБЭКИ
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
    'image/jxl': CATEGORY_PHOTO_VIDEO,
    'image/qoi': CATEGORY_PHOTO_VIDEO,
    'image/svg+xml': CATEGORY_PHOTO_VIDEO,
    'image/x-icon': CATEGORY_PHOTO_VIDEO,
    'image/vnd.adobe.photoshop': CATEGORY_PHOTO_VIDEO,
    'video/mp4': CATEGORY_PHOTO_VIDEO,
    'video/avi': CATEGORY_PHOTO_VIDEO,
    'video/x-msvideo': CATEGORY_PHOTO_VIDEO,
    'video/x-matroska': CATEGORY_PHOTO_VIDEO,
    'video/quicktime': CATEGORY_PHOTO_VIDEO,
    'video/webm': CATEGORY_PHOTO_VIDEO,
    'video/x-ms-wmv': CATEGORY_PHOTO_VIDEO,
    'video/3gpp': CATEGORY_PHOTO_VIDEO,
    'video/mpeg': CATEGORY_PHOTO_VIDEO,
    'video/x-flv': CATEGORY_PHOTO_VIDEO,
    'text/plain': CATEGORY_DOCUMENTS,
    'text/rtf': CATEGORY_DOCUMENTS,
    'text/markdown': CATEGORY_DOCUMENTS,
    'text/csv': CATEGORY_DOCUMENTS,
    'application/json': CATEGORY_DOCUMENTS,
    'application/xml': CATEGORY_DOCUMENTS,
    'application/msword': CATEGORY_DOCUMENTS,
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': CATEGORY_DOCUMENTS,
    'application/vnd.ms-excel': CATEGORY_DOCUMENTS,
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': CATEGORY_DOCUMENTS,
    'application/vnd.ms-powerpoint': CATEGORY_DOCUMENTS,
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': CATEGORY_DOCUMENTS,
    'application/vnd.oasis.opendocument.text': CATEGORY_DOCUMENTS,
    'application/vnd.oasis.opendocument.spreadsheet': CATEGORY_DOCUMENTS,
    'application/vnd.oasis.opendocument.presentation': CATEGORY_DOCUMENTS,
    'application/pdf': CATEGORY_DOCUMENTS,
    'application/epub+zip': CATEGORY_DOCUMENTS,
    'image/vnd.djvu': CATEGORY_DOCUMENTS,
    'application/x-sqlite3': CATEGORY_DOCUMENTS,
    'application/x-blender': CATEGORY_DOCUMENTS,
    'model/gltf-binary': CATEGORY_DOCUMENTS,
    'application/x-bittorrent': CATEGORY_DOCUMENTS,
    'font/ttf': CATEGORY_DOCUMENTS,
    'font/otf': CATEGORY_DOCUMENTS,
    'font/woff': CATEGORY_DOCUMENTS,
    'font/woff2': CATEGORY_DOCUMENTS,
    'audio/mpeg': CATEGORY_AUDIO,
    'audio/mp4': CATEGORY_AUDIO,
    'audio/x-m4a': CATEGORY_AUDIO,
    'audio/wav': CATEGORY_AUDIO,
    'audio/x-wav': CATEGORY_AUDIO,
    'audio/flac': CATEGORY_AUDIO,
    'audio/aac': CATEGORY_AUDIO,
    'audio/ogg': CATEGORY_AUDIO,
    'audio/opus': CATEGORY_AUDIO,
    'audio/midi': CATEGORY_AUDIO,
    'application/zip': CATEGORY_ARCHIVES,
    'application/x-rar-compressed': CATEGORY_ARCHIVES,
    'application/x-7z-compressed': CATEGORY_ARCHIVES,
    'application/x-tar': CATEGORY_ARCHIVES,
    'application/gzip': CATEGORY_ARCHIVES,
    'application/x-bzip2': CATEGORY_ARCHIVES,
    'application/x-xz': CATEGORY_ARCHIVES,
    'application/zstd': CATEGORY_ARCHIVES,
    'application/x-lz4': CATEGORY_ARCHIVES,
    'application/vnd.microsoft.portable-executable': CATEGORY_INSTALLERS,
    'application/x-msdownload': CATEGORY_INSTALLERS,
    'application/x-executable': CATEGORY_INSTALLERS,
    'application/x-elf': CATEGORY_INSTALLERS,
    'application/x-msi': CATEGORY_INSTALLERS,
    'application/vnd.android.package-archive': CATEGORY_INSTALLERS,
    'application/java-archive': CATEGORY_INSTALLERS,
    'text/x-python': CATEGORY_CODE,
    'text/javascript': CATEGORY_CODE,
    'text/html': CATEGORY_CODE,
    'text/css': CATEGORY_CODE,
}

MIME_PREFIX_FALLBACK: Dict[str, Tuple[str, str]] = {
    'image/': (CATEGORY_PHOTO_VIDEO, 'Фотографии'),
    'video/': (CATEGORY_PHOTO_VIDEO, 'Видео'),
    'audio/': (CATEGORY_AUDIO, 'Музыка'),
    'font/': (CATEGORY_DOCUMENTS, 'Шрифты'),
    'model/': (CATEGORY_DOCUMENTS, '3D и CAD'),
    'text/': (CATEGORY_DOCUMENTS, 'Текстовые документы'),
}

EXT_TO_CATEGORY: Dict[str, str] = {
    **{ext: CATEGORY_PHOTO_VIDEO for ext in PHOTO_EXTENSIONS},
    **{ext: CATEGORY_PHOTO_VIDEO for ext in VIDEO_EXTENSIONS},
    **{ext: CATEGORY_DOCUMENTS for ext in DOCUMENT_EXTENSIONS},
    **{ext: CATEGORY_AUDIO for ext in AUDIO_EXTENSIONS},
    **{ext: CATEGORY_ARCHIVES for ext in ARCHIVE_EXTENSIONS},
    **{ext: CATEGORY_INSTALLERS for ext in INSTALLER_EXTENSIONS},
    **{ext: CATEGORY_CODE for ext in CODE_EXTENSIONS},
}


def _build_subcategory_mapping() -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    groups = (
        (_RASTER_PHOTO_EXTS, 'Фотографии'),
        (_RAW_PHOTO_EXTS, 'RAW-фото'),
        (_VECTOR_LIGHT_EXTS, 'Графика и вектор'),
        (VIDEO_EXTENSIONS, 'Видео'),
        (_TEXT_DOC_EXTS, 'Текстовые документы'),
        (_TABLE_EXTS, 'Таблицы'),
        (_PRESENTATION_EXTS, 'Презентации'),
        (frozenset({'pdf', 'xps', 'oxps'}), 'PDF'),
        (_PDF_EBOOK_EXTS - frozenset({'pdf', 'xps', 'oxps'}), 'Электронные книги'),
        (_DESIGN_EXTS, 'Дизайн и макеты'),
        (_3D_CAD_EXTS, '3D и CAD'),
        (_FONT_EXTS, 'Шрифты'),
        (_DB_EXTS, 'Базы данных'),
        (_SUBTITLE_EXTS, 'Субтитры'),
        (_PROJECT_EXTS, 'Проекты монтажа'),
        (_SECURITY_OTHER_DOC_EXTS, 'Данные и сертификаты'),
        (_MUSIC_AUDIO_EXTS, 'Музыка'),
        (_DAW_MIDI_EXTS, 'Звуковые проекты и плейлисты'),
        (ARCHIVE_EXTENSIONS - _DISK_IMAGE_EXTS, 'Архивы'),
        (_DISK_IMAGE_EXTS, 'Образы дисков'),
        (INSTALLER_EXTENSIONS - _ROM_FW_EXTS, 'Инсталляторы'),
        (_ROM_FW_EXTS, 'Прошивки и образы'),
        (_WEB_EXTS, 'Веб'),
        (_STYLE_EXTS, 'Стили'),
        (_CONFIG_CODE_EXTS, 'Конфигурация и сборка'),
        (CODE_EXTENSIONS - _WEB_EXTS - _STYLE_EXTS - _CONFIG_CODE_EXTS, 'Исходный код'),
    )
    for exts, sub in groups:
        for ext in exts:
            mapping.setdefault(ext, sub)
    mapping.update({
        'image/jpeg': 'Фотографии', 'image/png': 'Фотографии',
        'image/gif': 'Фотографии', 'image/heic': 'Фотографии',
        'image/avif': 'Фотографии', 'image/webp': 'Фотографии',
        'image/vnd.adobe.photoshop': 'Графика и вектор',
        'image/svg+xml': 'Графика и вектор',
        'video/mp4': 'Видео', 'video/avi': 'Видео', 'video/x-msvideo': 'Видео',
        'video/quicktime': 'Видео', 'video/x-matroska': 'Видео',
        'text/plain': 'Текстовые документы', 'application/msword': 'Текстовые документы',
        'application/vnd.ms-excel': 'Таблицы', 'application/vnd.ms-powerpoint': 'Презентации',
        'application/pdf': 'PDF', 'application/epub+zip': 'Электронные книги',
        'image/vnd.djvu': 'Электронные книги', 'application/x-sqlite3': 'Базы данных',
        'application/x-blender': '3D и CAD', 'model/gltf-binary': '3D и CAD',
        'audio/mpeg': 'Музыка', 'audio/wav': 'Музыка', 'audio/flac': 'Музыка',
        'audio/mp4': 'Музыка', 'audio/ogg': 'Музыка', 'audio/midi': 'Звуковые проекты и плейлисты',
        'application/zip': 'Архивы', 'application/x-rar-compressed': 'Архивы',
        'application/x-7z-compressed': 'Архивы', 'application/gzip': 'Архивы',
    })
    return mapping


SUBCATEGORY_MAPPING: Dict[str, str] = _build_subcategory_mapping()
CATEGORY_MAPPING: Dict[str, str] = {**MIME_TO_CATEGORY, **EXT_TO_CATEGORY}

CATEGORIES = {
    CATEGORY_PHOTO_VIDEO: {
        "exts": PHOTO_EXTENSIONS | VIDEO_EXTENSIONS,
        "icon": "🖼", "color": "#ffb830", "folder": "Фото и Видео", "desc": "Изображения, RAW и видео",
    },
    CATEGORY_DOCUMENTS: {
        "exts": DOCUMENT_EXTENSIONS,
        "icon": "📄", "color": "#4090e0", "folder": "Документы", "desc": "Текст, книги, 3D/CAD, шрифты, БД",
    },
    CATEGORY_AUDIO: {
        "exts": AUDIO_EXTENSIONS,
        "icon": "🎵", "color": "#9040d0", "folder": "Аудио и Музыка", "desc": "Музыка, lossless, DAW и плейлисты",
    },
    CATEGORY_ARCHIVES: {
        "exts": ARCHIVE_EXTENSIONS,
        "icon": "📦", "color": "#f09840", "folder": "Архивы", "desc": "Архивы, пакеты и образы дисков",
    },
    CATEGORY_INSTALLERS: {
        "exts": INSTALLER_EXTENSIONS,
        "icon": "⚙", "color": "#80e820", "folder": "Программы", "desc": "Установщики, библиотеки, прошивки",
    },
    CATEGORY_CODE: {
        "exts": CODE_EXTENSIONS,
        "icon": "💻", "color": "#20c8a0", "folder": "Код", "desc": "Исходный код, веб, конфиги",
    },
    CATEGORY_OTHER: {
        "exts": set(),
        "icon": "📁", "color": "#907040", "folder": "Прочее", "desc": "Редкие и пользовательские файлы",
    },
}


def parse_custom_extension_rules(rules_str: str) -> Dict[str, str]:
    """Разбирает строку вида '.xyz=Документы .myraw=Фото и Видео' в словарь {ext: category}."""
    if not rules_str or not str(rules_str).strip():
        return {}
    import re
    valid_categories = set(CATEGORIES.keys())
    parsed: Dict[str, str] = {}
    raw = str(rules_str).strip()
    for match in re.finditer(r'(\.?[A-Za-z0-9_+.-]+)\s*=\s*([^;.\n]+?)(?=\s+\.?[A-Za-z0-9_+.-]+\s*=|\s*;|\s*$)', raw):
        ext = match.group(1).strip().lower().lstrip('.')
        cat = match.group(2).strip()
        if ext and cat in valid_categories:
            parsed[ext] = cat
    return parsed


def get_supported_formats_summary() -> List[Tuple[str, int, str]]:
    """Возвращает сводку по всем поддерживаемым категориям для UI."""
    return [
        (CATEGORY_PHOTO_VIDEO, len(PHOTO_EXTENSIONS | VIDEO_EXTENSIONS), "JPG, PNG, HEIC, AVIF, JXL, QOI, RAW (CR2/CR3/NEF/ARW/DNG), PSD, SVG, MP4, MKV, MOV, BRAW"),
        (CATEGORY_DOCUMENTS, len(DOCUMENT_EXTENSIONS), "PDF, DOCX, XLSX, PPTX, DJVU, EPUB, FB2.ZIP, CBZ/CBR, SQLite, BLEND/FBX/STL/GLB/DWG, TTF/WOFF2, SRT/ASS"),
        (CATEGORY_AUDIO, len(AUDIO_EXTENSIONS), "MP3, FLAC, WAV, OGG, OPUS, M4A, DSF/DFF, APE, MIDI, FLP, ALS, AUP3, M3U8, CUE"),
        (CATEGORY_ARCHIVES, len(ARCHIVE_EXTENSIONS), "ZIP, RAR/RAR5, 7Z, TAR.GZ/ZST/XZ, ISO, QCOW2, VHDX, OVA, NUPKG, WHL, VSIX"),
        (CATEGORY_INSTALLERS, len(INSTALLER_EXTENSIONS), "EXE, MSI, APK, DEB, RPM, DMG, AppImage, DLL, SYS, ELF, HEX, UF2, ROM"),
        (CATEGORY_CODE, len(CODE_EXTENSIONS), "PY, JS/TS/D.TS, C/C++/RS/GO, HTML/CSS/QSS, JSON/YAML/TOML, SH/PS1, GLSL, SOL, IPYNB + Dockerfile/Makefile"),
    ]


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
