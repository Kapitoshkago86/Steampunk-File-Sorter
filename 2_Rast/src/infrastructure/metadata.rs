use chrono::{DateTime, Datelike, Local, NaiveDate, NaiveDateTime, Timelike, TimeZone};
use lofty::prelude::{Accessor, AudioFile, TaggedFileExt};
use std::fs::File;
use std::io::{BufReader, Read, Seek, SeekFrom};
use std::path::Path;

/// Seconds between Mac epoch (1904-01-01) and Unix epoch (1970-01-01).
const MAC_TO_UNIX_EPOCH_SECS: u64 = 2_082_844_800;

/// Audio technical and tag metadata for `PreviewDialog`.
#[derive(Debug, Clone, Default)]
pub struct AudioSummary {
    pub duration_secs: u64,
    pub bitrate_kbps: Option<u32>,
    pub sample_rate_hz: Option<u32>,
    pub title: Option<String>,
    pub artist: Option<String>,
    pub album: Option<String>,
    pub year: Option<u32>,
    pub genre: Option<String>,
}

/// Reads the most accurate plausible capture/creation date using the full archive chain:
/// 1. EXIF (`DateTimeOriginal` / `DateTimeDigitized` / `DateTime`)
/// 2. MP4/MOV `mvhd` creation_time atom
/// 3. RIFF AVI `IDIT` chunk (vintage Canon/Nikon/Casio/MiniDV cameras)
/// 4. Sibling `.MOI` camcorder metadata file (JVC/Panasonic/Canon `.mod`)
/// 5. Date parsed from filename (`IMG_20140715_183022`, `2014-07-15`, etc.)
/// 6. Earliest plausible filesystem timestamp (`min(mtime, created)`)
///
/// Rejects dead-battery camera default dates (`1970`, `1980`, `2000-01-01 00:00:00`, etc.),
/// returning `None` so those files go safely into `📅 Проверить дату`.
#[must_use]
pub fn read_media_date(
    path: &Path,
    preserve_exif: bool,
    mtime: DateTime<Local>,
    created: DateTime<Local>,
) -> Option<DateTime<Local>> {
    if preserve_exif {
        if let Some(dt) = read_exif_date(path).filter(|&d| !is_suspicious_camera_date(d)) {
            return Some(dt);
        }
        if let Some(dt) = read_mp4_creation_date(path).filter(|&d| !is_suspicious_camera_date(d)) {
            return Some(dt);
        }
        if let Some(dt) = read_avi_idit_date(path).filter(|&d| !is_suspicious_camera_date(d)) {
            return Some(dt);
        }
        if let Some(dt) = read_moi_sidecar_date(path).filter(|&d| !is_suspicious_camera_date(d)) {
            return Some(dt);
        }
        if let Some(dt) = read_audio_tag_date(path).filter(|&d| !is_suspicious_camera_date(d)) {
            return Some(dt);
        }
    }

    if let Some(dt) = parse_date_from_filename(path).filter(|&d| !is_suspicious_camera_date(d)) {
        return Some(dt);
    }

    let mut candidates = [created, mtime];
    candidates.sort();
    candidates
        .into_iter()
        .find(|&dt| !is_suspicious_camera_date(dt))
}

/// Detects common dead-battery camera factory reset dates or out-of-range timestamps.
#[must_use]
pub fn is_suspicious_camera_date(dt: DateTime<Local>) -> bool {
    let year = dt.year();
    let max_year = Local::now().year() + 1;
    if !(1990..=max_year).contains(&year) {
        return true;
    }
    let is_midnight = dt.hour() == 0 && dt.minute() == 0 && dt.second() == 0;
    let is_jan1 = dt.month() == 1 && dt.day() == 1;
    // Classic dead-battery camera defaults (Canon/Nikon/Sony/Olympus factory epoch)
    is_jan1 && is_midnight && matches!(year, 1998..=2005)
}

