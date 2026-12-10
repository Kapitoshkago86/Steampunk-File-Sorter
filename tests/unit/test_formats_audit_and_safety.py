# -*- coding: utf-8 -*-
"""Тесты аудита форматов: редкие расширения, magic bytes, защита от удаления и UI."""
import io
import zipfile
from datetime import datetime
from unittest.mock import Mock

from src.application.use_cases.deduplicate import DeduplicateUseCase
from src.application.use_cases.scan_folder import ScanFolderUseCase
from src.domain.entities.file_item import FileItem
from src.domain.services.categorizer import Categorizer
from src.infrastructure.detectors.signature_scanner import SignatureScanner
from src.infrastructure.processors.generic_processor import GenericProcessor
from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
from src.shared.constants.categories import (
    CATEGORY_ARCHIVES, CATEGORY_AUDIO, CATEGORY_CODE,
    CATEGORY_DOCUMENTS, CATEGORY_INSTALLERS, CATEGORY_OTHER,
    CATEGORY_PHOTO_VIDEO, parse_custom_extension_rules,
)


def _cat() -> Categorizer:
    return Categorizer(SignatureScanner(enable_cache=False))


def test_rare_modern_formats_and_special_filenames(tmp_path):
    categorizer = _cat()
    cases = [
        ("model.blend", CATEGORY_DOCUMENTS, "3D и CAD"),
        ("part.stl", CATEGORY_DOCUMENTS, "3D и CAD"),
        ("scene.glb", CATEGORY_DOCUMENTS, "3D и CAD"),
        ("blueprint.dwg", CATEGORY_DOCUMENTS, "3D и CAD"),
        ("typeface.woff2", CATEGORY_DOCUMENTS, "Шрифты"),
        ("design.fig", CATEGORY_DOCUMENTS, "Дизайн и макеты"),
        ("comic.cbz", CATEGORY_DOCUMENTS, "Электронные книги"),
        ("store.sqlite3", CATEGORY_DOCUMENTS, "Базы данных"),
        ("subs.srt", CATEGORY_DOCUMENTS, "Субтитры"),
        ("clip.braw", CATEGORY_PHOTO_VIDEO, "Видео"),
        ("image.qoi", CATEGORY_PHOTO_VIDEO, "Фотографии"),
        ("beat.flp", CATEGORY_AUDIO, "Звуковые проекты и плейлисты"),
        ("hi_res.dsf", CATEGORY_AUDIO, "Музыка"),
        ("vm_disk.qcow2", CATEGORY_ARCHIVES, "Образы дисков"),
        ("firmware.uf2", CATEGORY_INSTALLERS, "Прошивки и образы"),
        ("shader.glsl", CATEGORY_CODE, "Исходный код"),
        ("types.d.ts", CATEGORY_CODE, "Исходный код"),
        ("book.fb2.zip", CATEGORY_DOCUMENTS, "Электронные книги"),
        ("archive.tar.zst", CATEGORY_ARCHIVES, "Архивы"),
        ("Dockerfile", CATEGORY_CODE, "Конфигурация и сборка"),
        ("Makefile", CATEGORY_CODE, "Конфигурация и сборка"),
        ("LICENSE", CATEGORY_DOCUMENTS, "Текстовые документы"),
    ]
    for filename, exp_cat, exp_sub in cases:
        fp = tmp_path / filename
        fp.touch()
        cat, sub = categorizer.categorize(FileItem.from_path(fp))
        assert (filename, cat, sub) == (filename, exp_cat, exp_sub)


