// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) Celarvel
// Selected BetterRecall br-sign offline key/trust implementation. See vendor/UPSTREAM.md.
#![allow(dead_code)]
use crate::pq_keys;
use br_trust::{
    KeyEntry, KeyStatus, RELEASE_THRESHOLD_V1, ReleasePolicy, RevokeReason, Role, RootSet, SigFile,
    TRUST_FORMAT, TRUST_FORMAT_PQ, TrustFile, add_signature, keyid, sign_bytes, sign_bytes_hybrid,
    verify_chain,
};
use p256::ecdsa::SigningKey;
use p256::pkcs8::{DecodePrivateKey, EncodePrivateKey, EncodePublicKey, LineEnding};
use rand_core::OsRng;
use std::{
    collections::BTreeMap,
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    time::SystemTime,
};
const PASSPHRASE_ENV: &str = "DESKMATEY_SIGN_PASSPHRASE";
const MIN_PASSPHRASE: usize = 12;

pub(super) fn usage() -> &'static str {
    "Usage:\n  \
     matey-sign keygen [--role root|release] [--encrypt] [--pq] --private <path> --public <path>\n  \
     matey-sign trust init [--pq] --root <pub.pem>... --threshold <n> --release <pub.pem> --owner \"<name (@handle)>\" [--channels dev|dev,stable] --expires <RFC3339> --out <dir>\n  \
     matey-sign trust next --prev <trust-N.json> [--add-release <pub.pem> --owner \"...\" [--channels dev|dev,stable]] [--retire <keyid>] [--revoke <keyid> --reason compromised|lost-possibly-stolen] [--replace-root <old keyid> <new pub.pem>] [--expires <RFC3339>] --out <dir>\n  \
     matey-sign trust sign --key <priv.pem> <trust-N.json>\n  \
     matey-sign trust verify <dir>"
}

pub(super) fn passphrase_from_env(
    new_key: bool,
) -> Result<p256::elliptic_curve::zeroize::Zeroizing<String>, String> {
    let pw = std::env::var(PASSPHRASE_ENV)
        .map_err(|_| format!("set {PASSPHRASE_ENV} to the key passphrase"))?;
    if new_key && pw.chars().count() < MIN_PASSPHRASE {
        return Err(format!(
            "the passphrase needs at least {MIN_PASSPHRASE} characters"
        ));
    }
    Ok(p256::elliptic_curve::zeroize::Zeroizing::new(pw))
}

pub(super) fn read_private_pem(
    path: &Path,
) -> Result<p256::elliptic_curve::zeroize::Zeroizing<String>, String> {
    let raw = p256::elliptic_curve::zeroize::Zeroizing::new(
        fs::read_to_string(path)
            .map_err(|e| format!("reading private key '{}': {e}", path.display()))?,
    );
    if !raw.contains("ENCRYPTED PRIVATE KEY") {
        return Err("DeskMatey requires passphrase-encrypted private keys".into());
    }
    let pw = passphrase_from_env(false)?;
    let sk = SigningKey::from_pkcs8_encrypted_pem(raw.trim(), pw.as_bytes())
        .map_err(|_| format!("wrong passphrase or damaged key '{}'", path.display()))?;
    sk.to_pkcs8_pem(LineEnding::LF)
        .map_err(|e| format!("encoding private key PEM: {e}"))
}

