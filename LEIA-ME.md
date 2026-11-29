# Farol Alto — pacote para continuar o projeto

- Raiz do repositório — o PWA pronto (index.html, sw.js, manifest, ícones). É o que o GitHub Pages publica.
- `fontes/` — de onde o app é gerado: `v2head.html` + `v2body.html` são o app; `build_pwa.py` gera a pasta `pwa/` (copie o conteúdo dela para a raiz)
  (troca a IA do Claude pela OpenAI, salva por compartilhamento, logo do canal, manifest e service worker).
  `mkmap.py` gerou o mapa da luz no chão medido do vídeo original da BMW (`lightmap.b64`).
  `enquadramento-padrao.json` = proporções do enquadramento padrão (faróis a 24%/70% da largura, 59,5% da altura).
- `fontes/logo-garagem-0a100.png` — logo do canal recortada (1024×1024, fundo transparente).

## O que o app faz hoje
Grátis/Pro (teste), logo do canal na versão grátis (720×1280), Pro em 1080×1920 com logo opcional,
detecção de faróis e foto acesa com IA (OpenAI: gpt-5-mini lê a foto, gpt-image-2 gera; chave só no aparelho, modo teste),
estilos Neblina (BMW) e Fachos (Audi), filtro noite regulável, pinça para zoom/arrastar, prévia fixa e lupa no celular.

## Próximos passos combinados
1. (feito) App publicado no GitHub Pages.
2. Servidor de créditos (Cloudflare Workers + banco), chave da OpenAI só no servidor, compra por Pix, Pro liberado pelo servidor.
3. Depois: versão que gera carros; app de loja com Live Photo direto.

## Onde mexer agora
- `index.html` (raiz) é a versão atual do app. As mudanças são feitas direto nele.
  A pasta `fontes/` guarda os arquivos da primeira versão (protótipo) e o mapa de luz medido.
- Versão de testes dentro do Claude (IA pela conta do Claude, sem chave): gere com
  `python3 fontes/build_artifact.py saida.html` e publique como artifact junto com `demo.jpg` e `logo.png`.
- `worker/` é o servidor (Cloudflare Worker): chave da OpenAI escondida, código do dono, planos e créditos.
  Veja `worker/LEIA-ME.md` para instalar.

## Grátis x Pro (fase de testes: tudo liberado)
No `index.html`, `const PRO_UNLOCKED = true;` deixa tudo liberado para os testes.
Quando o pagamento estiver pronto, troque para `false` e o app passa a respeitar o plano:

| Recurso | Grátis | Pro |
|---|---|---|
| Acender farol (efeito do app), neblina, fachos, joystick, cores | sim | sim |
| Sequencial (Audi), piscar | sim | sim |
| Vídeo | 720×1280 com logo do canal | 1080×1920, logo do canal opcional |
| Logo da marca + nome do carro, posição livre, tamanho | não | sim |
| Detecção de faróis por IA | sim (limite a definir) | sim |
| Foto acesa gerada por IA (OpenAI) | não | créditos |

Logos das marcas: Simple Icons (simpleicons.org, dados CC0). Os símbolos são marcas registradas dos donos;
marcas que não estão no Simple Icons (BYD, Mercedes-Benz, GWM, Haval, Chery, JAC, Jaguar, Land Rover, Lexus,
Alfa Romeo, Dodge, Cupra, Troller) aparecem com o nome escrito.
