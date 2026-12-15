// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) Celarvel

//! WinUI 3 / Fluent Design controls with exact metrics, states (rest, pointer over,
//! pressed, disabled, keyboard focus with two-ring focus visual), and motion.

use std::cell::Cell;
use std::rc::Rc;
use std::time::Duration;

use gpui::{
    Animation, AnimationExt as _, AnyElement, App, Bounds, BoxShadow, ClickEvent,
    Context, Div, ElementId, Entity, FocusHandle, Font, FontWeight,
    InteractiveElement as _, IntoElement, KeyDownEvent, MouseButton, MouseDownEvent,
    MouseMoveEvent, MouseUpEvent, ParentElement as _, PathBuilder, Pixels, RenderOnce,
    SharedString, StatefulInteractiveElement as _, Styled as _, TextRun, Window, canvas, div,
    ease_out_quint, point, prelude::FluentBuilder as _, px, Role, Toggled,
};
use crate::{h_flex, v_flex};

use crate::motion;

use super::icons::{
    ACCEPT, CALENDAR, CHECKMARK_GLYPH, CHEVRON_DOWN, CHEVRON_LEFT, CHEVRON_RIGHT, CHEVRON_UP_DOWN,
    DISMISS, STATUS_CIRCLE_CHECKMARK, STATUS_CIRCLE_ERROR_X, STATUS_CIRCLE_EXCLAMATION, STATUS_CIRCLE_INFO,
    STATUS_CIRCLE_OUTER, glyph_icon,
};
use super::tokens::{FluentTheme, ThemeVariant, hex_argb};
use super::typography::{
    FONT_TEXT, TypeStyle, apply_type_style, body, body_strong, caption, subtitle,
};

type ClickHandler = Rc<dyn Fn(&ClickEvent, &mut Window, &mut App)>;
type ToggleHandler = Rc<dyn Fn(bool, &mut Window, &mut App)>;
type SliderValueHandler = Rc<dyn Fn(f32, &mut Window, &mut App)>;

fn keyed_focus_handle(
    window: &mut Window,
    cx: &mut App,
    id: &ElementId,
    suffix: &'static str,
) -> FocusHandle {
    window
        .use_keyed_state(
            gpui::ElementId::NamedChild(std::sync::Arc::new(id.clone()), suffix.into()),
            cx,
            |_, cx| cx.focus_handle().tab_stop(true),
        )
        .read(cx)
        .clone()
}

pub fn focus_visual_shadows(t: &FluentTheme) -> Vec<BoxShadow> {
    vec![
        BoxShadow {
            color: t.focus_stroke_outer.into(),
            offset: point(px(0.0), px(0.0)),
            blur_radius: px(0.0),
            spread_radius: px(3.0),
            inset: false,
        },
        BoxShadow {
            color: t.focus_stroke_inner.into(),
            offset: point(px(0.0), px(0.0)),
            blur_radius: px(0.0),
            spread_radius: px(1.0),
            inset: false,
        },
    ]
}

pub const TOGGLE_FOCUS_PAD: f32 = 6.0;

pub fn focus_visual_shadows_inset(t: &FluentTheme) -> Vec<BoxShadow> {
    vec![
        BoxShadow {
            color: t.focus_stroke_inner.into(),
            offset: point(px(0.0), px(0.0)),
            blur_radius: px(0.0),
            spread_radius: px(3.0),
            inset: true,
        },
        BoxShadow {
            color: t.focus_stroke_outer.into(),
            offset: point(px(0.0), px(0.0)),
            blur_radius: px(0.0),
            spread_radius: px(2.0),
            inset: true,
        },
    ]
}

pub fn fluent_card(t: &FluentTheme) -> Div {
    div()
        .w_full()
        .min_w_0()
        .bg(t.card_bg_default)
        .border_1()
        .border_color(t.card_stroke_default)
        .rounded(px(8.0))
        .p(px(16.0))
}

