// SPDX-License-Identifier: AGPL-3.0-only
use betterrecall_ui::fluent::{
    controls::{FluentButton, FluentToggleSwitch, fluent_card},
    tokens::FluentTheme,
    typography::{body, caption, subtitle, title},
};
use gpui::{
    App, Bounds, Context, Entity, Image, ImageFormat, MouseButton, QuitMode, SharedString,
    Subscription, Task, TitlebarOptions, Window, WindowBounds, WindowKind, WindowOptions, div, img,
    prelude::*, px, size,
};
use gpui_ce_elements::editable_text::{
    EditableTextState, StringStorage, TextChanged,
    actions::{DEFAULT_INPUT_CONTEXT, default_bindings},
    text_input,
};
use matey_core::{Character, Companion, Settings};
use matey_runtime::{Engine, Event, log_event};
use std::{
    path::PathBuf,
    sync::{Arc, Mutex},
    time::Duration,
};
mod character;

fn main() {
    if matey_security::startup().is_err() {
        eprintln!("DeskMatey: release integrity verification failed");
        std::process::exit(86);
    }
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--self-test") {
        let mut settings = Settings::default();
        if let Some(pair) = args.windows(2).find(|a| a[0] == "--model-endpoint") {
            settings.demo = false;
            settings.endpoint = pair[1].clone();
        }
        if let Some(pair) = args.windows(2).find(|a| a[0] == "--model-name") {
            settings.model = pair[1].clone();
        }
        let mode = if settings.demo { "demo" } else { "local_model" };
        let result =
            Engine::new(settings, Character::placeholder()).and_then(|mut e| e.reply("hello"));
        if let Ok(result) = result {
            println!(
                "{}",
                serde_json::json!({"status":"pass","mode":mode,"actions":result.turn.calls.len(),"elapsed_ms":result.elapsed_ms})
            );
            return;
        }
        std::process::exit(1);
    }
    if args.iter().any(|a| a == "--probe-betterrecall") {
        let result = matey_runtime::memory::probe();
        let ok = result["status"] == "ok";
        println!(
            "{}",
            serde_json::json!({"betterrecall":if ok {"available"} else {"unavailable"}})
        );
        std::process::exit(if ok { 0 } else { 1 });
    }
    let dir = args
        .windows(2)
        .find(|a| a[0] == "--data-dir")
        .map(|a| PathBuf::from(&a[1]))
        .unwrap_or_else(matey_runtime::data_dir);
    let smoke = args.iter().any(|a| a == "--smoke");
    let pack = match args.windows(2).find(|a| a[0] == "--character") {
        Some(a) => match character::load(std::path::Path::new(&a[1])) {
            Ok(p) => Some(p),
            Err(()) => {
                eprintln!("Character assets failed validation");
                std::process::exit(2);
            }
        },
        None => None,
    };
    // Suppress panic contents: model text, paths and desktop observations must not enter crash logs.
    std::panic::set_hook(Box::new(|_| {
        eprintln!("DeskMatey stopped unexpectedly (panic details suppressed)")
    }));
    // Same Windows initialization as gpui_ce_platform, without resolving other OS backends.
    let platform =
        gpui_windows::WindowsPlatform::new(false).expect("Windows platform initialization");
    gpui::Application::with_platform(std::rc::Rc::new(platform))
        .with_quit_mode(QuitMode::LastWindowClosed)
        .run(move |cx| {
            cx.bind_keys(default_bindings().as_keybindings(Some(DEFAULT_INPUT_CONTEXT)));
            let bounds = Bounds::centered(None, size(px(980.), px(700.)), cx);
            let opened = cx.open_window(
                WindowOptions::default()
                    .window_bounds(WindowBounds::Windowed(bounds))
                    .window_min_size(size(px(760.), px(560.)))
                    .titlebar(
                        TitlebarOptions::default()
                            .title(SharedString::from("DeskMatey — development preview")),
                    ),
                move |_, cx| cx.new(|cx| Shell::new(dir, smoke, pack, cx)),
            );
            if opened.is_err() {
                eprintln!("DeskMatey could not create its GPUI window");
                cx.quit();
                return;
            }
            cx.activate(true);
        });
}

