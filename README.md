Inspired by https://github.com/mathiasbynens/dotfiles

Personal dotfiles for Arch Linux, managed with [GNU Stow](https://www.gnu.org/software/stow/).

## Contents

- **Shell**: bash config, prompt, aliases, functions, exports, path
- **Editor**: Neovim (Lua config with LSP, treesitter, fzf) and Emacs (org-mode, org-roam)
- **Terminal**: Alacritty, tmux (with sessionizer script)
- **WM**: i3 with py3status, dunst, rofi
- **Git**: gitconfig with aliases and diff tooling
- **AI**: Shared agent config (`~/.agents/`) for pi and Claude Code — AGENTS.md + Agent Skills

## Setup

### 1. Stow dotfiles

The managed files live in `stow_files/`. To symlink them into `~`:

```bash
stow -t ~ stow_files
```

On a new machine, prefer `./my-arch-setup --setup-stow`. It first creates
`~/.claude`, `~/.gnupg`, `~/.pi/agent/extensions`, `~/.config/herdr`,
`~/.config/pulse` and `~/.config/systemd/user` as real directories. Without
them, stow links each one as a single symlink into this repo, and the tools
then write credentials, keys and sockets into `stow_files/`.

Use `--adopt` when setting up for the first time on a machine that already has some of these files — this pulls the existing files into the stow directory first. Be careful: it will overwrite files already in `stow_files/`.

```bash
stow -t ~ stow_files --adopt
```

### 2. Verify symlink integrity

Run `scripts/stow-verify` to validate all symlinks — both inside `stow_files/` and the stow-managed links in `~`. It checks that relative symlinks resolve within `stow_files/` and that stowed links point to readable files.

```bash
./scripts/stow-verify
```

Run this whenever you add or reorganize symlinks, or right before `stow -R`.

### 3. Arch Linux setup script

`./my-arch-setup` is an interactive script that installs and configures everything from scratch. Run with no arguments for the full setup, or pass a specific flag to run just one step.

```
./my-arch-setup --help
```

Notable setup commands:

| Flag | Description |
|---|---|
| `--setup-stow` | Init submodules, stow dotfiles, enable systemd user units |
| `--setup-tmux-plugins` | Install TPM and the tmux plugins |
| `--setup-herdr` | Install or update Herdr and its Claude/Pi integrations |
| `--setup-dns` | Route DNS through systemd-resolved, so Tailscale and VPN clients stop overwriting `/etc/resolv.conf` |
| `--setup-i3` | i3 window manager + py3status + brightness controls |
| `--setup-nvim` | Neovim (pacman or nightly from AUR) |
| `--setup-emacs` | Emacs (pacman or build from source) |
| `--setup-rofi` | rofi launcher + AUR extensions |
| `--setup-sound` | PipeWire + Bluetooth |
| `--setup-gpg` | GPG key setup instructions |
| `--setup-fzf` | fzf fuzzy finder |
| `--setup-rustup` | Rust toolchain via rustup |
| `--setup-ledger` | ledger-cli (AUR or from source) |
| `--install-pacman-packages` | Base + dev packages |
| `--install-aur-packages` | AUR packages via yay |
| `--install-cargo-packages` | Rust tools (alacritty, ripgrep, fd, dust) |
| `--install-flatpak-packages` | Flatpak apps (NewsFlash, Foliate, Flameshot) |
| `--manual-setup-packages` | Instructions for Docker, JDK, Dropbox, Conda, etc. |

No arguments runs the full interactive setup from top to bottom.

## Notes

- Keep `~/.gitconfig.local` (gitignored) for machine-specific git config (signing key, etc.)
- Store API keys in `~/.extra` — GPG-encrypt it, do not commit it
- i3, tmux, Claude and systemd configs use `~`, `$HOME` or `%h`, not a fixed username. i3 still expects this repo at `~/workspace/dotfiles`.
- Init git submodules before running the setup script: `git submodule init && git submodule update`
