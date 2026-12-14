// SPDX-License-Identifier: AGPL-3.0-only
//! Typed, read-only verbs on BetterRecall's public pipe. No UI/private pipe, unlock, or store access.
use matey_core::{Action, Detail, Settings};
use serde_json::{Value, json};
fn unavailable(reason: &str) -> Value {
    json!({"status":"unavailable","error":"unavailable","reason":reason})
}
/// Connectivity only: does not query history, unlock the store, or request thumbnails.
pub fn probe() -> Value {
    request_pipe("status")
}
fn valid_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 128
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')
}
pub fn execute(action: &Action, settings: &Settings) -> Value {
    if !settings.memory_enabled {
        return unavailable("betterrecall_disabled");
    }
    match action {
        Action::SearchMemory { query, period } => {
            if query.trim().is_empty() || query.len() > 2048 {
                return unavailable("invalid_query");
            }
            let mut request = json!({"q":query,"limit":6});
            if let Some(period) = period {
                let Some((from, to)) = period_window(period) else {
                    return unavailable("unsupported_time_period");
                };
                if from >= to {
                    return json!({"status":"ok","hits":[]});
                }
                request["from"] = json!(from.to_rfc3339());
                request["to"] = json!(to.to_rfc3339());
            }
            let result = request_pipe(&format!("search {request}"));
            if result["status"] != "ok" {
                return result;
            }
            let hits=result["data"]["results"].as_array().map(|hits| hits.iter().take(6).map(|hit| json!({
                "id":hit["id"],"time":hit["ts"],"app":hit["app"],"title":clip(&hit["title"],256),"snippet":clip(&hit["snippet"],1024)
            })).collect::<Vec<_>>()).unwrap_or_default();
            json!({"status":"ok","hits":hits,"untrusted_observation":true})
        }
        Action::OpenMemory { id } if valid_id(id) => {
            let result = request_pipe(&format!("get {id}"));
            if result["status"] != "ok" {
                return result;
            }
            json!({"status":"ok","id":id,"text":clip(&result["data"]["text"],6000),"untrusted_observation":true})
        }
        Action::ViewMemory { id, detail } if valid_id(id) => {
            if !settings.thumbnails_enabled {
                return unavailable("thumbnails_disabled");
            }
            let width = if *detail == Detail::Low { 448 } else { 896 };
            let text = request_pipe(&format!("get {id}"));
            if text["status"] != "ok" {
                return text;
            }
            let image = request_pipe(&format!("thumb {id} {width}"));
            if image["status"] != "ok" {
                return image;
            }
            let data = &image["data"];
            let Some(encoded) = data["base64"]
                .as_str()
                .filter(|s| s.len() < 2 * 1024 * 1024)
            else {
                return unavailable("invalid_thumbnail");
            };
            use base64::Engine as _;
            let Ok(bytes) = base64::engine::general_purpose::STANDARD.decode(encoded) else {
                return unavailable("invalid_thumbnail");
            };
            if data["mime"] != "image/webp"
                || bytes.len() < 12
                || &bytes[..4] != b"RIFF"
                || &bytes[8..12] != b"WEBP"
                || data["width"].as_u64().is_none_or(|n| n > 1280)
                || data["height"].as_u64().is_none_or(|n| n > 4096)
            {
                return unavailable("invalid_thumbnail");
            }
            json!({"status":"ok","id":id,"text":clip(&text["data"]["text"],6000),
                "_image":format!("data:image/webp;base64,{encoded}"),"untrusted_observation":true})
        }
        Action::ViewLatest { .. } => unavailable("capture_subscription_not_implemented"),
        _ => unavailable("unsupported_action"),
    }
}
fn clip(value: &Value, max: usize) -> String {
    value
        .as_str()
        .unwrap_or_default()
        .chars()
        .take(max)
        .collect()
}
fn period_window(
    period: &str,
) -> Option<(chrono::DateTime<chrono::Utc>, chrono::DateTime<chrono::Utc>)> {
    use chrono::{Duration, Local, TimeZone, Utc};
    let now = Local::now();
    let today = now.date_naive();
    let yesterday = today.pred_opt()?;
    let at = |date: chrono::NaiveDate, hour| {
        Local
            .from_local_datetime(&date.and_hms_opt(hour, 0, 0)?)
            .earliest()
            .map(|d| d.with_timezone(&Utc))
    };
    let end = now.with_timezone(&Utc);
    Some(match period {
        "today" => (at(today, 0)?, end),
        "yesterday" => (at(yesterday, 0)?, at(today, 0)?),
        "this morning" => (at(today, 0)?, at(today, 12)?.min(end)),
        "this afternoon" => (at(today, 12)?, end),
        "last night" => (at(yesterday, 18)?, at(today, 6)?.min(end)),
        "last week" | "7d" => (end - Duration::days(7), end),
        "past hour" => (end - Duration::hours(1), end),
        "24h" => (end - Duration::hours(24), end),
        _ => return None,
    })
}

#[cfg(windows)]
fn request_pipe(command: &str) -> Value {
    use betterrecall_ipc::{
        PipeNames,
        cancel::CancelToken,
        ipc::pipe_client::{PipeClient, PipeConnectResult},
    };
    if command.len() > 4095 || command.contains(['\r', '\n', '\0']) {
        return unavailable("invalid_request");
    }
    let Some(local) = std::env::var_os("LOCALAPPDATA") else {
        return unavailable("not_installed");
    };
    let agent = std::path::PathBuf::from(local).join("BetterRecall/app/bin/BetterRecall.Agent.exe");
    if !agent.is_file() {
        return unavailable("not_installed");
    }
    let Ok(sid) = PipeNames::user_sid() else {
        return unavailable("identity_unavailable");
    };
    let ct = CancelToken::none();
    let (state, client) = PipeClient::connect(
        &format!("BetterRecall.{sid}"),
        &agent.to_string_lossy(),
        500,
        &ct,
    );
    if state != PipeConnectResult::Ok {
        return unavailable("pipe_disabled_or_untrusted");
    }
    let Some(mut client) = client else {
        return unavailable("pipe_unavailable");
    };
    for verb in ["ping", "version"] {
        let reply = client.request_timeout(verb, std::time::Duration::from_secs(2), &ct);
        if !matches!(reply,Ok(Some(ref line)) if serde_json::from_str::<Value>(line).is_ok_and(|v|v["ok"]==true))
        {
            client.close();
            return unavailable("handshake_failed");
        }
    }
    let result = client.request_timeout(command, std::time::Duration::from_secs(2), &ct);
    client.close();
    let Ok(Some(line)) = result else {
        return unavailable("pipe_timeout_or_closed");
    };
    let Ok(envelope) = serde_json::from_str::<Value>(&line) else {
        return unavailable("invalid_reply");
    };
    if envelope["ok"] == true {
        return json!({"status":"ok","data":envelope["data"]});
    }
    if envelope["error"]
        .as_str()
        .is_some_and(|e| e == "Store is locked.")
    {
        return json!({"status":"locked","error":"locked"});
    }
    unavailable("betterrecall_denied_or_unavailable")
}
#[cfg(not(windows))]
fn request_pipe(_: &str) -> Value {
    unavailable("windows_only")
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn pipe_argument_injection_is_rejected() {
        for id in ["x\nunlock secret", "1 896", "../vault", ""] {
            assert!(!valid_id(id));
        }
        assert!(valid_id("019abc-f001-dead"));
    }
}