pub(super) fn cmd_keygen(args: &[String]) -> Result<(), String> {
    let mut private_path: Option<PathBuf> = None;
    let mut public_path: Option<PathBuf> = None;
    let mut role = Role::Release;
    let mut encrypt = false;
    let mut pq = false;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--encrypt" => encrypt = true,
            "--pq" => pq = true,
            "--private" if i + 1 < args.len() => {
                i += 1;
                private_path = Some(PathBuf::from(&args[i]));
            }
            "--public" if i + 1 < args.len() => {
                i += 1;
                public_path = Some(PathBuf::from(&args[i]));
            }
            "--role" if i + 1 < args.len() => {
                i += 1;
                role = match args[i].as_str() {
                    "root" => Role::Root,
                    "release" => Role::Release,
                    other => {
                        return Err(format!(
                            "invalid --role '{other}' (expected 'root' or 'release')"
                        ));
                    }
                };
            }
            other => return Err(format!("unexpected argument '{other}'")),
        }
        i += 1;
    }

    let _ = role;
    let priv_p = private_path.ok_or("keygen requires --private <path>")?;
    let pub_p = public_path.ok_or("keygen requires --public <path>")?;

    if priv_p.exists() {
        return Err(format!(
            "refusing to overwrite existing private key '{}'",
            priv_p.display()
        ));
    }
    if pub_p.exists() {
        return Err(format!(
            "refusing to overwrite existing public key '{}'",
            pub_p.display()
        ));
    }

    let passphrase = if encrypt {
        Some(passphrase_from_env(true)?)
    } else {
        None
    };
    let signing_key = SigningKey::random(&mut OsRng);
    let verifying_key = signing_key.verifying_key();

    let priv_pem = match passphrase {
        Some(ref pw) => signing_key
            .to_pkcs8_encrypted_pem(&mut OsRng, pw.as_bytes(), LineEnding::LF)
            .map_err(|e| format!("encrypting private key PEM: {e}"))?,
        None => signing_key
            .to_pkcs8_pem(LineEnding::LF)
            .map_err(|e| format!("encoding private key PEM: {e}"))?,
    };
    let pub_pem = verifying_key
        .to_public_key_pem(LineEnding::LF)
        .map_err(|e| format!("encoding public key PEM: {e}"))?;
    let fp = keyid(&pub_pem).map_err(|e| format!("computing key fingerprint: {e}"))?;

    for p in [pq_keys::pq_path(&priv_p), pq_keys::pq_path(&pub_p)] {
        if pq && p.exists() {
            return Err(format!(
                "refusing to overwrite existing ML-DSA key '{}'",
                p.display()
            ));
        }
    }
    write_new_file(&priv_p, priv_pem.as_bytes())?;
    write_new_file(&pub_p, pub_pem.as_bytes())?;
    if pq {
        pq_keys::generate(&priv_p, &pub_p, passphrase.as_ref().map(|p| p.as_str()))?;
    }

    println!("{fp}");
    Ok(())
}

pub(super) fn cmd_pq_keygen(args: &[String]) -> Result<(), String> {
    let mut private_path: Option<PathBuf> = None;
    let mut public_path: Option<PathBuf> = None;
    let mut encrypt = false;
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--encrypt" => encrypt = true,
            "--private" if i + 1 < args.len() => {
                i += 1;
                private_path = Some(PathBuf::from(&args[i]));
            }
            "--public" if i + 1 < args.len() => {
                i += 1;
                public_path = Some(PathBuf::from(&args[i]));
            }
            other => return Err(format!("unexpected argument '{other}'")),
        }
        i += 1;
    }
    let priv_p = private_path.ok_or("pq-keygen requires --private <path>")?;
    let pub_p = public_path.ok_or("pq-keygen requires --public <path>")?;
    let pem = read_private_pem(&priv_p)?;
    let sk = SigningKey::from_pkcs8_pem(pem.trim())
        .map_err(|e| format!("invalid private key PEM: {e}"))?;
    let pub_pem = read_pub_pem(&pub_p)?;
    let paired = sk
        .verifying_key()
        .to_public_key_pem(LineEnding::LF)
        .map_err(|e| format!("encoding public key PEM: {e}"))?;
    if keyid(&paired).ok() != keyid(&pub_pem).ok() {
        return Err(format!(
            "'{}' is not the public key of '{}'",
            pub_p.display(),
            priv_p.display()
        ));
    }
    let passphrase = if encrypt {
        Some(passphrase_from_env(true)?)
    } else {
        None
    };
    pq_keys::generate(&priv_p, &pub_p, passphrase.as_ref().map(|p| p.as_str()))?;
    println!(
        "{}",
        keyid(&pub_pem).map_err(|e| format!("computing key fingerprint: {e}"))?
    );
    Ok(())
}

