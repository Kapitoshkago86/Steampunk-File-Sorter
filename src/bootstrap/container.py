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
from src.infrastructure.hardware.hardware_provider import HardwareCollector
from src.domain.services.categorizer import Categorizer
from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.shared.constants.categories import CATEGORY_MAPPING, SUBCATEGORY_MAPPING
from src.shared.constants.months import MONTHS_RU_GENITIVE

# GUI controllers
from src.presentation.gui.controllers.sorting_controller import SortingController
from src.presentation.gui.controllers.hardware_controller import HardwareController
from src.presentation.gui.controllers.time_controller import TimeController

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
            journal_path = Path(__file__).parent.parent.parent / "logs" / "file_operations.json"
            self._cache['file_operations'] = FileOperations(journal_path=journal_path)
        return self._cache['file_operations']

    @property
    def generic_processor(self):
        if 'generic_processor' not in self._cache:
            self._cache['generic_processor'] = GenericProcessorImpl(
                file_ops=self.file_operations,
                preserve_subfolders=self._settings.get('preserve_subfolders', False),
                conflict_strategy=self._settings.get('conflict_strategy', 'suffix'),
                min_free_space_mb=self._settings.get('min_free_space_mb', 100)
            )
        return self._cache['generic_processor']

    @property
    def media_processor(self):
        if 'media_processor' not in self._cache:
            self._cache['media_processor'] = MediaProcessorImpl(
                rename=self._settings.get('rename_media', True),
                no_date_folder="📅 Без даты",
                month_names=MONTHS_RU_GENITIVE,
                name_template="%Y_%m_%d-%H_%M_%S"
            )
        return self._cache['media_processor']

    @property
    def duplicate_remover(self):
        if 'duplicate_remover' not in self._cache:
            if self._settings.get('remove_duplicates', True):
                self._cache['duplicate_remover'] = DuplicateRemoverImpl(
                    hash_algo=self._settings.get('hash_algorithm', 'xxhash'),
                    use_gpu=self._settings.get('use_gpu', False),
                    use_trash=self._settings.get('use_recycle_bin', True),
                    treat_empty_as_unique=True
                )
            else:
                self._cache['duplicate_remover'] = None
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
            self._cache['categorizer'] = Categorizer(
                detector=self.detector
            )
            Categorizer.reset_debug_stats()
        return self._cache['categorizer']

    # ------------------------------------------------------------------
    # Application (orchestrator)
    # ------------------------------------------------------------------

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
                settings=self._settings
            )
        return self._cache['sorting_orchestrator']

    # ------------------------------------------------------------------
    # GUI controllers
    # ------------------------------------------------------------------

    @property
    def sorting_controller(self):
        if 'sorting_controller' not in self._cache:
            self._cache['sorting_controller'] = SortingController(
                orchestrator=self.sorting_orchestrator
            )
        return self._cache['sorting_controller']

    @property
    def hardware_controller(self):
        if 'hardware_controller' not in self._cache:
            self._cache['hardware_controller'] = HardwareController()
        return self._cache['hardware_controller']

    @property
    def time_controller(self):
        if 'time_controller' not in self._cache:
            self._cache['time_controller'] = TimeController()
        return self._cache['time_controller']

    def get_all_for_window(self):
        return {
            'sorting_controller': self.sorting_controller,
            'hardware_controller': self.hardware_controller,
            'time_controller': self.time_controller,
            'settings': self._settings,
        }
