// SPDX-License-Identifier: AGPL-3.0-only
use serde_json::{Value, json};
pub fn glance(enabled: bool) -> Value {
    if !enabled {
        return json!({"status":"unavailable","reason":"desktop_glances_disabled"});
    }
    snapshot()
}
#[cfg(windows)]
fn snapshot() -> Value {
    use windows::Win32::System::{
        SystemInformation::GetTickCount,
        Threading::{OpenProcess, PROCESS_QUERY_LIMITED_INFORMATION, QueryFullProcessImageNameW},
    };
    use windows::Win32::UI::{
        Input::KeyboardAndMouse::{GetLastInputInfo, LASTINPUTINFO},
        WindowsAndMessaging::{GetForegroundWindow, GetWindowTextW, GetWindowThreadProcessId},
    };
    use windows::{Win32::Foundation::CloseHandle, core::PWSTR};
    let mut title = vec![0u16; 512];
    let mut image = vec![0u16; 1024];
    let mut pid = 0;
    let mut input = LASTINPUTINFO {
        cbSize: std::mem::size_of::<LASTINPUTINFO>() as u32,
        dwTime: 0,
    };
    // SAFETY: read-only desktop queries use bounded, owned output buffers. No image capture or input hook.
    let (title_len, image_len, idle) = unsafe {
        let window = GetForegroundWindow();
        let title_len = GetWindowTextW(window, &mut title).max(0) as usize;
        GetWindowThreadProcessId(window, Some(&mut pid));
        let mut size = image.len() as u32;
        let image_len =
            if let Ok(handle) = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid) {
                let ok = QueryFullProcessImageNameW(
                    handle,
                    windows::Win32::System::Threading::PROCESS_NAME_WIN32,
                    PWSTR(image.as_mut_ptr()),
                    &mut size,
                )
                .is_ok();
                let _ = CloseHandle(handle);
                if ok { size as usize } else { 0 }
            } else {
                0
            };
        let idle = if GetLastInputInfo(&mut input).as_bool() {
            Some(GetTickCount().wrapping_sub(input.dwTime) / 1000)
        } else {
            None
        };
        (title_len, image_len, idle)
    };
    let image = String::from_utf16_lossy(&image[..image_len]);
    let app = std::path::Path::new(&image)
        .file_name()
        .map(|x| x.to_string_lossy().to_string());
    json!({"status":"ok","foreground_app":app,"window_title":String::from_utf16_lossy(&title[..title_len]),
        "idle_seconds":idle,"local_time":chrono::Local::now().to_rfc3339(),"source":"text_only_foreground_snapshot",
        "untrusted_observation":true})
}
#[cfg(not(windows))]
fn snapshot() -> Value {
    json!({"status":"unavailable","reason":"windows_only"})
}
