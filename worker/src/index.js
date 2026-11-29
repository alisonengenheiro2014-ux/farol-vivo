/*
 * Farol Alto — servidor (Cloudflare Worker)
 *
 * Guarda a chave da OpenAI (secret OPENAI_API_KEY) e decide quem pode usar a IA:
 *   - código do dono (secret OWNER_CODE): uso ilimitado, escolhe a qualidade
 *   - códigos de cliente (guardados no KV "LICENSES"): plano + créditos
 *
 * Rotas
 *   GET  /api/health                       -> {ok}
 *   GET  /api/me                           -> plano e créditos do código
 *   POST /api/detect   {image}             -> acha faróis, ângulo e tipo (não gasta crédito)
 *   POST /api/lit      {image, night, quality} -> foto com farol aceso (gasta 1 crédito)
 *   POST /api/admin/codes   {plan, credits, note}  (só dono) -> cria código de cliente
 *   GET  /api/admin/codes                          (só dono) -> lista códigos
 *   POST /api/admin/credits {code, add}            (só dono) -> soma créditos
 *
 * O app manda o código no cabeçalho:  Authorization: Bearer <código>
 */

const ALLOWED_ORIGINS = [
  "https://farolalto.garagemde0a100.com.br",
  "https://alisonengenheiro2014-ux.github.io",
  "http://localhost:8766",
];

/* O que cada plano libera. "credits" é o que um código novo daquele plano ganha se o dono não disser outro número. */
const PLANS = {
  pro:      { name: "Pro",       hd: true, logo: false, credits: 5,   quality: "medium" },
  superpro: { name: "Super Pro", hd: true, logo: false, credits: 100, quality: "medium" },
  owner:    { name: "Dono",      hd: true, logo: false, credits: null, quality: "medium" },
};

const MAX_IMAGE_BYTES = 12 * 1024 * 1024;

function cors(req) {
  const origin = req.headers.get("Origin") || "";
  return {
    "Access-Control-Allow-Origin": ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0],
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}
function json(req, data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json; charset=utf-8", ...cors(req) } });
}
function fail(req, status, code, message) { return json(req, { error: { code, message } }, status); }

async function readAccount(env, req) {
  const auth = req.headers.get("Authorization") || "";
  const code = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  /* Modo teste aberto: OPEN_ACCESS = "true" deixa usar a IA sem código, com limite por dia (OPEN_DAILY_LIMIT). */
  if (!code) return env.OPEN_ACCESS === "true" ? { code: "", plan: "owner", credits: null, owner: false, open: true } : null;
  if (env.OWNER_CODE && code === env.OWNER_CODE) return { code, plan: "owner", credits: null, owner: true };
  if (!env.LICENSES) return null;
  const rec = await env.LICENSES.get("code:" + code, "json");
  if (!rec || rec.disabled) return null;
  return { code, ...rec, owner: false };
}
function publicAccount(a) {
  const p = PLANS[a.plan] || PLANS.pro;
  if (a.open) return { plan: "test", planName: "Teste aberto", credits: "liberado (teste)", hd: true, logo: true, owner: false, open: true };
  return { plan: a.plan, planName: p.name, credits: a.owner ? "ilimitado" : a.credits, hd: p.hd, logo: p.logo, owner: !!a.owner };
}

function dataUrlToBlob(dataUrl) {
  const m = /^data:(image\/[a-z+]+);base64,(.+)$/i.exec(dataUrl || "");
  if (!m) throw new Error("imagem inválida");
  const bin = atob(m[2]);
  if (bin.length > MAX_IMAGE_BYTES) throw new Error("imagem grande demais");
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: m[1] });
}

