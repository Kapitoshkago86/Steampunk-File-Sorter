from pathlib import Path
from typing import List, Optional
import logging
from src.domain.interfaces.detector import Detector

logger = logging.getLogger(__name__)

class CompositeDetector(Detector):
    def __init__(self, detectors: List[Detector]):
        if not detectors:
            logger.warning("CompositeDetector создан с пустым списком детекторов")
        self._detectors = detectors

    def detect(self, path: Path) -> Optional[str]:
        for detector in self._detectors:
            mime = detector.detect(path)
            if mime:
                return mime
        return None