/// Returns up to 10 human-readable EXIF `(tag_name, value)` pairs for `PreviewDialog`.
#[must_use]
pub fn read_exif_summary(path: &Path) -> Vec<(String, String)> {
    let Ok(file) = File::open(path) else {
        return Vec::new();
    };
    let mut reader = BufReader::new(file);
    let Ok(exif_data) = exif::Reader::new().read_from_container(&mut reader) else {
        return Vec::new();
    };

    let priority_tags = [
        exif::Tag::DateTimeOriginal,
        exif::Tag::Make,
        exif::Tag::Model,
        exif::Tag::LensModel,
        exif::Tag::ExposureTime,
        exif::Tag::FNumber,
        exif::Tag::PhotographicSensitivity,
        exif::Tag::FocalLength,
        exif::Tag::PixelXDimension,
        exif::Tag::PixelYDimension,
    ];

    let mut out = Vec::new();
    for tag in priority_tags {
        if let Some(field) = exif_data.get_field(tag, exif::In::PRIMARY) {
            out.push((
                tag.to_string(),
                field.display_value().with_unit(&exif_data).to_string(),
            ));
        }
    }
    out
}

/// Reads audio technical properties and ID3/Vorbis/MP4 tags via `lofty` for `PreviewDialog`.
#[must_use]
pub fn read_audio_summary(path: &Path) -> Option<AudioSummary> {
    let tagged = lofty::read_from_path(path).ok()?;
    let props = tagged.properties();
    let tag = tagged.primary_tag().or_else(|| tagged.first_tag());

    Some(AudioSummary {
        duration_secs: props.duration().as_secs(),
        bitrate_kbps: props.audio_bitrate(),
        sample_rate_hz: props.sample_rate(),
        title: tag.and_then(|t| t.title().map(|s| s.into_owned())),
        artist: tag.and_then(|t| t.artist().map(|s| s.into_owned())),
        album: tag.and_then(|t| t.album().map(|s| s.into_owned())),
        year: tag.and_then(Accessor::year),
        genre: tag.and_then(|t| t.genre().map(|s| s.into_owned())),
    })
}

fn read_exif_date(path: &Path) -> Option<DateTime<Local>> {
    let file = File::open(path).ok()?;
    let mut reader = BufReader::new(file);
    let exif_data = exif::Reader::new().read_from_container(&mut reader).ok()?;

    for tag in [
        exif::Tag::DateTimeOriginal,
        exif::Tag::DateTimeDigitized,
        exif::Tag::DateTime,
    ] {
        if let Some(field) = exif_data.get_field(tag, exif::In::PRIMARY) {
            let text = field.display_value().to_string();
            if let Some(dt) = parse_exif_datetime(&text) {
                return Some(dt);
            }
        }
    }
    None
}

fn parse_exif_datetime(raw: &str) -> Option<DateTime<Local>> {
    let cleaned = raw.trim().trim_matches('"');
    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M:%S"] {
        if let Ok(naive) = NaiveDateTime::parse_from_str(cleaned, fmt)
            && let Some(local_dt) = Local.from_local_datetime(&naive).single()
        {
            return Some(local_dt);
        }
    }
    None
}

/// Reads `IDIT` digitization/capture date from vintage RIFF AVI files (Canon/Nikon/Casio/MiniDV).
pub fn read_avi_idit_date(path: &Path) -> Option<DateTime<Local>> {
    let ext = path
        .extension()
        .and_then(|e| e.to_str())
        .map(str::to_ascii_lowercase)?;
    if ext != "avi" {
        return None;
    }
    let mut file = File::open(path).ok()?;
    let mut buf = vec![0_u8; 64 * 1024];
    let n = file.read(&mut buf).ok()?;
    let slice = &buf[..n];
    if slice.len() < 12 || &slice[0..4] != b"RIFF" || &slice[8..12] != b"AVI " {
        return None;
    }

    let pos = slice.windows(4).position(|w| w == b"IDIT")?;
    if pos + 8 > slice.len() {
        return None;
    }
    let chunk_len = u32::from_le_bytes([
        slice[pos + 4],
        slice[pos + 5],
        slice[pos + 6],
        slice[pos + 7],
    ]) as usize;
    let end = (pos + 8 + chunk_len.min(64)).min(slice.len());
    let raw = std::str::from_utf8(&slice[pos + 8..end])
        .ok()?
        .trim_matches(['\0', ' ', '\r', '\n']);

    for fmt in [
        "%a %b %e %H:%M:%S %Y",
        "%a %b %d %H:%M:%S %Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y:%m:%d %H:%M:%S",
    ] {
        if let Ok(naive) = NaiveDateTime::parse_from_str(raw, fmt)
            && let Some(dt) = Local.from_local_datetime(&naive).single()
        {
            return Some(dt);
        }
    }
    None
}

