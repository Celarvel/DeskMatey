// SPDX-License-Identifier: AGPL-3.0-only
//! DeskMatey domain and payload checks over BetterRecall's hybrid trust implementation.
use br_trust::{
    Purpose, SigFile, TRUST_FORMAT_PQ, TrustFile, VerifiedTrust, parse_rfc3339_utc, verify_chain,
};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::Read,
    path::{Component, Path},
    time::SystemTime,
};

pub const PRODUCT: &str = "com.celarvel.deskmatey";
#[derive(Debug, thiserror::Error)]
pub enum SecurityError {
    #[error("Invalid or untrusted hybrid release signature")]
    Signature,
    #[error("Release metadata rejected (product, channel, version, time or trust policy)")]
    Policy,
    #[error("Release files were modified, missing, linked, or unexpected")]
    Integrity,
    #[error("Release files could not be read")]
    Io,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FileRecord {
    pub sha256: String,
    pub bytes: u64,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub format: u32,
    pub product: String,
    pub channel: String,
    pub version: String,
    pub sequence: u64,
    pub trust_version: u64,
    pub expires: String,
    pub files: BTreeMap<String, FileRecord>,
}

/// Canonical sorted-key JSON plus LF, compatible with the upstream signing convention.
pub fn canonical<T: Serialize>(value: &T) -> Result<Vec<u8>, SecurityError> {
    fn sort(value: serde_json::Value) -> serde_json::Value {
        match value {
            serde_json::Value::Object(map) => {
                let sorted: BTreeMap<_, _> = map.into_iter().map(|(k, v)| (k, sort(v))).collect();
                serde_json::Value::Object(sorted.into_iter().collect())
            }
            serde_json::Value::Array(items) => {
                serde_json::Value::Array(items.into_iter().map(sort).collect())
            }
            other => other,
        }
    }
    let value = serde_json::to_value(value).map_err(|_| SecurityError::Policy)?;
    let mut bytes = serde_json::to_vec(&sort(value)).map_err(|_| SecurityError::Policy)?;
    bytes.push(b'\n');
    Ok(bytes)
}

pub fn anchor(
    root: &[u8],
    signature: &[u8],
    steps: &[(&[u8], SigFile)],
    now: SystemTime,
) -> Result<VerifiedTrust, SecurityError> {
    let signature = SigFile::from_bytes(signature).map_err(|_| SecurityError::Signature)?;
    let initial = TrustFile::from_bytes(root).map_err(|_| SecurityError::Signature)?;
    require_pq(&initial)?;
    for (bytes, _) in steps {
        require_pq(&TrustFile::from_bytes(bytes).map_err(|_| SecurityError::Signature)?)?;
    }
    let steps: Vec<_> = steps.iter().map(|(bytes, sig)| (*bytes, sig)).collect();
    let trust =
        verify_chain(root, &signature, &steps, now).map_err(|_| SecurityError::Signature)?;
    if trust.expired {
        return Err(SecurityError::Policy);
    }
    Ok(trust)
}
fn require_pq(trust: &TrustFile) -> Result<(), SecurityError> {
    // Do not let a legacy/classical-only chain silently downgrade the hybrid release path.
    if trust.format != TRUST_FORMAT_PQ || trust.keys.values().any(|k| k.mldsa65.is_none()) {
        return Err(SecurityError::Policy);
    }
    Ok(())
}
pub fn verify_manifest(
    bytes: &[u8],
    signature: &[u8],
    trust: &VerifiedTrust,
    channel: &str,
    minimum_sequence: u64,
    now: SystemTime,
) -> Result<Manifest, SecurityError> {
    if bytes.len() > 1024 * 1024 || signature.len() > 256 * 1024 {
        return Err(SecurityError::Policy);
    }
    require_pq(&trust.trust)?;
    let manifest: Manifest = serde_json::from_slice(bytes).map_err(|_| SecurityError::Policy)?;
    if canonical(&manifest)? != bytes
        || manifest.format != 1
        || manifest.product != PRODUCT
        || manifest.channel != channel
        || !matches!(channel, "dev" | "stable")
        || manifest.sequence < minimum_sequence
        || manifest.sequence == 0
        || manifest.version.is_empty()
        || manifest.trust_version != trust.trust.version
        || manifest.files.is_empty()
        || manifest.files.len() > 1024
        || parse_rfc3339_utc(&manifest.expires).map_err(|_| SecurityError::Policy)? <= now
    {
        return Err(SecurityError::Policy);
    }
    let sig = SigFile::from_bytes(signature).map_err(|_| SecurityError::Signature)?;
    trust
        .check_release_signature(
            bytes,
            &sig,
            Purpose::Update {
                channel: channel.into(),
            },
        )
        .map_err(|_| SecurityError::Signature)?;
    for (path, file) in &manifest.files {
        if !safe_relative(path)
            || file.sha256.len() != 64
            || !file
                .sha256
                .bytes()
                .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        {
            return Err(SecurityError::Integrity);
        }
    }
    Ok(manifest)
}
fn safe_relative(path: &str) -> bool {
    !path.is_empty()
        && path.len() < 240
        && !path.contains(['\\', ':', '\0'])
        && !path.ends_with(['.', ' '])
        && !Path::new(path).is_absolute()
        && Path::new(path)
            .components()
            .all(|c| matches!(c, Component::Normal(_)))
        && path.split('/').all(|part| !part.ends_with(['.', ' ']))
        && path != "integrity.json"
        && path != "integrity.sig.json"
}
fn linked(meta: &fs::Metadata) -> bool {
    if meta.file_type().is_symlink() {
        return true;
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 {
            return true;
        }
    }
    false
}
fn inventory(root: &Path, dir: &Path, files: &mut BTreeSet<String>) -> Result<(), SecurityError> {
    for entry in fs::read_dir(dir).map_err(|_| SecurityError::Io)? {
        let entry = entry.map_err(|_| SecurityError::Io)?;
        let path = entry.path();
        let meta = fs::symlink_metadata(&path).map_err(|_| SecurityError::Io)?;
        if linked(&meta) {
            return Err(SecurityError::Integrity);
        }
        if meta.is_dir() {
            inventory(root, &path, files)?;
        } else if meta.is_file() {
            let relative = path
                .strip_prefix(root)
                .map_err(|_| SecurityError::Integrity)?
                .to_str()
                .ok_or(SecurityError::Integrity)?
                .replace('\\', "/");
            if relative != "integrity.json" && relative != "integrity.sig.json" {
                files.insert(relative);
            }
        } else {
            return Err(SecurityError::Integrity);
        }
        if files.len() > 1024 {
            return Err(SecurityError::Integrity);
        }
    }
    Ok(())
}
fn hash(path: &Path) -> Result<FileRecord, SecurityError> {
    let mut file = fs::File::open(path).map_err(|_| SecurityError::Io)?;
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 64 * 1024];
    let mut bytes = 0;
    loop {
        let count = file.read(&mut buffer).map_err(|_| SecurityError::Io)?;
        if count == 0 {
            break;
        }
        hasher.update(&buffer[..count]);
        bytes += count as u64;
    }
    use std::fmt::Write as _;
    let mut digest = String::with_capacity(64);
    for byte in hasher.finalize().iter() {
        let _ = write!(digest, "{byte:02x}");
    }
    Ok(FileRecord {
        sha256: digest,
        bytes,
    })
}
pub fn manifest_for(
    root: &Path,
    version: String,
    channel: String,
    sequence: u64,
    trust_version: u64,
    expires: String,
) -> Result<Manifest, SecurityError> {
    let mut paths = BTreeSet::new();
    inventory(root, root, &mut paths)?;
    let mut files = BTreeMap::new();
    for path in paths {
        if !safe_relative(&path) {
            return Err(SecurityError::Integrity);
        }
        files.insert(path.clone(), hash(&root.join(path))?);
    }
    Ok(Manifest {
        format: 1,
        product: PRODUCT.into(),
        channel,
        version,
        sequence,
        trust_version,
        expires,
        files,
    })
}
pub fn verify_files(root: &Path, manifest: &Manifest) -> Result<(), SecurityError> {
    if linked(&fs::symlink_metadata(root).map_err(|_| SecurityError::Io)?) {
        return Err(SecurityError::Integrity);
    }
    let mut actual = BTreeSet::new();
    inventory(root, root, &mut actual)?;
    if actual != manifest.files.keys().cloned().collect() {
        return Err(SecurityError::Integrity);
    }
    for (path, expected) in &manifest.files {
        if !safe_relative(path) {
            return Err(SecurityError::Integrity);
        }
        let actual = hash(&root.join(path))?;
        if actual.bytes != expected.bytes || actual.sha256 != expected.sha256 {
            return Err(SecurityError::Integrity);
        }
    }
    Ok(())
}

