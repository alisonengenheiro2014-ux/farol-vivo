# Farol Alto — documentação completa do projeto

App que transforma a foto do carro em **tela de bloqueio animada**: ao desbloquear o celular, o farol acende.
Dono: canal **Garagem de 0 a 100**. Este arquivo é a fonte de verdade para qualquer pessoa ou IA que for trabalhar no projeto.

---

## 1. Endereços

| O quê | Onde |
|---|---|
| Repositório | https://github.com/alisonengenheiro2014-ux/farol-vivo (branch `main`) |
| App publicado (GitHub Pages) | https://alisonengenheiro2014-ux.github.io/farol-vivo/ |
| Domínio próprio (pendente certificado HTTPS) | https://farolalto.garagemde0a100.com.br (CNAME na Hostinger → `alisonengenheiro2014-ux.github.io`) |
| Versão de testes dentro do Claude (IA pela conta do Claude, sem chave) | https://claude.ai/artifact/BNhvUqjx7TF9jDDmVakP2J (privada do dono) |

Publicação: todo `push` na `main` atualiza o GitHub Pages em 1–2 min. O arquivo `CNAME` na raiz define o domínio.

---

## 2. Estrutura do repositório

```
index.html            ← O APP INTEIRO (HTML + CSS + JS num arquivo só). É aqui que se mexe.
sw.js                 ← service worker (cache offline). Ao mudar o app, subir a versão: const C = "farolalto-vNN"
manifest.webmanifest  ← nome/ícone do app instalável (PWA)
CNAME                 ← domínio próprio do GitHub Pages
demo.jpg              ← foto de exemplo carregada ao abrir
logo.png, icon-*.png, apple-touch-icon.png ← logo do canal e ícones
modelos/              ← carros de exemplo (par apagado/aceso + miniatura)
  bmw-m4-off.jpg / bmw-m4-on.jpg / bmw-m4-thumb.jpg
  audi-estudio-off.jpg / audi-estudio-on.jpg / audi-estudio-thumb.jpg
vendor/               ← bibliotecas de terceiros (MIT): mp4-muxer.js, livephoto.js, LICENSES.md
worker/               ← servidor da IA (Cloudflare Worker) — ainda NÃO publicado
  src/index.js, wrangler.toml, LEIA-ME.md
fontes/               ← material de origem e ferramentas
  build_artifact.py   ← gera a versão de testes do Claude a partir do index.html
  build_pwa.py, v2head.html, v2body.html ← versão antiga (histórico; NÃO usar para editar)
  mkmap.py, lightmap.b64 ← mapa da luz no chão medido no vídeo da BMW
  enquadramento-padrao.json ← proporções do enquadramento padrão
  logo-garagem-0a100.png ← logo do canal (1024×1024, fundo transparente)
LEIA-ME.md            ← resumo curto + tabela Grátis × Pro
PROJETO.md            ← este arquivo
COLABORACAO.md        ← quadro de tarefas e recados entre as IAs
```

---

## 3. Como o app funciona (fluxo)

1. **Foto**: a pessoa sobe a foto do carro (ou escolhe um carro de exemplo).
2. **IA detecta** faróis, ângulo, tipo de farol, traçado do LED, contorno da lente e enquadra o carro.
3. **Efeito** acende o farol (LED traçado, projetores, brilho, luz no chão: Fachos ou Neblina).
4. **Ajustes** em abas: Foto · Farol · Luz · Marca · Salvar, + joystick do facho na prévia.
5. **Salvar** gera vídeo de 3 s (MP4) → a pessoa transforma em Live Photo (iPhone) ou usa direto (Android).

---

## 4. Mapa do código (`index.html`)

Procure pelos nomes abaixo (Ctrl+F). Tudo fica dentro de um único bloco `<script>{ ... }</script>` no fim do arquivo.

### Estado e tempo
- `const S = {...}` — **todo o estado** (luzes, cor, estilo, zoom, nome, plano…).
- `const DUR = 2.2, CYCLE = 4.4, EXPORT_LEN = 3.0` — duração da animação/vídeo.
- `lightLevel(t)`, `beamLevel(t)` — curvas de acendimento. Modos: `S.ramp` = `"snap"` (direto), `"soft"` (suave), `"seq"` (sequencial); `S.flicker` = piscar (`FLICK`).
- `SEQ`, `seqLED(t)`, `seqMode()` — modo Sequencial (LED acende em etapas, facho cresce).

### Enquadramento (foto 9:16)
- `PW = 1080, PH = 1920` — tamanho da "placa" (tela).
- `base()`, `xform()` — posição/zoom da foto; leve zoom-in durante a animação.
- `buildPlate()` / `paintPlate()` — monta a foto na tela; bordas que sobram são preenchidas com a própria foto espelhada e desfocada.
- `autoFrame()` (pelos faróis, carro de frente), `autoFrameBox()` (pelo contorno do carro, carro em ângulo), `setFrameNoBorders()` — **só deixa borda se o carro não couber**.
- `TPL` — enquadramento padrão (faróis a 24%/70% da largura, 59,5% da altura).
- Pinça/arrastar: handlers `pointerdown/move/up` do `cv` (`ptrs`, `pinch`, `drag`), `setFraming()`, `zoomAround()`. Pinça em cima do nome/logo muda o tamanho dele.

