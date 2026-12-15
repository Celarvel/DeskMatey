use std::{env, fs, path::PathBuf};
fn main() {
    println!("cargo:rerun-if-env-changed=DESKMATEY_TRUST_ROOT");
    println!("cargo:rerun-if-env-changed=DESKMATEY_TRUST_ROOT_SIG");
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("OUT_DIR"));
    for (var, file) in [
        ("DESKMATEY_TRUST_ROOT", "root.json"),
        ("DESKMATEY_TRUST_ROOT_SIG", "root.sig.json"),
    ] {
        let bytes = match env::var_os(var) {
            Some(path) => {
                println!("cargo:rerun-if-changed={}", PathBuf::from(&path).display());
                let bytes = fs::read(path).expect("could not read DeskMatey public trust root");
                assert!(
                    !bytes.is_empty() && bytes.len() < 256 * 1024,
                    "invalid public trust material size"
                );
                bytes
            }
            None if env::var_os("CARGO_FEATURE_PRODUCTION").is_some() => panic!(
                "Production requires DESKMATEY_TRUST_ROOT and DESKMATEY_TRUST_ROOT_SIG; public trust material only"
            ),
            None => Vec::new(),
        };
        fs::write(out.join(file), bytes).expect("write embedded public trust material");
    }
}
