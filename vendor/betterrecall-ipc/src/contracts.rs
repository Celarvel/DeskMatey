// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) Celarvel
// Selected br-contracts layout methods, preserved for the trusted public pipe.
use std::{ffi::{OsString,c_void},io,path::{Path,PathBuf}};
use std::os::windows::ffi::{OsStrExt,OsStringExt};
use windows::Win32::Foundation::{CloseHandle,GetLastError,HANDLE,HLOCAL,LocalFree};
use windows::Win32::Security::Authorization::ConvertSidToStringSidW;
use windows::Win32::Security::{GetTokenInformation,TOKEN_QUERY,TOKEN_USER,TokenUser};
use windows::Win32::Storage::FileSystem::{CreateFileW,FILE_FLAG_BACKUP_SEMANTICS,FILE_NAME_NORMALIZED,FILE_SHARE_DELETE,FILE_SHARE_READ,FILE_SHARE_WRITE,GetFinalPathNameByHandleW,GetFullPathNameW,OPEN_EXISTING};
use windows::Win32::System::Threading::{GetCurrentProcess,OpenProcessToken};
use windows::core::{PCWSTR,PWSTR};
struct OwnedHandle(HANDLE);
impl Drop for OwnedHandle { fn drop(&mut self) {
    // SAFETY: this guard owns the handle and closes it once.
    unsafe { let _ = CloseHandle(self.0); }
} }
struct LocalMem(*mut c_void);
impl Drop for LocalMem { fn drop(&mut self) {
    // SAFETY: this guard owns the LocalAlloc pointer returned by SID conversion.
    unsafe { let _ = LocalFree(Some(HLOCAL(self.0))); }
} }

pub fn full_path(path: &Path) -> io::Result<PathBuf> {
    if path.as_os_str().is_empty() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "path is empty",
        ));
    }
    let wide: Vec<u16> = path.as_os_str().encode_wide().chain(Some(0)).collect();
    if wide[..wide.len() - 1].contains(&0) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "path contains null byte",
        ));
    }
    let mut buf = vec![0u16; 1024];
    loop {
        // SAFETY: wide is NUL-terminated UTF-16 and buf is a valid writable u16 slice.
        let len = unsafe { GetFullPathNameW(PCWSTR(wide.as_ptr()), Some(&mut buf), None) };
        if len == 0 {
            return Err(io::Error::last_os_error());
        }
        if (len as usize) < buf.len() {
            return Ok(PathBuf::from(OsString::from_wide(&buf[..len as usize])));
        }
        buf.resize(len as usize + 1, 0);
    }
}
fn final_path(path: &Path) -> Option<PathBuf> {
    let wide: Vec<u16> = path.as_os_str().encode_wide().chain(Some(0)).collect();
    // SAFETY: wide is NUL-terminated UTF-16; returned handle is immediately wrapped in OwnedHandle.
    let h = unsafe {
        CreateFileW(
            PCWSTR(wide.as_ptr()),
            0,
            FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
            None,
            OPEN_EXISTING,
            FILE_FLAG_BACKUP_SEMANTICS,
            None,
        )
    }
    .ok()?;
    let _guard = OwnedHandle(h);
    let mut buf = vec![0u16; 1024];
    // SAFETY: h is a live file handle guarded by _guard and buf is a valid writable u16 slice.
    let mut n = unsafe { GetFinalPathNameByHandleW(h, &mut buf, FILE_NAME_NORMALIZED) };
    if n == 0 {
        return None;
    }
    if n as usize >= buf.len() {
        buf.resize(n as usize + 1, 0);
        // SAFETY: h is still alive and buf has been resized to hold the required path length.
        n = unsafe { GetFinalPathNameByHandleW(h, &mut buf, FILE_NAME_NORMALIZED) };
        if n == 0 || n as usize >= buf.len() {
            return None;
        }
    }
    let s = OsString::from_wide(&buf[..n as usize])
        .to_string_lossy()
        .into_owned();
    let cleaned = if s.get(..8).is_some_and(|p| p.eq_ignore_ascii_case(r"\\?\UNC\")) {
        format!(r"\\{}", &s[8..])
    } else if let Some(stripped) = s.strip_prefix(r"\\?\") {
        stripped.to_string()
    } else {
        s
    };
    if cleaned.len() > 3 {
        Some(PathBuf::from(cleaned.trim_end_matches('\\')))
    } else {
        Some(PathBuf::from(cleaned))
    }
}
pub struct InstallLayout;
impl InstallLayout {
pub fn real_path(path: &Path) -> PathBuf {
        if path.to_string_lossy().trim().is_empty() {
            return path.to_path_buf();
        }
        let Ok(mut full) = full_path(path) else {
            return path.to_path_buf();
        };
        let full_str = full.to_string_lossy();
        if full_str.len() > 3 && full_str.ends_with('\\') {
            full = PathBuf::from(full_str.trim_end_matches('\\'));
        }
        let mut rest: Vec<OsString> = Vec::new();
        let mut cur = Some(full.as_path());
        while let Some(p) = cur {
            if p.exists()
                && let Some(mut real) = final_path(p)
            {
                for part in rest.into_iter().rev() {
                    real.push(part);
                }
                return real;
            }
            if let Some(leaf) = p.file_name()
                && !leaf.is_empty()
            {
                rest.push(leaf.to_os_string());
                cur = p.parent();
            } else {
                break;
            }
        }
        full
    }
}

pub struct PipeNames;
impl PipeNames {
pub fn user_sid() -> io::Result<String> {
        // SAFETY: token and SID buffer lifetimes are guarded by OwnedHandle/LocalMem; buf holds TOKEN_USER returned by GetTokenInformation and sid_pwstr is NUL-terminated UTF-16.
        unsafe {
            let mut token = HANDLE::default();
            OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token)
                .map_err(|e| io::Error::from_raw_os_error(e.code().0))?;
            let _token_guard = OwnedHandle(token);

            let mut needed = 0u32;
            let _ = GetTokenInformation(token, TokenUser, None, 0, &mut needed);
            if needed == 0 {
                return Err(io::Error::from_raw_os_error(GetLastError().0 as i32));
            }
            let mut buf = vec![0u8; needed as usize];
            GetTokenInformation(
                token,
                TokenUser,
                Some(buf.as_mut_ptr().cast::<c_void>()),
                needed,
                &mut needed,
            )
            .map_err(|e| io::Error::from_raw_os_error(e.code().0))?;

            let user = &*(buf.as_ptr().cast::<TOKEN_USER>());
            let mut sid_pwstr = PWSTR::null();
            ConvertSidToStringSidW(user.User.Sid, &mut sid_pwstr)
                .map_err(|e| io::Error::from_raw_os_error(e.code().0))?;
            let _sid_guard = LocalMem(sid_pwstr.0.cast::<c_void>());
            let mut len = 0usize;
            while *sid_pwstr.0.add(len) != 0 {
                len += 1;
            }
            let slice = std::slice::from_raw_parts(sid_pwstr.0, len);
            Ok(OsString::from_wide(slice).to_string_lossy().into_owned())
        }
    }
pub fn base(configured: &str) -> &str {
        for prefix in [r"\\.\pipe\", r"\pipe\"] {
            if configured.len() >= prefix.len()
                && configured.is_char_boundary(prefix.len())
                && configured[..prefix.len()].eq_ignore_ascii_case(prefix)
            {
                return &configured[prefix.len()..];
            }
        }
        configured
    }
}
