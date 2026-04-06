from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

class Detector(ABC):
    @abstractmethod
    def detect(self, path: Path) -> Optional[str]:
        """Возвращает MIME-тип файла или None."""
        pass