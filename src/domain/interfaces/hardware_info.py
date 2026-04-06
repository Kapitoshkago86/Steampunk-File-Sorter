from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

@dataclass
class DiskInfo:
    drive: str = ""
    label: str = ""
    model: str = ""
    type: str = "Неизвестно"
    fs: str = ""
    total_gb: int = 0
    used_gb: int = 0
    free_gb: int = 0
    used_percent: float = 0.0
    is_system: bool = False
    is_removable: bool = False

@dataclass
class GPUInfo:
    model: str = "Не обнаружена"
    memory_gb: float = 0.0
    cuda_version: str = ""
    driver_version: str = ""
    opencl_available: bool = False
    recommended_for_hashing: bool = False
    is_nvidia: bool = False
    is_amd: bool = False
    is_intel: bool = False

@dataclass
class MotherboardInfo:
    manufacturer: str = "Неизвестно"
    model: str = "Неизвестно"
    version: str = ""
    serial: str = ""
    bios_vendor: str = ""
    bios_version: str = ""
    bios_date: str = ""

@dataclass
class NetworkAdapterInfo:
    name: str = ""
    mac_address: str = ""
    ipv4: List[str] = field(default_factory=list)
    ipv6: List[str] = field(default_factory=list)
    is_up: bool = False
    speed: int = 0

@dataclass
class TemperatureInfo:
    cpu: Optional[float] = None
    gpu: Optional[float] = None
    motherboard: Optional[float] = None
    disks: Dict[str, float] = field(default_factory=dict)

@dataclass
class DiskDetails(DiskInfo):
    model: str = ""
    serial: str = ""
    interface: str = ""
    media_type: str = ""
    temperature_c: Optional[float] = None
    is_ssd: bool = False

@dataclass
class HardwareInfo:
    timestamp: datetime = field(default_factory=datetime.now)
    cpu_model: str = "Неизвестно"
    cpu_architecture: str = ""
    cpu_physical_cores: int = 0
    cpu_logical_cores: int = 0
    cpu_base_freq_mhz: int = 0
    cpu_max_freq_mhz: int = 0
    cpu_cache_l3_kb: int = 0
    cpu_used_percent: float = 0.0
    cpu_recommended_threads: int = 2

    ram_total_gb: float = 0.0
    ram_type: str = ""
    ram_freq_mhz: int = 0
    ram_available_gb: float = 0.0
    ram_used_gb: float = 0.0
    ram_used_percent: float = 0.0
    ram_recommended_buffer_mb: int = 64

    gpu: GPUInfo = field(default_factory=GPUInfo)
    disks: List[DiskDetails] = field(default_factory=list)
    motherboard: MotherboardInfo = field(default_factory=MotherboardInfo)
    network: List[NetworkAdapterInfo] = field(default_factory=list)
    temperatures: TemperatureInfo = field(default_factory=TemperatureInfo)

    os_name: str = ""
    os_version: str = ""
    os_build: str = ""
    os_arch: str = ""
    os_lang: str = ""
    os_theme: str = ""

class HardwareInfoCollector(ABC):
    @abstractmethod
    def collect(self, force_refresh: bool = False, run_speed_test: bool = False) -> HardwareInfo:
        pass

    @abstractmethod
    def recommend_settings(self, hw_info: HardwareInfo) -> Dict[str, Any]:
        pass