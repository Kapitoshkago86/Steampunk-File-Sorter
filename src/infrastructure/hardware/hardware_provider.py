"""
Модуль: hardware_provider.py
Слой: infrastructure.hardware
Назначение: Сбор информации об оборудовании без Qt-зависимостей.
           Содержит коллекторы для CPU, RAM, GPU, дисков, материнской платы, сети, ОС.
           Использует psutil, cpuinfo, GPUtil, pynvml, pyopencl, WMI.
Зависимости: psutil, cpuinfo, GPUtil, pynvml, pyopencl, wmi (Windows), ctypes, platform
"""

import sys
import os
import time
import re
import platform
import socket
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple, Callable

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)

import psutil
try:
    import cpuinfo
except ImportError:
    cpuinfo = None

# GPU (опционально)
try:
    import GPUtil
    GPUTIL_AVAILABLE = True
except ImportError:
    GPUTIL_AVAILABLE = False
try:
    import pynvml
    PYNVML_AVAILABLE = True
except ImportError:
    PYNVML_AVAILABLE = False
try:
    import pyopencl as cl
    PYOPENCL_AVAILABLE = True
except ImportError:
    PYOPENCL_AVAILABLE = False

# Windows API
if platform.system() == 'Windows':
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

    def get_volume_label(drive_root: str) -> str:
        drive_root = drive_root.rstrip('\\') + '\\'
        volume_name_buffer = ctypes.create_unicode_buffer(256)
        file_system_name_buffer = ctypes.create_unicode_buffer(256)
        success = kernel32.GetVolumeInformationW(
            drive_root,
            volume_name_buffer,
            len(volume_name_buffer),
            None, None, None,
            file_system_name_buffer,
            len(file_system_name_buffer)
        )
        if success:
            return volume_name_buffer.value
        return ""

    def get_disk_model_serial(drive_letter: str) -> Tuple[str, str, str, bool]:
        try:
            import wmi
            c = wmi.WMI()
            drive_letter = drive_letter.rstrip(':')
            for disk in c.Win32_DiskDrive():
                for partition in disk.associators("Win32_DiskDriveToDiskPartition"):
                    for logical in partition.associators("Win32_LogicalDiskToPartition"):
                        if logical.DeviceID == drive_letter + ':':
                            model = disk.Model or ""
                            serial = disk.SerialNumber or ""
                            interface = disk.InterfaceType or ""
                            is_ssd = 'SSD' in model.upper() or 'NVMe' in interface.upper()
                            return model, serial, interface, is_ssd
        except Exception as e:
            logger.debug(f"WMI disk info error for {drive_letter}: {e}")
        return "", "", "", False

else:
    def get_volume_label(drive_root: str) -> str:
        return ""
    def get_disk_model_serial(drive_letter: str) -> Tuple[str, str, str, bool]:
        return "", "", "", False

from src.domain.interfaces.hardware_info import (
    HardwareInfoCollector, HardwareInfo, DiskDetails, GPUInfo,
    MotherboardInfo, NetworkAdapterInfo, TemperatureInfo
)

class TimedCache:
    def __init__(self, ttl_seconds: int = 5):
        self._cache: Dict[str, Any] = {}
        self._timestamps: Dict[str, float] = {}
        self.ttl = ttl_seconds

    def get(self, key: str, fetcher: Callable[[], Any]) -> Any:
        now = time.time()
        if key in self._cache and now - self._timestamps[key] < self.ttl:
            return self._cache[key]
        value = fetcher()
        self._cache[key] = value
        self._timestamps[key] = now
        return value

    def invalidate(self, key: str = None):
        if key:
            self._cache.pop(key, None)
            self._timestamps.pop(key, None)
        else:
            self._cache.clear()
            self._timestamps.clear()

_hw_cache = TimedCache(ttl_seconds=5)

