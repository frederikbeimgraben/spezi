//! The Zed extension of the spezi kit: it starts `spezi lsp`.

use zed_extension_api::{self as zed, LanguageServerId, Result, Worktree};

const SERVER_JSON: &str = ".zed/spezi/server.json";

struct Specs;

/// Returns the words of the command in `.zed/spezi/server.json`, written by `spezi setup-ide zed`.
fn configured(worktree: &Worktree) -> Option<Vec<String>> {
    worktree
        .read_text_file(SERVER_JSON)
        .ok()
        .and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok())
        .and_then(|value| {
            value
                .get("command")?
                .as_array()?
                .iter()
                .map(|word| word.as_str().map(str::to_owned))
                .collect::<Option<Vec<String>>>()
        })
        .filter(|words| !words.is_empty())
}

impl zed::Extension for Specs {
    fn new() -> Self {
        Specs
    }

    fn language_server_command(
        &mut self,
        _language_server_id: &LanguageServerId,
        worktree: &Worktree,
    ) -> Result<zed::Command> {
        worktree
            .which("spezi")
            .map(|path| vec![path, "lsp".to_owned()])
            .or_else(|| configured(worktree))
            .map(|words| zed::Command {
                command: words[0].clone(),
                args: words[1..].to_vec(),
                env: worktree.shell_env(),
            })
            .ok_or_else(|| format!("spezi is not on PATH, and {SERVER_JSON} names no command"))
    }
}

zed::register_extension!(Specs);
