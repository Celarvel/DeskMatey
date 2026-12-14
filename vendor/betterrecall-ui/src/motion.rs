// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) Celarvel
// Selected BetterRecall brush transitions. System reduced-motion is set by the host.
use gpui::{App, Motion, StyleTransitions};
pub fn is_reduced(cx: &App) -> bool { cx.reduce_motion() }
pub fn brushes(t: StyleTransitions) -> StyleTransitions {
    let brush = || Motion::new(std::time::Duration::from_millis(83));
    t.bg(brush()).border_color(brush()).text_color(brush())
}
