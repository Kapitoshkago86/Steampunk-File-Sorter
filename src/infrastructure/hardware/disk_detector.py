# -*- coding: utf-8 -*-
"""
Модуль: disk_detector.py
Слой: infrastructure.hardware
Назначение: Определение типа диска (HDD, SSD, NVMe, USB, Network)
           и выдача рекомендаций по оптимизации производительности.
Зависимости: os, sys, pathlib, typing, logging, platform
"""

import os
import sys
import platform
import subprocess
import threading
from pathlib import Path
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import logging
import time

logger = logging.getLogger(__name__)


class DiskType(Enum):
    """Типы дисков."""
    HDD = "HDD"           # Механический жёсткий диск
    SSD = "SSD"           # SATA SSD
    NVME = "NVMe"         # NVMe SSD
    USB = "USB"           # USB-накопитель
    NETWORK = "Network"   # Сетевой диск
    UNKNOWN = "Unknown"   # Не удалось определить


@dataclass
class PerformanceProfile:
    """
    Профиль производительности для определённого типа диска.
    Содержит оптимизированные параметры для операций с файлами.
    """
    name: str
    disk_type: DiskType

    # Потоки
    scan_threads: int = 4          # Потоки для сканирования
    hash_threads: int = 4          # Потоки для хеширования
    move_threads: int = 2          # Потоки для перемещения

    # Буферы
    read_buffer_mb: int = 16       # Размер буфера чтения (МБ)
    write_buffer_mb: int = 16      # Размер буфера записи (МБ)
    hash_chunk_kb: int = 256       # Размер чанка для хеширования (КБ)
    quick_compare_kb: int = 64     # Размер для быстрого сравнения (КБ)

    # Поведение
    sequential_scan: bool = False  # Последовательное чтение (для HDD)
    parallel_io: bool = True       # Параллельный I/O
    use_memory_mapping: bool = False  # Использовать mmap для больших файлов

    # Ограничения
    max_files_per_batch: int = 1000  # Файлов в одном батче
    progress_update_interval: int = 100  # Обновлять прогресс каждые N файлов

    # Описание
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Конвертирует профиль в словарь настроек."""
        return {
            "scan_threads": self.scan_threads,
            "hash_threads": self.hash_threads,
            "move_threads": self.move_threads,
            "read_buffer_mb": self.read_buffer_mb,
            "write_buffer_mb": self.write_buffer_mb,
            "hash_chunk_kb": self.hash_chunk_kb,
            "quick_compare_kb": self.quick_compare_kb,
            "sequential_scan": self.sequential_scan,
            "parallel_io": self.parallel_io,
            "max_files_per_batch": self.max_files_per_batch,
            "progress_update_interval": self.progress_update_interval,
        }


# Предустановленные профили производительности
PERFORMANCE_PROFILES: Dict[DiskType, PerformanceProfile] = {
    DiskType.HDD: PerformanceProfile(
        name="HDD (Механический диск)",
        disk_type=DiskType.HDD,
        scan_threads=2,
        hash_threads=2,
        move_threads=1,
        read_buffer_mb=64,
        write_buffer_mb=64,
        hash_chunk_kb=512,
        quick_compare_kb=128,
        sequential_scan=True,
        parallel_io=False,
        max_files_per_batch=500,
        progress_update_interval=200,
        description="Аккуратный режим: минимальные перемещения головки, крупные буферы"
    ),

    DiskType.SSD: PerformanceProfile(
        name="SSD (SATA)",
        disk_type=DiskType.SSD,
        scan_threads=8,
        hash_threads=8,
        move_threads=4,
        read_buffer_mb=16,
        write_buffer_mb=16,
        hash_chunk_kb=256,
        quick_compare_kb=64,
        sequential_scan=False,
        parallel_io=True,
        max_files_per_batch=2000,
        progress_update_interval=100,
        description="Сбалансированный режим: средняя параллельность"
    ),

    DiskType.NVME: PerformanceProfile(
        name="NVMe SSD",
        disk_type=DiskType.NVME,
        scan_threads=16,
        hash_threads=16,
        move_threads=8,
        read_buffer_mb=4,
        write_buffer_mb=4,
        hash_chunk_kb=256,
        quick_compare_kb=64,
        sequential_scan=False,
        parallel_io=True,
        use_memory_mapping=True,
        max_files_per_batch=5000,
        progress_update_interval=50,
        description="Максимальная производительность: высокая параллельность"
    ),

    DiskType.USB: PerformanceProfile(
        name="USB-накопитель",
        disk_type=DiskType.USB,
        scan_threads=2,
        hash_threads=2,
        move_threads=1,
        read_buffer_mb=32,
        write_buffer_mb=32,
        hash_chunk_kb=256,
        quick_compare_kb=64,
        sequential_scan=True,
        parallel_io=False,
        max_files_per_batch=500,
        progress_update_interval=100,
        description="Бережный режим: ограниченная скорость USB"
    ),

    DiskType.NETWORK: PerformanceProfile(
        name="Сетевой диск",
        disk_type=DiskType.NETWORK,
        scan_threads=4,
        hash_threads=4,
        move_threads=2,
        read_buffer_mb=32,
        write_buffer_mb=32,
        hash_chunk_kb=512,
        quick_compare_kb=128,
        sequential_scan=False,
        parallel_io=True,
        max_files_per_batch=1000,
        progress_update_interval=100,
        description="Сетевой режим: учитывает задержки сети"
    ),

    DiskType.UNKNOWN: PerformanceProfile(
        name="Неизвестный диск",
        disk_type=DiskType.UNKNOWN,
        scan_threads=4,
        hash_threads=4,
        move_threads=2,
        read_buffer_mb=16,
        write_buffer_mb=16,
        hash_chunk_kb=256,
        quick_compare_kb=64,
        sequential_scan=False,
        parallel_io=True,
        max_files_per_batch=1000,
        progress_update_interval=100,
        description="Безопасный режим по умолчанию"
    ),
}


@dataclass
class DiskInfo:
    """Информация о диске."""
    path: Path
    disk_type: DiskType
    device_name: str = ""
    filesystem: str = ""
    total_space_gb: float = 0.0
    free_space_gb: float = 0.0
    is_removable: bool = False
    profile: PerformanceProfile = field(default_factory=lambda: PERFORMANCE_PROFILES[DiskType.UNKNOWN])


class DiskDetector:
    """
    Класс для определения типа диска и выдачи рекомендаций по производительности.
    """

    def __init__(self):
        self._cache: Dict[str, DiskInfo] = {}
        self._type_cache: Dict[str, DiskType] = {}
        self._cache_lock = threading.Lock()
        self._system_info = self._get_system_info()

    def _get_system_info(self) -> Dict[str, Any]:
        """Получает информацию о системе."""
        return {
            "os": platform.system(),
            "os_version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        }

    def detect_disk_type(self, path: Path) -> DiskType:
        """
        Определяет тип диска по пути.

        Args:
            path: Путь к файлу или папке

        Returns:
            DiskType: Тип диска
        """
        try:
            # Получаем корень диска
            if not path.exists():
                path = path.parent
            if not path.exists():
                return DiskType.UNKNOWN

            root = self._get_disk_root(path)
            root_str = str(root)

            # Проверяем кэш типов (не отравляем _cache неполным DiskInfo)
            with self._cache_lock:
                if root_str in self._cache:
                    return self._cache[root_str].disk_type
                if root_str in self._type_cache:
                    return self._type_cache[root_str]

            # Определяем тип диска и сохраняем в _type_cache
            disk_type = self._detect_disk_type_internal(root)
            with self._cache_lock:
                self._type_cache[root_str] = disk_type

            return disk_type

        except Exception as e:
            logger.error(f"Ошибка при определении типа диска для {path}: {e}")
            return DiskType.UNKNOWN

    def _get_disk_root(self, path: Path) -> Path:
        """Получает корень диска."""
        try:
            # На Windows это будет C:\, D:\, etc.
            # На Linux это будет /
            if sys.platform == 'win32':
                anchor = path.resolve().anchor
                return Path(anchor) if anchor else Path(path.anchor or "C:\\")
            else:
                # На Linux ищем точку монтирования
                current = path.resolve()
                while current.parent != current:
                    if current.is_mount():
                        return current
                    current = current.parent
                return current
        except Exception:
            return Path(path.anchor or '/')

    def _detect_disk_type_internal(self, root: Path) -> DiskType:
        """Внутренняя логика определения типа диска."""
        root_str = str(root)

        # Проверяем, сетевой ли диск
        if self._is_network_drive(root_str):
            return DiskType.NETWORK

        # Проверяем, USB ли это
        if self._is_usb_drive(root_str):
            return DiskType.USB

        # На Windows используем WMI или PowerShell
        if sys.platform == 'win32':
            return self._detect_windows_disk_type(root_str)

        # На Linux читаем /sys/block или /proc
        if sys.platform.startswith('linux'):
            return self._detect_linux_disk_type(root_str)

        # На macOS используем diskutil
        if sys.platform == 'darwin':
            return self._detect_macos_disk_type(root_str)

        return DiskType.UNKNOWN

    def _get_win32_drive_type(self, root: str) -> Optional[int]:
        """Быстро получает Win32 GetDriveTypeW без запуска PowerShell."""
        if sys.platform != 'win32':
            return None
        try:
            import ctypes
            drive_path = root if root.endswith('\\') else f"{root}\\"
            return int(ctypes.windll.kernel32.GetDriveTypeW(drive_path))
        except Exception:
            return None

    def _is_network_drive(self, root: str) -> bool:
        """Проверяет, является ли диск сетевым."""
        if sys.platform == 'win32':
            if root.startswith('\\\\'):
                return True
            dtype = self._get_win32_drive_type(root)
            if dtype is not None:
                return dtype == 4  # DRIVE_REMOTE
        else:
            try:
                with open('/proc/mounts', 'r') as f:
                    for line in f:
                        if root in line and ('nfs' in line or 'smb' in line or 'cifs' in line):
                            return True
            except Exception:
                pass

        return False

    def _is_usb_drive(self, root: str) -> bool:
        """Проверяет, является ли именно указанный том USB-накопителем."""
        if sys.platform == 'win32':
            dtype = self._get_win32_drive_type(root)
            if dtype == 2:  # DRIVE_REMOVABLE
                return True
        else:
            try:
                for block in Path('/sys/block').iterdir():
                    removable_file = block / 'removable'
                    if removable_file.exists():
                        content = removable_file.read_text().strip()
                        if content == '1':
                            return True
            except Exception:
                pass

        return False

    def _detect_windows_disk_type(self, root: str) -> DiskType:
        """Определяет тип конкретного физического диска на Windows по букве тома."""
        drive_letter = root[0].upper() if root else 'C'

        try:
            ps_script = (
                f'$p = Get-Partition -DriveLetter "{drive_letter}" -ErrorAction SilentlyContinue; '
                'if ($p) { $d = $p | Get-Disk -ErrorAction SilentlyContinue; '
                'if ($d) { "$($d.BusType)|$($d.MediaType)|$($d.FriendlyName)" } }'
            )
            run_kwargs = {
                "capture_output": True,
                "text": True,
                "timeout": 6,
            }
            if hasattr(subprocess, "CREATE_NO_WINDOW"):
                run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(
                ['powershell', '-NoProfile', '-Command', ps_script],
                **run_kwargs,
            )
            if result.returncode == 0 and result.stdout.strip():
                line = result.stdout.strip().splitlines()[0].lower()
                if line.startswith('usb') or '|usb|' in line:
                    return DiskType.USB
                if 'nvme' in line:
                    return DiskType.NVME
                if 'ssd' in line or 'solid state' in line:
                    return DiskType.SSD
                if 'hdd' in line:
                    return DiskType.HDD
        except subprocess.TimeoutExpired:
            logger.warning("Таймаут при определении типа диска")
        except Exception as e:
            logger.debug(f"Ошибка PowerShell: {e}")

        # Fallback через Get-PhysicalDisk / реестр только при неудаче Storage cmdlet
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SYSTEM\CurrentControlSet\Services\disk\Enum") as key:
                count = winreg.QueryValueEx(key, "Count")[0]
                for i in range(count):
                    device = str(winreg.EnumValue(key, i)[1]).lower()
                    if 'nvme' in device:
                        return DiskType.NVME
                    if 'ssd' in device:
                        return DiskType.SSD
        except Exception:
            pass

        return DiskType.UNKNOWN

    def _detect_linux_disk_type(self, root: str) -> DiskType:
        """Определяет тип диска на Linux."""
        try:
            # Читаем информацию о блочных устройствах
            for block in Path('/sys/block').iterdir():
                if not block.name.startswith(('sd', 'nvme', 'vd', 'mmcblk')):
                    continue

                # Проверяем NVMe и rotational (HDD vs SSD)
                if 'nvme' in block.name:
                    return DiskType.NVME

                # Проверяем rotational (HDD vs SSD)
                rotational_file = block / 'queue' / 'rotational'
                if rotational_file.exists():
                    content = rotational_file.read_text().strip()
                    if content == '0':
                        return DiskType.SSD
                    elif content == '1':
                        return DiskType.HDD

        except Exception as e:
            logger.debug(f"Ошибка определения типа диска Linux: {e}")

        return DiskType.UNKNOWN

    def _detect_macos_disk_type(self, root: str) -> DiskType:
        """Определяет тип диска на macOS."""
        try:
            result = subprocess.run(
                ['diskutil', 'info', '-all'],
                capture_output=True, text=True, timeout=10
            )

            if result.returncode == 0:
                output = result.stdout.lower()
                if 'solid state' in output or 'ssd' in output:
                    return DiskType.SSD
                elif 'nvme' in output:
                    return DiskType.NVME
                elif 'usb' in output:
                    return DiskType.USB
                elif 'network' in output or 'nfs' in output or 'smb' in output:
                    return DiskType.NETWORK
                else:
                    return DiskType.HDD

        except Exception as e:
            logger.debug(f"Ошибка diskutil: {e}")

        return DiskType.UNKNOWN

    def get_disk_info(self, path: Path) -> DiskInfo:
        """
        Получает полную информацию о диске.

        Args:
            path: Путь к файлу или папке

        Returns:
            DiskInfo: Информация о диске
        """
        try:
            root = self._get_disk_root(path)
            root_str = str(root)

            # Проверяем кэш
            with self._cache_lock:
                if root_str in self._cache:
                    return self._cache[root_str]

            disk_type = self._detect_disk_type_internal(root)
            profile = PERFORMANCE_PROFILES.get(disk_type, PERFORMANCE_PROFILES[DiskType.UNKNOWN])

            # Получаем информацию о месте
            import shutil
            usage = shutil.disk_usage(root)

            info = DiskInfo(
                path=root,
                disk_type=disk_type,
                total_space_gb=usage.total / (1024**3),
                free_space_gb=usage.free / (1024**3),
                profile=profile
            )

            # Кэшируем
            with self._cache_lock:
                self._cache[root_str] = info

            return info

        except Exception as e:
            logger.error(f"Ошибка получения информации о диске: {e}")
            return DiskInfo(
                path=Path("/"),
                disk_type=DiskType.UNKNOWN,
                profile=PERFORMANCE_PROFILES[DiskType.UNKNOWN]
            )

    def get_performance_profile(self, path: Path) -> PerformanceProfile:
        """
        Получает профиль производительности для диска.

        Args:
            path: Путь к файлу или папке

        Returns:
            PerformanceProfile: Профиль с оптимизированными параметрами
        """
        info = self.get_disk_info(path)
        return info.profile

    def benchmark_disk(self, path: Path, size_mb: int = 10) -> Dict[str, float]:
        """
        Выполняет простой бенчмарк диска.

        Args:
            path: Путь для теста
            size_mb: Размер тестового файла в МБ

        Returns:
            Dict с результатами бенчмарка
        """
        import tempfile

        results = {
            "write_speed_mbps": 0.0,
            "read_speed_mbps": 0.0,
            "random_access_ms": 0.0
        }

        try:
            test_dir = path if path.is_dir() else path.parent

            # Тест записи
            with tempfile.NamedTemporaryFile(dir=test_dir, delete=False) as f:
                test_file = Path(f.name)

            try:
                # Запись
                data = os.urandom(size_mb * 1024 * 1024)
                start = time.perf_counter()
                with open(test_file, 'wb') as f:
                    f.write(data)
                write_time = max(time.perf_counter() - start, 1e-6)
                results["write_speed_mbps"] = size_mb / write_time

                # Чтение
                start = time.perf_counter()
                with open(test_file, 'rb') as f:
                    _ = f.read()
                read_time = max(time.perf_counter() - start, 1e-6)
                results["read_speed_mbps"] = size_mb / read_time

                # Random access
                start = time.perf_counter()
                with open(test_file, 'rb') as f:
                    for idx in range(100):
                        pos = (len(data) // 100) * ((idx * 37) % 100)
                        f.seek(pos)
                        f.read(4096)
                random_time = time.perf_counter() - start
                results["random_access_ms"] = (random_time / 100) * 1000

            finally:
                if test_file.exists():
                    test_file.unlink()

        except Exception as e:
            logger.error(f"Ошибка бенчмарка: {e}")

        return results

    def clear_cache(self):
        """Очищает кэш информации о дисках."""
        with self._cache_lock:
            self._cache.clear()


# Глобальный экземпляр
_global_detector: Optional[DiskDetector] = None
_global_detector_lock = threading.Lock()


def get_disk_detector() -> DiskDetector:
    """Возвращает глобальный экземпляр DiskDetector."""
    global _global_detector
    with _global_detector_lock:
        if _global_detector is None:
            _global_detector = DiskDetector()
        return _global_detector


def get_performance_profile(path: Path) -> PerformanceProfile:
    """Быстрый доступ к профилю производительности."""
    return get_disk_detector().get_performance_profile(path)
