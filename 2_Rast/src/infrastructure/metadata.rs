use chrono::{DateTime, Local, NaiveDate, NaiveDateTime, TimeZone};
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

/// Reads capture/creation date from EXIF, MP4/MOV `mvhd` atom, audio tags, or falls back to `mtime`.
#[must_use]
pub fn read_media_date(
    path: &Path,
    preserve_exif: bool,
    mtime: DateTime<Local>,
) -> Option<DateTime<Local>> {
    if preserve_exif {
        if let Some(dt) = read_exif_date(path) {
            return Some(dt);
        }
        if let Some(dt) = read_mp4_creation_date(path) {
            return Some(dt);
        }
        if let Some(dt) = read_audio_tag_date(path) {
            return Some(dt);
        }
    }
    Some(mtime)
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
            out.push((tag.to_string(), field.display_value().with_unit(&exif_data).to_string()));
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
    if !(1970..=2100).contains(&year) {
        return None;
    }
    let naive = NaiveDate::from_ymd_opt(i32::try_from(year).ok()?, 1, 1)?.and_hms_opt(0, 0, 0)?;
    Local.from_local_datetime(&naive).single()
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::Datelike;
    use tempfile::TempDir;

    #[test]
    fn parses_mp4_mvhd_creation_date() {
        let dir = TempDir::new().expect("tempdir");
        let path = dir.path().join("clip.mp4");
        // Build minimal moov -> mvhd (version 0) for 2024-06-15 12:00:00 UTC
        let unix_secs: u64 = 1_718_452_800;
        let mac_secs = (unix_secs + MAC_TO_UNIX_EPOCH_SECS) as u32;
        let mut mvhd = Vec::new();
        mvhd.extend_from_slice(&28_u32.to_be_bytes());
        mvhd.extend_from_slice(b"mvhd");
        mvhd.extend_from_slice(&[0, 0, 0, 0]); // version 0 + flags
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
}
