Размер: 0.33 КБ
Строк: 11
═══════════════════════════════════════════════════════════════════════════

# Скрипт сборки исполняемого файла
# Требует: pip install pyinstaller

pyinstaller --onefile --windowed --name "FileSorterPro" ^
    --icon="assets/icon.ico" ^
    --add-data "src;src" ^
    --hidden-import=PyQt6 ^
    --hidden-import=loguru ^
    --hidden-import=psutil ^
    launchers/gui_app.py