pub(super) fn pq_seed(
    key_path: &Path,
) -> Result<Option<p256::elliptic_curve::zeroize::Zeroizing<[u8; 32]>>, String> {
    let pw = std::env::var(PASSPHRASE_ENV)
        .ok()
        .map(p256::elliptic_curve::zeroize::Zeroizing::new);
    pq_keys::read_seed(key_path, pw.as_ref().map(|p| p.as_str()))
}

pub(super) fn sign_entry(
    bytes: &[u8],
    priv_pem: &str,
    key_path: &Path,
    pq: bool,
) -> Result<br_trust::SigEntry, String> {
    if !pq {
        return sign_bytes(bytes, priv_pem).map_err(|e| format!("signing: {e}"));
    }
    let seed = pq_seed(key_path)?.ok_or_else(|| {
        format!(
            "'{}' has no ML-DSA-65 half ({}); run matey-sign pq-keygen first",
            key_path.display(),
            pq_keys::pq_path(key_path).display()
        )
    })?;
    sign_bytes_hybrid(bytes, priv_pem, &seed).map_err(|e| format!("signing: {e}"))
}

pub(super) fn pq_public_for(p: &Path, pq: bool) -> Result<Option<String>, String> {
    if !pq {
        return Ok(None);
    }
    pq_keys::read_public(p)?.map(Some).ok_or_else(|| {
        format!(
            "'{}' has no ML-DSA-65 half ({}); run matey-sign pq-keygen first",
            p.display(),
            pq_keys::pq_path(p).display()
        )
    })
}

pub(super) fn cmd_trust(args: &[String]) -> Result<(), String> {
    let Some(sub) = args.first().map(String::as_str) else {
        return Err(format!("trust requires a subcommand\n\n{}", usage()));
    };
    match sub {
        "init" => cmd_trust_init(&args[1..]),
        "next" => cmd_trust_next(&args[1..]),
        "sign" => cmd_trust_sign(&args[1..]),
        "verify" => cmd_trust_verify(&args[1..]),
        "-h" | "--help" | "help" => {
            println!("{}", usage());
            Ok(())
        }
        other => Err(format!("unknown trust subcommand '{other}'\n\n{}", usage())),
    }
}