struct Shell {
    pet: Companion,
    settings: Settings,
    engine: Arc<Mutex<Engine>>,
    dir: PathBuf,
    input: Entity<EditableTextState>,
    endpoint: Entity<EditableTextState>,
    model: Entity<EditableTextState>,
    subscriptions: Vec<Subscription>,
    _timer: Option<Task<()>>,
    busy: bool,
    page_settings: bool,
    transcript: Vec<(bool, String)>,
    status: String,
    ticks: u64,
    smoke: bool,
    smoke_popout_opened: bool,
    artwork: Option<character::Pack>,
    placeholder: Vec<Arc<Image>>,
}
impl Shell {
    fn new(
        dir: PathBuf,
        smoke: bool,
        artwork: Option<character::Pack>,
        cx: &mut Context<Self>,
    ) -> Self {
        let loaded = matey_runtime::load_settings(&dir);
        let status = if loaded.is_ok() {
            "Ready. Your conversation stays in memory."
        } else {
            "Settings could not be read. Using safe defaults; review Settings before saving."
        }
        .to_owned();
        let settings = loaded.unwrap_or_default();
        let mut pet = Companion::default();
        if let Some(pack) = &artwork {
            pet.character = pack.character.clone();
        }
        let engine = Arc::new(Mutex::new(
            Engine::new(settings.clone(), pet.character.clone())
                .expect("validated default settings"),
        ));
        let input = cx.new(|cx| EditableTextState::new(StringStorage::default(), cx));
        let endpoint = cx.new(|cx| EditableTextState::new(StringStorage::default(), cx));
        let model = cx.new(|cx| EditableTextState::new(StringStorage::default(), cx));
        let subscriptions = vec![cx.subscribe(&input, |_, _, _: &TextChanged, cx| cx.notify())];
        let timer=cx.spawn(async move |shell,cx| {
            loop {
                cx.background_executor().timer(Duration::from_millis(200)).await;
                if shell.update(cx,|shell,cx| {
                    let blink=shell.ticks.is_multiple_of(23);
                    shell.ticks+=1;
                    if !shell.settings.reduced_motion && !shell.pet.quiet
                        && (shell.artwork.is_some() || blink || shell.ticks%23==0) { cx.notify(); }
                    if shell.smoke && shell.ticks==3 { shell.send_text("hello".into(),cx); }
                    if shell.smoke && shell.ticks==5 { shell.open_pet(cx); }
                    if shell.smoke && shell.ticks>=8 { shell.smoke_popout_opened |= cx.windows().len()>=2; }
                    if shell.smoke && ((shell.ticks>=15 && !shell.busy) || shell.ticks>=400) {
                        log_event(&shell.dir,Event::Stopped,0);
                        println!("{}",serde_json::json!({"smoke":"complete","reply_received":shell.transcript.iter().any(|(user,_)|!*user)&&!shell.busy,"popout_opened":shell.smoke_popout_opened}));
                        cx.quit();
                    }
                }).is_err() {break;}
            }
        });
        log_event(&dir, Event::Started, 0);
        Self {
            pet,
            settings,
            engine,
            dir,
            input,
            endpoint,
            model,
            subscriptions,
            _timer: Some(timer),
            busy: false,
            page_settings: false,
            transcript: Vec::new(),
            status,
            ticks: 0,
            smoke,
            smoke_popout_opened: false,
            artwork,
            placeholder: vec![Self::draw_placeholder(false), Self::draw_placeholder(true)],
        }
    }
    fn toggle(
        cx: &Context<Self>,
        change: fn(&mut Settings, bool),
    ) -> impl Fn(bool, &mut Window, &mut App) + 'static {
        let shell = cx.entity().downgrade();
        move |value, _, cx| {
            shell
                .update(cx, |s, cx| {
                    change(&mut s.settings, value);
                    cx.notify();
                })
                .ok();
        }
    }
    fn send(&mut self, cx: &mut Context<Self>) {
        let text = self.input.read(cx).as_str().trim().to_string();
        if text.is_empty() || self.busy {
            return;
        }
        self.input = cx.new(|cx| EditableTextState::new(StringStorage::default(), cx));
        self.subscriptions.clear();
        self.subscriptions
            .push(cx.subscribe(&self.input, |_, _, _: &TextChanged, cx| cx.notify()));
        self.send_text(text, cx);
    }
    fn send_text(&mut self, text: String, cx: &mut Context<Self>) {
        if self.busy || text.chars().count() > matey_core::MAX_MESSAGE {
            self.status = "Keep messages under 4,096 characters.".into();
            cx.notify();
            return;
        }
        self.transcript.push((true, text.clone()));
        self.busy = true;
        self.status = "Thinking…".into();
        self.pet.animation = "thinking".into();
        cx.notify();
        let engine = self.engine.clone();
        cx.spawn(async move |shell, cx| {
            let outcome = cx
                .background_spawn(async move {
                    engine
                        .lock()
                        .map_err(|_| matey_runtime::RuntimeError::Connection)?
                        .reply(&text)
                })
                .await;
            shell
                .update(cx, |shell, cx| {
                    shell.busy = false;
                    shell.pet.animation = "idle".into();
                    match outcome {
                        Ok(outcome) => {
                            if shell.pet.apply(&outcome.turn).is_ok() {
                                for call in outcome.turn.calls {
                                    if let matey_core::Action::Say { text } = call.action {
                                        shell.transcript.push((false, text));
                                    }
                                }
                                shell.status = format!(
                                    "Ready · {} ms · {} tool calls",
                                    outcome.elapsed_ms, outcome.tool_count
                                );
                                log_event(&shell.dir, Event::ReplyOk, outcome.elapsed_ms);
                            } else {
                                shell.status = "The model turn was rejected.".into();
                                log_event(&shell.dir, Event::ReplyRejected, 0);
                            }
                        }
                        Err(error) => {
                            shell.status = error.to_string();
                            log_event(&shell.dir, Event::ModelUnavailable, 0);
                        }
                    }
                    while shell.transcript.len() > 40 {
                        shell.transcript.remove(0);
                    }
                    cx.notify();
                })
                .ok();
        })
        .detach();
    }
    fn save(&mut self, cx: &mut Context<Self>) {
        if self.busy {
            return;
        }
        let mut settings = self.settings.clone();
        let endpoint = self.endpoint.read(cx).as_str().trim();
        if !endpoint.is_empty() {
            settings.endpoint = endpoint.into();
        }
        let model = self.model.read(cx).as_str().trim();
        if !model.is_empty() {
            settings.model = model.into();
        }
        match Engine::new(settings.clone(), self.pet.character.clone()) {
            Ok(engine) => {
                if matey_runtime::save_settings(&self.dir, &settings).is_ok() {
                    self.settings = settings;
                    self.engine = Arc::new(Mutex::new(engine));
                    self.status = "Settings saved. The model context has been cleared.".into();
                    log_event(&self.dir, Event::SettingsSaved, 0);
                } else {
                    self.status = "Settings could not be saved.".into();
                }
            }
            Err(error) => {
                self.status = error.to_string();
                log_event(&self.dir, Event::SettingsRejected, 0);
            }
        }
        cx.set_reduce_motion(self.settings.reduced_motion);
        cx.notify();
    }
    fn pet_image(&self) -> Arc<Image> {
        if let Some(pack) = &self.artwork {
            let name = if self.pet.quiet {
                "sleep"
            } else {
                &self.pet.animation
            };
            if let Some(frames) = pack
                .frames
                .get(name)
                .or_else(|| pack.frames.get("idle"))
                .filter(|f| !f.is_empty())
            {
                let index = if self.settings.reduced_motion || self.pet.quiet {
                    0
                } else {
                    ((self.ticks * 200) / pack.character.frame_ms) as usize % frames.len()
                };
                return frames[index].clone();
            }
        }
        let sleepy = self.pet.quiet || self.pet.animation == "sleep";
        self.placeholder[usize::from(
            sleepy || (!self.settings.reduced_motion && self.ticks.is_multiple_of(23)),
        )]
        .clone()
    }
    fn draw_placeholder(closed: bool) -> Arc<Image> {
        let eyes = if closed {
            "M78 104h12 M118 104h12"
        } else {
            "M82 98v10 M122 98v10"
        };
        let svg = format!(
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="208" height="208" viewBox="0 0 208 208"><ellipse cx="104" cy="182" rx="52" ry="8" fill="#000" opacity=".12"/><path d="M46 91Q32 35 70 58Q104 38 138 58Q176 35 162 91Q175 158 130 167H78Q33 158 46 91Z" fill="#9cdfe0" stroke="#356e7d" stroke-width="4"/><path d="M53 75L54 56L71 67M137 67L154 56L155 75" fill="#d5f6ef"/><ellipse cx="104" cy="132" rx="42" ry="28" fill="#d5f6ef"/><path d="{eyes}" stroke="#254c63" stroke-width="7" stroke-linecap="round"/><path d="M98 117q6 8 12 0" fill="none" stroke="#254c63" stroke-width="3" stroke-linecap="round"/><ellipse cx="69" cy="117" rx="10" ry="5" fill="#f5acc2"/><ellipse cx="139" cy="117" rx="10" ry="5" fill="#f5acc2"/><path d="M80 165v9M128 165v9" stroke="#356e7d" stroke-width="8" stroke-linecap="round"/></svg>"##
        );
        Arc::new(Image::from_bytes(ImageFormat::Svg, svg.into_bytes()))
    }
    fn open_pet(&self, cx: &mut Context<Self>) {
        let shell = cx.entity();
        // Windows draws a new GPUI window synchronously. Release the Shell update
        // before PetWindow's first render reads it.
        cx.defer(move |cx| {
            let bounds = Bounds::centered(None, size(px(260.), px(350.)), cx);
            let _ = cx.open_window(
                WindowOptions::default()
                    .window_bounds(WindowBounds::Windowed(bounds))
                    .kind(WindowKind::Floating)
                    .is_resizable(false)
                    .titlebar(TitlebarOptions::default().title(SharedString::from("Matey"))),
                |_, cx| {
                    cx.new(|cx| {
                        let observation = cx.observe(&shell, |_, _, cx| cx.notify());
                        PetWindow {
                            shell,
                            _observation: observation,
                        }
                    })
                },
            );
        });
    }
}
impl Render for Shell {
    fn render(&mut self, _window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let theme = FluentTheme::from_flags(self.settings.dark, false);
        // Preserve retained rendering between mascot frames; invalidate only on a theme change.
        if cx
            .try_global::<FluentTheme>()
            .is_none_or(|current| current.variant != theme.variant)
        {
            cx.set_global(theme.clone());
        }
        cx.set_reduce_motion(self.settings.reduced_motion);
        let side = div()
            .w(px(205.))
            .h_full()
            .flex()
            .flex_col()
            .gap_3()
            .p_5()
            .bg(theme.solid_bg_base)
            .child(title("DeskMatey"))
            .child(caption("YOUR DESKTOP COMPANION").text_color(theme.text_secondary))
            .child(div().h_6())
            .child(
                FluentButton::new("chat")
                    .label("Conversation")
                    .on_click(cx.listener(|s, _, _, cx| {
                        s.page_settings = false;
                        cx.notify();
                    })),
            )
            .child(
                FluentButton::new("settings")
                    .label("Settings")
                    .on_click(cx.listener(|s, _, _, cx| {
                        s.page_settings = true;
                        cx.notify();
                    })),
            )
            .child(div().flex_1())
            .child(
                caption(if self.settings.demo {
                    "Demo · no model connected"
                } else {
                    "Local model · cloud off"
                })
                .text_color(theme.text_secondary),
            )
            .child(caption("Development preview").text_color(theme.text_tertiary));
        let content = if self.page_settings {
            self.settings_page(cx).into_any_element()
        } else {
            self.chat_page(cx).into_any_element()
        };
        div()
            .size_full()
            .flex()
            .bg(theme.solid_bg_secondary)
            .text_color(theme.text_primary)
            .font_family("Segoe UI Variable Text")
            .child(side)
            .child(
                div()
                    .flex_1()
                    .min_w_0()
                    .flex()
                    .flex_col()
                    .p_6()
                    .gap_4()
                    .child(content)
                    .child(caption(self.status.clone()).text_color(theme.text_secondary)),
            )
    }
}
impl Shell {
    fn chat_page(&self, cx: &mut Context<Self>) -> gpui::AnyElement {
        let t = FluentTheme::of(cx);
        let mut chat = div()
            .id("messages")
            .flex_1()
            .min_h_0()
            .overflow_y_scroll()
            .flex()
            .flex_col()
            .gap_3();
        if self.transcript.is_empty() {
            chat=chat.child(div().p_5().child(subtitle("A little company for your day."))
                .child(body("Chat here, or pop Matey out onto your desktop. Your model and the final character art can be connected as they become ready.").text_color(t.text_secondary)));
        }
        for (i, (user, text)) in self.transcript.iter().enumerate() {
            chat = chat.child(
                div()
                    .id(("message", i))
                    .w_full()
                    .p_3()
                    .rounded_lg()
                    .bg(if *user {
                        t.control_fill_secondary
                    } else {
                        t.card_bg_default
                    })
                    .child(
                        caption(if *user {
                            "You".to_string()
                        } else {
                            self.pet.character.name.clone()
                        })
                        .text_color(t.accent_text_primary),
                    )
                    .child(body(text.clone())),
            );
        }
        div()
            .flex_1()
            .min_h_0()
            .flex()
            .flex_col()
            .gap_4()
            .child(
                div()
                    .flex()
                    .items_center()
                    .justify_between()
                    .child(title("Conversation"))
                    .child(
                        FluentButton::new("clear")
                            .label("Clear chat")
                            .disabled(self.busy)
                            .on_click(cx.listener(|s, _, _, cx| {
                                s.transcript.clear();
                                s.engine.lock().expect("engine").clear();
                                s.pet.speech = "Fresh start.".into();
                                cx.notify();
                            })),
                    ),
            )
            .child(
                fluent_card(&t)
                    .flex()
                    .items_center()
                    .gap_4()
                    .child(
                        img(self.pet_image())
                            .w(px(128.))
                            .h(px(128.))
                            .flex_shrink_0(),
                    )
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .flex()
                            .flex_col()
                            .gap_2()
                            .child(subtitle(self.pet.character.name.clone()))
                            .child(body(self.pet.speech.clone()))
                            .child(
                                caption("Temporary character · artist's mascot coming later")
                                    .text_color(t.text_secondary),
                            ),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .flex_shrink_0()
                            .gap_2()
                            .child(
                                FluentButton::new("popout")
                                    .label("Pop out")
                                    .on_click(cx.listener(|s, _, _, cx| s.open_pet(cx))),
                            )
                            .child(
                                FluentButton::new("quiet")
                                    .label(if self.pet.quiet {
                                        "Resume"
                                    } else {
                                        "Quiet mode"
                                    })
                                    .on_click(cx.listener(|s, _, _, cx| {
                                        s.pet.quiet = !s.pet.quiet;
                                        cx.notify();
                                    })),
                            ),
                    ),
            )
            .child(chat)
            .child(
                div()
                    .flex()
                    .gap_3()
                    .items_center()
                    .child(
                        text_input("chat-input")
                            .state(self.input.downgrade())
                            .placeholder("Say something to Matey…")
                            .w_full()
                            .min_h_auto()
                            .max_h_auto()
                            .whitespace_nowrap()
                            .px_3()
                            .py_2()
                            .rounded_lg()
                            .border_1()
                            .border_color(t.control_stroke_default)
                            .bg(t.control_fill_default),
                    )
                    .child(
                        FluentButton::new("send")
                            .accent()
                            .label(if self.busy { "Thinking…" } else { "Send" })
                            .disabled(self.busy)
                            .on_click(cx.listener(|s, _, _, cx| s.send(cx))),
                    ),
            )
            .into_any_element()
    }
    fn settings_page(&self, cx: &mut Context<Self>) -> gpui::AnyElement {
        let t = FluentTheme::of(cx);
        div().id("settings-page").flex_1().min_h_0().overflow_y_scroll().flex().flex_col().gap_4()
            .child(title("Settings"))
            .child(caption("Changes take effect when saved. Cloud providers are reserved for a later version.").text_color(t.text_secondary))
            .child(fluent_card(&t).flex().flex_col().gap_3().child(subtitle("Local brain"))
                .child(FluentToggleSwitch::new("demo",self.settings.demo).header("Demo replies").disabled(self.busy)
                    .on_toggle(Self::toggle(cx,|s,v|s.demo=v)))
                .child(caption(format!("Current endpoint: {}",self.settings.endpoint)))
                .child(text_input("endpoint").state(self.endpoint.downgrade()).placeholder("http://127.0.0.1:8080/v1/chat/completions")
                    .px_3().py_2().bg(t.control_fill_default).rounded_md())
                .child(caption(format!("Current model alias: {}",self.settings.model)))
                .child(text_input("model").state(self.model.downgrade()).placeholder("deskmatey").px_3().py_2().bg(t.control_fill_default).rounded_md()))
            .child(fluent_card(&t).flex().flex_col().gap_3().child(subtitle("Privacy & activity"))
                .child(caption("These switches grant the local model access on request. Titles, OCR and images stay in RAM; none are written to diagnostic logs."))
                .child(FluentToggleSwitch::new("glance",self.settings.desktop_glances).header("Allow text-only desktop glances").disabled(self.busy)
                    .on_toggle(Self::toggle(cx,|s,v|s.desktop_glances=v)))
                .child(FluentToggleSwitch::new("memory",self.settings.memory_enabled).header("Allow BetterRecall memory tools").disabled(self.busy)
                    .on_toggle(Self::toggle(cx,|s,v|s.memory_enabled=v)))
                .child(FluentToggleSwitch::new("images",self.settings.thumbnails_enabled).header("Allow BetterRecall thumbnails").disabled(self.busy)
                    .on_toggle(Self::toggle(cx,|s,v|s.thumbnails_enabled=v)))
                .child(caption("BetterRecall must also allow scripts and this executable. Unlock BetterRecall yourself when needed.")))
            .child(fluent_card(&t).flex().flex_col().gap_3().child(subtitle("Appearance"))
                .child(FluentToggleSwitch::new("dark",self.settings.dark).header("Dark theme")
                    .on_toggle(Self::toggle(cx,|s,v|s.dark=v)))
                .child(FluentToggleSwitch::new("motion",self.settings.reduced_motion).header("Reduce motion")
                    .on_toggle(Self::toggle(cx,|s,v|s.reduced_motion=v))))
            .child(FluentButton::new("save").accent().label("Save settings").disabled(self.busy).on_click(cx.listener(|s,_,_,cx|s.save(cx)))).into_any_element()
    }
}
struct PetWindow {
    shell: Entity<Shell>,
    _observation: Subscription,
}
impl Render for PetWindow {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let shell = self.shell.read(cx);
        let t = FluentTheme::of(cx);
        div()
            .size_full()
            .flex()
            .flex_col()
            .items_center()
            .justify_center()
            .p_4()
            .gap_2()
            .bg(t.solid_bg_base)
            .text_color(t.text_primary)
            .on_mouse_down(MouseButton::Left, |_, window, _| window.start_window_move())
            .child(img(shell.pet_image()).w(px(180.)).h(px(180.)))
            .child(body(if shell.pet.quiet {
                "Quiet mode".into()
            } else {
                shell.pet.speech.clone()
            }))
            .child(caption("Drag to move · close to hide").text_color(t.text_secondary))
    }
}
