# -*- coding: utf-8 -*-
"""
Модуль: gpu_hasher.py
Слой: infrastructure.processors
Назначение: GPU-ускоренное хеширование файлов через OpenCL.
           Поддержка CUDA (через PyOpenCL) и fallback на CPU.
Зависимости: pyopencl, numpy, hashlib, pathlib, logging
"""

import hashlib
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import threading

logger = logging.getLogger(__name__)

# Попытка импорта OpenCL
try:
    import pyopencl as cl
    import numpy as np
    OPENCL_AVAILABLE = True
    logger.info("OpenCL доступен для GPU-ускорения хеширования")
except ImportError:
    OPENCL_AVAILABLE = False
    logger.info("OpenCL недоступен, будет использоваться CPU")

# Попытка импорта xxhash
try:
    import xxhash
    XXHASH_AVAILABLE = True
except ImportError:
    XXHASH_AVAILABLE = False


class GPUHasher:
    """
    Класс для GPU-ускоренного хеширования файлов.
    Использует OpenCL для параллельного вычисления хешей.
    """

    # OpenCL kernel для xxhash-like хеширования (упрощённая версия)
    OPENCL_KERNEL = """
    __kernel void hash_chunk(
        __global const uchar* data,
        __global ulong* results,
        const ulong chunk_size,
        const ulong total_size
    ) {
        ulong gid = get_global_id(0);
        ulong start = gid * chunk_size;
        ulong end = min(start + chunk_size, total_size);

        // Простой хеш (FNV-1a вариант)
        ulong hash = 14695981039346656037UL;
        for (ulong i = start; i < end; i++) {
            hash ^= data[i];
            hash *= 1099511628211UL;
        }
        results[gid] = hash;
    }
    """

    MAX_GPU_FILE_SIZE = 128 * 1024 * 1024  # 128 МБ: защита от OOM при полной загрузке в OpenCL

    def __init__(self, use_gpu: bool = True, chunk_size: int = 256 * 1024,
                 max_workers: int = 4):
        """
        Инициализация GPU-хешера.

        Args:
            use_gpu: Использовать GPU если доступно
            chunk_size: Размер чанка для чтения (256KB по умолчанию)
            max_workers: Количество потоков для CPU fallback
        """
        self.use_gpu = use_gpu and OPENCL_AVAILABLE
        self.chunk_size = chunk_size
        self.max_workers = max_workers
        self._context = None
        self._queue = None
        self._program = None
        self._gpu_lock = threading.Lock()

        if self.use_gpu:
            self._init_opencl()

    def _init_opencl(self) -> bool:
        """Инициализация OpenCL контекста."""
        try:
            # Выбираем платформу и устройство
            platforms = cl.get_platforms()
            if not platforms:
                logger.warning("OpenCL платформы не найдены")
                self.use_gpu = False
                return False

            # Предпочитаем NVIDIA или AMD GPU
            device = None
            for platform in platforms:
                devices = platform.get_devices()
                for d in devices:
                    device_type = cl.device_type.to_string(d.type)
                    if 'GPU' in device_type:
                        device = d
                        logger.info(f"Выбрано GPU устройство: {d.name}")
                        break
                if device:
                    break

            if device is None:
                # Fallback на любое доступное устройство
                for platform in platforms:
                    devices = platform.get_devices()
                    if devices:
                        device = devices[0]
                        logger.info(f"Используется устройство: {device.name}")
                        break

            if device is None:
                logger.warning("OpenCL устройства не найдены")
                self.use_gpu = False
                return False

            self._context = cl.Context([device])
            self._queue = cl.CommandQueue(self._context)
            self._program = cl.Program(self._context, self.OPENCL_KERNEL).build()

            logger.info("OpenCL успешно инициализирован")
            return True

        except Exception as e:
            logger.error(f"Ошибка инициализации OpenCL: {e}")
            self.use_gpu = False
            return False

    def is_gpu_available(self) -> bool:
        """Проверяет доступность GPU."""
        return self.use_gpu and self._context is not None

    def get_device_info(self) -> Optional[Dict[str, str]]:
        """Возвращает информацию о GPU устройстве."""
        if not self.is_gpu_available():
            return None

        try:
            device = self._context.devices[0]
            return {
                "name": device.name,
                "vendor": device.vendor,
                "type": cl.device_type.to_string(device.type),
                "memory": f"{device.global_mem_size // (1024*1024)} MB",
                "compute_units": str(device.max_compute_units),
            }
        except Exception:
            return None

    def hash_file(self, file_path: Path, algo: str = 'xxhash') -> Optional[str]:
        """
        Вычисляет хеш файла.

        Args:
            file_path: Путь к файлу
            algo: Алгоритм хеширования ('xxhash', 'sha256', 'md5')

        Returns:
            Хеш-строка или None при ошибке
        """
        try:
            stat = file_path.stat()
            size = stat.st_size

            if size == 0:
                # Пустые файлы получают детерминированный хеш
                return hashlib.sha256(b"").hexdigest()

            # Для GPU используем специальный метод только при допустимом размере (защита от OOM)
            if self.use_gpu and algo == 'xxhash' and 1024 * 1024 < size <= self.MAX_GPU_FILE_SIZE:
                return self._hash_file_gpu(file_path, algo)
            return self._hash_file_cpu(file_path, algo)

        except (OSError, IOError) as e:
            logger.error(f"Ошибка чтения файла {file_path}: {e}")
            return None
        except Exception as e:
            logger.error(f"Непредвиденная ошибка при хешировании {file_path}: {e}")
            return None

    def _hash_file_cpu(self, file_path: Path, algo: str = 'xxhash') -> Optional[str]:
        """CPU-реализация хеширования."""
        try:
            if algo == 'xxhash' and XXHASH_AVAILABLE:
                hasher = xxhash.xxh64()
            elif algo == 'sha256':
                hasher = hashlib.sha256()
            elif algo == 'md5':
                hasher = hashlib.md5()
            else:
                hasher = hashlib.sha256()

            with open(file_path, 'rb') as f:
                while True:
                    chunk = f.read(self.chunk_size)
                    if not chunk:
                        break
                    hasher.update(chunk)

            return hasher.hexdigest()

        except Exception as e:
            logger.error(f"Ошибка CPU хеширования {file_path}: {e}")
            return None

    def _hash_file_gpu(self, file_path: Path, fallback_algo: str = 'xxhash') -> Optional[str]:
        """GPU-реализация хеширования через OpenCL (потокобезопасная)."""
        try:
            with open(file_path, 'rb') as f:
                data = f.read()

            data_size = len(data)
            if data_size == 0:
                return hashlib.sha256(b"").hexdigest()
            np_data = np.frombuffer(data, dtype=np.uint8)

            num_chunks = (data_size + self.chunk_size - 1) // self.chunk_size
            results = np.zeros(num_chunks, dtype=np.uint64)

            mf = cl.mem_flags
            with self._gpu_lock:
                data_buf = cl.Buffer(self._context, mf.READ_ONLY | mf.COPY_HOST_PTR, hostbuf=np_data)
                results_buf = cl.Buffer(self._context, mf.WRITE_ONLY, results.nbytes)
                try:
                    self._program.hash_chunk(
                        self._queue, (num_chunks,), None,
                        data_buf, results_buf,
                        np.uint64(self.chunk_size), np.uint64(data_size)
                    )
                    cl.enqueue_copy(self._queue, results, results_buf)
                finally:
                    data_buf.release()
                    results_buf.release()

            return f"gpu:{hashlib.sha256(results.tobytes()).hexdigest()}"

        except Exception as e:
            logger.warning(f"GPU хеширование не удалось, fallback на CPU ({fallback_algo}): {e}")
            return self._hash_file_cpu(file_path, fallback_algo)

    def hash_files_batch(self, files: List[Path], algo: str = 'xxhash',
                         progress_callback: Optional[Callable[[int, int], None]] = None,
                         cancel_check: Optional[Callable[[], bool]] = None) -> Dict[Path, str]:
        """
        Массовое хеширование файлов с многопоточностью.

        Args:
            files: Список путей к файлам
            algo: Алгоритм хеширования
            progress_callback: Callback для прогресса
            cancel_check: Функция проверки отмены

        Returns:
            Словарь {путь: хеш}
        """
        results = {}
        total = len(files)
        processed = 0

        def hash_single(file_path: Path) -> Tuple[Path, Optional[str]]:
            return file_path, self.hash_file(file_path, algo)

        num_workers = min(2, self.max_workers) if self.use_gpu else self.max_workers
        cancelled = False
        executor = ThreadPoolExecutor(max_workers=num_workers)
        try:
            futures = {executor.submit(hash_single, f): f for f in files}
            for future in as_completed(futures):
                if cancel_check and cancel_check():
                    logger.info("Массовое хеширование отменено")
                    cancelled = True
                    break
                try:
                    file_path, hash_val = future.result()
                    if hash_val is not None:
                        results[file_path] = hash_val
                except Exception as e:
                    logger.error(f"Ошибка при хешировании: {e}")
                processed += 1
                if progress_callback:
                    progress_callback(processed, total)
        finally:
            executor.shutdown(wait=not cancelled, cancel_futures=cancelled)

        return results

    def cleanup(self):
        """Освобождение ресурсов GPU (потокобезопасно)."""
        with self._gpu_lock:
            self._program = None
            self._queue = None
            self._context = None
            self.use_gpu = False
        logger.debug("Ресурсы GPU освобождены")

    def __del__(self):
        self.cleanup()


# Глобальный экземпляр для переиспользования
_global_hasher: Optional[GPUHasher] = None
_global_hasher_lock = threading.Lock()


def get_gpu_hasher(use_gpu: bool = True) -> GPUHasher:
    """Возвращает глобальный экземпляр GPUHasher (потокобезопасно)."""
    global _global_hasher
    with _global_hasher_lock:
        if _global_hasher is None:
            _global_hasher = GPUHasher(use_gpu=use_gpu)
        return _global_hasher


def is_gpu_acceleration_available() -> bool:
    """Проверяет доступность GPU-ускорения."""
    return OPENCL_AVAILABLE
