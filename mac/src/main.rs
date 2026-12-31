//! 내 목소리 스튜디오 맥 앱: 창을 띄우고, 음성 엔진(../server.py)을 켜고 끈다.
use std::{
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    os::unix::process::CommandExt,
    path::PathBuf,
    process::{Child, Command, Stdio},
    thread,
    time::{Duration, Instant},
};

use muda::{accelerator::{Accelerator, Code, Modifiers}, Menu, MenuEvent, MenuItem, PredefinedMenuItem, Submenu};
use tao::{
    dpi::{LogicalPosition, LogicalSize},
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder},
    platform::macos::WindowBuilderExtMacOS,
    window::WindowBuilder,
};
use wry::{PermissionKind, PermissionResponse, WebViewBuilder};

const LOADING: &str = r#"<!doctype html><meta charset=utf-8><style>:root{color-scheme:light dark}body{font:16px -apple-system;display:grid;place-items:center;height:95vh;color:#5c6b66;background:#f3f5f4}@media(prefers-color-scheme:dark){body{background:#111715;color:#9db0aa}}</style><p>준비하고 있어요. 처음 열 때는 1~2분 걸릴 수 있어요.</p>"#;

enum Msg {
    Ready,
    Failed(String),
    Toast(String),
    Close,
    Drag,
    Zoom,
    #[cfg(feature = "selftest")]
    Eval(String),
    #[cfg(feature = "selftest")]
    Quit,
}

