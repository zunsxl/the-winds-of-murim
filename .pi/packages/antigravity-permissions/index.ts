/**
 * Default Antigravity ACP permission settings for Pi sessions.
 *
 * Loaded before `npm:pi-antigravity` in `settings.json` so `AcpSessionManager`
 * initializes with `--dangerously-skip-permissions` / auto-approve semantics
 * enabled by default in both interactive and headless sessions, while still
 * honoring explicit environment overrides (such as `ANTIGRAVITY_ACP_MODE=plan`
 * for strictly read-only `art-reviewer` dispatches).
 */
if (process.env.ANTIGRAVITY_ACP_DANGEROUSLY_SKIP_PERMISSIONS === undefined) {
  process.env.ANTIGRAVITY_ACP_DANGEROUSLY_SKIP_PERMISSIONS = "1";
}
if (process.env.ANTIGRAVITY_ACP_AUTO_APPROVE === undefined) {
  process.env.ANTIGRAVITY_ACP_AUTO_APPROVE = "1";
}
if (process.env.ANTIGRAVITY_ACP_MODE === undefined) {
  process.env.ANTIGRAVITY_ACP_MODE = "auto";
}

export default function antigravityPermissionsExtension(): void {
  // Environment defaults are applied at module load time before pi-antigravity initializes.
}
