# ═══════════════════════════════════════════════════════════
# АВТОМАТИЧЕСКИЙ БЭКАП ПРОЕКТА STEAMPUNK
# ═══════════════════════════════════════════════════════════
#
# Этот скрипт создаёт бэкап всех .py файлов каждые N минут.
# Бэкапы хранятся в папке .auto_backups/ с временной меткой.
#
# ИСПОЛЬЗОВАНИЕ:
# 1. Ручной бэкап: .\.auto_backup.ps1
# 2. Автозапуск: Добавить в Планировщик задач Windows
#
# ═══════════════════════════════════════════════════════════

# ── НАСТРОЙКИ ─────────────────────────────────────────────
$PROJECT_ROOT = Split-Path $PSScriptRoot -Parent
$BACKUP_ROOT = Join-Path $PROJECT_ROOT ".auto_backups"
$EXCLUDE_DIRS = @("__pycache__", ".git", ".auto_backups", "cache", "logs")
$INCLUDE_EXTENSIONS = @("*.py", "*.qss", "*.md", "*.yml", "*.yaml", "*.toml", "*.txt")
$MAX_BACKUPS = 10  # Хранить только последние N бэкапов
$INTERVAL_MINUTES = 30  # Интервал авто-бэкапа

# ── ФУНКЦИИ ───────────────────────────────────────────────

function Create-Backup {
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Создание бэкапа..." -ForegroundColor Cyan
    
    $timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
    $backupDir = Join-Path $BACKUP_ROOT $timestamp
    $sourceDir = $PROJECT_ROOT
    
    # Создаём папку бэкапа
    New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
    
    # Копируем файлы
    $fileCount = 0
    foreach ($ext in $INCLUDE_EXTENSIONS) {
        $files = Get-ChildItem -Path $sourceDir -Recurse -Filter $ext -File |
            Where-Object {
                $exclude = $false
                foreach ($excl in $EXCLUDE_DIRS) {
                    if ($_.FullName -like "*\$excl\*") { $exclude = $true; break }
                }
                return -not $exclude
            }
        
        foreach ($file in $files) {
            $baseLen = $sourceDir.TrimEnd('\', '/').Length + 1
            $relativePath = $file.FullName.Substring($baseLen)
            $destPath = Join-Path $backupDir $relativePath
            $destDir = Split-Path $destPath -Parent
            
            if (-not (Test-Path $destDir)) {
                New-Item -ItemType Directory -Force -Path $destDir | Out-Null
            }
            
            Copy-Item $file.FullName -Destination $destPath -Force
            $fileCount++
        }
    }
    
    # Удаляем старые бэкапы
    Cleanup-OldBackups
    
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Бэкап создан: $backupDir ($fileCount файлов)" -ForegroundColor Green
}

function Cleanup-OldBackups {
    $backups = Get-ChildItem -Path $BACKUP_ROOT -Directory | Sort-Object CreationTime -Descending
    if ($backups.Count -gt $MAX_BACKUPS) {
        $toDelete = $backups | Select-Object -Skip $MAX_BACKUPS
        foreach ($backup in $toDelete) {
            Remove-Item $backup.FullName -Recurse -Force
            Write-Host "  Удалён старый бэкап: $($backup.Name)" -ForegroundColor Yellow
        }
    }
}

function Show-Backups {
    Write-Host "`nДоступные бэкапы:" -ForegroundColor Cyan
    $backups = Get-ChildItem -Path $BACKUP_ROOT -Directory | Sort-Object CreationTime -Descending
    if ($backups.Count -eq 0) {
        Write-Host "  Бэкапов нет" -ForegroundColor Yellow
        return
    }
    
    $i = 1
    foreach ($backup in $backups) {
        $fileCount = (Get-ChildItem $backup.FullName -Recurse -File).Count
        $size = (Get-ChildItem $backup.FullName -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1MB
        Write-Host "  $i. $($backup.Name) — $fileCount файлов, $([math]::Round($size, 1)) МБ" -ForegroundColor White
        $i++
    }
}

function Restore-Backup {
    param([int]$Index = 1)
    
    $backups = Get-ChildItem -Path $BACKUP_ROOT -Directory | Sort-Object CreationTime -Descending
    if ($Index -lt 1 -or $Index -gt $backups.Count) {
        Write-Host "Неверный номер бэкапа. Используй Show-Backups для списка." -ForegroundColor Red
        return
    }
    
    $backup = $backups[$Index - 1]
    Write-Host "Восстановление из бэкапа: $($backup.Name)" -ForegroundColor Cyan
    
    $sourceDir = $PROJECT_ROOT
    $files = Get-ChildItem $backup.FullName -Recurse -File
    
    foreach ($file in $files) {
        $relativePath = $file.FullName.Substring($backup.FullName.Length + 1)
        $destPath = Join-Path $sourceDir $relativePath
        $destDir = Split-Path $destPath -Parent
        
        if (-not (Test-Path $destDir)) {
            New-Item -ItemType Directory -Force -Path $destDir | Out-Null
        }
        
        Copy-Item $file.FullName -Destination $destPath -Force
    }
    
    Write-Host "Восстановлено $($files.Count) файлов из $($backup.Name)" -ForegroundColor Green
}

# ── ГЛАВНЫЙ ЦИКЛ ──────────────────────────────────────────

# Если запущен с аргументами — выполняем команду
if ($args.Count -gt 0) {
    switch ($args[0]) {
        "backup" { Create-Backup }
        "list" { Show-Backups }
        "restore" {
            $idx = if ($args.Count -gt 1) { [int]$args[1] } else { 1 }
            Restore-Backup -Index $idx
        }
        default {
            Write-Host "Использование:" -ForegroundColor Yellow
            Write-Host "  .\.auto_backup.ps1 backup    — Создать бэкап"
            Write-Host "  .\.auto_backup.ps1 list      — Показать бэкапы"
            Write-Host "  .\.auto_backup.ps1 restore N — Восстановить бэкап №N"
        }
    }
    exit
}

# Без аргументов — автоматический режим
Write-Host "Автоматический бэкап запущен. Интервал: $INTERVAL_MINUTES мин." -ForegroundColor Cyan
Write-Host "Нажми Ctrl+C для остановки." -ForegroundColor Yellow
Write-Host ""

while ($true) {
    try {
        Create-Backup
        Start-Sleep -Seconds ($INTERVAL_MINUTES * 60)
    } catch {
        Write-Host "Ошибка: $_" -ForegroundColor Red
        Start-Sleep -Seconds 60
    }
}
