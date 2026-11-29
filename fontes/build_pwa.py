"""Build the standalone PWA (outside Claude) from the artifact sources."""
import os, shutil, json, base64
OUT = 'pwa'
os.makedirs(OUT, exist_ok=True)
head = open('v2head.html').read()
body = open('v2body.html').read()

def R(s, a, c):
    assert a in s, a[:90]
    return s.replace(a, c, 1)

# ---------- 1. saving files: share sheet on phones, download elsewhere ----------
body = R(body, '''let dl = null;
window.claude?.use?.("downloads").then(d => { dl = d; }).catch(() => {});
async function save(name, blob){
  if (dl) { try { await dl.save({filename:name, data:blob}); status("Salvo: " + name); return true; }
    catch (err) { if (err && err.code === "declined") { status("Download cancelado."); return true; } } }
  return false;
}''', '''async function save(name, blob){
  const file = new File([blob], name, {type: blob.type || (name.endsWith(".png") ? "image/png" : "video/mp4")});
  try {
    if (navigator.canShare && navigator.canShare({files:[file]})) { await navigator.share({files:[file], title:"Farol Alto"}); status("Pronto: escolha “Salvar vídeo/imagem” para ir para a galeria."); return true; }
  } catch (e) { if (e && e.name === "AbortError") { status("Cancelado."); return true; } }
  try { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000); status("Baixado: " + name); return true; }
  catch (e) { return false; }
}''')

# ---------- 2. AI through OpenAI (test mode: owner's key stays on this device) ----------
body = R(body, 'window.claude?.use?.("sample").then(s => { if (!s) return; s.limits().then(l => { if (l && l.images) { sampleFn = s; $("detect").hidden = false; } }).catch(() => {}); }).catch(() => {});',
'''/* OpenAI (test mode): the key is typed by the owner and kept only on this device.
   In the paid version the key lives on our server and the app spends credits instead. */
const AI = {key:"", visionModel:"gpt-5-mini", imageModel:"gpt-image-2", quality:"medium"};
try { Object.assign(AI, JSON.parse(localStorage.getItem("fv_ai") || "{}")); } catch (e) {}
function saveAI(){ try { localStorage.setItem("fv_ai", JSON.stringify(AI)); } catch (e) {} }
function aiReady(){ return !!AI.key; }
function needKey(){ if (aiReady()) return false; setTip("Para usar a IA, coloque sua chave da OpenAI em “IA (teste do dono)”, no fim da página.", 6000); const k = document.getElementById("aiKey"); k.scrollIntoView({behavior:"smooth", block:"center"}); setTimeout(() => k.focus(), 500); return true; }
function refreshAIUI(){ sampleFn = aiReady() ? true : null; $("detect").hidden = false; $("genLit").hidden = false; $("aiKeyState").textContent = aiReady() ? "Chave salva neste aparelho." : "Sem chave: a IA fica desligada (o resto do app funciona)."; }
async function openaiJSON(prompt, blob){
  const url = await new Promise(res => { const r = new FileReader(); r.onload = () => res(r.result); r.readAsDataURL(blob); });
  const resp = await fetch("https://api.openai.com/v1/chat/completions", {method:"POST", headers:{"Content-Type":"application/json", "Authorization":"Bearer " + AI.key},
    body: JSON.stringify({model: AI.visionModel, response_format:{type:"json_object"},
      messages:[{role:"user", content:[{type:"text", text: prompt}, {type:"image_url", image_url:{url, detail:"high"}}]}]})});
  const j = await resp.json().catch(() => ({}));
  if (!resp.ok) throw {code: resp.status === 401 ? "bad_key" : resp.status === 429 ? "rate_limited" : "api", message: j.error && j.error.message || ("HTTP " + resp.status)};
  const txt = j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content || "";
  try { return JSON.parse(txt); } catch (e) { const m = txt.match(/\\{[\\s\\S]*\\}/); if (m) return JSON.parse(m[0]); throw {code:"invalid_json", message:txt.slice(0, 200)}; }
}''')
body = R(body, '    const r = await sampleFn.json(AI_PROMPT, {images: [blob]});', '    const r = await openaiJSON(AI_PROMPT, blob);')
body = R(body, '''    const msg = {not_granted:"Você não liberou a IA para este app. Marque os faróis tocando neles.", rate_limited:"Limite de uso da IA atingido agora. Tente de novo mais tarde ou marque na mão.", invalid_json:"A IA não respondeu direito. Toque em “Detectar faróis com IA” de novo."}[e && e.code] || "Não deu para analisar agora. Marque os faróis tocando neles.";''',
'''    const msg = ({bad_key:"Chave da OpenAI recusada. Confira em “IA (teste)”.", rate_limited:"Limite ou saldo da OpenAI atingido. Tente mais tarde ou marque na mão.", invalid_json:"A IA não respondeu direito. Toque em “Detectar faróis com IA” de novo."}[e && e.code] || "Não deu para analisar agora (" + ((e && e.message) || "erro") + "). Marque os faróis tocando neles.");''')
body = R(body, '    if (e && (e.code === "not_granted" || e.code === "sampling_disabled" || e.code === "images_unavailable")) { sampleFn = null; $("detect").hidden = true; }', '')