### Efeito do farol (o "acender")
- `prepImage()`, `buildGlow()` — gera a camada de luz a partir dos pixels claros da lente (`S.sens`, `S.gain`, `S.fill`).
- `drawLED()` / `strokeLEDPaths()` / `drawLensFill()` — **LED no padrão da BMW real**: linhas brancas sólidas (`S.drl`), projetores (`S.proj`), interior da lente levemente aceso (`S.lens`). Sem linha de contorno (foi removida a pedido).
- `drawLEDLive()` — versão progressiva para o modo Sequencial.
- `autoFill()` — detecta lente escurecida e acende a lente inteira quando não há LED traçado.
- `TINT` (cor do farol) e `BEAM_TINT` (cor da luz que sai): `led`, `xenon`, `halo` (amarelado).
- `render(c, W, H, t, guides, ft)` — desenha um quadro completo (usado na prévia e na exportação).

### Luz no chão
- **Fachos** (`S.ground = "fog"`): `drawLightMap()` usa `LIGHTMAP` = luz **medida** do vídeo da BMW (quadro aceso − apagado), colorida por `tintedMap()`, posicionada pelos dois faróis e girada pelo joystick.
- **Neblina** (`S.ground = "beams"`): `drawBeams()` = cones suaves com fumaça (`smokeTex()`), pulsação no Sequencial.
- ⚠️ Os rótulos foram trocados a pedido: o valor interno `"fog"` aparece como **Fachos** e `"beams"` como **Neblina**.
- Joystick: `joyUI()`, `joyMove()`, `currentHeading()`; `S.heading` (direção em graus), `S.beamLen` (comprimento). Painel `#beamPanel` (recolhível: `bpToggle`/`bpExpand`).

### Filtros
- `buildNight()` / `autoNight()` — filtro noite contínuo (`S.nightAmt`), aplicado automaticamente em foto clara.
- `S.dark` — clarear (negativo) / escurecer.

### IA (detecção)
- `AI_PROMPT` — pedido em JSON: `view`, `car_box`, `headlights[]` com `x,y,w,h,angle_deg`, `lens` (contorno), `drl` (polilinhas do LED), `projectors`, `headlight_type`, `beam_heading_deg`, `scene_brightness`, `issues`.
- `CLOSE_PROMPT` — se houver **foto do farol de perto**, ela vai junto e a IA devolve `closeup` (traçado na foto de perto).
- `detectAI()` → `openaiJSON()` → `applyAI()` (aplica tudo; suaviza curvas com Catmull-Rom) / `rejectPhoto()` (recusa traseira, lateral sem farol, sem carro).
- Quem responde: na versão do Claude, `claudeSample.json()` (conta do Claude); no site, **servidor** (`api()` → Worker) ou **chave própria** em "Modo desenvolvedor" (OpenAI direto). Ver `serverMode()`, `aiReady()`, `needKey()`.
- `genLit()` — **foto acesa gerada por IA** (OpenAI `gpt-image-2`). Seção escondida (`<div class="ai" hidden>`) até a etapa paga.

### Antes/depois do farol de perto
- `closeImg`, `applyClose()`, `renderCloseLit()`, `drawBA()` — comparação deslizante no passo Foto.

### Carros de exemplo
- `MODELS = [...]`, `useModel()` — cada modelo é um par **apagado/aceso real** (`litKind = "image"`), com marca e opção `flicker`.
- Para adicionar: colocar `xxx-off.jpg`, `xxx-on.jpg` (9:16, mesmo enquadramento) e `xxx-thumb.jpg` em `modelos/`, uma linha em `MODELS` e os arquivos em `SHELL` no `sw.js`.

### Marca e nome (recurso Pro)
- `LOGOS` (44 logos em vetor do Simple Icons, CC0), `BRANDS`, `brandLogo()`, grade `#brands`.
- `drawTitle()` — logo + nome, `S.tmode` (logo+nome / só logo / só nome), `S.lsize`, `S.tsize`, posição `S.tx/S.ty` (arrastável).
- `drawWatermark()` — logo do canal (`logo.png`) na versão grátis.
- `PRO_UNLOCKED = true` — **tudo liberado para testes**. Trocar para `false` quando o pagamento existir.

