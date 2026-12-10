# -*- coding: utf-8 -*-
"""
Модуль: hardware_advice.py
Слой: presentation.gui.views
Назначение: Преобразование данных HardwareInfo и рекомендаций в данные для панелей и советов оптимизатора.
"""
from typing import Any, Dict, List, Optional, Tuple

from src.domain.interfaces.hardware_info import HardwareInfo


def generate_disk_advice(total_gb: float, free_gb: float, used_pct: float) -> str:
    """Формирует текстовый совет по состоянию заполненности диска."""
    if used_pct > 90:
        return f"⚠ КРИТИЧНО: диск заполнен на {used_pct:.0f}%! Рекомендуется очистка и дедупликация."
    if used_pct > 75:
        return f"⚡ ВНИМАНИЕ: диск заполнен на {used_pct:.0f}%. Рекомендуется дедупликация."
    if free_gb < 5:
        return "⚠ МАЛО МЕСТА: осталось <5 ГБ. Пора освободить хранилище."
    return f"✓ Диск в норме. Свободно {free_gb:.1f} ГБ из {total_gb:.1f} ГБ."


def build_hardware_view_payload(
    hw_info: HardwareInfo,
    rec: Optional[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], float, float, List[str], bool]:
    """
    Возвращает (disks_data, cpu_pct, disk_pct, tips, is_unknown_hw) для обновления GUI.
    """
    disks_data = [
        {
            'drive': d.drive,
            'label': d.label,
            'type': d.type,
            'total_gb': d.total_gb,
            'used_gb': d.used_gb,
            'free_gb': d.free_gb,
            'used_percent': d.used_percent,
            'is_system': d.is_system,
        }
        for d in (hw_info.disks or [])
    ]

    cpu_pct = float(getattr(hw_info, 'cpu_used_percent', 0.0) or 0.0)
    disk_pct = 0.0
    sys_disk = None
    if hw_info.disks:
        sys_disk = next((d for d in hw_info.disks if d.is_system), hw_info.disks[0])
        disk_pct = float(getattr(sys_disk, 'used_percent', 0.0) or 0.0)

    tips: List[str] = []
    if isinstance(rec, dict):
        if rec.get('explanation'):
            tips.append(rec['explanation'])
        elif rec.get('recommended_mode'):
            tips.append(
                f"Режим: {rec['recommended_mode']} · Потоков: {rec.get('threads', 'авто')} · "
                f"Хеш: {str(rec.get('hash_algorithm', 'xxhash')).upper()}"
            )
        tips.extend(rec.get('warnings') or [])
    if sys_disk is not None:
        tips.append(generate_disk_advice(sys_disk.total_gb, sys_disk.free_gb, sys_disk.used_percent))

    is_unknown = hw_info.cpu_model == "Неизвестно" and hw_info.ram_total_gb == 0
    return disks_data, cpu_pct, disk_pct, tips, is_unknown