def safe_call(func: Callable, *args, default=None, log_error: bool = False, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as e:
        if log_error:
            logger.debug(f"Ошибка в {func.__name__}: {e}")
        return default

def _parse_cache_size(size_str: str) -> int:
    if not size_str:
        return 0
    size_str = size_str.strip().upper()
    match = re.match(r'(\d+(?:\.\d+)?)\s*(KB|MB|GB)', size_str)
    if not match:
        return 0
    value, unit = match.groups()
    value = float(value)
    if unit == 'KB':
        return int(value)
    elif unit == 'MB':
        return int(value * 1024)
    elif unit == 'GB':
        return int(value * 1024 * 1024)
    return 0

class BaseCollector:
    _cache = _hw_cache

    @classmethod
    def get_cache_key(cls, *args) -> str:
        return f"{cls.__name__}:{':'.join(str(a) for a in args)}"

    @classmethod
    def collect_cached(cls, *args, **kwargs):
        key = cls.get_cache_key(*args)
        return cls._cache.get(key, lambda: cls._collect(*args, **kwargs))

    @classmethod
    def _collect(cls, *args, **kwargs):
        raise NotImplementedError

class CPUCollector(BaseCollector):
    @classmethod
    def _collect(cls) -> Tuple[str, str, int, int, int, int, int, float, int]:
        cpu_model = "Неизвестно"
        cpu_arch = ""
        phys_cores = safe_call(psutil.cpu_count, default=0, logical=False)
        log_cores = safe_call(psutil.cpu_count, default=0, logical=True)
        base_freq = 0
        max_freq = 0
        cache_l3 = 0
        used_percent = safe_call(psutil.cpu_percent, default=0.0, interval=0.1)

        if cpuinfo:
            try:
                ci = cpuinfo.get_cpu_info()
                cpu_model = ci.get('brand_raw', 'Неизвестно')
                cpu_arch = ci.get('arch', '')
                hz = ci.get('hz_actual')
                if isinstance(hz, (list, tuple)) and len(hz) >= 2:
                    base_freq = int(hz[0] / 1_000_000)
                hz_max = ci.get('hz_advertised')
                if isinstance(hz_max, (list, tuple)) and len(hz_max) >= 2:
                    max_freq = int(hz_max[0] / 1_000_000)
                l3_str = ci.get('l3_cache_size', '')
                if l3_str:
                    cache_l3 = _parse_cache_size(l3_str)
            except Exception as e:
                logger.debug(f"cpuinfo error: {e}")

        if cpu_model == "Неизвестно" and platform.system() == 'Windows':
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                cpu_model = winreg.QueryValueEx(key, "ProcessorNameString")[0]
                winreg.CloseKey(key)
            except Exception as e:
                logger.debug(f"Registry CPU error: {e}")

        if cpu_model == "Неизвестно":
            cpu_model = platform.processor() or "Неизвестно"

        if base_freq == 0:
            freq = safe_call(psutil.cpu_freq)
            if freq:
                base_freq = int(freq.current)

        recommended_threads = min(max(2, int(log_cores * 0.8) if log_cores else 2), 16)

        return (cpu_model, cpu_arch, phys_cores, log_cores,
                base_freq, max_freq, cache_l3, used_percent, recommended_threads)

class RAMCollector(BaseCollector):
    _memory_type_map = {
        0: "Unknown", 1: "Other", 2: "DRAM", 3: "Synchronous DRAM",
        4: "Cache DRAM", 5: "EDO", 6: "EDRAM", 7: "VRAM", 8: "SRAM",
        9: "RAM", 10: "ROM", 11: "Flash", 12: "EEPROM", 13: "FEPROM",
        14: "EPROM", 15: "CDRAM", 16: "3DRAM", 17: "SDRAM", 18: "SGRAM",
        19: "RDRAM", 20: "DDR", 21: "DDR2", 22: "DDR2 FB-DIMM",
        24: "DDR3", 25: "FBD2", 26: "DDR4", 34: "DDR5",
    }

    @classmethod
    def _collect(cls) -> Tuple[float, str, int, float, float, float, int]:
        mem = safe_call(psutil.virtual_memory)
        if mem is None:
            return (0.0, "", 0, 0.0, 0.0, 0.0, 64)

        total_gb = round(mem.total / (1024 ** 3), 1)
        avail_gb = round(mem.available / (1024 ** 3), 1)
        used_gb = round(mem.used / (1024 ** 3), 1)
        used_percent = round(mem.percent, 1)
        ram_type = ""
        freq = 0

        if platform.system() == 'Windows':
            try:
                import wmi
                w = wmi.WMI()
                memory_modules = list(w.Win32_PhysicalMemory())
                if memory_modules:
                    first = memory_modules[0]
                    smbios_type = getattr(first, 'SMBIOSMemoryType', None)
                    if smbios_type is not None:
                        ram_type = cls._memory_type_map.get(int(smbios_type), "")
                    if not ram_type:
                        mem_type_code = getattr(first, 'MemoryType', None)
                        if mem_type_code is not None:
                            ram_type = cls._memory_type_map.get(int(mem_type_code), "")
                    speed = getattr(first, 'Speed', None)
                    if speed:
                        freq = int(speed)
            except Exception as e:
                logger.debug(f"WMI RAM error: {e}")

        recommended_buffer_mb = min(1024, max(64, int(avail_gb * 1024 * 0.1)))

        return (total_gb, ram_type, freq, avail_gb, used_gb, used_percent, recommended_buffer_mb)

class GPUCollector(BaseCollector):
    @classmethod
    def _collect(cls) -> GPUInfo:
        gpu = GPUInfo()

        if PYNVML_AVAILABLE:
            try:
                pynvml.nvmlInit()
                try:
                    device_count = pynvml.nvmlDeviceGetCount()
                    if device_count > 0:
                        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                        name = pynvml.nvmlDeviceGetName(handle)
                        if isinstance(name, bytes):
                            name = name.decode()
                        gpu.model = name
                        mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                        gpu.memory_gb = round(mem_info.total / (1024 ** 3), 1)
                        try:
                            cuda_ver = pynvml.nvmlSystemGetCudaDriverVersion()
                            gpu.cuda_version = str(cuda_ver)
                        except Exception as e:
                            pass
                        try:
                            driver = pynvml.nvmlSystemGetDriverVersion()
                            if isinstance(driver, bytes):
                                driver = driver.decode()
                            gpu.driver_version = driver
                        except Exception as e:
                            pass
                        gpu.is_nvidia = True
                finally:
                    pynvml.nvmlShutdown()
            except Exception as e:
                logger.debug(f"NVML error: {e}")

        if gpu.model == "Не обнаружена" and GPUTIL_AVAILABLE:
            try:
                gpus = GPUtil.getGPUs()
                if gpus:
                    g = gpus[0]
                    gpu.model = g.name
                    gpu.memory_gb = g.memoryTotal
                    gpu.driver_version = g.driver
                    if "NVIDIA" in g.name:
                        gpu.is_nvidia = True
                    elif "AMD" in g.name or "Radeon" in g.name:
                        gpu.is_amd = True
                    elif "Intel" in g.name:
                        gpu.is_intel = True
            except Exception as e:
                logger.debug(f"GPUtil error: {e}")

        if PYOPENCL_AVAILABLE:
            try:
                platforms = cl.get_platforms()
                gpu.opencl_available = len(platforms) > 0
            except Exception as e:
                pass

        gpu.recommended_for_hashing = (gpu.is_nvidia and gpu.cuda_version) or gpu.opencl_available
        return gpu

class DisksCollector(BaseCollector):
    @classmethod
    def _collect(cls, run_speed_test: bool = False) -> List[DiskDetails]:
        disks = []
        partitions = safe_call(psutil.disk_partitions, default=[])

        for part in partitions:
            if 'cdrom' in part.opts or 'loop' in part.fstype:
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except Exception:
                continue

            if platform.system() == 'Windows':
                drive = part.mountpoint[:2].upper()
                label = get_volume_label(part.mountpoint)
                model, serial, interface, is_ssd = get_disk_model_serial(drive)
            else:
                drive = part.mountpoint
                label = ""
                model = ""
                serial = ""
                interface = ""
                is_ssd = False

            disk_type = cls._determine_disk_type(part.device, usage.total, is_ssd)

            disk = DiskDetails(
                drive=drive,
                label=label,
                model=model,
                type=disk_type,
                fs=part.fstype,
                total_gb=usage.total // (1024 ** 3),
                used_gb=usage.used // (1024 ** 3),
                free_gb=usage.free // (1024 ** 3),
                used_percent=usage.percent,
                is_system=(drive == 'C:' or drive == '/'),
                is_removable=('removable' in part.opts),
                serial=serial,
                interface=interface,
                media_type=disk_type,
                is_ssd=is_ssd,
            )
            disks.append(disk)

        return disks

    @classmethod
    def _determine_disk_type(cls, device_path: str, total_bytes: int, is_ssd: bool) -> str:
        if is_ssd:
            device_lower = device_path.lower()
            if 'nvme' in device_lower:
                return "NVMe"
            else:
                return "SSD"
        device_lower = device_path.lower()
        total_gb = total_bytes // (1024 ** 3)
        if 'nvme' in device_lower:
            return "NVMe"
        if 'ssd' in device_lower:
            return "SSD"
        if 'hdd' in device_lower or 'harddisk' in device_lower:
            return "HDD"
        if total_gb > 1000:
            return "HDD"
        else:
            return "SSD"

class MotherboardCollector(BaseCollector):
    @classmethod
    def _collect(cls) -> MotherboardInfo:
        mb = MotherboardInfo()
        if platform.system() == 'Windows':
            try:
                import wmi
                c = wmi.WMI()
                for board in c.Win32_BaseBoard():
                    mb.manufacturer = board.Manufacturer or "Неизвестно"
                    mb.model = board.Product or "Неизвестно"
                    mb.version = board.Version or ""
                    mb.serial = board.SerialNumber or ""
                    break
                for bios in c.Win32_BIOS():
                    mb.bios_vendor = bios.Manufacturer or ""
                    mb.bios_version = bios.SMBIOSBIOSVersion or ""
                    mb.bios_date = bios.ReleaseDate or ""
                    break
            except Exception as e:
                logger.debug(f"WMI motherboard error: {e}")

            if mb.manufacturer == "Неизвестно" or mb.model == "Неизвестно":
                try:
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS")
                    mb.manufacturer = winreg.QueryValueEx(key, "BaseBoardManufacturer")[0]
                    mb.model = winreg.QueryValueEx(key, "BaseBoardProduct")[0]
                    mb.version = winreg.QueryValueEx(key, "BaseBoardVersion")[0]
                    mb.serial = winreg.QueryValueEx(key, "BaseBoardSerialNumber")[0]
                    mb.bios_vendor = winreg.QueryValueEx(key, "BIOSVendor")[0]
                    mb.bios_version = winreg.QueryValueEx(key, "BIOSVersion")[0]
                    mb.bios_date = winreg.QueryValueEx(key, "BIOSReleaseDate")[0]
                    winreg.CloseKey(key)
                except Exception as e:
                    logger.debug(f"Registry motherboard error: {e}")
        return mb

class NetworkCollector(BaseCollector):
    @classmethod
    def _collect(cls) -> List[NetworkAdapterInfo]:
        adapters = []
        stats = safe_call(psutil.net_if_stats, default={})
        addrs = safe_call(psutil.net_if_addrs, default={})
        for iface, addr_list in addrs.items():
            info = NetworkAdapterInfo(name=iface)
            stat = stats.get(iface)
            if stat:
                info.is_up = stat.isup
                info.speed = stat.speed if stat.speed else 0
            for addr in addr_list:
                if addr.family == socket.AF_INET:
                    info.ipv4.append(addr.address)
                elif addr.family == socket.AF_INET6:
                    info.ipv6.append(addr.address)
                elif addr.family == psutil.AF_LINK:
                    info.mac_address = addr.address
            adapters.append(info)
        return adapters

class TemperatureCollector(BaseCollector):
    @classmethod
    def _collect(cls) -> TemperatureInfo:
        temps = TemperatureInfo()
        if platform.system() == 'Windows':
            error_msg = ""
            try:
                import wmi
                c = wmi.WMI(namespace="root\\wmi")
                for ts in c.MSAcpi_ThermalZoneTemperature():
                    temp_k = ts.CurrentTemperature / 10.0
                    temp_c = temp_k - 273.15
                    if temps.cpu is None:
                        temps.cpu = round(temp_c, 1)
            except Exception as e:
                error_msg = str(e)
                if "0x80041003" in error_msg or "Access is denied" in error_msg:
                    logger.debug("WMI temperature: Требуемые права администратора (ожидаемое поведение)")
                else:
                    logger.debug(f"WMI temperature: {type(e).__name__}: {e}")

            if PYNVML_AVAILABLE:
                try:
                    pynvml.nvmlInit()
                    try:
                        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                        temps.gpu = float(temp)
                    finally:
                        pynvml.nvmlShutdown()
                except Exception as e:
                    logger.debug(f"NVML temperature: {type(e).__name__} (может быть нормально если нет GPU NVIDIA)")
        return temps

class OSCollector(BaseCollector):
    @classmethod
    def _collect(cls) -> Tuple[str, str, str, str, str, str]:
        os_name = platform.system()
        os_version = platform.version()
        os_build = ""
        if platform.system() == 'Windows':
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")
                os_version = winreg.QueryValueEx(key, "ProductName")[0]
                os_build = winreg.QueryValueEx(key, "CurrentBuild")[0]
                winreg.CloseKey(key)
            except Exception as e:
                win_ver = safe_call(platform.win32_ver, default=("", "", "", ""))
                os_build = win_ver[1] if len(win_ver) > 1 else ''
        os_arch = platform.machine()
        os_lang = "Неизвестно"
        try:
            import locale
            lang, _ = locale.getdefaultlocale()
            os_lang = lang if lang else "Неизвестно"
        except Exception as e:
            pass

        os_theme = "Системная"
        if platform.system() == 'Windows':
            try:
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
                )
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                winreg.CloseKey(key)
                os_theme = "Светлая" if value == 1 else "Тёмная"
            except Exception as e:
                pass

        return (os_name, os_version, os_build, os_arch, os_lang, os_theme)

