use crate::domain::entities::ConflictStrategy;
use crate::domain::error::SorterError;
use chrono::Local;
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};

/// One entry in `logs/file_operations.jsonl` supporting atomic session undo.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct JournalRecord {
    pub timestamp: String,
    pub session_id: String,
    pub op: String,
    pub src: Option<String>,
    pub dst: Option<String>,
}

/// Checks if `dst` equals `src` or is nested inside `src` (which would cause recursive loops).
#[must_use]
pub fn is_forbidden_sort_nesting(src: &Path, dst: &Path) -> bool {
    let norm = |p: &Path| {
        p.canonicalize()
            .unwrap_or_else(|_| p.to_path_buf())
            .to_string_lossy()
            .trim_end_matches(['\\', '/'])
            .to_ascii_lowercase()
    };
    let s = norm(src);
    let d = norm(dst);
    if s.is_empty() || d.is_empty() {
        return false;
    }
    if s == d {
        return true;
    }
    d.starts_with(&format!("{s}\\")) || d.starts_with(&format!("{s}/"))
}

/// Returns `true` if `path` appears to be exclusively locked by another process.
#[must_use]
pub fn is_file_locked(path: &Path) -> bool {
    OpenOptions::new().read(true).write(true).open(path).is_err()
}

/// Checks if a destination path is inside dangerous Windows system directories.
#[must_use]
pub fn is_system_protected_path(path: &Path) -> bool {
    let norm = path.to_string_lossy().to_ascii_lowercase();
    for env_key in ["SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"] {
        if let Ok(val) = std::env::var(env_key) {
            let sys = val.to_ascii_lowercase();
            if !sys.is_empty() && norm.starts_with(&sys) {
                return true;
            }
        }
    }
    false
}

/// Sanitizes a filename component by replacing Windows-illegal characters.
#[must_use]
pub fn sanitize_filename(name: &str) -> String {
    name.chars()
        .map(|c| match c {
            '<' | '>' | ':' | '"' | '/' | '\\' | '|' | '?' | '*' => '_',
            c if c.is_control() => '_',
            c => c,
        })
        .collect()
}

/// Shortens filename stem if the total path exceeds `max_len`.
#[must_use]
pub fn shorten_target_path(target: &Path, max_len: usize) -> PathBuf {
    let s = target.to_string_lossy();
    if s.chars().count() <= max_len || max_len < 40 {
        return target.to_path_buf();
    }
    let Some(parent) = target.parent() else {
        return target.to_path_buf();
    };
    let stem = target
        .file_stem()
        .and_then(|v| v.to_str())
        .unwrap_or("file");
    let ext = target
        .extension()
        .and_then(|v| v.to_str())
        .map(|e| format!(".{e}"))
        .unwrap_or_default();

    let parent_len = parent.to_string_lossy().chars().count() + 1;
    let ext_len = ext.chars().count();
    let budget = max_len.saturating_sub(parent_len + ext_len).max(8);
    let truncated: String = stem.chars().take(budget).collect();
    parent.join(format!("{truncated}{ext}"))
}

/// Resolves destination path conflicts (`Suffix`, `Overwrite`, `Skip`) while tracking
/// reserved paths across concurrent worker threads.
pub fn resolve_conflict(
    desired: &Path,
    strategy: ConflictStrategy,
    reserved: &mut HashSet<PathBuf>,
) -> Result<Option<PathBuf>, SorterError> {
    let exists = desired.exists() || reserved.contains(desired);
    if !exists {
        reserved.insert(desired.to_path_buf());
        return Ok(Some(desired.to_path_buf()));
    }

    match strategy {
        ConflictStrategy::Skip => Ok(None),
        ConflictStrategy::Overwrite => {
            reserved.insert(desired.to_path_buf());
            Ok(Some(desired.to_path_buf()))
        }
        ConflictStrategy::Suffix => {
            let parent = desired.parent().unwrap_or_else(|| Path::new("."));
            let stem = desired
                .file_stem()
                .and_then(|s| s.to_str())
                .unwrap_or("file");
            let ext = desired
                .extension()
                .and_then(|e| e.to_str())
                .map(|e| format!(".{e}"))
                .unwrap_or_default();

            for i in 1_usize..100_000 {
                let candidate = parent.join(format!("{stem} ({i}){ext}"));
                if !candidate.exists() && !reserved.contains(&candidate) {
                    reserved.insert(candidate.clone());
                    return Ok(Some(candidate));
                }
            }
            Err(SorterError::FileExists(desired.to_path_buf()))
        }
    }
}

/// Moves `src` to `dst`, creating parent folders and falling back to buffered copy+delete
/// when moving across drives/filesystems.
pub fn move_file_safe(
    src: &Path,
    dst: &Path,
    overwrite: bool,
    buffer_kb: usize,
) -> Result<(), SorterError> {
    if let Some(parent) = dst.parent() {
        std::fs::create_dir_all(parent).map_err(|e| SorterError::io(parent, e))?;
    }
    if overwrite && dst.exists() {
        std::fs::remove_file(dst).map_err(|e| SorterError::io(dst, e))?;
    }
    match std::fs::rename(src, dst) {
        Ok(()) => Ok(()),
        Err(_) => {
            copy_with_buffer(src, dst, buffer_kb)?;
            std::fs::remove_file(src).map_err(|e| SorterError::io(src, e))?;
            Ok(())
        }
    }
}