pub(super) fn cmd_trust_init(args: &[String]) -> Result<(), String> {
    let mut root_paths: Vec<PathBuf> = Vec::new();
    let mut threshold: Option<u32> = None;
    let mut release_path: Option<PathBuf> = None;
    let mut owner: Option<String> = None;
    let mut channels: Option<Vec<String>> = None;
    let mut expires: Option<String> = None;
    let mut out_dir: Option<PathBuf> = None;
    let mut pq = false;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--pq" => pq = true,
            "--root" if i + 1 < args.len() => {
                i += 1;
                root_paths.push(PathBuf::from(&args[i]));
            }
            "--threshold" if i + 1 < args.len() => {
                i += 1;
                let n: u32 = args[i]
                    .parse()
                    .map_err(|_| format!("invalid --threshold '{}'", args[i]))?;
                threshold = Some(n);
            }
            "--release" if i + 1 < args.len() => {
                i += 1;
                release_path = Some(PathBuf::from(&args[i]));
            }
            "--owner" if i + 1 < args.len() => {
                i += 1;
                owner = Some(args[i].clone());
            }
            "--channels" if i + 1 < args.len() => {
                i += 1;
                channels = Some(parse_channels_arg(&args[i])?);
            }
            "--expires" if i + 1 < args.len() => {
                i += 1;
                expires = Some(args[i].clone());
            }
            "--out" if i + 1 < args.len() => {
                i += 1;
                out_dir = Some(PathBuf::from(&args[i]));
            }
            other => return Err(format!("unexpected argument '{other}'")),
        }
        i += 1;
    }

    if root_paths.is_empty() {
        return Err("trust init requires at least one --root <pub.pem>".to_string());
    }
    let threshold = threshold.ok_or("trust init requires --threshold <n>")?;
    let rel_p = release_path.ok_or("trust init requires --release <pub.pem>")?;
    let owner = owner.ok_or("trust init requires --owner \"<name (@handle)>\"")?;
    let expires = expires.ok_or("trust init requires --expires <RFC3339>")?;
    let out = out_dir.ok_or("trust init requires --out <dir>")?;

    let mut keys = BTreeMap::new();
    let mut root_ids = Vec::with_capacity(root_paths.len());
    for rp in &root_paths {
        let pem = read_pub_pem(rp)?;
        let id = keyid(&pem).map_err(|e| format!("reading root key '{}': {e}", rp.display()))?;
        if keys.contains_key(&id) {
            return Err(format!("duplicate root key '{}'", rp.display()));
        }
        root_ids.push(id.clone());
        let mut entry = root_key_entry(pem);
        entry.mldsa65 = pq_public_for(rp, pq)?;
        keys.insert(id, entry);
    }

    let rel_pem = read_pub_pem(&rel_p)?;
    let rel_id =
        keyid(&rel_pem).map_err(|e| format!("reading release key '{}': {e}", rel_p.display()))?;
    if keys.contains_key(&rel_id) {
        return Err("release key must not reuse a root key".to_string());
    }
    keys.insert(
        rel_id,
        KeyEntry {
            role: Role::Release,
            public: rel_pem,
            status: Some(KeyStatus::Active),
            since: Some(1),
            retired: None,
            revoked: None,
            reason: None,
            owner: Some(owner),
            added: Some(1),
            channels,
            mldsa65: pq_public_for(&rel_p, pq)?,
        },
    );

    let trust = TrustFile {
        format: if pq { TRUST_FORMAT_PQ } else { TRUST_FORMAT },
        version: 1,
        expires,
        root: RootSet {
            threshold,
            keys: root_ids,
        },
        release: ReleasePolicy {
            threshold: RELEASE_THRESHOLD_V1,
        },
        keys,
    };

    let trust_bytes = trust
        .to_canonical_bytes()
        .map_err(|e| format!("invalid trust-1.json: {e}"))?;
    let trust_path = out.join("trust-1.json");
    let sig_path = out.join("trust-1.sig.json");

    write_new_file(&trust_path, &trust_bytes)?;
    if !sig_path.exists() {
        let empty_sig = SigFile::default()
            .to_canonical_bytes()
            .map_err(|e| format!("serializing empty signature file: {e}"))?;
        write_new_file(&sig_path, &empty_sig)?;
    }

    println!("wrote {}", trust_path.display());
    Ok(())
}

struct PendingAddRelease {
    pub_path: PathBuf,
    owner: Option<String>,
    channels: Option<Vec<String>>,
}

struct PendingRevoke {
    keyid: String,
    reason: Option<RevokeReason>,
}

