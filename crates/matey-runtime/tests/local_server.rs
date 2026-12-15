// SPDX-License-Identifier: AGPL-3.0-only
use matey_core::{Character, Settings};
use matey_runtime::Engine;
use serde_json::{Value, json};
use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
    time::Duration,
};
fn server(response: String) -> (String, thread::JoinHandle<Value>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let url = format!(
        "http://{}/v1/chat/completions",
        listener.local_addr().unwrap()
    );
    let handle = thread::spawn(move || {
        let (mut socket, _) = listener.accept().unwrap();
        socket
            .set_read_timeout(Some(Duration::from_secs(10)))
            .unwrap();
        let mut bytes = Vec::new();
        let mut one = [0u8; 1];
        while !bytes.ends_with(b"\r\n\r\n") {
            socket.read_exact(&mut one).unwrap();
            bytes.push(one[0]);
            assert!(bytes.len() < 16384);
        }
        let headers = String::from_utf8(bytes).unwrap();
        let length: usize = headers
            .lines()
            .find_map(|line| {
                line.to_ascii_lowercase()
                    .strip_prefix("content-length:")
                    .map(|x| x.trim().parse().unwrap())
            })
            .unwrap();
        assert!(length < 128 * 1024);
        let mut body = vec![0; length];
        socket.read_exact(&mut body).unwrap();
        write!(socket,"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",response.len(),response).unwrap();
        serde_json::from_slice(&body).unwrap()
    });
    (url, handle)
}
#[test]
fn local_model_round_trip_uses_native_tool_contract() {
    let reply = json!({"choices":[{"finish_reason":"tool_calls","message":{"role":"assistant","content":null,
        "tool_calls":[{"id":"call_1","type":"function","function":{"name":"say","arguments":"{\"text\":\"Hey there.\"}"}}]}}]});
    let (endpoint, server) = server(reply.to_string());
    let settings = Settings {
        demo: false,
        endpoint,
        ..Settings::default()
    };
    let result = Engine::new(settings, Character::placeholder())
        .unwrap()
        .reply("hello")
        .unwrap();
    assert_eq!(result.turn.calls.len(), 1);
    let request = server.join().unwrap();
    assert_eq!(request["stream"], false);
    assert_eq!(request["chat_template_kwargs"]["enable_thinking"], false);
    assert_eq!(request["tools"].as_array().unwrap().len(), 9);
}
#[test]
fn malformed_and_truncated_outputs_are_rejected() {
    for message in [
        json!({"finish_reason":"length","message":{"content":"partial"}}),
        json!({"finish_reason":"tool_calls","message":{"tool_calls":[{"id":"call_1","function":{"name":"shell","arguments":"{}"}}]}}),
    ] {
        let (endpoint, server) = server(json!({"choices":[message]}).to_string());
        let settings = Settings {
            demo: false,
            endpoint,
            ..Settings::default()
        };
        assert!(
            Engine::new(settings, Character::placeholder())
                .unwrap()
                .reply("hello")
                .is_err()
        );
        server.join().unwrap();
    }
}
