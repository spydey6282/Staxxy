//! Staxxy desktop shell — hosts the React frontend and (later) spawns the
//! Python backend as a managed sidecar. For now the backend is started
//! separately (see backend/run.py); the shell just provides the window.

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .run(tauri::generate_context!())
        .expect("error while running Staxxy");
}
