// Reports the pi session id to tmux-workspaces, so tmux restore can resume it.
// Mirrors the claude SessionStart hook; see ~/bin/tmux-workspaces.
// Also reports working/idle agent state for the tmux status bar and `ts`.
// Pi reports blocked only as OSC 7501, which tmux does not forward.
import { execFile } from "node:child_process";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const bin = `${process.env.HOME}/bin/tmux-workspaces`;

function run(args: string[]): void {
  if (!process.env.TMUX_PANE) return;
  execFile(bin, args, { env: process.env }, (err) => {
    if (err) console.error(`tmux-workspaces ${args[0]} failed: ${err.message}`);
  });
}

export default function (pi: ExtensionAPI) {
  pi.on("session_start", async (event, ctx) => {
    if (ctx?.mode === "tui") run(["state", ctx.isIdle?.() === false ? "working" : "idle"]);
    if (event.reason === "reload") return;
    run(["record", "pi", ctx.sessionManager.getSessionId(), String(process.pid)]);
  });

  pi.on("agent_start", (_event, ctx) => {
    if (ctx?.mode !== "tui") return;
    run(["state", "working"]);
  });

  pi.on("agent_settled", (_event, ctx) => {
    if (ctx?.mode !== "tui" || ctx.isIdle?.() !== true) return;
    run(["state", "idle"]);
  });

  pi.on("session_shutdown", (_event, ctx) => {
    if (ctx?.mode !== "tui") return;
    run(["state", "clear"]);
  });
}
