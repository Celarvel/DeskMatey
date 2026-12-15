// SPDX-License-Identifier: AGPL-3.0-only
//! Offline signing only. Never shipped with the companion, never run by the test harness.
use std::{fs, path::Path, time::SystemTime};
mod pq_keys;
mod upstream;
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(error) = run(&args) {
        eprintln!("matey-sign: {error}");
        std::process::exit(1);
    }
}
fn run(args: &[String]) -> Result<(), String> {
    match args.first().map(String::as_str) {
        Some("keygen") => {
            let mut options = args[1..].to_vec();
            options.extend(["--encrypt".into(), "--pq".into()]);
            upstream::cmd_keygen(&options)
        }
        Some("trust") => {
            let mut options = args[1..].to_vec();
            if options.first().is_some_and(|s| s == "init") {
                options.push("--pq".into());
            }
            upstream::cmd_trust(&options)
        }
        Some("sign-layout") if args.len() == 8 => {
            let layout = Path::new(&args[1]);
            let trust = load_trust(Path::new(&args[2]))?;
            let manifest = matey_security::manifest_for(
                layout,
                args[4].clone(),
                args[7].clone(),
                args[5].parse().map_err(|_| "invalid sequence")?,
                trust.trust.version,
                args[6].clone(),
            )
            .map_err(|e| e.to_string())?;
            let bytes = matey_security::canonical(&manifest).map_err(|e| e.to_string())?;
            let key = Path::new(&args[3]);
            let pem = upstream::read_private_pem(key)?;
            let entry = upstream::sign_entry(&bytes, &pem, key, true)?;
            let sig = br_trust::SigFile {
                signatures: vec![entry],
            }
            .to_canonical_bytes()
            .map_err(|e| e.to_string())?;
            let verified = matey_security::verify_manifest(
                &bytes,
                &sig,
                &trust,
                &args[7],
                1,
                SystemTime::now(),
            )
            .map_err(|e| e.to_string())?;
            matey_security::verify_files(layout, &verified).map_err(|e| e.to_string())?;
            fs::write(layout.join("integrity.json"), bytes)
                .map_err(|_| "could not write manifest")?;
            fs::write(layout.join("integrity.sig.json"), sig)
                .map_err(|_| "could not write signature")?;
            println!("Hybrid-signed DeskMatey layout verified locally. Nothing uploaded.");
            Ok(())
        }
        Some("verify-layout") if args.len() == 4 => {
            let layout = Path::new(&args[1]);
            let trust = load_trust(Path::new(&args[2]))?;
            let bytes = fs::read(layout.join("integrity.json")).map_err(|_| "manifest missing")?;
            let sig =
                fs::read(layout.join("integrity.sig.json")).map_err(|_| "signature missing")?;
            let manifest = matey_security::verify_manifest(
                &bytes,
                &sig,
                &trust,
                &args[3],
                1,
                SystemTime::now(),
            )
            .map_err(|e| e.to_string())?;
            matey_security::verify_files(layout, &manifest).map_err(|e| e.to_string())?;
            println!("DeskMatey layout verified.");
            Ok(())
        }
        _ => {
            println!("{}", upstream::usage());
            println!(
                "\nDeskMatey payload commands:\n  matey-sign sign-layout <layout> <trust-dir> <encrypted-private.pem> <version> <sequence> <expires-RFC3339> <dev|stable>\n  matey-sign verify-layout <layout> <trust-dir> <dev|stable>\nPassphrase: DESKMATEY_SIGN_PASSPHRASE (never a command-line argument).\nKeygen always uses encryption and hybrid signatures. No publishing commands exist."
            );
            Ok(())
        }
    }
}
fn load_trust(dir: &Path) -> Result<br_trust::VerifiedTrust, String> {
    let root = fs::read(dir.join("trust-1.json")).map_err(|_| "public root missing")?;
    let signature = fs::read(dir.join("trust-1.sig.json")).map_err(|_| "root signature missing")?;
    let mut versions = Vec::new();
    for entry in fs::read_dir(dir).map_err(|_| "trust directory unavailable")? {
        let name = entry
            .map_err(|_| "trust directory unavailable")?
            .file_name();
        let name = name.to_string_lossy();
        if let Some(v) = name
            .strip_prefix("trust-")
            .and_then(|n| n.strip_suffix(".json"))
            .and_then(|n| n.parse::<u64>().ok())
            && v > 1
        {
            versions.push(v);
        }
    }
    versions.sort_unstable();
    if versions.len() > 100 {
        return Err("too many rotations".into());
    }
    let mut steps = Vec::new();
    for version in versions {
        let bytes =
            fs::read(dir.join(format!("trust-{version}.json"))).map_err(|_| "rotation missing")?;
        let sig = fs::read(dir.join(format!("trust-{version}.sig.json")))
            .map_err(|_| "rotation signature missing")?;
        steps.push((
            bytes,
            br_trust::SigFile::from_bytes(&sig).map_err(|e| e.to_string())?,
        ));
    }
    let borrowed: Vec<_> = steps
        .iter()
        .map(|(bytes, sig)| (bytes.as_slice(), sig.clone()))
        .collect();
    matey_security::anchor(&root, &signature, &borrowed, SystemTime::now())
        .map_err(|e| e.to_string())
}