# ---------- 3. "Gerar foto acesa com IA": edit the framed 9:16 plate with gpt-image ----------
body = R(body, '          <p class="hint2" id="litStatus"></p>',
'''          <div class="tools" style="justify-content:flex-start;margin-top:8px"><button class="btn main" id="genLit" hidden>Gerar foto acesa com IA</button></div>
          <p class="hint2" id="litStatus"></p>''')
body = R(body, 'function applyAI(r){',
'''/* The plate (photo already framed in 9:16, borders filled, night filter applied) is sent
   inside a 2:3 canvas (the closest size the image API makes); the 9:16 middle of the answer
   lines up with the plate again, so the lit version matches pixel for pixel. */
let litFrameKey = "";
const frameKey = () => [S.zoom, S.panX, S.panY, S.nightAmt, img.src.length].map(v => typeof v === "number" ? v.toFixed(4) : v).join("|");
async function genLit(){
  if (!aiReady() || aiBusy) return;
  if (plateDirty) buildPlate();
  aiBusy = true; const btn = $("genLit"); btn.disabled = true; $("genLit2").disabled = true;
  $("litStatus").textContent = "Gerando a foto acesa com IA… pode levar até 1 minuto."; setTip("Gerando a foto com o farol aceso…", 90000);
  try {
    const GW = 1024, GH = 1536, cw = Math.round(GH*PW/PH), x0 = Math.round((GW-cw)/2);
    const src2 = document.createElement("canvas"); src2.width = GW; src2.height = GH; const sx = src2.getContext("2d");
    sx.filter = "blur(18px)"; sx.drawImage(plate, -GW*0.1, -GH*0.05, GW*1.2, GH*1.1); sx.filter = "none";
    sx.drawImage(plate, x0, 0, cw, GH);
    const blob = await new Promise(res => src2.toBlob(res, "image/png"));
    const night = S.nightAmt > 0.2 ? " The scene must stay a dark night scene." : "";
    const prompt = "Edit this photo. Keep EVERYTHING exactly the same: the same car, color, wheels, plate, stickers, body kit, reflections, background, framing, camera angle and composition. The ONLY change: switch on the car's front headlights as if they were really turned on at night - bright white LED light coming from inside the headlight lenses, following the real shape of this car's headlights (if it has angel-eye rings, light the rings; if the lenses are tinted, the light still shines through), a soft glow around them and a soft light beam lighting the ground and the mist in front of the car." + night + " Do not add text, logos, people or other cars.";
    const fd = new FormData(); fd.append("model", AI.imageModel); fd.append("image", blob, "carro.png"); fd.append("prompt", prompt);
    fd.append("size", GW + "x" + GH); fd.append("quality", AI.quality); fd.append("n", "1");
    const resp = await fetch("https://api.openai.com/v1/images/edits", {method:"POST", headers:{"Authorization":"Bearer " + AI.key}, body: fd});
    const j = await resp.json().catch(() => ({}));
    if (!resp.ok) throw {message: j.error && j.error.message || ("HTTP " + resp.status)};
    const b64 = j.data && j.data[0] && j.data[0].b64_json; if (!b64) throw {message:"A IA não devolveu imagem."};
    const out = new Image(); await new Promise((res, rej) => { out.onload = res; out.onerror = rej; out.src = "data:image/png;base64," + b64; });
    const sc = out.naturalWidth/GW;
    lctx.clearRect(0, 0, PW, PH); lctx.drawImage(out, x0*sc, 0, cw*sc, out.naturalHeight, 0, 0, PW, PH);
    lit = out; litKind = "plate"; litFrameKey = frameKey(); $("noLit").hidden = false;
    S.fog = Math.min(S.fog, 0.4); setCtl("fog");
    $("litStatus").textContent = "Foto acesa gerada. Toque em “Simular desbloqueio”. Se mexer no enquadramento, gere de novo."; setTip("Foto acesa pronta!", 3000);
    editUntil = 0; playStart = performance.now();
  } catch (e) {
    $("litStatus").textContent = "Não deu para gerar: " + ((e && e.message) || "erro") ; setTip("Não deu para gerar a foto acesa.", 4000);
  } finally { aiBusy = false; btn.disabled = false; $("genLit2").disabled = false; }
}
$("genLit").addEventListener("click", () => { if (!needKey()) genLit(); });
$("genLit2").addEventListener("click", () => { if (!needKey()) genLit(); });
function applyAI(r){''')
# lit kinds: uploaded photo (image space) vs AI result (plate space, tied to the framing)
body = R(body, '  if (lit) paintPlate(lit, lctx);',
'''  if (lit && litKind === "image") paintPlate(lit, lctx);
  if (lit && litKind === "plate" && frameKey() !== litFrameKey) { lit = null; $("noLit").hidden = true; $("litStatus").textContent = "O enquadramento mudou: toque em “Gerar foto acesa com IA” de novo."; }''')
