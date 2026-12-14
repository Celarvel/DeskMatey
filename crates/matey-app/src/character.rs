// SPDX-License-Identifier: AGPL-3.0-only
use gpui::{Image, ImageFormat};
use matey_core::Character;
use std::{
    collections::BTreeMap,
    io::{Cursor, Read},
    path::Path,
    sync::Arc,
};
pub struct Pack {
    pub character: Character,
    pub frames: BTreeMap<String, Vec<Arc<Image>>>,
}
pub fn load(manifest: &Path) -> Result<Pack, ()> {
    let root = manifest
        .parent()
        .ok_or(())?
        .canonicalize()
        .map_err(|_| ())?;
    let file = std::fs::File::open(manifest).map_err(|_| ())?;
    let mut bytes = Vec::new();
    file.take(16385).read_to_end(&mut bytes).map_err(|_| ())?;
    if bytes.len() > 16384 {
        return Err(());
    }
    let character: Character = serde_json::from_slice(&bytes).map_err(|_| ())?;
    character.validate().map_err(|_| ())?;
    let mut frames = BTreeMap::new();
    let mut total_bytes = 0;
    let mut total_pixels = 0u64;
    let mut count = 0;
    for (name, paths) in &character.animations {
        let mut images = Vec::new();
        for path in paths {
            let path = root.join(path).canonicalize().map_err(|_| ())?;
            if !path.starts_with(&root) {
                return Err(());
            }
            let file = std::fs::File::open(&path).map_err(|_| ())?;
            let mut bytes = Vec::new();
            file.take(4 * 1024 * 1024 + 1)
                .read_to_end(&mut bytes)
                .map_err(|_| ())?;
            total_bytes += bytes.len();
            count += 1;
            if bytes.len() > 4 * 1024 * 1024 || total_bytes > 16 * 1024 * 1024 || count > 256 {
                return Err(());
            }
            let reader = image::ImageReader::new(Cursor::new(&bytes))
                .with_guessed_format()
                .map_err(|_| ())?;
            let format = match reader.format() {
                Some(image::ImageFormat::Png) => ImageFormat::Png,
                Some(image::ImageFormat::WebP) => ImageFormat::Webp,
                _ => return Err(()),
            };
            let (w, h) = reader.into_dimensions().map_err(|_| ())?;
            total_pixels += u64::from(w) * u64::from(h);
            if w == 0 || h == 0 || w > 2048 || h > 2048 || total_pixels > 8 * 1024 * 1024 {
                return Err(());
            }
            images.push(Arc::new(Image::from_bytes(format, bytes)));
        }
        frames.insert(name.clone(), images);
    }
    Ok(Pack { character, frames })
}