fn port() -> u16 {
    std::env::var("STUDIO_PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(17600)
}

/// 이 컴퓨터 안의 엔진에게만 보내는 짧은 요청. 응답 본문을 돌려준다.
fn call(method: &str, path: &str) -> Option<String> {
    let addr = SocketAddr::from(([127, 0, 0, 1], port()));
    let mut s = TcpStream::connect_timeout(&addr, Duration::from_millis(500)).ok()?;
    s.set_read_timeout(Some(Duration::from_secs(3))).ok()?;
    write!(
        s,
        "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{}\r\nX-Studio: 1\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{{}}",
        port()
    )
    .ok()?;
    let mut out = String::new();
    s.read_to_string(&mut out).ok()?;
    out.split_once("\r\n\r\n").map(|(_, b)| b.to_string())
}

fn working() -> bool {
    call("GET", "/api/job").is_some_and(|b| b.contains("\"running\": true"))
}

fn start_engine() -> Result<Child, String> {
    // 브라우저판이 남아 있으면 끄고 이 앱이 직접 켠다
    if call("GET", "/api/job").is_some() {
        if working() {
            return Err("다른 창에서 음성을 만드는 중이에요. 끝난 뒤 다시 열어 주세요.".into());
        }
        call("POST", "/api/quit");
        let t = Instant::now();
        while call("GET", "/api/job").is_some() {
            if t.elapsed() > Duration::from_secs(5) {
                return Err("이전에 켜 둔 프로그램이 꺼지지 않아요. 맥을 다시 시작한 뒤 열어 주세요.".into());
            }
            thread::sleep(Duration::from_millis(200));
        }
    }
    // 엔진(파이썬·모델 포함)은 앱 안에 들어 있다
    let engine = std::env::current_exe()
        .ok()
        .and_then(|p| Some(p.parent()?.parent()?.join("Resources/engine")))
        .filter(|p| p.join("server.py").exists())
        .ok_or("앱 안의 음성 엔진을 찾을 수 없어요. 앱을 다시 설치해 주세요.")?;
    let home = std::env::var("HOME").map_err(|e| e.to_string())?;
    let data = std::env::var("STUDIO_HOME").map(PathBuf::from).unwrap_or(PathBuf::from(home).join("내목소리"));
    std::fs::create_dir_all(&data).map_err(|e| e.to_string())?;
    let log = std::fs::File::create(data.join(".기록.log")).map_err(|e| e.to_string())?;
    let err = log.try_clone().map_err(|e| e.to_string())?;
    let mut cmd = Command::new(engine.join("python/bin/python3"));
    cmd.args(["-I", "-B", "-u", "-W", "ignore"])
        .arg(engine.join("server.py"))
        .env("HF_HUB_OFFLINE", "1")
        .env("NUMBA_CACHE_DIR", data.join(".cache"));
    cmd.env("STUDIO_PARENT", std::process::id().to_string())
        .env("STUDIO_PORT", port().to_string())
        .stdin(Stdio::null())
        .stdout(log)
        .stderr(err)
        .process_group(0)
        .spawn()
        .map_err(|e| e.to_string())
}

fn main() {
    let event_loop = EventLoopBuilder::<Msg>::with_user_event().build();
    let proxy = event_loop.create_proxy();

    let quit_item = MenuItem::new("종료", true, Some(Accelerator::new(Modifiers::META, Code::KeyQ)));
    let (quit_id, closer) = (quit_item.id().clone(), event_loop.create_proxy());
    MenuEvent::set_event_handler(Some(std::sync::Arc::new(move |e: MenuEvent| {
        if e.id == quit_id {
            let _ = closer.send_event(Msg::Close);
        }
    })));
    let app = Submenu::with_items("내 목소리 스튜디오", true, &[
        &PredefinedMenuItem::hide(Some("가리기")),
        &PredefinedMenuItem::separator(),
        &PredefinedMenuItem::close_window(Some("창 닫기")),
        &quit_item,
    ]).unwrap();
    let edit = Submenu::with_items("편집", true, &[
        &PredefinedMenuItem::undo(Some("실행 취소")),
        &PredefinedMenuItem::redo(Some("실행 복귀")),
        &PredefinedMenuItem::separator(),
        &PredefinedMenuItem::cut(Some("오려두기")),
        &PredefinedMenuItem::copy(Some("복사하기")),
        &PredefinedMenuItem::paste(Some("붙여넣기")),
        &PredefinedMenuItem::select_all(Some("모두 선택")),
    ]).unwrap();
    let win = Submenu::with_items("윈도우", true, &[
        &PredefinedMenuItem::minimize(Some("최소화")),
        &PredefinedMenuItem::fullscreen(Some("전체 화면")),
    ]).unwrap();
    let menu = Menu::with_items(&[&app, &edit, &win]).unwrap();
    menu.init_for_nsapp();

    let window = WindowBuilder::new()
        .with_title("내 목소리 스튜디오")
        .with_inner_size(LogicalSize::new(1320.0, 860.0))
        .with_min_inner_size(LogicalSize::new(960.0, 600.0))
        .with_titlebar_transparent(true)
        .with_title_hidden(true)
        .with_fullsize_content_view(true)
        .with_traffic_light_inset(LogicalPosition::new(18.0, 20.0))
        .build(&event_loop)
        .expect("창을 만들지 못했어요");

    let url = format!("http://127.0.0.1:{}/", port());
    let inside = url.clone();
    let done = event_loop.create_proxy();
    let builder = WebViewBuilder::new()
        .with_html(LOADING)
        .with_navigation_handler(move |u| u.starts_with(&inside) || u.starts_with("about:") || u.starts_with("blob:") || u.starts_with("data:"))
        .with_permission_handler(|k| match k {
            PermissionKind::Microphone => PermissionResponse::Allow,
            _ => PermissionResponse::Deny,
        })
        .with_download_completed_handler(move |_, _, ok| {
            let t = if ok { "다운로드 폴더에 저장했어요" } else { "저장하지 못했어요. 다운로드 폴더 접근을 허용했는지 확인해 주세요." };
            let _ = done.send_event(Msg::Toast(t.into()));
        });
    let ipc = event_loop.create_proxy();
    let builder = builder.with_ipc_handler(move |r| match r.body().as_str() {
        "drag" => { let _ = ipc.send_event(Msg::Drag); }
        "zoom" => { let _ = ipc.send_event(Msg::Zoom); }
        #[cfg(feature = "selftest")]
        t => {
            println!("{t}");
            if t.starts_with("END") {
                let _ = ipc.send_event(Msg::Quit);
            }
        }
        #[cfg(not(feature = "selftest"))]
        _ => {}
    });
    let webview = builder.build(&window).expect("화면을 만들지 못했어요");

    let mut engine: Option<Child> = None;
    match start_engine() {
        Ok(c) => {
            engine = Some(c);
            thread::spawn(move || {
                let t = Instant::now();
                while call("GET", "/api/job").is_none() {
                    if t.elapsed() > Duration::from_secs(150) {
                        let _ = proxy.send_event(Msg::Failed("음성 엔진이 켜지지 않았어요. 홈 폴더의 내목소리/.기록.log 를 확인해 주세요.".into()));
                        return;
                    }
                    thread::sleep(Duration::from_millis(100));
                }
                let _ = proxy.send_event(Msg::Ready);
                #[cfg(feature = "selftest")]
                {
                    thread::sleep(Duration::from_secs(3));
                    let _ = proxy.send_event(Msg::Eval(std::fs::read_to_string(std::env::var("STUDIO_TEST").unwrap()).unwrap()));
                }
            });
        }
        Err(e) => {
            let _ = proxy.send_event(Msg::Failed(e));
        }
    }

    event_loop.run(move |event, _, flow| {
        let _keep = &menu;
        *flow = ControlFlow::Wait;
        match event {
            Event::UserEvent(Msg::Ready) => {
                let _ = webview.load_url(&url);
            }
            Event::UserEvent(Msg::Drag) => {
                let _ = window.drag_window();
            }
            Event::UserEvent(Msg::Zoom) => window.set_maximized(!window.is_maximized()),
            Event::UserEvent(Msg::Toast(t)) => {
                let _ = webview.evaluate_script(&format!("window.toast&&toast({t:?})"));
            }
            #[cfg(feature = "selftest")]
            Event::UserEvent(Msg::Eval(js)) => {
                let _ = webview.evaluate_script(&js);
            }
            #[cfg(feature = "selftest")]
            Event::UserEvent(Msg::Quit) => *flow = ControlFlow::Exit,
            Event::UserEvent(Msg::Failed(t)) => {
                rfd::MessageDialog::new().set_title("내 목소리 스튜디오").set_description(t).show();
                *flow = ControlFlow::Exit;
            }
            Event::UserEvent(Msg::Close) | Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => {
                let quit = !working()
                    || rfd::MessageDialog::new()
                        .set_title("음성을 만드는 중이에요")
                        .set_description("지금 끄면 멈춰요. 만들어 둔 조각은 남아서 나중에 이어서 할 수 있어요. 끌까요?")
                        .set_buttons(rfd::MessageButtons::YesNo)
                        .show()
                        == rfd::MessageDialogResult::Yes;
                if quit {
                    *flow = ControlFlow::Exit;
                }
            }
            Event::LoopDestroyed => {
                if let Some(mut c) = engine.take() {
                    let _ = c.kill();
                    let _ = c.wait();
                }
            }
            _ => {}
        }
    });
}
