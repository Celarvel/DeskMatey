// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) Celarvel
//! Selected BetterRecall Fluent controls; see UPSTREAM.md for the exact source and adaptations.
#![allow(unused_imports, dead_code)]
pub mod fluent;
pub mod motion;

pub fn h_flex() -> gpui::Div {
    use gpui::Styled;
    gpui::div().flex().items_center()
}
pub fn v_flex() -> gpui::Div {
    use gpui::Styled;
    gpui::div().flex().flex_col()
}