/// Reads JVC/Panasonic/Canon camcorder `.MOI` date for a `.mod` (or `.moi`) file.
pub fn read_moi_sidecar_date(path: &Path) -> Option<DateTime<Local>> {
    let ext = path
        .extension()
        .and_then(|e| e.to_str())
        .map(str::to_ascii_lowercase)?;

    let moi_path = if ext == "moi" {
        path.to_path_buf()
    } else if ext == "mod" {
        let upper = path.with_extension("MOI");
        let lower = path.with_extension("moi");
        if upper.exists() {
            upper
        } else if lower.exists() {
            lower
        } else {
            return None;
        }
    } else {
        return None;
    };

    let mut buf = [0_u8; 16];
    let mut file = File::open(&moi_path).ok()?;
    file.read_exact(&mut buf).ok()?;
    // MOI header: bytes 6..=7 = BE year, 8 = month, 9 = day, 10 = hour, 11 = min
    let year = i32::from(u16::from_be_bytes([buf[6], buf[7]]));
    let month = u32::from(buf[8]);
    let day = u32::from(buf[9]);
    let hour = u32::from(buf[10]);
    let min = u32::from(buf[11]);

    let date = NaiveDate::from_ymd_opt(year, month, day)?;
    let naive = date.and_hms_opt(hour.min(23), min.min(59), 0)?;
    Local.from_local_datetime(&naive).single()
}

/// Extracts plausible dates from camera/smartphone/messenger filenames
/// (e.g. `IMG_20140715_183022.jpg`, `VID-20160322-WA0001.mp4`, `2018-05-09 14.20.00.png`).
#[must_use]
pub fn parse_date_from_filename(path: &Path) -> Option<DateTime<Local>> {
    let stem = path.file_stem()?.to_str()?;
    let bytes = stem.as_bytes();
    let max_year = Local::now().year() + 1;

    // Scan for YYYY[sep?]MM[sep?]DD([sep?]HH[sep?]MM[sep?]SS)?
    for i in 0..bytes.len() {
        if i + 8 > bytes.len() {
            break;
        }
        // Avoid matching inside a longer digit run like a 13-digit Unix timestamp
        if i > 0 && bytes[i - 1].is_ascii_digit() {
            continue;
        }
        if !bytes[i..i + 4].iter().all(u8::is_ascii_digit) {
            continue;
        }
        let Ok(year) = stem[i..i + 4].parse::<i32>() else {
            continue;
        };
        if !(1990..=max_year).contains(&year) {
            continue;
        }

        // Pattern A: YYYY-MM-DD / YYYY_MM_DD / YYYY.MM.DD
        if i + 10 <= bytes.len()
            && matches!(bytes[i + 4], b'-' | b'_' | b'.')
            && bytes[i + 7] == bytes[i + 4]
            && let (Ok(m), Ok(d)) = (
                stem[i + 5..i + 7].parse::<u32>(),
                stem[i + 8..i + 10].parse::<u32>(),
            )
            && let Some(date) = NaiveDate::from_ymd_opt(year, m, d)
        {
            let (hh, mm, ss) = parse_optional_hms(stem, i + 10);
            if let Some(naive) = date.and_hms_opt(hh, mm, ss)
                && let Some(dt) = Local.from_local_datetime(&naive).single()
            {
                return Some(dt);
            }
        }

        // Pattern B: YYYYMMDD (not followed immediately by more digits unless separated)
        let boundary_ok = i + 8 == bytes.len() || !bytes[i + 8].is_ascii_digit();
        if boundary_ok
            && let (Ok(m), Ok(d)) = (
                stem[i + 4..i + 6].parse::<u32>(),
                stem[i + 6..i + 8].parse::<u32>(),
            )
            && let Some(date) = NaiveDate::from_ymd_opt(year, m, d)
        {
            let (hh, mm, ss) = parse_optional_hms(stem, i + 8);
            if let Some(naive) = date.and_hms_opt(hh, mm, ss)
                && let Some(dt) = Local.from_local_datetime(&naive).single()
            {
                return Some(dt);
            }
        }
    }
    None
}

