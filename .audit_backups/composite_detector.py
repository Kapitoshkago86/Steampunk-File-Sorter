from pathlib import Path
from typing import List, Optional
from src.domain.interfaces.detector import Detector

class CompositeDetector(Detector):
    def __init__(self, detectors: List[Detector]):
        self._detectors = detectors

    def detect(self, path: Path) -> Optional[str]:
        for detector in self._detectors:
            mime = detector.detect(path)
            if mime:
                return mime
        return None