body = R(body, 'let lit = null;', 'let lit = null, litKind = "image";')
body = R(body, '  lit = im; plateDirty = true; $("noLit").hidden = false;', '  lit = im; litKind = "image"; plateDirty = true; $("noLit").hidden = false;')

# stage shortcut: 'Acender com IA' right under the preview
body = R(body, '<button class="btn" id="replay">Simular desbloqueio</button>', '<button class="btn" id="replay">Simular desbloqueio</button>\n        <button class="btn main" id="genLit2">Acender com IA</button>')

# ---------- 4. settings panel (test) ----------
body = R(body, '      <p class="note">O exemplo é a foto do seu Civic. Nada é enviado para servidor: tudo roda no seu aparelho.</p>',
'''      <section class="step">
        <h2><b>⚙</b>IA (teste do dono)</h2>
        <p>Só para testes: a chave da OpenAI fica guardada apenas neste aparelho. Na versão paga, a chave fica no nosso servidor e o cliente usa créditos.</p>
        <label class="lab" for="aiKey">Chave da API da OpenAI</label>
        <input type="password" id="aiKey" autocomplete="off" placeholder="sk-...">
        <div class="pair">
          <div><label class="lab" for="aiVision">Modelo que lê a foto</label><input type="text" id="aiVision"></div>
          <div><label class="lab" for="aiImage">Modelo que gera a foto acesa</label><input type="text" id="aiImage"></div>
        </div>
        <label class="lab">Qualidade da foto acesa</label>
        <div class="seg" id="aiQ"><button data-v="low">Baixa (mais barata)</button><button data-v="medium">Média</button><button data-v="high">Alta (mais cara)</button></div>
        <div class="tools" style="justify-content:flex-start;margin-top:12px"><button class="btn main" id="aiSave">Salvar</button><button class="btn" id="aiForget">Apagar chave</button></div>
        <p class="hint2" id="aiKeyState"></p>
      </section>
      <p class="note">Sem a chave, nada sai do seu aparelho. Com a IA ligada, a foto vai para a OpenAI para análise e geração.</p>''')
body = R(body, '$("detect").addEventListener("click", detectAI);',
'''$("detect").addEventListener("click", () => { if (!needKey()) detectAI(); });
$("aiKey").value = AI.key; $("aiVision").value = AI.visionModel; $("aiImage").value = AI.imageModel;
document.querySelectorAll("#aiQ button").forEach(bt => bt.setAttribute("aria-pressed", String(bt.dataset.v === AI.quality)));
$("aiQ").addEventListener("click", e => { const bt = e.target.closest("button"); if (!bt) return; AI.quality = bt.dataset.v; document.querySelectorAll("#aiQ button").forEach(x => x.setAttribute("aria-pressed", String(x === bt))); saveAI(); });
$("aiSave").addEventListener("click", () => { AI.key = $("aiKey").value.trim(); AI.visionModel = $("aiVision").value.trim() || "gpt-5-mini"; AI.imageModel = $("aiImage").value.trim() || "gpt-image-2"; saveAI(); refreshAIUI(); });
$("aiForget").addEventListener("click", () => { AI.key = ""; $("aiKey").value = ""; saveAI(); refreshAIUI(); });
refreshAIUI();''')

