// Prints the Anthropic key saved in SkyBrief's settings (../config.json), if any. Used by setup-discord-bot.bat.
import { readFileSync } from "node:fs";
try {
  const cfg = JSON.parse(readFileSync(new URL("../../config.json", import.meta.url), "utf8"));
  process.stdout.write(String(cfg.anthropic_key || "").trim());
} catch {
  /* no saved key */
}
