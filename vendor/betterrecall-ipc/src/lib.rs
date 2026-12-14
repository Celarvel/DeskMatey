// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) Celarvel
//! BetterRecall's trusted overlapped pipe client, with a small contracts adapter.
#![cfg(windows)]
extern crate self as br_contracts;
pub mod cancel;
mod contracts;
pub use contracts::{InstallLayout, PipeNames};
pub mod ipc {
    pub mod pipe_client;
    pub mod pipe_stream;
    pub mod process_info;
}
#[derive(Debug, thiserror::Error)]
pub enum LineError {
    #[error("Line exceeds {0} bytes")]
    TooLong(usize),
    #[error("I/O error")]
    Io(#[from] std::io::Error),
}
mod log {
    pub struct Log;
    impl Log {
        // Upstream messages may contain image paths. Keep them out of application logs.
        pub fn info(_: &str) {}
        pub fn warn(_: &str) {}
    }
}
mod win32 {
    pub fn win32_to_io(e: windows::core::Error) -> std::io::Error {
        std::io::Error::from_raw_os_error(e.code().0 & 0xffff)
    }
    pub fn current_process_id() -> u32 {
        // SAFETY: read-only process identifier lookup.
        unsafe { windows::Win32::System::Threading::GetCurrentProcessId() }
    }
    pub fn process_id_to_session_id(pid: u32) -> Option<u32> {
        let mut session = 0;
        // SAFETY: session points to a valid stack output variable.
        unsafe { windows::Win32::System::RemoteDesktop::ProcessIdToSessionId(pid, &mut session) }.ok()?;
        Some(session)
    }
    pub fn tick_count64() -> i64 {
        // SAFETY: read-only monotonic system uptime.
        unsafe { windows::Win32::System::SystemInformation::GetTickCount64() as i64 }
    }
}
