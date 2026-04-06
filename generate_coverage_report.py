# -*- coding: utf-8 -*-
"""
Скрипт для генерации сводного отчёта о покрытии тестами.
Использование: python generate_coverage_report.py
"""
import json
from pathlib import Path
from datetime import datetime

def generate_coverage_report():
    """Генерирует сводный отчёт о покрытии."""
    coverage_file = Path(__file__).resolve().parent / "tests" / "reports" / "coverage.json"

    if not coverage_file.exists():
        # Пробуем альтернативный путь
        coverage_file = Path(__file__).resolve().parent / "tests" / "reports" / "coverage" / "coverage.json"
        if not coverage_file.exists():
            print("❌ Файл отчёта о покрытии не найден!")
            print("Запустите сначала: pytest --cov=src --cov-report=json")
            return

    # Парсим JSON отчёт
    try:
        with open(coverage_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"⚠️  Не удалось прочитать JSON: {e}")
        print("=" * 70)
        print("📊 ОТЧЁТ О ПОКРЫТИИ ТЕСТАМИ")
        print("=" * 70)
        print(f"Дата генерации: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")
        print("=" * 70)
        print()
        print("⚠️  Детальный отчёт доступен в HTML формате:")
        print("📁 tests/reports/coverage/index.html")
        print("=" * 70)
        return
    except OSError as e:
        print(f"❌ Ошибка чтения файла: {e}")
        return

    files = data.get('files', {})

    # Группируем по слоям
    layers = {
        'presentation/gui': {'files': 0, 'statements': 0, 'missing': 0},
        'infrastructure': {'files': 0, 'statements': 0, 'missing': 0},
        'application': {'files': 0, 'statements': 0, 'missing': 0},
        'domain': {'files': 0, 'statements': 0, 'missing': 0},
        'shared': {'files': 0, 'statements': 0, 'missing': 0},
    }

    for file_path, file_data in files.items():
        # Нормализуем путь
        if '\\' in file_path:
            file_path = file_path.replace('\\', '/')

        summary = file_data.get('summary', {})
        n_statements = summary.get('executed_lines', 0) + summary.get('missing_lines', 0)
        n_missing = summary.get('missing_lines', 0)

        # Определяем слой
        if 'presentation/gui' in file_path or 'presentation\\gui' in file_path:
            layer = 'presentation/gui'
        elif 'infrastructure' in file_path:
            layer = 'infrastructure'
        elif 'application' in file_path:
            layer = 'application'
        elif 'domain' in file_path:
            layer = 'domain'
        elif 'shared' in file_path:
            layer = 'shared'
        else:
            continue

        layers[layer]['files'] += 1
        layers[layer]['statements'] += n_statements
        layers[layer]['missing'] += n_missing

    # Выводим отчёт
    print("=" * 70)
    print("📊 ОТЧЁТ О ПОКРЫТИИ ТЕСТАМИ")
    print("=" * 70)
    print(f"Дата генерации: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")
    print("=" * 70)
    print()

    total_statements = 0
    total_missing = 0

    print(f"{'Слой':<25} {'Файлов':<10} {'Строк':<10} {'Покрыто':<10} {'Статус'}")
    print("-" * 70)

    for layer_name, layer_data in layers.items():
        statements = layer_data['statements']
        missing = layer_data['missing']
        files = layer_data['files']

        if statements > 0:
            coverage = ((statements - missing) / statements) * 100
        else:
            coverage = 0

        total_statements += statements
        total_missing += missing

        # Определяем статус
        if coverage >= 80:
            status = "🟢 Отлично"
        elif coverage >= 60:
            status = "🟡 Хорошо"
        elif coverage >= 40:
            status = "🟠 Требует внимания"
        else:
            status = "🔴 Критично"

        print(f"{layer_name:<25} {files:<10} {statements:<10} {coverage:>6.1f}%    {status}")

    print("-" * 70)

    if total_statements > 0:
        total_coverage = ((total_statements - total_missing) / total_statements) * 100
    else:
        total_coverage = 0

    print(f"{'ВСЕГО':<25} {'':<10} {total_statements:<10} {total_coverage:>6.1f}%")
    print("=" * 70)

    # Рекомендации
    print()
    print("💡 РЕКОМЕНДАЦИИ:")
    print("-" * 70)

    if total_coverage < 40:
        print("❌ Покрытие критически низкое! Необходимо добавить тесты.")
    elif total_coverage < 60:
        print("⚠️  Покрытие ниже рекомендуемого. Добавьте тесты для критических модулей.")
    elif total_coverage < 80:
        print("✅ Покрытие хорошее. Продолжайте в том же духе!")
    else:
        print("🎉 Отличное покрытие! Проект готов к релизу.")

    print()
    print("📁 Детальный отчёт: tests/reports/coverage/index.html")
    print("=" * 70)

    # Сохраняем отчёт в файл
    report_dir = Path(__file__).resolve().parent / "tests" / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_file = report_dir / "coverage_summary.txt"
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write("=" * 70 + "\n")
        f.write("ОТЧЁТ О ПОКРЫТИИ ТЕСТАМИ\n")
        f.write("=" * 70 + "\n")
        f.write(f"Дата генерации: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n")
        f.write("=" * 70 + "\n\n")

        for layer_name, layer_data in layers.items():
            statements = layer_data['statements']
            missing = layer_data['missing']
            files = layer_data['files']

            if statements > 0:
                coverage = ((statements - missing) / statements) * 100
            else:
                coverage = 0

            f.write(f"{layer_name}: {coverage:.1f}% ({files} файлов, {statements} строк)\n")

        f.write("\n" + "=" * 70 + "\n")
        f.write(f"ОБЩЕЕ ПОКРЫТИЕ: {total_coverage:.1f}%\n")
        f.write("=" * 70 + "\n")

    print(f"📄 Отчёт сохранён: {report_file}")

if __name__ == "__main__":
    generate_coverage_report()