fn parse_optional_hms(stem: &str, start: usize) -> (u32, u32, u32) {
    let bytes = stem.as_bytes();
    if start + 7 <= bytes.len()
        && matches!(bytes[start], b'_' | b'-' | b' ')
        && bytes[start + 1..start + 7].iter().all(u8::is_ascii_digit)
        && let (Ok(h), Ok(m), Ok(s)) = (
            stem[start + 1..start + 3].parse::<u32>(),
            stem[start + 3..start + 5].parse::<u32>(),
            stem[start + 5..start + 7].parse::<u32>(),
        )
        && h < 24
        && m < 60
        && s < 60
    {
        return (h, m, s);
    }
    (12, 0, 0)
}

/// Pure-Rust ISO-BMFF (MP4/MOV/M4V/3GP) `moov -> mvhd` creation_time reader.
fn read_mp4_creation_date(path: &Path) -> Option<DateTime<Local>> {
    let ext = path
        .extension()
        .and_then(|e| e.to_str())
        .map(str::to_ascii_lowercase)?;
    if !matches!(ext.as_str(), "mp4" | "mov" | "m4v" | "3gp" | "qt") {
        return None;
    }

    let mut file = File::open(path).ok()?;
    let file_len = file.metadata().ok()?.len();
    let mut pos = 0_u64;

    while pos + 8 <= file_len {
        file.seek(SeekFrom::Start(pos)).ok()?;
        let mut hdr = [0_u8; 8];
        file.read_exact(&mut hdr).ok()?;
        let mut size = u64::from(u32::from_be_bytes([hdr[0], hdr[1], hdr[2], hdr[3]]));
        let atom = &hdr[4..8];
        let mut header_len = 8_u64;

        if size == 1 && pos + 16 <= file_len {
            let mut ext_sz = [0_u8; 8];
            file.read_exact(&mut ext_sz).ok()?;
            size = u64::from_be_bytes(ext_sz);
            header_len = 16;
        } else if size == 0 {
            size = file_len.saturating_sub(pos);
        }
        if size < header_len {
            break;
        }

        if atom == b"moov" {
            let moov_end = (pos + size).min(file_len);
            return find_mvhd_creation(&mut file, pos + header_len, moov_end);
        }
        pos = pos.saturating_add(size);
    }
    None
}

fn find_mvhd_creation(file: &mut File, mut pos: u64, end: u64) -> Option<DateTime<Local>> {
    while pos + 8 <= end {
        file.seek(SeekFrom::Start(pos)).ok()?;
        let mut hdr = [0_u8; 8];
        file.read_exact(&mut hdr).ok()?;
        let size = u64::from(u32::from_be_bytes([hdr[0], hdr[1], hdr[2], hdr[3]]));
        if size < 8 {
            break;
        }
        if &hdr[4..8] == b"mvhd" {
            let mut payload = [0_u8; 20];
            file.read_exact(&mut payload).ok()?;
            let version = payload[0];
            let mac_secs = if version == 1 {
                u64::from_be_bytes([
                    payload[4], payload[5], payload[6], payload[7], payload[8], payload[9],
                    payload[10], payload[11],
                ])
            } else {
                u64::from(u32::from_be_bytes([
                    payload[4], payload[5], payload[6], payload[7],
                ]))
            };
            if mac_secs > MAC_TO_UNIX_EPOCH_SECS {
                let unix_secs = i64::try_from(mac_secs - MAC_TO_UNIX_EPOCH_SECS).ok()?;
                return Local.timestamp_opt(unix_secs, 0).single();
            }
            return None;
        }
        pos = pos.saturating_add(size);
    }
    None
}