def test_signature_scanner_detects_extended_magic_and_zip_subtypes(tmp_path):
    scanner = SignatureScanner(enable_cache=False)

    # Сырые сигнатуры без расширения
    raw_cases = [
        ("sig_heic", b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00", "image/heic"),
        ("sig_avif", b"\x00\x00\x00\x18ftypavif\x00\x00\x00\x00", "image/avif"),
        ("sig_mov", b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00", "video/quicktime"),
        ("sig_mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00", "audio/mpeg"),
        ("sig_flac", b"fLaC\x00\x00\x00\x22\x10\x00\x10\x00", "audio/flac"),
        ("sig_7z", bytes.fromhex("377ABCAF271C0004") + b"\x00" * 8, "application/x-7z-compressed"),
        ("sig_gz", b"\x1f\x8b\x08\x00\x00\x00\x00\x00", "application/gzip"),
        ("sig_zst", bytes.fromhex("28B52FFD") + b"\x00" * 8, "application/zstd"),
        ("sig_rar5", bytes.fromhex("526172211A070100") + b"\x00" * 4, "application/x-rar-compressed"),
        ("sig_sqlite", b"SQLite format 3\x00" + b"\x00" * 8, "application/x-sqlite3"),
        ("sig_blend", b"BLENDER-v305REND", "application/x-blender"),
        ("sig_glb", b"glTF\x02\x00\x00\x00\x00\x00\x00\x00", "model/gltf-binary"),
        ("sig_psd", b"8BPS\x00\x01\x00\x00\x00\x00", "image/vnd.adobe.photoshop"),
    ]
    categorizer = Categorizer(scanner, deep_signature_detection=True)
    for name, payload, exp_mime in raw_cases:
        fp = tmp_path / name
        fp.write_bytes(payload)
        assert scanner.detect(fp) == exp_mime
        cat, _ = categorizer.categorize(FileItem.from_path(fp))
        assert cat != CATEGORY_OTHER

    # ZIP-контейнеры: DOCX и EPUB без расширения
    docx_buf = io.BytesIO()
    with zipfile.ZipFile(docx_buf, "w") as zf:
        zf.writestr("word/document.xml", "<w:document/>")
    docx_p = tmp_path / "mystery_doc"
    docx_p.write_bytes(docx_buf.getvalue())
    assert scanner.detect(docx_p) == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert categorizer.categorize(FileItem.from_path(docx_p))[0] == CATEGORY_DOCUMENTS

    epub_buf = io.BytesIO()
    with zipfile.ZipFile(epub_buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
    epub_p = tmp_path / "mystery_book"
    epub_p.write_bytes(epub_buf.getvalue())
    assert scanner.detect(epub_p) == "application/epub+zip"
    assert categorizer.categorize(FileItem.from_path(epub_p)) == (CATEGORY_DOCUMENTS, "Электронные книги")


def test_mime_prefix_fallback_handles_rare_mime(tmp_path):
    mock_det = Mock()
    mock_det.detect.return_value = "image/x-rare-camera-raw"
    cat, sub = Categorizer(mock_det).categorize(FileItem.from_path((tmp_path / "shot.xraw").touch() or (tmp_path / "shot.xraw")))
    assert (cat, sub) == (CATEGORY_PHOTO_VIDEO, "Фотографии")


def test_dedup_protects_unknown_formats_when_enabled(tmp_path):
    u1 = tmp_path / "a.myrare"
    u2 = tmp_path / "b.myrare"
    k1 = tmp_path / "a.txt"
    k2 = tmp_path / "b.txt"
    for p in (u1, u2):
        p.write_bytes(b"RARE_PAYLOAD")
    for p in (k1, k2):
        p.write_bytes(b"TEXT_PAYLOAD")

    remover = Mock()
    remover._cancelled = False
    remover.find_duplicates.return_value = {"h_rare": [u1, u2], "h_txt": [k1, k2]}
    remover.remove_duplicates.return_value = (1, 12, 0)

    uc = DeduplicateUseCase(remover, settings={"remove_duplicates": True, "protect_unknown_from_dedup": True})
    found, removed, _, _ = uc.execute([u1, u2, k1, k2])

    assert found == 2
    assert removed == 1
    passed_groups = remover.remove_duplicates.call_args.args[0]
    assert "h_rare" not in passed_groups
    assert passed_groups == {"h_txt": [k1, k2]}


def test_generic_processor_groups_unknown_by_extension_and_noext(tmp_path):
    proc = GenericProcessor(group_unknown_by_extension=True)
    rare = FileItem(
        path=tmp_path / "data.myrare", name="data.myrare", size=10, extension="myrare",
        modified_time=datetime.now(), created_time=datetime.now(), accessed_time=datetime.now(),
        is_hidden=False, category=CATEGORY_OTHER, subcategory="Прочее",
    )
    noext = FileItem(
        path=tmp_path / "blobfile", name="blobfile", size=10, extension="",
        modified_time=datetime.now(), created_time=datetime.now(), accessed_time=datetime.now(),
        is_hidden=False, category=CATEGORY_OTHER, subcategory="Прочее",
    )
    dest = tmp_path / "out"
    assert proc.get_target_path(rare, dest, CATEGORY_OTHER, "Прочее") == dest / "Прочее" / "По_расширению" / "MYRARE" / "data.myrare"
    assert proc.get_target_path(noext, dest, CATEGORY_OTHER, "Прочее") == dest / "Прочее" / "Без_расширения" / "blobfile"


def test_scan_folder_includes_user_dot_dirs_when_skip_system_disabled(tmp_path):
    dot_dir = tmp_path / ".myassets"
    dot_dir.mkdir()
    asset = dot_dir / "model.blend"
    asset.write_text("blend", encoding="utf-8")

    uc = ScanFolderUseCase(_cat(), Mock(read_date_taken=Mock(return_value=None)), Mock(), settings={
        "skip_system_files": False, "enable_cache": False,
    })
    items = uc.execute(tmp_path)
    assert [i.name for i in items] == ["model.blend"]
    assert items[0].category == CATEGORY_DOCUMENTS


def test_custom_extension_rules_parsing_categorizer_and_dialog(tmp_path, qtbot):
    parsed = parse_custom_extension_rules(".xyz=Документы; .myraw=Фото и Видео")
    assert parsed == {"xyz": CATEGORY_DOCUMENTS, "myraw": CATEGORY_PHOTO_VIDEO}

    categorizer = _cat()
    categorizer.update_settings({"custom_extension_rules": ".xyz=Документы"})
    f = tmp_path / "custom.xyz"
    f.touch()
    assert categorizer.categorize(FileItem.from_path(f))[0] == CATEGORY_DOCUMENTS

    dlg = ExpertModeDialog(None, current_settings={
        "protect_unknown_from_dedup": False,
        "group_unknown_by_extension": False,
        "deep_signature_detection": False,
        "custom_extension_rules": ".xyz=Документы",
    })
    qtbot.addWidget(dlg)
    s = dlg.get_settings()
    assert s["protect_unknown_from_dedup"] is False
    assert s["group_unknown_by_extension"] is False
    assert s["deep_signature_detection"] is False
    assert s["custom_extension_rules"] == ".xyz=Документы"
    assert dlg._validate_custom_rules(".xyz=Документы; .myraw=Фото и Видео") is True
    assert dlg._validate_custom_rules(".xyz=НесуществующаяКатегория") is False