pub(super) fn cmd_trust_next(args: &[String]) -> Result<(), String> {
    let mut prev_path: Option<PathBuf> = None;
    let mut out_dir: Option<PathBuf> = None;
    let mut expires: Option<String> = None;
    let mut adds: Vec<PendingAddRelease> = Vec::new();
    let mut pending_owner: Option<String> = None;
    let mut pending_channels: Option<Vec<String>> = None;
    let mut retires: Vec<String> = Vec::new();
    let mut revokes: Vec<PendingRevoke> = Vec::new();
    let mut pending_reason: Option<RevokeReason> = None;
    let mut replace_roots: Vec<(String, PathBuf)> = Vec::new();

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--prev" if i + 1 < args.len() => {
                i += 1;
                prev_path = Some(PathBuf::from(&args[i]));
            }
            "--add-release" if i + 1 < args.len() => {
                i += 1;
                adds.push(PendingAddRelease {
                    pub_path: PathBuf::from(&args[i]),
                    owner: pending_owner.take(),
                    channels: pending_channels.take(),
                });
            }
            "--owner" if i + 1 < args.len() => {
                i += 1;
                if let Some(last) = adds.last_mut()
                    && last.owner.is_none()
                {
                    last.owner = Some(args[i].clone());
                } else if pending_owner.is_none() {
                    pending_owner = Some(args[i].clone());
                } else {
                    return Err("--owner specified without a matching --add-release".to_string());
                }
            }
            "--channels" if i + 1 < args.len() => {
                i += 1;
                let parsed = parse_channels_arg(&args[i])?;
                if let Some(last) = adds.last_mut()
                    && last.channels.is_none()
                {
                    last.channels = Some(parsed);
                } else if pending_channels.is_none() {
                    pending_channels = Some(parsed);
                } else {
                    return Err("--channels specified without a matching --add-release".to_string());
                }
            }
            "--retire" if i + 1 < args.len() => {
                i += 1;
                retires.push(args[i].clone());
            }
            "--revoke" if i + 1 < args.len() => {
                i += 1;
                revokes.push(PendingRevoke {
                    keyid: args[i].clone(),
                    reason: pending_reason.take(),
                });
            }
            "--reason" if i + 1 < args.len() => {
                i += 1;
                let parsed = parse_revoke_reason(&args[i])?;
                if let Some(last) = revokes.last_mut()
                    && last.reason.is_none()
                {
                    last.reason = Some(parsed);
                } else if pending_reason.is_none() {
                    pending_reason = Some(parsed);
                } else {
                    return Err("--reason specified without a matching --revoke".to_string());
                }
            }
            "--replace-root" if i + 2 < args.len() => {
                let old_id = args[i + 1].clone();
                let new_pub = PathBuf::from(&args[i + 2]);
                replace_roots.push((old_id, new_pub));
                i += 2;
            }
            "--expires" if i + 1 < args.len() => {
                i += 1;
                expires = Some(args[i].clone());
            }
            "--out" if i + 1 < args.len() => {
                i += 1;
                out_dir = Some(PathBuf::from(&args[i]));
            }
            other => return Err(format!("unexpected argument '{other}'")),
        }
        i += 1;
    }

    if pending_owner.is_some() {
        return Err("--owner requires --add-release <pub.pem>".to_string());
    }
    if pending_channels.is_some() {
        return Err("--channels requires --add-release <pub.pem>".to_string());
    }
    if pending_reason.is_some() {
        return Err("--reason requires --revoke <keyid>".to_string());
    }

    let prev_p = prev_path.ok_or("trust next requires --prev <trust-N.json>")?;
    let out = out_dir.ok_or("trust next requires --out <dir>")?;

    let prev_bytes =
        fs::read(&prev_p).map_err(|e| format!("reading '{}': {e}", prev_p.display()))?;
    let prev = TrustFile::from_bytes(&prev_bytes)
        .map_err(|e| format!("parsing '{}': {e}", prev_p.display()))?;

    let mut next = prev.clone();
    next.version = prev
        .version
        .checked_add(1)
        .ok_or("trust version overflow")?;
    if let Some(exp) = expires {
        next.expires = exp;
    }

    for (old_id, new_pub_p) in replace_roots {
        let Some(pos) = next.root.keys.iter().position(|k| k == &old_id) else {
            return Err(format!(
                "root keyid '{old_id}' is not in the current root set"
            ));
        };
        let new_pem = read_pub_pem(&new_pub_p)?;
        let new_id = keyid(&new_pem)
            .map_err(|e| format!("reading new root key '{}': {e}", new_pub_p.display()))?;
        if new_id == old_id || next.keys.contains_key(&new_id) {
            return Err(format!(
                "new root key '{new_id}' already exists in trust file"
            ));
        }
        next.root.keys[pos] = new_id.clone();
        next.keys.remove(&old_id);
        let mut entry = root_key_entry(new_pem);
        entry.mldsa65 = pq_public_for(&new_pub_p, prev.format == TRUST_FORMAT_PQ)?;
        next.keys.insert(new_id, entry);
    }

    for add in adds {
        let owner = add.owner.ok_or_else(|| {
            format!(
                "--add-release '{}' requires --owner",
                add.pub_path.display()
            )
        })?;
        let pem = read_pub_pem(&add.pub_path)?;
        let id = keyid(&pem)
            .map_err(|e| format!("reading release key '{}': {e}", add.pub_path.display()))?;
        if next.keys.contains_key(&id) {
            return Err(format!("key '{id}' already exists in trust file"));
        }
        next.keys.insert(
            id,
            KeyEntry {
                role: Role::Release,
                public: pem,
                status: Some(KeyStatus::Active),
                since: Some(next.version),
                retired: None,
                revoked: None,
                reason: None,
                owner: Some(owner),
                added: Some(next.version),
                channels: add.channels,
                mldsa65: pq_public_for(&add.pub_path, prev.format == TRUST_FORMAT_PQ)?,
            },
        );
    }

    for key_id in retires {
        let entry = next
            .keys
            .get_mut(&key_id)
            .ok_or_else(|| format!("unknown keyid '{key_id}' for --retire"))?;
        if entry.role != Role::Release {
            return Err(format!("key '{key_id}' is not a release key"));
        }
        if entry.status == Some(KeyStatus::Revoked) {
            return Err(format!("cannot retire already revoked key '{key_id}'"));
        }
        entry.status = Some(KeyStatus::Retired);
        entry.retired = Some(next.version);
    }

    for rev in revokes {
        let reason = rev
            .reason
            .ok_or_else(|| format!("--revoke '{}' requires --reason", rev.keyid))?;
        let entry = next
            .keys
            .get_mut(&rev.keyid)
            .ok_or_else(|| format!("unknown keyid '{}' for --revoke", rev.keyid))?;
        if entry.role != Role::Release {
            return Err(format!("key '{}' is not a release key", rev.keyid));
        }
        entry.status = Some(KeyStatus::Revoked);
        entry.revoked = Some(next.version);
        entry.reason = Some(reason);
    }

    let next_bytes = next
        .to_canonical_bytes()
        .map_err(|e| format!("invalid trust-{}.json: {e}", next.version))?;
    let next_path = out.join(format!("trust-{}.json", next.version));
    write_new_file(&next_path, &next_bytes)?;

    println!("wrote {} (version {})", next_path.display(), next.version);
    Ok(())
}

