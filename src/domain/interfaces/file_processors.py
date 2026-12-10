from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Dict, List, Tuple, Callable

from src.domain.entities.file_item import FileItem

class GenericProcessor(ABC):
    @abstractmethod
    def get_target_path(self, file_item: FileItem, dest_root: Path,
                        category: str, subcategory: str) -> Optional[Path]:
        pass

class MediaProcessor(ABC):
    @abstractmethod
    def get_target_path(self, file_item: FileItem, dest_root: Path) -> Optional[Path]:
        pass

class DuplicateRemover(ABC):
    @abstractmethod
    def find_duplicates(
        self,
        files: List[Path],
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, List[Path]]:
        pass

    @abstractmethod
    def remove_duplicates(
        self,
        duplicate_groups: Dict[str, List[Path]],
        keep_strategy: str = 'first',
        progress_callback: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        simulate: bool = False,
    ) -> Tuple[int, int, int]:
        pass