#[derive(IntoElement)]
pub struct FluentSettingsCard {
    id: ElementId,
    glyph: &'static str,
    header: SharedString,
    description: Option<SharedString>,
    action_glyph: Option<&'static str>,
    disabled_note: Option<SharedString>,
    on_click: Option<ClickHandler>,
}

impl FluentSettingsCard {
    pub fn new(id: impl Into<ElementId>, glyph: &'static str, header: impl Into<SharedString>) -> Self {
        Self {
            id: id.into(),
            glyph,
            header: header.into(),
            description: None,
            action_glyph: Some(CHEVRON_RIGHT),
            disabled_note: None,
            on_click: None,
        }
    }

    pub fn description(mut self, text: impl Into<SharedString>) -> Self {
        self.description = Some(text.into());
        self
    }

    pub fn action_glyph(mut self, glyph: &'static str) -> Self {
        self.action_glyph = Some(glyph);
        self
    }

    pub fn disabled_note(mut self, note: Option<SharedString>) -> Self {
        self.disabled_note = note;
        self
    }

    pub fn on_click(mut self, f: impl Fn(&ClickEvent, &mut Window, &mut App) + 'static) -> Self {
        self.on_click = Some(Rc::new(f));
        self
    }
}

pub const SETTINGS_CARD_MIN_H: f32 = 68.0;

impl RenderOnce for FluentSettingsCard {
    fn render(self, window: &mut Window, cx: &mut App) -> impl IntoElement {
        let t = FluentTheme::of(cx);
        let focus = keyed_focus_handle(window, cx, &self.id, "fluent-settings-card-focus");
        let shadows = focus_visual_shadows(&t);
        let hover_bg = t.control_fill_secondary;
        let active_bg = t.control_fill_tertiary;
        let line = self.disabled_note.clone().or(self.description.clone());
        let on_click_mouse = self.on_click.clone();
        let on_click_key = self.on_click;
        div()
            .id(self.id)
            .role(Role::Button)
            .aria_label(self.header.clone())
            .when_some(line.clone(), |d, l| d.aria_description(l))
            .w_full()
            .min_w_0()
            .min_h(px(SETTINGS_CARD_MIN_H))
            .flex()
            .items_center()
            .gap(px(16.0))
            .px(px(16.0))
            .py(px(12.0))
            .bg(t.card_bg_default)
            .border_1()
            .border_color(t.card_stroke_default)
            .rounded(px(8.0))
            .cursor_pointer()
            .track_focus(&focus)
            .focus_visible(move |s| s.shadow(shadows.clone()))
            .transitions(motion::brushes)
            .hover(move |s| s.bg(hover_bg))
            .active(move |s| s.bg(active_bg))
            .when_some(on_click_mouse, |d, cb| {
                d.on_click(move |ev, window, cx| {
                    if !ev.is_keyboard() {
                        cb(ev, window, cx);
                    }
                })
            })
            .when_some(on_click_key, |d, cb| {
                d.on_key_down(move |ev: &KeyDownEvent, window, cx| {
                    if matches!(ev.keystroke.key.as_str(), "enter" | "space") {
                        cb(&ClickEvent::default(), window, cx);
                        cx.stop_propagation();
                    }
                })
            })
            .child(
                glyph_icon(self.glyph, 20.0)
                    .flex_none()
                    .text_color(t.text_primary),
            )
            .child(
                div()
                    .flex()
                    .flex_col()
                    .flex_1()
                    .min_w_0()
                    .gap(px(2.0))
                    .child(body(self.header).text_color(t.text_primary))
                    .when_some(line, |d, l| d.child(caption(l).text_color(t.text_secondary))),
            )
            .when_some(self.action_glyph, |d, g| {
                d.child(glyph_icon(g, 13.0).flex_none().text_color(t.text_secondary))
            })
    }
}

