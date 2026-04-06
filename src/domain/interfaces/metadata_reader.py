from abc import ABC, abstractmethod
from pathlib import Path
from datetime import datetime
from typing import Optional

class MetadataReader(ABC):
    @abstractmethod
    def read_date_taken(self, path: Path) -> Optional[datetime]:
        """Извлекает дату съёмки из файла."""
        pass