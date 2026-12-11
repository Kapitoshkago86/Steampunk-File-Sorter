use crate::domain::error::SorterError;
use std::path::Path;
use std::process::Command;

const REG_BASE: &str = r"HKCU\Software\Classes\Directory\shell\SteampunkSorter2";
const REG_CMD: &str = r"HKCU\Software\Classes\Directory\shell\SteampunkSorter2\command";

/// Checks whether the Explorer context menu entry `"Разобрать в 2 Rast"` is registered for the current user.
#[must_use]
pub fn is_context_menu_installed() -> bool {
    #[cfg(windows)]
    {
        Command::new("reg.exe")
            .args(["query", REG_BASE])
            .output()
            .is_ok_and(|o| o.status.success())
    }
    #[cfg(not(windows))]
    {
        false
    }
}

/// Registers `"Разобрать в 2 Rast"` in the Windows Explorer folder context menu under `HKCU` (no admin required).
pub fn install_context_menu(exe_path: &Path) -> Result<(), SorterError> {
    #[cfg(windows)]
    {
        let exe_str = exe_path.to_string_lossy();
        run_reg(&[
            "add",
            REG_BASE,
            "/ve",
            "/t",
            "REG_SZ",
            "/d",
            "Разобрать в 2 Rast",
            "/f",
        ])?;
        run_reg(&[
            "add",
            REG_BASE,
            "/v",
            "Icon",
            "/t",
            "REG_SZ",
            "/d",
            &format!("{exe_str},0"),
            "/f",
        ])?;
        run_reg(&[
            "add",
            REG_CMD,
            "/ve",
            "/t",
            "REG_SZ",
            "/d",
            &format!("\"{exe_str}\" \"%1\""),
            "/f",
        ])?;
        Ok(())
    }
    #[cfg(not(windows))]
    {
        let _ = exe_path;
        Err(SorterError::InvalidPath(
            "windows context menu is only supported on windows".to_owned(),
        ))
    }
}

/// Removes `"Разобрать в 2 Rast"` from the Windows Explorer folder context menu (`HKCU`).
pub fn uninstall_context_menu() -> Result<(), SorterError> {
    #[cfg(windows)]
    {
        let out = Command::new("reg.exe")
            .args(["delete", REG_BASE, "/f"])
            .output()
            .map_err(|e| SorterError::InvalidPath(format!("reg.exe failed: {e}")))?;
        if !out.status.success() && is_context_menu_installed() {
            return Err(SorterError::InvalidPath(
                "failed to remove context menu key".to_owned(),
            ));
        }
        Ok(())
    }
    #[cfg(not(windows))]
    {
        Ok(())
    }
}

#[cfg(windows)]
fn run_reg(args: &[&str]) -> Result<(), SorterError> {
    let out = Command::new("reg.exe")
        .args(args)
        .output()
        .map_err(|e| SorterError::InvalidPath(format!("reg.exe failed: {e}")))?;
    if !out.status.success() {
        let stderr = String::from_utf8_lossy(&out.stderr);
        return Err(SorterError::InvalidPath(format!("reg.exe error: {stderr}")));
    }
    Ok(())
}