pub fn fluent_keycap(label: impl Into<SharedString>, t: &FluentTheme) -> Div {
    div()
        .bg(t.control_fill_default)
        .border_t_1()
        .border_l_1()
        .border_r_1()
        .border_b_2()
        .border_color(t.control_stroke_default)
        .rounded(px(4.0))
        .pl(px(8.0))
        .pr(px(8.0))
        .pt(px(2.0))
        .pb(px(3.0))
        .flex()
        .items_center()
        .justify_center()
        .child(caption(label).text_color(t.text_primary))
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FluentButtonKind {
    Standard,
    Accent,
    Subtle,
    Danger,
}

#[derive(IntoElement)]
pub struct FluentButton {
    id: ElementId,
    kind: FluentButtonKind,
    label: Option<SharedString>,
    child: Option<AnyElement>,
    disabled: bool,
    min_width: Option<Pixels>,
    min_height: Option<Pixels>,
    width: Option<Pixels>,
    height: Option<Pixels>,
    padding: Option<(Pixels, Pixels, Pixels, Pixels)>,
    focus_handle: Option<FocusHandle>,
    on_click: Option<ClickHandler>,
    accessible_name: Option<SharedString>,
}

impl FluentButton {
    pub fn new(id: impl Into<ElementId>) -> Self {
        Self {
            id: id.into(),
            kind: FluentButtonKind::Standard,
            label: None,
            child: None,
            disabled: false,
            min_width: None,
            min_height: Some(px(32.0)),
            width: None,
            height: None,
            padding: None,
            focus_handle: None,
            on_click: None,
            accessible_name: None,
        }
    }

    pub fn accessible_name(mut self, name: impl Into<SharedString>) -> Self {
        self.accessible_name = Some(name.into());
        self
    }

    pub fn accent(mut self) -> Self {
        self.kind = FluentButtonKind::Accent;
        self
    }

    pub fn subtle(mut self) -> Self {
        self.kind = FluentButtonKind::Subtle;
        self
    }

    pub fn danger(mut self) -> Self {
        self.kind = FluentButtonKind::Danger;
        self
    }

    pub fn label(mut self, label: impl Into<SharedString>) -> Self {
        self.label = Some(label.into());
        self
    }

    pub fn content(mut self, child: impl IntoElement) -> Self {
        self.child = Some(child.into_any_element());
        self
    }

    pub fn disabled(mut self, disabled: bool) -> Self {
        self.disabled = disabled;
        self
    }

    pub fn min_w(mut self, w: Pixels) -> Self {
        self.min_width = Some(w);
        self
    }

    pub fn size(mut self, w: Pixels, h: Pixels) -> Self {
        self.width = Some(w);
        self.height = Some(h);
        self.min_height = None;
        self
    }

    pub fn padding(mut self, top: Pixels, right: Pixels, bottom: Pixels, left: Pixels) -> Self {
        self.padding = Some((top, right, bottom, left));
        self
    }

    pub fn focus_handle(mut self, handle: FocusHandle) -> Self {
        self.focus_handle = Some(handle);
        self
    }

    pub fn on_click(mut self, f: impl Fn(&ClickEvent, &mut Window, &mut App) + 'static) -> Self {
        self.on_click = Some(Rc::new(f));
        self
    }
}

impl RenderOnce for FluentButton {
    fn render(self, window: &mut Window, cx: &mut App) -> impl IntoElement {
        let t = FluentTheme::of(cx);
        let focus_handle = match self.focus_handle {
            Some(h) => h,
            None => keyed_focus_handle(window, cx, &self.id, "fluent-btn-focus"),
        };

        let (bg, bg_hover, bg_active, bg_dis, fg, fg_hover, fg_active, fg_dis, bd, bd_hover, bd_active, bd_dis) =
            match self.kind {
                FluentButtonKind::Standard => (
                    t.control_fill_default,
                    t.control_fill_secondary,
                    t.control_fill_tertiary,
                    t.control_fill_disabled,
                    t.text_primary,
                    if t.is_high_contrast() {
                        t.text_on_accent_primary
                    } else {
                        t.text_primary
                    },
                    if t.is_high_contrast() {
                        t.text_on_accent_primary
                    } else {
                        t.text_secondary
                    },
                    t.text_disabled,
                    t.control_elevation_bottom,
                    t.control_elevation_top,
                    t.control_stroke_default,
                    t.control_stroke_default,
                ),
                FluentButtonKind::Accent => (
                    t.accent_fill_default,
                    t.accent_fill_secondary,
                    t.accent_fill_tertiary,
                    t.accent_fill_disabled,
                    t.text_on_accent_primary,
                    t.text_on_accent_primary,
                    t.text_on_accent_secondary,
                    t.text_on_accent_disabled,
                    t.accent_elevation_bottom,
                    t.accent_elevation_top,
                    t.control_fill_transparent,
                    t.control_fill_transparent,
                ),
                FluentButtonKind::Subtle => (
                    t.subtle_button_bg,
                    t.subtle_fill_secondary,
                    t.subtle_fill_tertiary,
                    t.subtle_fill_disabled,
                    t.text_primary,
                    if t.is_high_contrast() {
                        t.text_on_accent_primary
                    } else {
                        t.text_primary
                    },
                    if t.is_high_contrast() {
                        t.text_on_accent_primary
                    } else {
                        t.text_secondary
                    },
                    t.text_disabled,
                    t.subtle_button_border,
                    t.subtle_button_border,
                    t.subtle_button_border,
                    t.subtle_button_border,
                ),
                FluentButtonKind::Danger => (
                    t.danger_fill,
                    t.danger_fill_hover,
                    t.danger_fill_pressed,
                    t.accent_fill_disabled,
                    t.text_on_danger,
                    t.text_on_danger,
                    t.text_on_danger,
                    t.text_on_accent_disabled,
                    t.danger_fill,
                    t.danger_fill_hover,
                    t.danger_fill_pressed,
                    t.control_fill_transparent,
                ),
            };

        let (pt, pr, pb, pl) = self
            .padding
            .unwrap_or((px(5.0), px(11.0), px(6.0), px(11.0)));

        let disabled = self.disabled;
        let on_click_key = self.on_click.clone();
        let on_click_mouse = self.on_click;
        let shadows = focus_visual_shadows(&t);
        let reduced = motion::is_reduced(cx);

        let a11y_name = self.accessible_name.clone().or_else(|| self.label.clone());
        let mut base = div()
            .id(self.id)
            .role(Role::Button)
            .when_some(a11y_name, |d, n| d.aria_label(n))
            .aria_disabled(self.disabled)
            .flex()
            .items_center()
            .justify_center()
            .rounded(px(4.0))
            .border_1()
            .pt(pt)
            .pr(pr)
            .pb(pb)
            .pl(pl)
            .when_some(self.min_width, |d, w| d.min_w(w))
            .when_some(self.min_height, |d, h| d.min_h(h))
            .when_some(self.width, |d, w| d.w(w))
            .when_some(self.height, |d, h| d.h(h))
            .bg(if disabled { bg_dis } else { bg })
            .border_color(if disabled { bd_dis } else { bd })
            .text_color(if disabled { fg_dis } else { fg });

        base = apply_type_style(base, TypeStyle::Body);

        if !disabled {
            base = base
                .cursor_pointer()
                .track_focus(&focus_handle)
                .focus_visible(move |s| s.shadow(shadows.clone()))
                .transitions(motion::brushes)
                .hover(move |s| s.bg(bg_hover).border_color(bd_hover).text_color(fg_hover))
                .active(move |s| {
                    let s = s.bg(bg_active).border_color(bd_active).text_color(fg_active);
                    if reduced { s } else { s.opacity(0.95) }
                })
                .when_some(on_click_mouse, |d, cb| {
                    d.on_click(move |ev, window, cx| {
                        if !ev.is_keyboard() {
                            cb(ev, window, cx);
                        }
                    })
                })
                .when_some(on_click_key, |d, cb| {
                    d.on_key_down(move |ev: &KeyDownEvent, window, cx| {
                        if matches!(ev.keystroke.key.as_str(), "enter" | "space") {
                            cb(&ClickEvent::default(), window, cx);
                            cx.stop_propagation();
                        }
                    })
                });
        }

        if let Some(child) = self.child {
            base.child(child)
        } else if let Some(label) = self.label {
            base.child(div().min_w_0().truncate().child(label))
        } else {
            base
        }
    }
}

#[derive(IntoElement)]
pub struct FluentHyperlinkButton {
    id: ElementId,
    label: SharedString,
    disabled: bool,
    padding: (Pixels, Pixels, Pixels, Pixels),
    on_click: Option<ClickHandler>,
}

impl FluentHyperlinkButton {
    pub fn new(id: impl Into<ElementId>, label: impl Into<SharedString>) -> Self {
        Self {
            id: id.into(),
            label: label.into(),
            disabled: false,
            padding: (px(6.0), px(12.0), px(7.0), px(12.0)),
            on_click: None,
        }
    }

    pub fn padding(mut self, top: Pixels, right: Pixels, bottom: Pixels, left: Pixels) -> Self {
        self.padding = (top, right, bottom, left);
        self
    }

    pub fn on_click(mut self, f: impl Fn(&ClickEvent, &mut Window, &mut App) + 'static) -> Self {
        self.on_click = Some(Rc::new(f));
        self
    }
}

impl RenderOnce for FluentHyperlinkButton {
    fn render(self, window: &mut Window, cx: &mut App) -> impl IntoElement {
        let t = FluentTheme::of(cx);
        let focus_handle = keyed_focus_handle(window, cx, &self.id, "fluent-link-focus");

        let (pt, pr, pb, pl) = self.padding;
        let shadows = focus_visual_shadows(&t);
        let on_click_key = self.on_click.clone();
        let on_click_mouse = self.on_click;

        let mut base = div()
            .id(self.id)
            .role(Role::Link)
            .aria_label(self.label.clone())
            .flex()
            .items_center()
            .justify_center()
            .rounded(px(4.0))
            .border_1()
            .border_color(t.subtle_fill_transparent)
            .bg(t.subtle_fill_transparent)
            .pt(pt)
            .pr(pr)
            .pb(pb)
            .pl(pl)
            .text_color(if self.disabled {
                t.accent_text_disabled
            } else {
                t.accent_text_primary
            });

        base = apply_type_style(base, TypeStyle::Body);

        if !self.disabled {
            let hover_bg = t.subtle_fill_secondary;
            let active_bg = t.subtle_fill_tertiary;
            let hover_fg = t.accent_text_secondary;
            let active_fg = t.accent_text_tertiary;

            base = base
                .cursor_pointer()
                .track_focus(&focus_handle)
                .focus_visible(move |s| s.shadow(shadows.clone()))
                .transitions(motion::brushes)
                .hover(move |s| s.bg(hover_bg).text_color(hover_fg))
                .active(move |s| s.bg(active_bg).text_color(active_fg))
                .when_some(on_click_mouse, |d, cb| {
                    d.on_click(move |ev, window, cx| {
                        if !ev.is_keyboard() {
                            cb(ev, window, cx);
                        }
                    })
                })
                .when_some(on_click_key, |d, cb| {
                    d.on_key_down(move |ev: &KeyDownEvent, window, cx| {
                        if matches!(ev.keystroke.key.as_str(), "enter" | "space") {
                            cb(&ClickEvent::default(), window, cx);
                            cx.stop_propagation();
                        }
                    })
                });
        }

        base.child(self.label)
    }
}

struct ToggleAnimState {
    last_checked: bool,
    from_checked: bool,
    generation: u64,
    hovered: bool,
}

#[derive(IntoElement)]
pub struct FluentToggleSwitch {
    id: ElementId,
    checked: bool,
    disabled: bool,
    header: Option<SharedString>,
    accessible_name: Option<SharedString>,
    on_content: Option<SharedString>,
    off_content: Option<SharedString>,
    on_toggle: Option<ToggleHandler>,
}

impl FluentToggleSwitch {
    pub fn new(id: impl Into<ElementId>, checked: bool) -> Self {
        Self {
            id: id.into(),
            checked,
            disabled: false,
            header: None,
            accessible_name: None,
            on_content: None,
            off_content: None,
            on_toggle: None,
        }
    }

    pub fn disabled(mut self, disabled: bool) -> Self {
        self.disabled = disabled;
        self
    }

    pub fn accessible_name(mut self, name: impl Into<SharedString>) -> Self {
        self.accessible_name = Some(name.into());
        self
    }

    pub fn header(mut self, header: impl Into<SharedString>) -> Self {
        self.header = Some(header.into());
        self
    }

    pub fn on_off_content(
        mut self,
        on_text: impl Into<SharedString>,
        off_text: impl Into<SharedString>,
    ) -> Self {
        self.on_content = Some(on_text.into());
        self.off_content = Some(off_text.into());
        self
    }

    pub fn on_toggle(mut self, f: impl Fn(bool, &mut Window, &mut App) + 'static) -> Self {
        self.on_toggle = Some(Rc::new(f));
        self
    }
}

impl RenderOnce for FluentToggleSwitch {
    fn render(self, window: &mut Window, cx: &mut App) -> impl IntoElement {
        let t = FluentTheme::of(cx);
        let checked = self.checked;
        let disabled = self.disabled;
        let reduced = motion::is_reduced(cx);

        let focus_handle = keyed_focus_handle(window, cx, &self.id, "fluent-toggle-focus");

        let anim_state = window.use_keyed_state(
            gpui::ElementId::NamedChild(std::sync::Arc::new(self.id.clone()), "fluent-toggle-anim".into()),
            cx,
            |_, _| ToggleAnimState {
                last_checked: checked,
                from_checked: checked,
                generation: 0,
                hovered: false,
            },
        );
        let (prev_checked, anim_gen, hovered) = anim_state.update(cx, |st, _| {
            if st.last_checked != checked {
                st.from_checked = st.last_checked;
                st.last_checked = checked;
                st.generation = st.generation.wrapping_add(1);
            }
            (st.from_checked, st.generation, st.hovered)
        });

        let (track_bg, track_bg_hover, track_bg_pressed, track_border, track_border_hover, knob_bg) =
            if disabled {
                if checked {
                    (
                        t.toggle_fill_on_disabled,
                        t.toggle_fill_on_disabled,
                        t.toggle_fill_on_disabled,
                        t.toggle_fill_on_disabled,
                        t.toggle_fill_on_disabled,
                        t.toggle_knob_on_disabled,
                    )
                } else {
                    (
                        t.toggle_fill_off_disabled,
                        t.toggle_fill_off_disabled,
                        t.toggle_fill_off_disabled,
                        t.toggle_stroke_off_disabled,
                        t.toggle_stroke_off_disabled,
                        t.toggle_knob_off_disabled,
                    )
                }
            } else if checked {
                (
                    t.toggle_fill_on,
                    t.toggle_fill_on_hover,
                    t.toggle_fill_on_pressed,
                    if t.is_high_contrast() {
                        t.toggle_fill_on
                    } else {
                        t.control_fill_transparent
                    },
                    if t.is_high_contrast() {
                        t.toggle_stroke_off
                    } else {
                        t.control_fill_transparent
                    },
                    if hovered {
                        t.toggle_knob_on_hover
                    } else {
                        t.toggle_knob_on
                    },
                )
            } else {
                (
                    t.toggle_fill_off,
                    t.toggle_fill_off_hover,
                    t.toggle_fill_off_pressed,
                    t.toggle_stroke_off,
                    t.toggle_stroke_off_hover,
                    if hovered {
                        t.toggle_knob_off_hover
                    } else {
                        t.toggle_knob_off
                    },
                )
            };

        let knob_size = if hovered && !disabled { 14.0 } else { 12.0 };
        let knob_top = (18.0 - knob_size) / 2.0;
        let off_x = if hovered && !disabled { 2.0 } else { 3.0 };
        let on_x = 38.0 - knob_size - off_x;
        let start_x = if prev_checked { on_x } else { off_x };
        let end_x = if checked { on_x } else { off_x };

        let knob_base = div()
            .absolute()
            .top(px(knob_top))
            .w(px(knob_size))
            .h(px(knob_size))
            .rounded_full()
            .bg(knob_bg);

        let knob_el: AnyElement = if reduced || anim_gen == 0 {
            knob_base.left(px(end_x)).into_any_element()
        } else {
            knob_base
                .with_animation(
                    ("fluent-toggle-knob", anim_gen),
                    Animation::new(Duration::from_millis(150)).with_easing(ease_out_quint()),
                    move |el, delta| {
                        let x = start_x + (end_x - start_x) * delta;
                        el.left(px(x))
                    },
                )
                .into_any_element()
        };

        let track = div()
            .id(gpui::ElementId::NamedChild(std::sync::Arc::new(self.id.clone()), "fluent-toggle-track".into()))
            .relative()
            .w(px(40.0))
            .h(px(20.0))
            .rounded(px(10.0))
            .border_1()
            .border_color(track_border)
            .bg(track_bg)
            .when(!disabled, |d| {
                d.transitions(motion::brushes).hover(move |s| s.bg(track_bg_hover).border_color(track_border_hover))
                    .active(move |s| s.bg(track_bg_pressed))
            })
            .child(knob_el);

        let state_label = if checked {
            self.on_content.filter(|s| !s.is_empty())
        } else {
            self.off_content.filter(|s| !s.is_empty())
        };

        let on_toggle_click = self.on_toggle.clone();
        let on_toggle_key = self.on_toggle;
        let shadows = focus_visual_shadows_inset(&t);
        let anim_state_hover = anim_state.clone();

        let switch_row = h_flex()
            .id(self.id)
            .role(Role::Switch)
            .when_some(self.accessible_name.clone().or_else(|| self.header.clone()), |d, n| d.aria_label(n))
            .aria_toggled(if checked { Toggled::True } else { Toggled::False })
            .h(px(40.0))
            .px(px(TOGGLE_FOCUS_PAD))
            .mx(px(-TOGGLE_FOCUS_PAD))
            .when(state_label.is_none(), |d| d.min_w(px(52.0 + 2.0 * TOGGLE_FOCUS_PAD)))
            .when(state_label.is_some(), |d| d.min_w(px(72.0 + 2.0 * TOGGLE_FOCUS_PAD)))
            .items_center()
            .rounded(px(4.0))
            .when(!disabled, |d| {
                d.cursor_pointer()
                    .track_focus(&focus_handle)
                    .focus_visible(move |s| s.shadow(shadows.clone()))
                    .on_hover(move |is_hover, _window, cx| {
                        anim_state_hover.update(cx, |st, cx| {
                            if st.hovered != *is_hover {
                                st.hovered = *is_hover;
                                cx.notify();
                            }
                        });
                    })
                    .when_some(on_toggle_click, |d, cb| {
                        d.on_click(move |ev, window, cx| {
                            if !ev.is_keyboard() {
                                cb(!checked, window, cx);
                            }
                        })
                    })
                    .when_some(on_toggle_key, |d, cb| {
                        d.on_key_down(move |ev: &KeyDownEvent, window, cx| {
                            if matches!(ev.keystroke.key.as_str(), "space" | "enter") {
                                cb(!checked, window, cx);
                                cx.stop_propagation();
                            }
                        })
                    })
            })
            .child(track)
            .when_some(state_label, |d, text| {
                d.gap(px(12.0)).child(body(text).text_color(if disabled {
                    t.text_disabled
                } else {
                    t.text_primary
                }))
            });

        if let Some(header) = self.header {
            v_flex()
                .gap(px(4.0))
                .child(body(header).text_color(if disabled {
                    t.text_disabled
                } else {
                    t.text_primary
                }))
                .child(switch_row)
        } else {
            v_flex().child(switch_row)
        }
    }
}

