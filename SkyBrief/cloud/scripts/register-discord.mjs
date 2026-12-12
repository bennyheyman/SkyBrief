// Registers the /ask slash command with Discord. Run once (and again if you change the command):
//   set DISCORD_APP_ID=...  &&  set DISCORD_BOT_TOKEN=...  &&  node scripts/register-discord.mjs
// (macOS/Linux: DISCORD_APP_ID=... DISCORD_BOT_TOKEN=... node scripts/register-discord.mjs)
const app = process.env.DISCORD_APP_ID, token = process.env.DISCORD_BOT_TOKEN;
if (!app || !token) { console.error("Set DISCORD_APP_ID and DISCORD_BOT_TOKEN first (Discord Developer Portal → your app)."); process.exit(1); }
const commands = [{
  name: "ask", type: 1, description: "Ask the SkyBrief helper a question",
  options: [{ type: 3, name: "question", description: "What do you need help with?", required: true, max_length: 500 }],
}];
const r = await fetch(`https://discord.com/api/v10/applications/${app}/commands`, {
  method: "PUT", headers: { "content-type": "application/json", authorization: `Bot ${token}` }, body: JSON.stringify(commands),
});
console.log(r.ok ? "Registered /ask. It can take a minute to appear in Discord." : `Discord said ${r.status}: ${await r.text()}`);