pub fn startup() -> Result<(), SecurityError> {
    #[cfg(feature = "production")]
    {
        let root = include_bytes!(concat!(env!("OUT_DIR"), "/root.json"));
        let sig = include_bytes!(concat!(env!("OUT_DIR"), "/root.sig.json"));
        let trust = anchor(root, sig, &[], SystemTime::now())?;
        let exe = std::env::current_exe().map_err(|_| SecurityError::Io)?;
        let folder = exe.parent().ok_or(SecurityError::Io)?;
        let bytes = fs::read(folder.join("integrity.json")).map_err(|_| SecurityError::Io)?;
        let signature =
            fs::read(folder.join("integrity.sig.json")).map_err(|_| SecurityError::Io)?;
        let manifest = verify_manifest(&bytes, &signature, &trust, "stable", 1, SystemTime::now())?;
        let name = exe
            .file_name()
            .and_then(|n| n.to_str())
            .ok_or(SecurityError::Integrity)?;
        if !manifest.files.contains_key(name) {
            return Err(SecurityError::Integrity);
        }
        verify_files(folder, &manifest)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn manifest_hash_matches_sha256_standard_vector() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("vector");
        fs::write(&path, b"abc").unwrap();
        let record = hash(&path).unwrap();
        assert_eq!(record.bytes, 3);
        assert_eq!(
            record.sha256,
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
    use br_trust::{
        KeyStatus,
        testkit::{KeyPair, TestChain, set_status},
    };
    fn fixture() -> (KeyPair, TestChain, tempfile::TempDir, Manifest) {
        let key = KeyPair::generate();
        let chain = TestChain::new_pq(&[(&key, "DeskMatey QA")], "2099-01-01T00:00:00Z");
        let dir = tempfile::tempdir().unwrap();
        fs::write(dir.path().join("deskmatey.exe"), b"fixture").unwrap();
        let manifest = manifest_for(
            dir.path(),
            "1.0.0".into(),
            "stable".into(),
            2,
            1,
            "2099-01-01T00:00:00Z".into(),
        )
        .unwrap();
        (key, chain, dir, manifest)
    }
    #[test]
    fn hybrid_release_and_payload_tampering() {
        let (key, chain, dir, manifest) = fixture();
        let (root, sig) = chain.files(1);
        let trust = anchor(root, sig, &[], SystemTime::now()).unwrap();
        let bytes = canonical(&manifest).unwrap();
        let signature = key.sign_json_pq(&bytes);
        let verified =
            verify_manifest(&bytes, &signature, &trust, "stable", 1, SystemTime::now()).unwrap();
        verify_files(dir.path(), &verified).unwrap();
        fs::write(dir.path().join("deskmatey.exe"), b"modified").unwrap();
        assert!(verify_files(dir.path(), &verified).is_err());
        assert!(
            verify_manifest(
                &bytes,
                &key.sign_json(&bytes),
                &trust,
                "stable",
                1,
                SystemTime::now()
            )
            .is_err()
        );
    }
    #[test]
    fn rejects_wrong_product_expiry_rollback_and_channel() {
        let (key, chain, _, manifest) = fixture();
        let (root, sig) = chain.files(1);
        let trust = anchor(root, sig, &[], SystemTime::now()).unwrap();
        let mut wrong = manifest.clone();
        wrong.product = "com.celarvel.betterrecall".into();
        let mut expired = manifest.clone();
        expired.expires = "2020-01-01T00:00:00Z".into();
        for m in [wrong, expired] {
            let bytes = canonical(&m).unwrap();
            assert!(
                verify_manifest(
                    &bytes,
                    &key.sign_json_pq(&bytes),
                    &trust,
                    "stable",
                    1,
                    SystemTime::now()
                )
                .is_err()
            );
        }
        let bytes = canonical(&manifest).unwrap();
        let sig = key.sign_json_pq(&bytes);
        assert!(verify_manifest(&bytes, &sig, &trust, "stable", 3, SystemTime::now()).is_err());
        assert!(verify_manifest(&bytes, &sig, &trust, "dev", 1, SystemTime::now()).is_err());
    }
    #[test]
    fn rotation_and_revocation_are_enforced() {
        let (key, mut chain, _, mut manifest) = fixture();
        chain.next("2099-01-01T00:00:00Z", |trust| {
            set_status(trust, &key.id, KeyStatus::Revoked)
        });
        let (root, sig) = chain.files(1);
        let (step, step_sig) = chain.files(2);
        let trust = anchor(
            root,
            sig,
            &[(step, SigFile::from_bytes(step_sig).unwrap())],
            SystemTime::now(),
        )
        .unwrap();
        manifest.trust_version = 2;
        let bytes = canonical(&manifest).unwrap();
        assert!(
            verify_manifest(
                &bytes,
                &key.sign_json_pq(&bytes),
                &trust,
                "stable",
                1,
                SystemTime::now()
            )
            .is_err()
        );
    }
    #[test]
    fn unexpected_files_and_traversal_are_rejected() {
        let (_, _, dir, manifest) = fixture();
        fs::write(dir.path().join("planted.dll"), b"x").unwrap();
        assert!(verify_files(dir.path(), &manifest).is_err());
        for path in ["../private", "C:/x", "a\\b", "a:stream", "a./x", "a/../x"] {
            assert!(!safe_relative(path));
        }
    }
}
