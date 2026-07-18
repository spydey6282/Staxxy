//! Staxxy desktop shell — hosts the React frontend, spawns the packaged
//! Python backend as a sidecar, and lives in the system tray.

use std::net::{SocketAddr, TcpStream};
use std::process::{Child, Command};
use std::sync::Mutex;
use std::time::Duration;

use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager, RunEvent, WindowEvent};

/// Handle to the spawned backend process (None when a dev backend was reused).
struct Backend(Mutex<Option<Child>>);

fn backend_already_running() -> bool {
    let addr: SocketAddr = ([127, 0, 0, 1], 8756).into();
    TcpStream::connect_timeout(&addr, Duration::from_millis(400)).is_ok()
}

/// Find and start staxxy-backend.exe. Search order:
/// 1. bundled resources (installed app)
/// 2. %LOCALAPPDATA%/staxxy/pyi-dist (dev machine, after a PyInstaller build)
/// If neither exists we assume a manually-started dev backend.
fn spawn_backend(app: &AppHandle) -> Option<Child> {
    if backend_already_running() {
        eprintln!("staxxy: backend already on :8756 — not spawning a sidecar");
        return None;
    }
    let mut candidates: Vec<std::path::PathBuf> = Vec::new();
    if let Ok(dir) = app.path().resource_dir() {
        candidates.push(dir.join("staxxy-backend").join("staxxy-backend.exe"));
    }
    if let Ok(local) = std::env::var("LOCALAPPDATA") {
        candidates.push(
            std::path::PathBuf::from(local)
                .join("staxxy")
                .join("pyi-dist")
                .join("staxxy-backend")
                .join("staxxy-backend.exe"),
        );
    }
    for exe in candidates {
        if !exe.is_file() {
            continue;
        }
        let mut cmd = Command::new(&exe);
        // The backend watches this PID and exits if the shell dies — no orphans.
        cmd.arg("--parent-pid").arg(std::process::id().to_string());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            cmd.creation_flags(CREATE_NO_WINDOW);
        }
        match cmd.spawn() {
            Ok(child) => {
                eprintln!("staxxy: backend sidecar started from {}", exe.display());
                return Some(child);
            }
            Err(e) => eprintln!("staxxy: failed to spawn {}: {e}", exe.display()),
        }
    }
    eprintln!("staxxy: no packaged backend found — expecting a dev backend on :8756");
    None
}

fn kill_backend(app: &AppHandle) {
    if let Some(state) = app.try_state::<Backend>() {
        if let Some(mut child) = state.0.lock().unwrap().take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn show_main_window(app: &AppHandle) {
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.show();
        let _ = win.unminimize();
        let _ = win.set_focus();
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let child = spawn_backend(app.handle());
            app.manage(Backend(Mutex::new(child)));

            // ---- system tray ----
            let show = MenuItem::with_id(app, "show", "Show Staxxy", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit Staxxy", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show, &quit])?;
            TrayIconBuilder::with_id("staxxy-tray")
                .icon(tauri::include_image!("icons/icon.png"))
                .tooltip("Staxxy — your AI companion")
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "show" => show_main_window(app),
                    "quit" => {
                        kill_backend(app);
                        app.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        show_main_window(tray.app_handle());
                    }
                })
                .build(app)?;
            Ok(())
        })
        .on_window_event(|window, event| {
            // Closing the window hides to tray; Quit lives in the tray menu.
            if let WindowEvent::CloseRequested { api, .. } = event {
                let _ = window.hide();
                api.prevent_close();
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building Staxxy");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            kill_backend(app_handle);
        }
    });
}