fn read_audio_tag_date(path: &Path) -> Option<DateTime<Local>> {
    let tagged = lofty::read_from_path(path).ok()?;
    let tag = tagged.primary_tag().or_else(|| tagged.first_tag())?;
    let year = tag.year()?;
    if !(1990..=2100).contains(&year) {
        return None;
    }
    let naive = NaiveDate::from_ymd_opt(i32::try_from(year).ok()?, 6, 15)?.and_hms_opt(12, 0, 0)?;
    Local.from_local_datetime(&naive).single()
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    #[test]
    fn parses_mp4_mvhd_creation_date() {
        let dir = TempDir::new().expect("tempdir");
        let path = dir.path().join("clip.mp4");
        let unix_secs: u64 = 1_718_452_800;
        let mac_secs = (unix_secs + MAC_TO_UNIX_EPOCH_SECS) as u32;
        let mut mvhd = Vec::new();
        mvhd.extend_from_slice(&28_u32.to_be_bytes());
        mvhd.extend_from_slice(b"mvhd");
        mvhd.extend_from_slice(&[0, 0, 0, 0]);
        mvhd.extend_from_slice(&mac_secs.to_be_bytes());
        mvhd.extend_from_slice(&[0_u8; 12]);

        let mut moov = Vec::new();
        moov.extend_from_slice(&((8 + mvhd.len()) as u32).to_be_bytes());
        moov.extend_from_slice(b"moov");
        moov.extend_from_slice(&mvhd);
        std::fs::write(&path, &moov).expect("write mp4");

        let dt = read_mp4_creation_date(&path).expect("parsed date");
        assert_eq!(dt.year(), 2024);
        assert_eq!(dt.month(), 6);
    }

    #[test]
    fn parses_avi_idit_chunk_date() {
        let dir = TempDir::new().expect("tempdir");
        let path = dir.path().join("canon_old.avi");
        let date_bytes = b"Tue Jul 15 18:30:22 2014\0";
        let mut payload = Vec::new();
        payload.extend_from_slice(b"RIFF");
        payload.extend_from_slice(&100_u32.to_le_bytes());
        payload.extend_from_slice(b"AVI ");
        payload.extend_from_slice(b"IDIT");
        payload.extend_from_slice(&(date_bytes.len() as u32).to_le_bytes());
        payload.extend_from_slice(date_bytes);
        std::fs::write(&path, &payload).expect("write avi");

        let dt = read_avi_idit_date(&path).expect("avi idit date");
        assert_eq!(dt.year(), 2014);
        assert_eq!(dt.month(), 7);
        assert_eq!(dt.day(), 15);
    }

    #[test]
    fn parses_moi_sidecar_date() {
        let dir = TempDir::new().expect("tempdir");
        let mod_path = dir.path().join("MOV001.MOD");
        let moi_path = dir.path().join("MOV001.MOI");
        std::fs::write(&mod_path, b"video").expect("write mod");
        let mut moi = [0_u8; 16];
        let yr = 2008_u16.to_be_bytes();
        moi[6] = yr[0];
        moi[7] = yr[1];
        moi[8] = 8;
        moi[9] = 24;
        moi[10] = 15;
        moi[11] = 42;
        std::fs::write(&moi_path, moi).expect("write moi");

        let dt = read_moi_sidecar_date(&mod_path).expect("moi date");
        assert_eq!(dt.year(), 2008);
        assert_eq!(dt.month(), 8);
        assert_eq!(dt.day(), 24);
    }

    #[test]
    fn parses_date_from_filename_patterns() {
        let d1 = parse_date_from_filename(Path::new("IMG_20140715_183022.jpg")).expect("img");
        assert_eq!((d1.year(), d1.month(), d1.day(), d1.hour()), (2014, 7, 15, 18));

        let d2 = parse_date_from_filename(Path::new("WhatsApp Video 2020-12-05.mp4")).expect("wa");
        assert_eq!((d2.year(), d2.month(), d2.day()), (2020, 12, 5));

        assert!(parse_date_from_filename(Path::new("vacation_photo.jpg")).is_none());
    }

    #[test]
    fn rejects_dead_battery_camera_dates() {
        let reset_2000 = Local
            .from_local_datetime(
                &NaiveDate::from_ymd_opt(2000, 1, 1)
                    .expect("d")
                    .and_hms_opt(0, 0, 0)
                    .expect("t"),
            )
            .single()
            .expect("dt");
        assert!(is_suspicious_camera_date(reset_2000));

        let valid = Local
            .from_local_datetime(
                &NaiveDate::from_ymd_opt(2003, 5, 19)
                    .expect("d")
                    .and_hms_opt(14, 22, 10)
                    .expect("t"),
            )
            .single()
            .expect("dt");
        assert!(!is_suspicious_camera_date(valid));
    }
}
