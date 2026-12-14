// SPDX-License-Identifier: AGPL-3.0-only
//! Pure app state and the model contract. No filesystem, network, or desktop access.
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::collections::BTreeMap;

pub const MAX_MESSAGE: usize = 4096;
pub const MAX_HISTORY_CHARS: usize = 24_000;
pub const MAX_ACTIONS: usize = 8;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Character {
    pub schema: u32,
    pub name: String,
    pub persona: String,
    /// Paths are relative to this manifest; empty lists use the built-in placeholder.
    pub animations: BTreeMap<String, Vec<String>>,
    pub frame_ms: u64,
}
impl Character {
    pub fn placeholder() -> Self {
        serde_json::from_str(include_str!(
            "../../../assets/characters/placeholder/character.json"
        ))
        .expect("bundled character manifest")
    }
    pub fn validate(&self) -> Result<(), ContractError> {
        if self.schema != 1
            || self.name.trim().is_empty()
            || self.name.len() > 80
            || self.persona.len() > 4096
            || !(80..=2000).contains(&self.frame_ms)
            || !self.animations.contains_key("idle")
            || self.animations.len() > 32
        {
            return Err(ContractError::Invalid);
        }
        for (name, frames) in &self.animations {
            if name.is_empty()
                || name.len() > 40
                || frames.len() > 120
                || !name.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_')
            {
                return Err(ContractError::Invalid);
            }
            for frame in frames {
                let path = std::path::Path::new(frame);
                if frame.contains(['\\', ':'])
                    || path.is_absolute()
                    || path
                        .components()
                        .any(|c| !matches!(c, std::path::Component::Normal(_)))
                    || !matches!(
                        path.extension().and_then(|x| x.to_str()),
                        Some("png" | "webp")
                    )
                {
                    return Err(ContractError::Invalid);
                }
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Mood {
    Calm,
    Happy,
    Curious,
    Sleepy,
    Bored,
    Excited,
    Grumpy,
    Worried,
    Proud,
    Sad,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Silence {
    Busy,
    Focused,
    Repeat,
    NothingNew,
    LateSpam,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Detail {
    Low,
    High,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(
    tag = "name",
    content = "arguments",
    rename_all = "snake_case",
    deny_unknown_fields
)]
pub enum Action {
    Say {
        text: String,
    },
    SetAnimation {
        name: String,
    },
    SetMood {
        mood: Mood,
        intensity: f32,
    },
    StaySilent {
        reason: Silence,
    },
    GlanceDesktop {},
    SearchMemory {
        query: String,
        #[serde(default)]
        period: Option<String>,
    },
    OpenMemory {
        id: String,
    },
    ViewMemory {
        id: String,
        detail: Detail,
    },
    ViewLatest {
        frames: u8,
        detail: Detail,
    },
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolCall {
    pub id: String,
    pub action: Action,
}
#[derive(Debug, Clone)]
pub struct Turn {
    pub calls: Vec<ToolCall>,
}
#[derive(Debug, thiserror::Error, PartialEq)]
pub enum ContractError {
    #[error("Model output failed contract validation")]
    Invalid,
    #[error("Unknown or malformed model action")]
    Malformed,
}
fn bounded(text: &str, max: usize) -> bool {
    !text.trim().is_empty() && text.chars().count() <= max && !text.contains('\0')
}
impl Turn {
    pub fn validate(&self, character: &Character) -> Result<(), ContractError> {
        if self.calls.len() > MAX_ACTIONS {
            return Err(ContractError::Invalid);
        }
        let mut say_count = 0;
        let mut ids = std::collections::HashSet::new();
        for call in &self.calls {
            if !bounded(&call.id, 128) || !ids.insert(&call.id) {
                return Err(ContractError::Invalid);
            }
            let valid = match &call.action {
                Action::Say { text } => {
                    say_count += 1;
                    bounded(text, MAX_MESSAGE)
                }
                Action::SetAnimation { name } => character.animations.contains_key(name),
                Action::SetMood { intensity, .. } => {
                    intensity.is_finite() && (0.0..=1.0).contains(intensity)
                }
                Action::StaySilent { .. } => self.calls.len() == 1,
                Action::SearchMemory { query, period } => {
                    bounded(query, 512) && period.as_ref().is_none_or(|p| bounded(p, 80))
                }
                Action::OpenMemory { id } | Action::ViewMemory { id, .. } => {
                    bounded(id, 128)
                        && id
                            .bytes()
                            .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')
                }
                Action::ViewLatest { frames, .. } => (1..=4).contains(frames),
                Action::GlanceDesktop {} => true,
            };
            if !valid {
                return Err(ContractError::Invalid);
            }
        }
        if say_count > 1 {
            return Err(ContractError::Invalid);
        }
        Ok(())
    }

    /// OpenAI/Qwen tool calls. Validation is atomic: callers must validate before applying.
    pub fn from_message(message: &Value, character: &Character) -> Result<Self, ContractError> {
        let mut calls = Vec::new();
        if message
            .get("content")
            .is_some_and(|v| !v.is_null() && !v.is_string())
        {
            return Err(ContractError::Malformed);
        }
        if let Some(text) = message
            .get("content")
            .and_then(Value::as_str)
            .filter(|s| !s.trim().is_empty())
        {
            calls.push(ToolCall {
                id: "speech".into(),
                action: Action::Say { text: text.into() },
            });
        }
        if let Some(raw) = message.get("tool_calls") {
            let list = raw.as_array().ok_or(ContractError::Malformed)?;
            if list.len() > MAX_ACTIONS {
                return Err(ContractError::Invalid);
            }
            for item in list {
                let function = &item["function"];
                let arguments = match &function["arguments"] {
                    Value::String(s) if s.len() <= 8192 => {
                        serde_json::from_str(s).map_err(|_| ContractError::Malformed)?
                    }
                    v if v.is_object() => v.clone(),
                    _ => return Err(ContractError::Malformed),
                };
                let action = serde_json::from_value(
                    json!({"name": function["name"], "arguments": arguments}),
                )
                .map_err(|_| ContractError::Malformed)?;
                let id = item["id"]
                    .as_str()
                    .ok_or(ContractError::Malformed)?
                    .to_owned();
                if id == "speech" {
                    return Err(ContractError::Malformed);
                }
                calls.push(ToolCall { id, action });
            }
        }
        let turn = Self { calls };
        turn.validate(character)?;
        Ok(turn)
    }
}

pub fn tools(character: &Character) -> Value {
    let definitions = [
        (
            "say",
            json!({"text":{"type":"string","maxLength":4096}}),
            vec!["text"],
        ),
        (
            "set_animation",
            json!({"name":{"type":"string","enum":character.animations.keys().collect::<Vec<_>>()}}),
            vec!["name"],
        ),
        (
            "set_mood",
            json!({"mood":{"type":"string","enum":["happy","calm","bored","sleepy","excited","grumpy","worried","proud","curious","sad"]},"intensity":{"type":"number","minimum":0,"maximum":1}}),
            vec!["mood", "intensity"],
        ),
        (
            "stay_silent",
            json!({"reason":{"type":"string","enum":["busy","focused","repeat","nothing_new","late_spam"]}}),
            vec!["reason"],
        ),
        ("glance_desktop", json!({}), vec![]),
        (
            "search_memory",
            json!({"query":{"type":"string","maxLength":512},"period":{"type":"string","maxLength":80}}),
            vec!["query"],
        ),
        (
            "open_memory",
            json!({"id":{"type":"string","maxLength":128}}),
            vec!["id"],
        ),
        (
            "view_memory",
            json!({"id":{"type":"string","maxLength":128},"detail":{"type":"string","enum":["low","high"]}}),
            vec!["id", "detail"],
        ),
        (
            "view_latest",
            json!({"frames":{"type":"integer","minimum":1,"maximum":4},"detail":{"type":"string","enum":["low","high"]}}),
            vec!["frames", "detail"],
        ),
    ];
    Value::Array(
        definitions
            .into_iter()
            .map(|(name, properties, required)| {
                json!({
                    "type":"function", "function":{"name":name,"description":match name {
                        "say"=>"Speak one or two short sentences in the user's language.",
                        "set_animation"=>"Play an animation from this character's manifest.",
                        "set_mood"=>"Change persistent mood and intensity.",
                        "stay_silent"=>"Do nothing this turn; must be the only action.",
                        "glance_desktop"=>"Read an opt-in text-only desktop snapshot. No screenshot.",
                        "search_memory"=>"Search BetterRecall; period may be today, yesterday, this morning, this afternoon, last night, last week, or past hour.",
                        "open_memory"=>"Read redacted text from a BetterRecall capture ID.",
                        "view_memory"=>"Get a BetterRecall thumbnail and its OCR text; low or high detail.",
                        _=>"Get newest captures, oldest first. May return unavailable until the capture subscription is connected."
                    },"parameters":{"type":"object",
                    "properties":properties,"required":required,"additionalProperties":false}}
                })
            })
            .collect(),
    )
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Settings {
    pub schema: u32,
    pub demo: bool,
    pub endpoint: String,
    pub model: String,
    pub dark: bool,
    pub reduced_motion: bool,
    pub desktop_glances: bool,
    pub memory_enabled: bool,
    pub thumbnails_enabled: bool,
}
impl Default for Settings {
    fn default() -> Self {
        Self {
            schema: 1,
            demo: true,
            endpoint: "http://127.0.0.1:8080/v1/chat/completions".into(),
            model: "deskmatey".into(),
            dark: true,
            reduced_motion: false,
            desktop_glances: false,
            memory_enabled: false,
            thumbnails_enabled: false,
        }
    }
}
impl Settings {
    pub fn validate(&self) -> Result<(), ContractError> {
        if self.schema != 1 || !bounded(&self.model, 128) || self.endpoint.len() > 256 {
            return Err(ContractError::Invalid);
        }
        Ok(())
    }
}
#[derive(Debug, Clone)]
pub struct Companion {
    pub character: Character,
    pub mood: Mood,
    pub intensity: f32,
    pub animation: String,
    pub quiet: bool,
    pub speech: String,
}
impl Default for Companion {
    fn default() -> Self {
        Self {
            character: Character::placeholder(),
            mood: Mood::Calm,
            intensity: 0.5,
            animation: "idle".into(),
            quiet: false,
            speech: "Hey. I'm here when you need me.".into(),
        }
    }
}
impl Companion {
    pub fn apply(&mut self, turn: &Turn) -> Result<(), ContractError> {
        turn.validate(&self.character)?;
        for call in &turn.calls {
            match &call.action {
                Action::Say { text } if !self.quiet => self.speech.clone_from(text),
                Action::SetAnimation { name } => self.animation.clone_from(name),
                Action::SetMood { mood, intensity } => {
                    self.mood = *mood;
                    self.intensity = *intensity;
                }
                _ => {}
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn app_and_training_contract_vocabulary_match() {
        let source = include_str!("../../../Scripts/deskmatey/contract.py");
        let line = source
            .lines()
            .find_map(|line| line.strip_prefix("MOODS = "))
            .expect("training mood contract");
        let moods: Value = serde_json::from_str(line).expect("training mood JSON array");
        let schema = tools(&Character::placeholder());
        assert_eq!(
            schema[2]["function"]["parameters"]["properties"]["mood"]["enum"],
            moods
        );
        let names: Vec<_> = source
            .lines()
            .filter_map(|line| {
                line.trim_start()
                    .strip_prefix("f(\"")
                    .and_then(|s| s.split('"').next())
            })
            .collect();
        let app: Vec<_> = schema
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v["function"]["name"].as_str().unwrap())
            .collect();
        assert_eq!(app, names);
    }
    fn parse(v: Value) -> Result<Turn, ContractError> {
        Turn::from_message(&v, &Character::placeholder())
    }
    fn call(name: &str, arguments: Value) -> Value {
        json!({"tool_calls":[{"id":"t1","function":{"name":name,"arguments":arguments.to_string()}}]})
    }
    #[test]
    fn rejects_silent_speech_mix() {
        let mut v = call("stay_silent", json!({"reason":"focused"}));
        v["content"] = json!("hello");
        assert!(parse(v).is_err());
    }
    #[test]
    fn rejects_injection_and_bad_arguments() {
        for v in [
            call("shell", json!({"command":"whoami"})),
            call("say", json!({"text":"hi","shell":"cmd"})),
            call("set_mood", json!({"mood":"happy","intensity":2})),
            call("set_animation", json!({"name":"../evil"})),
            call("open_memory", json!({"id":0})),
            call("view_latest", json!({"frames":5,"detail":"low"})),
        ] {
            assert!(parse(v).is_err());
        }
    }
    #[test]
    fn invalid_batch_does_not_mutate_pet() {
        let mut pet = Companion::default();
        let before = pet.speech.clone();
        let turn = Turn {
            calls: vec![
                ToolCall {
                    id: "a".into(),
                    action: Action::Say { text: "new".into() },
                },
                ToolCall {
                    id: "b".into(),
                    action: Action::SetAnimation {
                        name: "not-real".into(),
                    },
                },
            ],
        };
        assert!(pet.apply(&turn).is_err());
        assert_eq!(pet.speech, before);
    }
    #[test]
    fn speech_only_and_native_calls_work() {
        assert!(parse(json!({"content":"Hello there."})).is_ok());
        assert!(parse(call("set_animation", json!({"name":"wave"}))).is_ok());
        assert!(parse(call("stay_silent", json!({"reason":"nothing_new"}))).is_ok());
    }
    #[test]
    fn artist_manifest_cannot_escape_directory() {
        let mut c = Character::placeholder();
        c.animations
            .insert("idle".into(), vec!["../private.png".into()]);
        assert!(c.validate().is_err());
    }
}