pub(super) fn cmd_trust_sign(args: &[String]) -> Result<(), String> {
    let mut key_path: Option<PathBuf> = None;
    let mut trust_path: Option<PathBuf> = None;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--key" if i + 1 < args.len() => {
                i += 1;
                key_path = Some(PathBuf::from(&args[i]));
            }
            other if !other.starts_with('-') && trust_path.is_none() => {
                trust_path = Some(PathBuf::from(other));
            }
            other => return Err(format!("unexpected argument '{other}'")),
        }
        i += 1;
    }

    let key_p = key_path.ok_or("trust sign requires --key <priv.pem>")?;
    let trust_p = trust_path.ok_or("trust sign requires <trust-N.json>")?;

    let trust_bytes =
        fs::read(&trust_p).map_err(|e| format!("reading '{}': {e}", trust_p.display()))?;
    let trust = TrustFile::from_bytes(&trust_bytes)
        .map_err(|e| format!("validating '{}': {e}", trust_p.display()))?;
    let priv_pem = read_private_pem(&key_p)?;

    let entry = sign_entry(
        &trust_bytes,
        &priv_pem,
        &key_p,
        trust.format == TRUST_FORMAT_PQ,
    )
    .map_err(|e| format!("signing '{}': {e}", trust_p.display()))?;
    let signer_id = entry.keyid.clone();

    let sig_path = sig_path_for(&trust_p)?;
    let mut sig_file = if sig_path.exists() {
        let existing =
            fs::read(&sig_path).map_err(|e| format!("reading '{}': {e}", sig_path.display()))?;
        SigFile::from_bytes(&existing)
            .map_err(|e| format!("parsing '{}': {e}", sig_path.display()))?
    } else {
        SigFile::default()
    };

    add_signature(&mut sig_file, entry);
    let sig_bytes = sig_file
        .to_canonical_bytes()
        .map_err(|e| format!("serializing '{}': {e}", sig_path.display()))?;
    fs::write(&sig_path, &sig_bytes)
        .map_err(|e| format!("writing '{}': {e}", sig_path.display()))?;

    println!(
        "signed trust v{} with {} ({} signature(s)) -> {}",
        trust.version,
        signer_id,
        sig_file.signatures.len(),
        sig_path.display()
    );
    Ok(())
}

