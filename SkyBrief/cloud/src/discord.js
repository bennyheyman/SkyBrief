// SkyBrief helper bot for Discord: pilots type /ask <question> and get an answer from SkyBrief's own guide.
//
// Discord sends each slash command here (an "Interactions Endpoint URL", so no always-on bot process is needed).
// We check Discord's signature, reply "thinking..." straight away (Discord wants an answer within 3 seconds),
// then ask Claude with SkyBrief's guide and edit the reply with the answer.
//
// Secrets (npx wrangler secret put NAME): DISCORD_PUBLIC_KEY, DISCORD_APP_ID, ANTHROPIC_API_KEY
// Register the /ask command once with: node scripts/register-discord.mjs   (see README)
import { KNOWLEDGE } from "./knowledge.js";

const DISCORD_API = "https://discord.com/api/v10";
const MODEL = "claude-haiku-5-5";

function hexToBytes(hex) {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
  return out;
}

async function verify(req, body, publicKey) {
  const sig = req.headers.get("X-Signature-Ed25519");
  const ts = req.headers.get("X-Signature-Timestamp");
  if (!sig || !ts || !publicKey || !/^[0-9a-f]+$/i.test(sig) || sig.length !== 128) return false;
  try {
    const key = await crypto.subtle.importKey("raw", hexToBytes(publicKey), { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify("Ed25519", key, hexToBytes(sig), new TextEncoder().encode(ts + body));
  } catch {
    return false;
  }
}

const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json" } });

const SYSTEM = `You are the SkyBrief helper in the SkyBrief Discord server. SkyBrief is a free companion app for Microsoft Flight Simulator 2024: briefings from SimBrief, VATSIM ATC and clearances, a voice copilot, checklists and a logbook.

Answer the pilot's question using ONLY the SkyBrief guide below. Be friendly and brief: a few sentences or a short numbered list, under 1,500 characters, plain Discord markdown. Name the exact buttons and screens from the guide (for example "Settings → Check my setup").
If the guide doesn't cover it, say you're not sure and suggest posting in the bug-reports forum or opening a ticket in #help. Never invent features, settings or prices. For general flight-sim or VATSIM questions not about SkyBrief, you may answer briefly from common knowledge, and say so.
Never ask for or repeat API keys, Hoppie codes or passwords; if someone posts one, tell them to delete the message and make a new key.

<skybrief_guide>
${KNOWLEDGE}
</skybrief_guide>`;

async function askClaude(env, question) {
  const r = await fetch(`${env.ANTHROPIC_BASE || "https://api.anthropic.com"}/v1/messages`, {
    method: "POST",
    headers: { "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json" },
    body: JSON.stringify({
      model: env.DISCORD_BOT_MODEL || MODEL,
      max_tokens: 600,
      // the guide is the same every time, so cache it: much cheaper for repeat questions
      system: [{ type: "text", text: SYSTEM, cache_control: { type: "ephemeral" } }],
      messages: [{ role: "user", content: question }],
    }),
  });
  if (!r.ok) throw new Error(`Anthropic ${r.status}`);
  const d = await r.json();
  return (d.content || []).filter((c) => c.type === "text").map((c) => c.text).join("").trim();
}

async function editReply(env, token, content) {
  await fetch(`${env.DISCORD_API_BASE || DISCORD_API}/webhooks/${env.DISCORD_APP_ID}/${token}/messages/@original`, {
    method: "PATCH",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ content: content.slice(0, 1990), allowed_mentions: { parse: [] } }),   // never pings @everyone
  });
}

export async function discordInteraction(req, env, ctx, rateLimit) {
  const body = await req.text();
  if (!(await verify(req, body, env.DISCORD_PUBLIC_KEY))) return new Response("Bad signature", { status: 401 });
  let i;
  try {
    i = JSON.parse(body);
  } catch {
    return new Response("Bad request", { status: 400 });
  }
  if (i.type === 1) return json({ type: 1 });                          // Discord checking the endpoint works
  if (i.type !== 2 || i.data?.name !== "ask") return json({ type: 4, data: { content: "I only know /ask for now.", flags: 64 } });

  const question = String((i.data.options || []).find((o) => o.name === "question")?.value || "").trim().slice(0, 500);
  const user = i.member?.user?.id || i.user?.id || "unknown";
  if (!question) return json({ type: 4, data: { content: "Ask me something, like `/ask How do I set my push-to-talk button?`", flags: 64 } });
  if (!env.ANTHROPIC_API_KEY) return json({ type: 4, data: { content: "The helper isn't set up yet. Open a ticket in #help.", flags: 64 } });
  if (!(await rateLimit(env, `ask:${user}`, 10, 3600)) || !(await rateLimit(env, "ask:all", 300, 3600))) {
    return json({ type: 4, data: { content: "You've asked a lot this hour. Try again later, or open a ticket in #help.", flags: 64 } });
  }

  ctx.waitUntil((async () => {
    let answer;
    try {
      answer = await askClaude(env, question);
    } catch (e) {
      console.error(e);
      answer = "Sorry, I couldn't answer right now. Please open a ticket in #help.";
    }
    await editReply(env, i.token, `> ${question.replace(/\n/g, " ")}\n\n${answer || "I'm not sure. Please open a ticket in #help."}`);
  })());
  return json({ type: 5 });                                               // "SkyBrief is thinking..."
}