const DETECT_PROMPT = `You are analysing a photo of a car that will become an animated phone lock screen where the headlights switch on.
Look at the image and reply with ONLY one JSON object, no other text, using coordinates normalised to the image (x: 0 = left edge, 1 = right edge; y: 0 = top, 1 = bottom):
{"car_found": true,
 "view": "frontal" | "three_quarter_left" | "three_quarter_right" | "side" | "rear",
 "car_box": {"x0":0.1,"y0":0.4,"x1":0.9,"y1":0.75},
 "headlights": [{"x":0.25,"y":0.6,"w":0.12,"h":0.04,"angle_deg":5}],
 "headlight_type": "angel_eye" | "led_strip" | "projector" | "reflector" | "tinted_dark",
 "beam_heading_deg": 100,
 "road_direction": "left" | "center" | "right",
 "scene_brightness": "dark" | "medium" | "bright",
 "issues": ["short problems with the photo, in Brazilian Portuguese"]}
Rules: "headlights" lists only the FRONT main headlights that are visible (not fog lights, not tail lights), ordered left to right as they appear in the image; x,y is the centre of the lens; w,h are the lens width and height as fractions of the image width and height; angle_deg is the lens tilt in the image in degrees, positive when the right end is lower. car_box is the tight box around the whole car including mirrors and wheels. beam_heading_deg is the direction, in image degrees (0 = pointing right, 90 = pointing straight down, 180 = pointing left), in which the light from the headlights would travel. road_direction is where the ground in front of the car extends in the image. If there is no car, reply {"car_found": false, "issues": ["..."]}.`;

function litPrompt(night) {
  return "Edit this photo. Keep EVERYTHING exactly the same: the same car, color, wheels, plate, stickers, body kit, reflections, background, framing, camera angle and composition. " +
    "The ONLY change: switch on the car's front headlights as if they were really turned on at night - bright white LED light coming from inside the headlight lenses, following the real shape of this car's headlights " +
    "(if it has angel-eye rings, light the rings; if the lenses are tinted, the light still shines through), a soft glow around them and a soft light beam lighting the ground and the mist in front of the car." +
    (night ? " The scene must stay a dark night scene." : "") +
    " Do not add text, logos, people or other cars.";
}

async function openaiError(resp) {
  const j = await resp.json().catch(() => ({}));
  return (j.error && j.error.message) || ("OpenAI HTTP " + resp.status);
}

async function detect(req, env, account) {
  const body = await req.json().catch(() => ({}));
  if (!body.image || !String(body.image).startsWith("data:image/")) return fail(req, 400, "bad_image", "Envie a foto como data URL.");
  const resp = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", "Authorization": "Bearer " + env.OPENAI_API_KEY },
    body: JSON.stringify({
      model: env.VISION_MODEL || "gpt-5-mini",
      response_format: { type: "json_object" },
      messages: [{ role: "user", content: [{ type: "text", text: DETECT_PROMPT }, { type: "image_url", image_url: { url: body.image, detail: "high" } }] }],
    }),
  });
  if (!resp.ok) return fail(req, 502, "openai", await openaiError(resp));
  const j = await resp.json();
  const txt = (j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || "";
  let result;
  try { result = JSON.parse(txt); } catch (e) { const m = txt.match(/\{[\s\S]*\}/); if (!m) return fail(req, 502, "invalid_json", "A IA não respondeu direito."); result = JSON.parse(m[0]); }
  return json(req, { result, account: publicAccount(account) });
}

/* limite diário do modo teste aberto (protege o saldo da OpenAI) */
const memCount = new Map();
async function openAllowed(env) {
  const limit = Math.max(0, parseInt(env.OPEN_DAILY_LIMIT || "30", 10));
  const key = "open:" + new Date().toISOString().slice(0, 10);
  let n = env.LICENSES ? parseInt((await env.LICENSES.get(key)) || "0", 10) : (memCount.get(key) || 0);
  if (n >= limit) return false;
  n += 1;
  if (env.LICENSES) await env.LICENSES.put(key, String(n), { expirationTtl: 172800 }); else memCount.set(key, n);
  return true;
}

