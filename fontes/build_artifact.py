"""Gera a versão de testes que roda dentro do Claude (artifact) a partir do index.html atual.

Na versão do Claude:
  - a IA usa a conta do Claude de quem abre (detecta faróis, ângulo e tipo) — sem chave nenhuma;
  - "Acender com IA" = detectar com o Claude + acender com o efeito do app;
  - salvar usa o recurso de download do Claude;
  - sem service worker nem aviso de instalação.

Uso:  python3 fontes/build_artifact.py SAIDA.html
(demo.jpg e logo.png são publicados junto, como arquivos do artifact)
"""
import sys

src = open('index.html', encoding='utf-8').read()
body = src[src.index('<body>') + len('<body>'): src.rindex('</body>')]

def R(a, b):
    global body
    assert body.count(a) == 1, (body.count(a), a[:80])
    body = body.replace(a, b)

R('<title>Farol Alto</title>', '<title>Farol Alto</title>\n<meta name="claude:viewport-fit-sides" content="cover">')

# sem service worker / aviso de instalação
R('if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});\n', '')
R('if (!(window.matchMedia && matchMedia("(display-mode: standalone)").matches) && !navigator.standalone) document.getElementById("install").hidden = false;\n', '')

# IA pela conta do Claude
R('function aiReady(){ return serverMode() || !!AI.key; }',
  '''let claudeSample = null;
window.claude?.use?.("sample").then(s => { if (!s) return; s.limits().then(l => { if (l && l.images) { claudeSample = s; refreshAIUI(); } }).catch(() => {}); }).catch(() => {});
const claudeMode = () => !!claudeSample && !serverMode() && !AI.key;
function aiReady(){ return claudeMode() || serverMode() || !!AI.key; }''')
R('''async function openaiJSON(prompt, blob, closeBlob){
  const url = await blobToDataURL(blob);''',
  '''async function openaiJSON(prompt, blob, closeBlob){
  if (claudeMode()) return await claudeSample.json(prompt, {images: closeBlob ? [blob, closeBlob] : [blob]});
  const url = await blobToDataURL(blob);''')
R('$("aiKeyState").textContent = serverMode() ?',
  '$("aiKeyState").textContent = claudeMode() ? "IA pela sua conta do Claude (sem chave): detecta os faróis e acende." : serverMode() ?')
R('$("genLit").addEventListener("click", () => { if (!needKey()) genLit(); });',
  '''async function acenderClaude(){
  setTip("Analisando a foto com o Claude…", 60000);
  const ok = await detectAI();
  if (ok === false) return;
  editUntil = 0; playStart = performance.now();
  setTip("Faróis acesos! A foto desenhada por IA (OpenAI) entra depois, na versão final.", 4500);
}
const acender = () => { if (needKey()) return; if (claudeMode()) acenderClaude(); else genLit(); };
$("genLit").addEventListener("click", acender);''')
R('$("genLit2").addEventListener("click", () => { if (!needKey()) genLit(); });', '$("genLit2").addEventListener("click", acender);')

# salvar pelo recurso de download do Claude
R('''async function save(name, blob){
''', '''let dl = null;
window.claude?.use?.("downloads").then(d => { dl = d; }).catch(() => {});
async function save(name, blob){
  if (dl) { try { await dl.save({filename:name, data:blob}); status("Salvo: " + name); return true; }
    catch (err) { if (err && err.code === "declined") { status("Download cancelado."); return true; } } }
''')

libs = ''.join('<script>' + open('vendor/' + n, encoding='utf-8').read().replace('</script', '<\\/script') + '</script>\n' for n in ('mp4-muxer.js', 'livephoto.js'))
body = body.replace('<script>', libs + '<script>', 1)
open(sys.argv[1], 'w', encoding='utf-8').write(body)
print('ok ->', sys.argv[1])
