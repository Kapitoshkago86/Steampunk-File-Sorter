# 🏗️ Архитектура

## Слои Clean Architecture
1. **Domain** — бизнес-логика (не зависит ни от чего)
2. **Application** — use cases (зависит от Domain)
3. **Infrastructure** — реализации (зависит от Domain)
4. **Presentation** — GUI (зависит от Application)

## Точка входа
`launchers/gui_app.py`

## Стандарты
- Файлы ≤800 строк (монолиты до 4000)
- Type hints во всех публичных API
- Docstrings в классах и методах