# -*- coding: utf-8 -*-
"""
Контейнер внедрения зависимостей.
"""

from pathlib import Path
from typing import Optional, Dict, Any

from src.domain.interfaces.hardware_info import HardwareInfoCollector
from src.infrastructure.detectors.mime_detector import MimeDetector
from src.infrastructure.detectors.signature_scanner import SignatureScanner
from src.infrastructure.detectors.composite_detector import CompositeDetector
from src.infrastructure.metadata.exif_reader import ExifReader
from src.infrastructure.processors.generic_processor import GenericProcessor as GenericProcessorImpl
from src.infrastructure.processors.media_processor import MediaProcessor as MediaProcessorImpl
from src.infrastructure.processors.duplicate_remover import DuplicateRemoverImpl
from src.infrastructure.file_system.file_operations import FileOperations
from src.infrastructure.cache import ScanCacheManager
from src.infrastructure.hardware.disk_detector import DiskDetector
from src.infrastructure.hardware.hardware_provider import HardwareCollector
from src.domain.services.categorizer import Categorizer
from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.shared.constants.months import MONTHS_RU_GENITIVE
from src.shared.constants.categories import parse_custom_extension_rules
from src.shared.utils.path_utils import get_app_data_dir

class DIContainer:
    def __init__(self, settings: Optional[Dict[str, Any]] = None):
        self._settings = settings or {}
        self._cache = {}

    # ------------------------------------------------------------------
    # Infrastructure
    # ------------------------------------------------------------------

    @property
    def mime_detector(self):
        if 'mime_detector' not in self._cache:
            self._cache['mime_detector'] = MimeDetector(
                allow_extension_fallback=True,
                enable_cache=True
            )
        return self._cache['mime_detector']

    @property
    def signature_scanner(self):
        if 'signature_scanner' not in self._cache:
            self._cache['signature_scanner'] = SignatureScanner(enable_cache=True)
        return self._cache['signature_scanner']

    @property
    def detector(self):
        if 'detector' not in self._cache:
            self._cache['detector'] = CompositeDetector([
                self.mime_detector,
                self.signature_scanner
            ])
        return self._cache['detector']

    @property
    def metadata_reader(self):
        if 'metadata_reader' not in self._cache:
            self._cache['metadata_reader'] = ExifReader(enable_cache=True)
        return self._cache['metadata_reader']

    @property
    def file_operations(self):
        if 'file_operations' not in self._cache:
            journal_path = get_app_data_dir(Path(__file__).resolve().parent.parent.parent) / "logs" / "file_operations.jsonl"
            buffer_kb = int(self._settings.get('io_buffer_size_kb', 64) or 64)
            self._cache['file_operations'] = FileOperations(
                journal_path=journal_path,
                buffer_size_kb=buffer_kb,
            )
        return self._cache['file_operations']

    @property
    def generic_processor(self):
        if 'generic_processor' not in self._cache:
            keep = self._settings.get('keep_subfolders', self._settings.get('preserve_subfolders', False))
            self._cache['generic_processor'] = GenericProcessorImpl(
                file_ops=self.file_operations,
                keep_subfolders=keep,
                conflict_strategy=self._settings.get('conflict_strategy', 'suffix'),
                min_free_space_mb=self._settings.get('min_free_space_mb', 100),
                enable_cache=self._settings.get('enable_cache', True),
                group_unknown_by_extension=self._settings.get('group_unknown_by_extension', True),
            )
        return self._cache['generic_processor']

    @property
    def media_processor(self):
        if 'media_processor' not in self._cache:
            self._cache['media_processor'] = MediaProcessorImpl(
                rename=self._settings.get('rename_media', True),
                no_date_folder="📅 Без даты",
                month_names=MONTHS_RU_GENITIVE,
                name_template="%Y_%m_%d-%H_%M_%S",
                conflict_strategy=self._settings.get('conflict_strategy', 'suffix'),
            )
        return self._cache['media_processor']

    @property
    def duplicate_remover(self):
        if 'duplicate_remover' not in self._cache:
            buffer_kb = int(self._settings.get('io_buffer_size_kb', 64) or 64)
            self._cache['duplicate_remover'] = DuplicateRemoverImpl(
                hash_algo=self._settings.get('hash_algorithm', 'xxhash'),
                use_gpu=self._settings.get('use_gpu', False),
                use_trash=self._settings.get('use_recycle_bin', True),
                chunk_size=max(4, buffer_kb) * 1024,
                treat_empty_as_unique=True,
            )
        return self._cache['duplicate_remover']

    @property
    def hardware_collector(self) -> HardwareInfoCollector:
        if 'hardware_collector' not in self._cache:
            self._cache['hardware_collector'] = HardwareCollector()
        return self._cache['hardware_collector']

    # ------------------------------------------------------------------
    # Domain services
    # ------------------------------------------------------------------

    @property
    def categorizer(self):
        if 'categorizer' not in self._cache:
            raw_rules = str(self._settings.get('custom_extension_rules', '') or '')
            self._cache['categorizer'] = Categorizer(
                detector=self.detector,
                deep_signature_detection=bool(self._settings.get('deep_signature_detection', True)),
                custom_rules=parse_custom_extension_rules(raw_rules),
            )
            Categorizer.reset_debug_stats()
        return self._cache['categorizer']

    # ------------------------------------------------------------------
    # Application (orchestrator)
    # ------------------------------------------------------------------

    @property
    def scan_cache_manager(self):
        if 'scan_cache_manager' not in self._cache:
            cache_dir = get_app_data_dir(Path(__file__).resolve().parent.parent.parent) / "cache"
            self._cache['scan_cache_manager'] = ScanCacheManager(cache_dir)
        return self._cache['scan_cache_manager']

    @property
    def disk_detector(self):
        if 'disk_detector' not in self._cache:
            self._cache['disk_detector'] = DiskDetector()
        return self._cache['disk_detector']

    @property
    def sorting_orchestrator(self):
        if 'sorting_orchestrator' not in self._cache:
            self._cache['sorting_orchestrator'] = SortingOrchestrator(
                categorizer=self.categorizer,
                metadata_reader=self.metadata_reader,
                media_processor=self.media_processor,
                generic_processor=self.generic_processor,
                file_ops=self.file_operations,
                duplicate_remover=self.duplicate_remover,
                settings=self._settings,
                cache_manager=self.scan_cache_manager,
                disk_detector=self.disk_detector,
            )
        return self._cache['sorting_orchestrator']

    # ------------------------------------------------------------------
    # GUI controllers
    # ------------------------------------------------------------------

    @property
    def sorting_controller(self):
        if 'sorting_controller' not in self._cache:
            from src.infrastructure.services.file_sorting_service import FileSortingService
            from src.presentation.gui.controllers.sorting_controller import SortingController
            self._cache['sorting_controller'] = SortingController(
                sorting_service=FileSortingService(self.sorting_orchestrator)
            )
        return self._cache['sorting_controller']

    @property
    def hardware_controller(self):
        if 'hardware_controller' not in self._cache:
            from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
            from src.presentation.gui.controllers.hardware_controller import HardwareController
            self._cache['hardware_controller'] = HardwareController(
                hardware_service=HardwareInfoService()
            )
        return self._cache['hardware_controller']

    @property
    def time_controller(self):
        if 'time_controller' not in self._cache:
            from src.infrastructure.services.time_service import TimeService
            from src.presentation.gui.controllers.time_controller import TimeController
            self._cache['time_controller'] = TimeController(
                time_service=TimeService()
            )
        return self._cache['time_controller']

    def get_all_for_window(self):
        return {
            'sorting_controller': self.sorting_controller,
            'hardware_controller': self.hardware_controller,
            'time_controller': self.time_controller,
            'settings': self._settings,
        }