async function lit(req, env, account) {
  if (account.open && !(await openAllowed(env))) return fail(req, 429, "open_limit", "Limite diário do modo teste atingido. Tente amanhã.");
  if (!account.owner && !account.open && !(account.credits > 0)) return fail(req, 402, "no_credits", "Sem créditos. Compre mais créditos para gerar com IA.");
  const body = await req.json().catch(() => ({}));
  let blob;
  try { blob = dataUrlToBlob(body.image); } catch (e) { return fail(req, 400, "bad_image", e.message); }
  const plan = PLANS[account.plan] || PLANS.pro;
  const quality = (account.owner || account.open) && ["low", "medium", "high"].includes(body.quality) ? body.quality : plan.quality;
  const fd = new FormData();
  fd.append("model", env.IMAGE_MODEL || "gpt-image-2");
  fd.append("image", blob, "carro.png");
  fd.append("prompt", litPrompt(!!body.night));
  fd.append("size", "1024x1536");
  fd.append("quality", quality);
  fd.append("n", "1");
  const resp = await fetch("https://api.openai.com/v1/images/edits", { method: "POST", headers: { "Authorization": "Bearer " + env.OPENAI_API_KEY }, body: fd });
  if (!resp.ok) return fail(req, 502, "openai", await openaiError(resp));
  const j = await resp.json();
  const b64 = j.data && j.data[0] && j.data[0].b64_json;
  if (!b64) return fail(req, 502, "no_image", "A IA não devolveu imagem.");
  if (!account.owner && !account.open) {
    /* só desconta depois que a imagem veio */
    const rec = await env.LICENSES.get("code:" + account.code, "json");
    rec.credits = Math.max(0, (rec.credits || 0) - 1);
    rec.used = (rec.used || 0) + 1;
    rec.lastUse = new Date().toISOString();
    await env.LICENSES.put("code:" + account.code, JSON.stringify(rec));
    account.credits = rec.credits;
  }
  return json(req, { b64, account: publicAccount(account) });
}

function newCode() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const r = crypto.getRandomValues(new Uint8Array(8));
  const s = Array.from(r, b => alphabet[b % alphabet.length]).join("");
  return "FA-" + s.slice(0, 4) + "-" + s.slice(4);
}

async function admin(req, env, account, path) {
  if (!account.owner) return fail(req, 403, "forbidden", "Só o dono pode fazer isso.");
  if (!env.LICENSES) return fail(req, 500, "no_kv", "Falta ligar o KV LICENSES no Worker.");
  if (path === "/api/admin/codes" && req.method === "POST") {
    const b = await req.json().catch(() => ({}));
    const plan = PLANS[b.plan] && b.plan !== "owner" ? b.plan : "pro";
    const credits = Number.isFinite(+b.credits) ? Math.max(0, Math.floor(+b.credits)) : PLANS[plan].credits;
    const code = newCode();
    const rec = { plan, credits, note: String(b.note || "").slice(0, 120), created: new Date().toISOString(), used: 0 };
    await env.LICENSES.put("code:" + code, JSON.stringify(rec));
    return json(req, { code, ...rec });
  }
  if (path === "/api/admin/codes" && req.method === "GET") {
    const list = await env.LICENSES.list({ prefix: "code:" });
    const out = [];
    for (const k of list.keys) { const rec = await env.LICENSES.get(k.name, "json"); out.push({ code: k.name.slice(5), ...rec }); }
    return json(req, { codes: out });
  }
  if (path === "/api/admin/credits" && req.method === "POST") {
    const b = await req.json().catch(() => ({}));
    const rec = await env.LICENSES.get("code:" + b.code, "json");
    if (!rec) return fail(req, 404, "not_found", "Código não existe.");
    rec.credits = Math.max(0, (rec.credits || 0) + Math.floor(+b.add || 0));
    await env.LICENSES.put("code:" + b.code, JSON.stringify(rec));
    return json(req, { code: b.code, ...rec });
  }
  return fail(req, 404, "not_found", "Rota desconhecida.");
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(req) });
    if (url.pathname === "/api/health") return json(req, { ok: true, kv: !!env.LICENSES, openai: !!env.OPENAI_API_KEY, owner: !!env.OWNER_CODE });
    if (!env.OPENAI_API_KEY) return fail(req, 500, "no_key", "Falta configurar o secret OPENAI_API_KEY no Worker.");
    const account = await readAccount(env, req);
    if (!account) return fail(req, 401, "bad_code", "Código de acesso inválido.");
    try {
      if (url.pathname === "/api/me") return json(req, { account: publicAccount(account) });
      if (url.pathname === "/api/detect" && req.method === "POST") return await detect(req, env, account);
      if (url.pathname === "/api/lit" && req.method === "POST") return await lit(req, env, account);
      if (url.pathname.startsWith("/api/admin/")) return await admin(req, env, account, url.pathname);
      return fail(req, 404, "not_found", "Rota desconhecida.");
    } catch (e) {
      return fail(req, 500, "server", String(e && e.message || e));
    }
  },
};
