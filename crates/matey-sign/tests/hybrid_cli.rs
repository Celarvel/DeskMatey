// SPDX-License-Identifier: AGPL-3.0-only
//! The actual offline CLI, with disposable test keys kept outside all report bundles.
use std::{
    fs,
    path::Path,
    process::{Command, Output},
};

fn command(args: &[&str], passphrase: &str) -> Output {
    Command::new(env!("CARGO_BIN_EXE_matey-sign"))
        .args(args)
        .env("DESKMATEY_SIGN_PASSPHRASE", passphrase)
        .output()
        .expect("start signing fixture")
}
fn success(args: &[&str], passphrase: &str) {
    let result = command(args, passphrase);
    assert!(
        result.status.success(),
        "signing fixture failed: {}",
        String::from_utf8_lossy(&result.stderr)
    );
}
fn text(path: &Path) -> &str {
    path.to_str().expect("fixture path")
}

#[test]
fn encrypted_hybrid_cli_signs_and_rejects_tampering() {
    let temporary = tempfile::tempdir().unwrap();
    let root = temporary.path().join("root.pem");
    let root_public = temporary.path().join("root.pub.pem");
    let release = temporary.path().join("release.pem");
    let release_public = temporary.path().join("release.pub.pem");
    let trust = temporary.path().join("public-trust");
    let layout = temporary.path().join("layout");
    let passphrase = format!(
        "DeskMatey-disposable-fixture-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    );
    for (role, private, public) in [
        ("root", &root, &root_public),
        ("release", &release, &release_public),
    ] {
        success(
            &[
                "keygen",
                "--role",
                role,
                "--private",
                text(private),
                "--public",
                text(public),
            ],
            &passphrase,
        );
        assert!(
            fs::read_to_string(private)
                .unwrap()
                .contains("BEGIN ENCRYPTED PRIVATE KEY")
        );
        let pq = private.with_file_name(format!(
            "{}.mldsa65",
            private.file_name().unwrap().to_string_lossy()
        ));
        assert!(
            fs::read_to_string(pq)
                .unwrap()
                .contains("BEGIN ENCRYPTED PRIVATE KEY")
        );
    }
    success(
        &[
            "trust",
            "init",
            "--root",
            text(&root_public),
            "--threshold",
            "1",
            "--release",
            text(&release_public),
            "--owner",
            "Disposable QA",
            "--expires",
            "2099-01-01T00:00:00Z",
            "--out",
            text(&trust),
        ],
        &passphrase,
    );
    success(
        &[
            "trust",
            "sign",
            "--key",
            text(&root),
            text(&trust.join("trust-1.json")),
        ],
        &passphrase,
    );
    success(&["trust", "verify", text(&trust)], &passphrase);
    fs::create_dir(&layout).unwrap();
    fs::write(layout.join("deskmatey.exe"), b"synthetic release fixture").unwrap();
    let args = [
        "sign-layout",
        text(&layout),
        text(&trust),
        text(&release),
        "1.0.0",
        "1",
        "2099-01-01T00:00:00Z",
        "stable",
    ];
    success(&args, &passphrase);
    success(
        &["verify-layout", text(&layout), text(&trust), "stable"],
        &passphrase,
    );
    assert!(!command(&args, "wrong fixture passphrase").status.success());
    fs::write(layout.join("deskmatey.exe"), b"tampered fixture").unwrap();
    assert!(
        !command(
            &["verify-layout", text(&layout), text(&trust), "stable"],
            &passphrase
        )
        .status
        .success()
    );
}