class HardwareCollector(HardwareInfoCollector):
    @staticmethod
    def collect(force_refresh: bool = False, run_speed_test: bool = False) -> HardwareInfo:
        if force_refresh:
            _hw_cache.invalidate()

        info = HardwareInfo()

        (info.cpu_model, info.cpu_architecture,
         info.cpu_physical_cores, info.cpu_logical_cores,
         info.cpu_base_freq_mhz, info.cpu_max_freq_mhz,
         info.cpu_cache_l3_kb, info.cpu_used_percent,
         info.cpu_recommended_threads) = CPUCollector.collect_cached()

        (info.ram_total_gb, info.ram_type, info.ram_freq_mhz,
         info.ram_available_gb, info.ram_used_gb,
         info.ram_used_percent, info.ram_recommended_buffer_mb) = RAMCollector.collect_cached()

        info.gpu = GPUCollector.collect_cached()
        info.disks = DisksCollector.collect_cached(run_speed_test=run_speed_test)
        info.motherboard = MotherboardCollector.collect_cached()
        info.network = NetworkCollector.collect_cached()
        info.temperatures = TemperatureCollector.collect_cached()

        (info.os_name, info.os_version, info.os_build,
         info.os_arch, info.os_lang, info.os_theme) = OSCollector.collect_cached()

        return info

    @staticmethod
    def recommend_settings(hw_info: HardwareInfo) -> Dict[str, Any]:
        system_disk = next((d for d in hw_info.disks if d.is_system), None)
        if system_disk is None and hw_info.disks:
            system_disk = hw_info.disks[0]

        disk_type = system_disk.type if system_disk else 'unknown'
        if disk_type in ('NVMe', 'SSD'):
            disk_threads = hw_info.cpu_recommended_threads
        else:
            disk_threads = 2

        rec = {
            'threads': min(hw_info.cpu_recommended_threads, disk_threads),
            'buffer_size_kb': 64,
            'hash_algorithm': 'xxhash' if disk_type in ['NVMe', 'SSD'] else 'sha256',
            'use_gpu': hw_info.gpu.recommended_for_hashing,
            'min_free_space_mb': 1000 if disk_type == 'HDD' else 500,
            'recommended_mode': _get_mode_name(disk_type, hw_info.cpu_logical_cores),
            'warnings': []
        }

        if hw_info.ram_available_gb < 2:
            rec['warnings'].append("Мало свободной памяти (<2 ГБ) — возможны замедления")
        if disk_type == 'HDD' and hw_info.cpu_logical_cores > 8:
            rec['warnings'].append("HDD не выиграет от большого количества потоков — ограничено 2 потоками")
        if system_disk and system_disk.used_percent > 90:
            rec['warnings'].append(f"Диск почти заполнен ({system_disk.used_percent:.0f}%) — риск нехватки места")

        return rec

def collect_hardware_info(force_refresh: bool = False, run_speed_test: bool = False) -> HardwareInfo:
    return HardwareCollector.collect(force_refresh=force_refresh, run_speed_test=run_speed_test)

def recommend_settings(hw_info: HardwareInfo) -> Dict[str, Any]:
    return HardwareCollector.recommend_settings(hw_info)

def _get_mode_name(disk_type: str, core_count: int) -> str:
    mode_map = {
        'NVMe': 'Ультра-быстрый (NVMe)',
        'SSD': 'Быстрый (SSD)',
        'hybrid': 'Сбалансированный (гибридный)',
        'HDD': 'Экономичный (HDD)',
        'unknown': 'Стандартный'
    }
    base = mode_map.get(disk_type, 'Стандартный')
    if core_count >= 16:
        return f"{base} — Многопоточный"
    return base

def get_optimal_thread_count() -> int:
    hw = collect_hardware_info()
    rec = recommend_settings(hw)
    return rec.get('threads', 2)

def clear_cache():
    _hw_cache.invalidate()