### Exportar
- `encodeMP4()` — renderiza quadro a quadro e gera **MP4 H.264 comum** (WebCodecs + `vendor/mp4-muxer.js`). Reserva: `MediaRecorder` (`pickMime()`).
- `exportSize()` — 1080×1920 (Pro/testes) ou 720×1280 (grátis).
- `#live` + `LivePhotoMaker` — monta o par JPEG+MOV de Live Photo (validado: mesmo content identifier, still-image-time, MakerNote Apple). **Botão escondido**: no iPhone, salvar pelo navegador não pareia (testado). Volta no app nativo.
- `save()` — compartilhar (celular) ou baixar (computador).
- Passo a passo de tela de bloqueio: `.howto`, `#osTab` (iPhone / Samsung / Outros Android).

### Interface
- Abas: `setTab()`, `#tabs`, `[data-panel]`. Visual "2026 refresh" no fim do `<style>`.
- Prévia fixa no celular (`.stage` sticky), lupa do farol (`#lens`, `drawLens()`), dicas (`setTip()`).
- `exportVideo(short)` — “Gerar vídeo” (3 s) e “Vídeo curto p/ iPhone (1,5 s)”: no curto o farol acende em 1 s e fica aceso; papel de parede do iPhone com vídeo longo dá “Movimento indisponível”.
- `wmBox` + `removeLogoTap()` — ✕ na logo (só na prévia, nunca no vídeo): no Grátis avisa que remover é do Pro; no Pro desmarca “Manter a logo”.
- Gancho de teste: `window.__farol.freeze(t)` congela a prévia no tempo `t`; `window.__farol.live()` volta.

---

## 5. O que está funcionando ✅

- Subir foto, pinça/arrastar/zoom, enquadramento automático sem borda quando o carro cabe.
- Detecção por IA (na versão do Claude) com recusa de foto errada.
- Efeito do farol estilo BMW: LED traçado, projetores, interior suave; angel eyes redondos.
- Modos: Direto, Suave, Sequencial, Piscar. Estilos: Fachos e Neblina. Joystick 360°. Cores LED/Xenon/Amarelado no farol **e** na luz.
- Filtro noite regulável, clarear/escurecer.
- Foto do farol de perto + antes/depois.
- Carros de exemplo: BMW M4, Audi Estúdio (com pisca).
- Marca + nome + logos embutidos, tamanho e posição livres.
- Vídeo MP4 3 s (1080×1920 / 720×1280), logo do canal na versão grátis.
- PWA instalável, abas, visual novo.

## 6. Pendente / problemas conhecidos ⚠️

1. **Certificado HTTPS do domínio** `farolalto.garagemde0a100.com.br`: GitHub ainda serve o certificado `*.github.io` (erro `ERR_CERT_COMMON_NAME_INVALID`). Resolver em Settings › Pages (remover e recolocar o domínio; checar registro CAA na Hostinger).
2. **Live Photo no iPhone**: pelo navegador não vira Live Photo. Solução: **app nativo** (Capacitor + plugin Swift com `PHAssetCreationRequest` adicionando `.photo` e `.pairedVideo`). Precisa de conta Apple Developer (US$ 99/ano) e Mac/Xcode (ou Mac na nuvem, ex.: Codemagic). Os arquivos gerados por `LivePhotoMaker` já estão corretos.
3. **Android**: app nativo pode definir o papel de parede com 1 toque (`WallpaperManager` / live wallpaper).
4. **IA no site (fora do Claude)**: o servidor `worker/` está pronto mas **não publicado** na Cloudflare. Hoje o site só usa IA com "Modo desenvolvedor" (chave própria). Ver `worker/LEIA-ME.md`.
5. **Pagamento / Pro / créditos**: não existe ainda. Plano: Grátis (720p + logo do canal) · Pro pagamento único (1080p, logo da marca/nome, sem logo do canal) · créditos de IA para foto acesa realista (OpenAI). `PRO_UNLOCKED` controla.
6. **Direitos de imagem**: fotos dos carros de exemplo vieram de wallpapers de terceiros — trocar por fotos próprias/geradas antes de vender. Logos de montadoras são marcas registradas: consultar advogado antes de vender o recurso.
7. A precisão do traçado do LED depende da IA; testar com vários carros reais.

---

## 7. Como testar

- Abrir o site (ou servir a pasta com `python3 -m http.server`) e usar a BMW de exemplo.
- Versão do Claude: `python3 fontes/build_artifact.py saida.html` e publicar `saida.html` como artifact junto com `demo.jpg`, `logo.png` e `modelos/*`.
- Testes automáticos usados até aqui: Playwright (Chromium) com a IA simulada (mock de `window.claude.use("sample")`), `__farol.freeze(t)` para conferir quadros, `ffprobe` para conferir o vídeo.

## 8. Regras para mexer

- Editar **só** `index.html` (e `sw.js`, `modelos/`, `worker/` quando for o caso). `fontes/v2*.html` e `build_pwa.py` são históricos.
- Toda mudança no app: subir `const C = "farolalto-vNN"` no `sw.js`.
- Commits pequenos, mensagem em português dizendo o quê e por quê.
- Nunca colocar chave de API no repositório (é público).
- Registrar o que fez em `COLABORACAO.md`.