pub(super) fn cmd_trust_verify(args: &[String]) -> Result<(), String> {
    let mut dir: Option<PathBuf> = None;
    for arg in args {
        if !arg.starts_with('-') && dir.is_none() {
            dir = Some(PathBuf::from(arg));
        } else {
            return Err(format!("unexpected argument '{arg}'"));
        }
    }
    let dir = dir.ok_or("trust verify requires <dir>")?;
    if !dir.is_dir() {
        return Err(format!("trust directory not found: '{}'", dir.display()));
    }

    let mut versions: Vec<(u64, PathBuf)> = Vec::new();
    let entries =
        fs::read_dir(&dir).map_err(|e| format!("reading directory '{}': {e}", dir.display()))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("reading entry in '{}': {e}", dir.display()))?;
        let name = entry.file_name().to_string_lossy().into_owned();
        if let Some(v) = parse_trust_filename(&name) {
            versions.push((v, entry.path()));
        }
    }
    versions.sort_by_key(|(v, _)| *v);

    if versions.is_empty() {
        return Err(format!(
            "no trust-<N>.json files found in '{}'",
            dir.display()
        ));
    }
    if versions[0].0 != 1 {
        return Err(format!(
            "missing trust-1.json in '{}' (lowest version found is {})",
            dir.display(),
            versions[0].0
        ));
    }

    let mut loaded: Vec<(u64, Vec<u8>, SigFile)> = Vec::with_capacity(versions.len());
    for (v, trust_p) in &versions {
        let trust_bytes =
            fs::read(trust_p).map_err(|e| format!("reading '{}': {e}", trust_p.display()))?;
        let sig_p = dir.join(format!("trust-{v}.sig.json"));
        let sig_bytes =
            fs::read(&sig_p).map_err(|e| format!("reading '{}': {e}", sig_p.display()))?;
        let sig = SigFile::from_bytes(&sig_bytes)
            .map_err(|e| format!("parsing '{}': {e}", sig_p.display()))?;
        loaded.push((*v, trust_bytes, sig));
    }

    let steps: Vec<(&[u8], &SigFile)> = loaded[1..]
        .iter()
        .map(|(_, bytes, sig)| (bytes.as_slice(), sig))
        .collect();
    let verified = verify_chain(&loaded[0].1, &loaded[0].2, &steps, SystemTime::now())
        .map_err(|e| format!("trust chain verification failed: {e}"))?;

    let latest_version = verified.trust.version;
    for (_, bytes, _) in &loaded {
        let tf = TrustFile::from_bytes(bytes)
            .map_err(|e| format!("parsing verified trust file: {e}"))?;
        let expired_note = if tf.version == latest_version && verified.expired {
            " [EXPIRED]"
        } else {
            ""
        };
        println!(
            "trust v{} (expires {}, root {}/{}, release threshold {}){expired_note}:",
            tf.version,
            tf.expires,
            tf.root.threshold,
            tf.root.keys.len(),
            tf.release.threshold
        );
        for (id, entry) in &tf.keys {
            match entry.role {
                Role::Root => {
                    println!("  {id} role=root");
                }
                Role::Release => {
                    let status = entry
                        .status
                        .map(|s| s.to_string())
                        .unwrap_or_else(|| "unknown".to_string());
                    let owner = entry.owner.as_deref().unwrap_or("");
                    let channels = match &entry.channels {
                        None => "dev,stable".to_string(),
                        Some(list) => list.join(","),
                    };
                    if let Some(reason) = entry.reason {
                        println!(
                            "  {id} role=release status={status} reason={reason} owner=\"{owner}\" channels={channels}"
                        );
                    } else {
                        println!(
                            "  {id} role=release status={status} owner=\"{owner}\" channels={channels}"
                        );
                    }
                }
            }
        }
    }

    Ok(())
}

