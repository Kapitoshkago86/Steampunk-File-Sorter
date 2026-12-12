use crate::domain::entities::{CategoryId, SortResult};
use crate::domain::error::SorterError;
use crate::presentation::theme::format_bytes;
use chrono::{Datelike, Local};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

/// Generates a steampunk-styled HTML archive summary `_Летопись_архива.html` in `dest_root`.
pub fn write_archive_chronicle_html(
    dest_root: &Path,
    result: &SortResult,
) -> Result<PathBuf, SorterError> {
    std::fs::create_dir_all(dest_root).map_err(|e| SorterError::io(dest_root, e))?;
    let report_path = dest_root.join("_Летопись_архива.html");

    let mut by_year: BTreeMap<String, (usize, u64)> = BTreeMap::new();
    for item in &result.scanned_files {
        if !item.category.is_media() {
            continue;
        }
        let year_key = item.date_taken.map_or_else(
            || "Проверить дату".to_owned(),
            |dt| format!("{:04}", dt.year()),
        );
        let entry = by_year.entry(year_key).or_insert((0, 0));
        entry.0 += 1;
        entry.1 = entry.1.saturating_add(item.size);
    }

    let mut year_rows = String::new();
    for (year, (count, bytes)) in &by_year {
        year_rows.push_str(&format!(
            "<tr><td>{year}</td><td>{count}</td><td>{}</td></tr>\n",
            format_bytes(*bytes)
        ));
    }
    if year_rows.is_empty() {
        year_rows.push_str("<tr><td colspan='3'>Медиафайлы по годам не обнаружены</td></tr>\n");
    }

    let mut cat_rows = String::new();
    for cat in CategoryId::ALL {
        let (count, bytes) = result.category_stats.get(&cat).copied().unwrap_or((0, 0));
        if count > 0 {
            cat_rows.push_str(&format!(
                "<tr><td>{} ({})</td><td>{count}</td><td>{}</td></tr>\n",
                cat.as_str(),
                cat.steampunk_label(),
                format_bytes(bytes)
            ));
        }
    }

    let now_str = Local::now().format("%Y-%m-%d %H:%M:%S").to_string();
    let html = format!(
        r#"<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Летопись архива — 2 Rast</title>
<style>
  body {{ background:#150c04; color:#e8c878; font-family:Georgia, serif; margin:28px; }}
  h1, h2 {{ color:#f5e060; border-bottom:1px solid #7a5010; padding-bottom:6px; }}
  .grid {{ display:flex; gap:16px; flex-wrap:wrap; margin-bottom:20px; }}
  .card {{ background:#1e1006; border:1px solid #c89020; border-radius:6px; padding:12px 18px; min-width:170px; }}
  .val {{ font-family:'Courier New', monospace; font-size:20px; color:#80e820; font-weight:bold; }}
  table {{ width:100%; border-collapse:collapse; margin-top:10px; margin-bottom:24px; background:#1e1006; }}
  th, td {{ border:1px solid #4a3008; padding:8px 12px; text-align:left; }}
  th {{ background:#38180a; color:#f5e060; }}
</style>
</head>
<body>
<h1>⚙ Летопись архива — Механический Сортировщик (2 Rast)</h1>
<p>Сформировано: <b>{now_str}</b></p>
<div class="grid">
  <div class="card"><div>Всего файлов</div><div class="val">{}</div></div>
  <div class="card"><div>Общий объём</div><div class="val">{}</div></div>
  <div class="card"><div>Уложено в архив</div><div class="val">{}</div></div>
  <div class="card"><div>Удалено 100% копий</div><div class="val">{}</div></div>
  <div class="card"><div>Сбережено места</div><div class="val">{}</div></div>
  <div class="card"><div>Ошибок</div><div class="val">{}</div></div>
</div>
<h2>📅 Хронология Фото и Видео по годам</h2>
<table>
  <tr><th>Год</th><th>Файлов</th><th>Объём</th></tr>
  {year_rows}
</table>
<h2>📦 Разбивка по отсекам</h2>
<table>
  <tr><th>Категория</th><th>Файлов</th><th>Объём</th></tr>
  {cat_rows}
</table>
</body>
</html>
"#,
        result.total_files,
        format_bytes(result.total_size_bytes),
        result.files_moved,
        result.duplicates_removed,
        format_bytes(result.space_saved_bytes),
        result.errors_count
    );

    std::fs::write(&report_path, html).map_err(|e| SorterError::io(&report_path, e))?;
    Ok(report_path)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::domain::entities::FileItem;
    use chrono::TimeZone;
    use tempfile::TempDir;

    #[test]
    fn generates_archive_chronicle_html() {
        let dir = TempDir::new().expect("tempdir");
        let now = Local::now();
        let dt_2014 = Local.with_ymd_and_hms(2014, 7, 15, 12, 0, 0).single().expect("dt");

        let mut res = SortResult {
            total_files: 1,
            total_size_bytes: 2048,
            files_moved: 1,
            scanned_files: vec![FileItem {
                path: dir.path().join("img.jpg"),
                name: "img.jpg".to_owned(),
                size: 2048,
                extension: "jpg".to_owned(),
                modified_time: now,
                created_time: now,
                relative_parent: None,
                is_hidden: false,
                is_system: false,
                category: CategoryId::PhotoVideo,
                subcategory: "Фотографии".to_owned(),
                date_taken: Some(dt_2014),
                error: None,
            }],
            ..SortResult::default()
        };
        res.category_stats.insert(CategoryId::PhotoVideo, (1, 2048));

        let out = write_archive_chronicle_html(dir.path(), &res).expect("write html");
        let text = std::fs::read_to_string(out).expect("read html");
        assert!(text.contains("2014"));
        assert!(text.contains("Летопись архива"));
    }
}
