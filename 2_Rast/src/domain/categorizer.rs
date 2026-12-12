use crate::domain::categories::{lookup_extension, lookup_mime, lookup_special_filename};
use crate::domain::entities::CategoryId;
use std::collections::HashMap;
use std::path::Path;

/// Classifies files following Version 1's 5-step priority order:
/// 0. Custom rules (`custom_extension_rules`)
/// 1. Special filenames (`dockerfile`, `makefile`, `.gitignore`, etc.)
/// 2. Compound & single extension lookup
/// 3. Optional deep MIME/signature inspection
/// 4. Fallback `CategoryId::Other`
#[derive(Debug, Clone, Default)]
pub struct Categorizer {
    custom_rules: HashMap<String, CategoryId>,
}

impl Categorizer {
    /// Builds a `Categorizer` parsing `custom_extension_rules` (e.g. `".xyz=Документы; .raw2=Фото и Видео"`).
    #[must_use]
    pub fn new(custom_rules_str: &str) -> Self {
        let mut custom_rules = HashMap::new();
        for chunk in custom_rules_str.split([';', ',', '\n']) {
            let trimmed = chunk.trim();
            if let Some((ext_part, cat_part)) = trimmed.split_once('=') {
                let ext = ext_part.trim().trim_start_matches('.').to_ascii_lowercase();
                if !ext.is_empty()
                    && let Some(cat) = CategoryId::from_name(cat_part)
                {
                    custom_rules.insert(ext, cat);
                }
            }
        }
        Self { custom_rules }
    }

    /// Extracts compound (`.tar.gz`, `.fb2.zip`, `.d.ts`) or single extension in lowercase without leading dot.
    #[must_use]
    pub fn extract_extension(file_name: &str) -> String {
        let lower = file_name.to_ascii_lowercase();
        for compound in ["tar.gz", "tar.bz2", "tar.xz", "tar.zst", "fb2.zip", "d.ts"] {
            if let Some(prefix) = lower.strip_suffix(compound)
                && prefix.ends_with('.')
                && prefix.len() > 1
            {
                return compound.to_owned();
            }
        }
        Path::new(&lower)
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_owned()
    }

    /// Categorizes a file using name, extension, and optional MIME detector callback.
    pub fn categorize_with<F>(
        &self,
        path: &Path,
        deep_signature: bool,
        detect_mime: F,
    ) -> (CategoryId, String)
    where
        F: FnOnce(&Path) -> Option<String>,
    {
        let file_name = path
            .file_name()
            .and_then(|n| n.to_str())
            .unwrap_or_default();
        let lower_name = file_name.to_ascii_lowercase();
        let ext = Self::extract_extension(file_name);

        // 0. Custom user rules
        if !ext.is_empty()
            && let Some(&cat) = self.custom_rules.get(&ext)
        {
            return (cat, "Пользовательские".to_owned());
        }

        // 1. Special filenames
        if let Some((cat, sub)) = lookup_special_filename(&lower_name) {
            return (cat, sub.to_owned());
        }

        // 2. Disambiguate `.mod` (Amiga tracker module vs JVC/Panasonic/Canon MPEG-2 camcorder video)
        if ext == "mod" {
            let has_moi = path.with_extension("MOI").is_file() || path.with_extension("moi").is_file();
            if has_moi
                || (deep_signature
                    && detect_mime(path).is_some_and(|m| m.starts_with("video/")))
            {
                return (CategoryId::PhotoVideo, "Видео".to_owned());
            }
            return (CategoryId::Audio, "Звуковые проекты и плейлисты".to_owned());
        }

        // 3. Compound or single extension
        if !ext.is_empty() {
            if let Some((cat, sub)) = lookup_extension(&ext) {
                return (cat, sub.to_owned());
            }
            if let Some((_, tail)) = ext.rsplit_once('.')
                && let Some((cat, sub)) = lookup_extension(tail)
            {
                return (cat, sub.to_owned());
            }
        }

        // 3. Deep magic-byte / MIME detection
        if deep_signature
            && let Some(mime) = detect_mime(path)
            && let Some((cat, sub)) = lookup_mime(&mime)
        {
            return (cat, sub.to_owned());
        }

        // 4. Fallback
        (CategoryId::Other, "Прочее".to_owned())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn categorizes_compound_extensions_and_special_filenames() {
        let cat = Categorizer::new("");
        let (c1, s1) = cat.categorize_with(Path::new("backup.tar.gz"), false, |_| None);
        assert_eq!(c1, CategoryId::Archives);
        assert_eq!(s1, "Архивы");

        let (c2, _) = cat.categorize_with(Path::new("Dockerfile"), false, |_| None);
        assert_eq!(c2, CategoryId::Code);

        let (c3, s3) = cat.categorize_with(Path::new("book.fb2.zip"), false, |_| None);
        assert_eq!(c3, CategoryId::Documents);
        assert_eq!(s3, "Электронные книги");
    }

    #[test]
    fn custom_rule_overrides_default_mapping() {
        let cat = Categorizer::new(".xyz=Документы; .jpg=Код");
        let (c1, s1) = cat.categorize_with(Path::new("secret.xyz"), false, |_| None);
        assert_eq!(c1, CategoryId::Documents);
        assert_eq!(s1, "Пользовательские");

        let (c2, _) = cat.categorize_with(Path::new("photo.jpg"), false, |_| None);
        assert_eq!(c2, CategoryId::Code);
    }

    #[test]
    fn falls_back_to_mime_when_extension_unknown() {
        let cat = Categorizer::new("");
        let (c1, s1) = cat.categorize_with(Path::new("blob_no_ext"), true, |_| {
            Some("image/png".to_owned())
        });
        assert_eq!(c1, CategoryId::PhotoVideo);
        assert_eq!(s1, "Фотографии");
    }
}