pub(super) fn root_key_entry(public: String) -> KeyEntry {
    KeyEntry {
        role: Role::Root,
        public,
        status: None,
        since: None,
        retired: None,
        revoked: None,
        reason: None,
        owner: None,
        added: None,
        channels: None,
        mldsa65: None,
    }
}

pub(super) fn read_pub_pem(path: &Path) -> Result<String, String> {
    let raw = fs::read_to_string(path)
        .map_err(|e| format!("reading public key '{}': {e}", path.display()))?;
    let mut normalized = raw.replace("\r\n", "\n");
    if !normalized.ends_with('\n') {
        normalized.push('\n');
    }
    Ok(normalized)
}

pub(super) fn parse_channels_arg(raw: &str) -> Result<Vec<String>, String> {
    let mut out = Vec::new();
    for part in raw.split(',') {
        let ch = part.trim();
        if ch != "dev" && ch != "stable" {
            return Err(format!(
                "invalid channel '{ch}' in --channels '{raw}' (expected 'dev' or 'stable')"
            ));
        }
        if out.iter().any(|existing| existing == ch) {
            return Err(format!("duplicate channel '{ch}' in --channels '{raw}'"));
        }
        out.push(ch.to_string());
    }
    if out.is_empty() {
        return Err("--channels must not be empty".to_string());
    }
    out.sort();
    Ok(out)
}

pub(super) fn parse_revoke_reason(raw: &str) -> Result<RevokeReason, String> {
    match raw {
        "compromised" => Ok(RevokeReason::Compromised),
        "lost-possibly-stolen" => Ok(RevokeReason::LostPossiblyStolen),
        other => Err(format!(
            "invalid --reason '{other}' (expected 'compromised' or 'lost-possibly-stolen')"
        )),
    }
}

pub(super) fn sig_path_for(trust_path: &Path) -> Result<PathBuf, String> {
    let name = trust_path
        .file_name()
        .and_then(|n| n.to_str())
        .ok_or_else(|| format!("invalid trust path '{}'", trust_path.display()))?;
    let sig_name = if let Some(stem) = name.strip_suffix(".json") {
        format!("{stem}.sig.json")
    } else {
        format!("{name}.sig.json")
    };
    Ok(trust_path.with_file_name(sig_name))
}

pub(super) fn parse_trust_filename(name: &str) -> Option<u64> {
    let rest = name.strip_prefix("trust-")?.strip_suffix(".json")?;
    if rest.is_empty() || !rest.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let v: u64 = rest.parse().ok()?;
    if v >= 1 && v.to_string() == rest {
        Some(v)
    } else {
        None
    }
}

pub(super) fn write_new_file(path: &Path, data: &[u8]) -> Result<(), String> {
    if let Some(parent) = path.parent()
        && !parent.as_os_str().is_empty()
    {
        fs::create_dir_all(parent)
            .map_err(|e| format!("creating parent dir '{}': {e}", parent.display()))?;
    }
    let mut f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|e| format!("creating '{}': {e}", path.display()))?;
    f.write_all(data)
        .map_err(|e| format!("writing '{}': {e}", path.display()))
}
