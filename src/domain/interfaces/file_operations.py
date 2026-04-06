from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Union, NamedTuple

class DiskUsage(NamedTuple):
    total: int
    used: int
    free: int

class FileOperations(ABC):
    @abstractmethod
    def atomic_move(self, src: Union[str, Path], dst: Union[str, Path],
                    min_free_space_mb: int = 100,
                    secure_hash: bool = False,
                    preserve_metadata: bool = True,
                    base_dir: Optional[Path] = None) -> Optional[Path]:
        pass

    @abstractmethod
    def create_directory(self, path: Union[str, Path]) -> bool:
        pass

    @abstractmethod
    def get_free_space(self, path: Union[str, Path]) -> Optional[int]:
        pass

    @abstractmethod
    def get_disk_usage(self, path: Union[str, Path]) -> Optional[DiskUsage]:
        pass

    @abstractmethod
    def file_exists(self, path: Union[str, Path]) -> bool:
        pass

    @abstractmethod
    def directory_exists(self, path: Union[str, Path]) -> bool:
        pass

    @abstractmethod
    def is_subpath(self, parent: Union[str, Path], child: Union[str, Path]) -> bool:
        pass

    @abstractmethod
    def sanitize_filename(self, filename: str) -> str:
        pass