# ---------- 5. channel logo as watermark ----------
body = R(body, 'let wmImg = null;', 'let wmImg = new Image(); wmImg.src = "logo.png";')
body = R(body, '''  if (wmImg && wmImg.naturalWidth) {
    const w = W*0.3, h = w*wmImg.naturalHeight/wmImg.naturalWidth, hh = Math.min(h, H*0.06), ww = hh*wmImg.naturalWidth/wmImg.naturalHeight;
    c.drawImage(wmImg, (W-ww)/2, y - hh/2, ww, hh);''', '''  if (wmImg && wmImg.naturalWidth) {
    const hh = W*0.17, ww = hh*wmImg.naturalWidth/wmImg.naturalHeight;
    c.drawImage(wmImg, (W-ww)/2, y - hh/2, ww, hh);''')
body = R(body, '<label class="btn" for="wmFile">Trocar logo do canal (PNG)</label><input type="file" id="wmFile" accept="image/*">', '')
body = R(body, 'loadFile($("wmFile"), im => { wmImg = im; });', '')

# ---------- 6. install hint + service worker ----------
body = R(body, '  <p class="lede">', '  <p class="install" id="install" hidden>Instale: no iPhone toque em Compartilhar › “Adicionar à Tela de Início”. No Android, menu ⋮ › “Instalar app”.</p>\n  <p class="lede">')
body = body.replace('</script>', '''
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
if (!(window.matchMedia && matchMedia("(display-mode: standalone)").matches) && !navigator.standalone) document.getElementById("install").hidden = false;
</script>''')

demo_b64 = open('civic2.b64').read().strip()
lightmap_b64 = open('lightmap.b64').read().strip()
full = head + body
full = full.replace('__LIGHTMAP__', lightmap_b64).replace('data:image/jpeg;base64,__DEMO__', 'demo.jpg')
full = full.replace('<meta name="claude:viewport-fit-sides" content="cover">', '')
full = full.replace('#status:empty{display:none}', '#status:empty{display:none}\n[hidden]{display:none!important}\n.install{font-size:14px;color:var(--ice2);background:#15171a;border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:10px 0 0}\ninput[type=password]{width:100%;font:16px Barlow,sans-serif;color:var(--ink);background:#0f1113;border:1px solid var(--line);border-radius:10px;padding:11px 12px}')
doc = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
       '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
       '<meta name="theme-color" content="#0b0c0e"><meta name="apple-mobile-web-app-capable" content="yes">'
       '<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">'
       '<meta name="apple-mobile-web-app-title" content="Farol Alto">'
       '<title>Farol Alto</title><link rel="manifest" href="manifest.webmanifest"><link rel="icon" href="icon-192.png"><link rel="apple-touch-icon" href="apple-touch-icon.png">'
       '<style>html,body{margin:0}body{padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left)}img{max-width:100%}</style>'
       '</head><body>' + full + '</body></html>')
open(os.path.join(OUT, 'index.html'), 'w').write(doc)

open(os.path.join(OUT, 'demo.jpg'), 'wb').write(base64.b64decode(demo_b64))
shutil.copy('logo/logo-512.png', os.path.join(OUT, 'logo.png'))
for f in ('icon-192.png', 'icon-512.png', 'apple-touch-icon.png'):
    shutil.copy('logo/' + f, os.path.join(OUT, f))
json.dump({"name":"Farol Alto","short_name":"Farol Alto","description":"Tela de bloqueio animada: o farol do seu carro acende quando você desbloqueia.",
           "start_url":".","scope":".","display":"standalone","orientation":"portrait","background_color":"#0b0c0e","theme_color":"#0b0c0e","lang":"pt-BR",
           "icons":[{"src":"icon-192.png","sizes":"192x192","type":"image/png","purpose":"any maskable"},{"src":"icon-512.png","sizes":"512x512","type":"image/png","purpose":"any maskable"}]},
          open(os.path.join(OUT, 'manifest.webmanifest'), 'w'), ensure_ascii=False, indent=1)
open(os.path.join(OUT, 'sw.js'), 'w').write('''/* Farol Alto service worker: app shell offline, always try the network first for the page so updates arrive */
const C = "farolalto-v4";
const SHELL = ["./", "index.html", "demo.jpg", "logo.png", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "manifest.webmanifest"];
self.addEventListener("install", e => { e.waitUntil(caches.open(C).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.hostname === "api.openai.com") return;
  if (e.request.mode === "navigate") { e.respondWith(fetch(e.request).then(r => { caches.open(C).then(c => c.put("index.html", r.clone())); return r; }).catch(() => caches.match("index.html"))); return; }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => { if (r.ok && u.origin === location.origin) { const cp = r.clone(); caches.open(C).then(c => c.put(e.request, cp)); } return r; })));
});
''')
print('built', sorted(os.listdir(OUT)))