/// Buffered file copy used for backups and cross-device moves.
pub fn copy_with_buffer(src: &Path, dst: &Path, buffer_kb: usize) -> Result<(), SorterError> {
    if let Some(parent) = dst.parent() {
        std::fs::create_dir_all(parent).map_err(|e| SorterError::io(parent, e))?;
    }
    let buf_len = buffer_kb.clamp(32, 4096) * 1024;
    let mut reader = BufReader::with_capacity(
        buf_len,
        File::open(src).map_err(|e| SorterError::io(src, e))?,
    );
    let mut writer = std::io::BufWriter::with_capacity(
        buf_len,
        File::create(dst).map_err(|e| SorterError::io(dst, e))?,
    );
    std::io::copy(&mut reader, &mut writer).map_err(|e| SorterError::io(dst, e))?;
    writer.flush().map_err(|e| SorterError::io(dst, e))?;
    Ok(())
}

/// Removes a file either to the OS Recycle Bin or permanently.
pub fn remove_file_safe(path: &Path, use_recycle_bin: bool) -> Result<(), SorterError> {
    if use_recycle_bin {
        trash::delete(path).map_err(|e| SorterError::InvalidPath(format!("trash delete failed: {e}")))
    } else {
        std::fs::remove_file(path).map_err(|e| SorterError::io(path, e))
    }
}

/// Appends a record to `logs/file_operations.jsonl`.
pub fn append_journal_record(log_dir: &Path, record: &JournalRecord) -> Result<(), SorterError> {
    std::fs::create_dir_all(log_dir).map_err(|e| SorterError::io(log_dir, e))?;
    let path = log_dir.join("file_operations.jsonl");
    let mut file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&path)
        .map_err(|e| SorterError::io(&path, e))?;
    let line = serde_json::to_string(record)?;
    writeln!(file, "{line}").map_err(|e| SorterError::io(&path, e))?;
    Ok(())
}

/// Reads the moves from the most recent non-undone session in `file_operations.jsonl`.
pub fn read_last_undoable_session(
    log_dir: &Path,
) -> Result<(String, Vec<(PathBuf, PathBuf)>), SorterError> {
    let path = log_dir.join("file_operations.jsonl");
    if !path.exists() {
        return Err(SorterError::NothingToUndo);
    }
    let file = File::open(&path).map_err(|e| SorterError::io(&path, e))?;
    let reader = BufReader::new(file);

    let mut records = Vec::new();
    for line in reader.lines().map_while(Result::ok) {
        if let Ok(rec) = serde_json::from_str::<JournalRecord>(&line) {
            records.push(rec);
        }
    }

    let undone: HashSet<String> = records
        .iter()
        .filter(|r| r.op == "undo")
        .map(|r| r.session_id.clone())
        .collect();

    let last_session = records
        .iter()
        .rev()
        .find(|r| r.op == "move" && !undone.contains(&r.session_id))
        .map(|r| r.session_id.clone())
        .ok_or(SorterError::NothingToUndo)?;

    let moves: Vec<(PathBuf, PathBuf)> = records
        .into_iter()
        .filter(|r| r.session_id == last_session && r.op == "move")
        .filter_map(|r| Some((PathBuf::from(r.src?), PathBuf::from(r.dst?))))
        .collect();

    if moves.is_empty() {
        return Err(SorterError::NothingToUndo);
    }

    Ok((last_session, moves))
}

/// Bottom-up cleanup of empty subdirectories inside `root`, never removing `root` itself.
pub fn remove_empty_subdirectories(root: &Path) -> usize {
    let mut dirs: Vec<PathBuf> = jwalk::WalkDir::new(root)
        .skip_hidden(false)
        .follow_links(false)
        .into_iter()
        .flatten()
        .filter(|e| e.file_type().is_dir() && e.path() != root)
        .map(|e| e.path())
        .collect();

    dirs.sort_by_key(|p| std::cmp::Reverse(p.components().count()));

    let mut removed = 0_usize;
    for dir in dirs {
        if std::fs::remove_dir(&dir).is_ok() {
            removed += 1;
        }
    }
    removed
}

/// Logs deleted duplicate paths to `logs/deleted_duplicates.log`.
pub fn log_deleted_duplicate(
    log_dir: &Path,
    removed: &Path,
    kept: &Path,
    size: u64,
    recycled: bool,
) -> Result<(), SorterError> {
    std::fs::create_dir_all(log_dir).map_err(|e| SorterError::io(log_dir, e))?;
    let path = log_dir.join("deleted_duplicates.log");
    let mut file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&path)
        .map_err(|e| SorterError::io(&path, e))?;
    let payload = serde_json::json!({
        "timestamp": Local::now().to_rfc3339(),
        "removed": removed.to_string_lossy(),
        "kept": kept.to_string_lossy(),
        "size": size,
        "recycled": recycled,
    });
    writeln!(file, "{payload}").map_err(|e| SorterError::io(&path, e))?;
    Ok(())
}
