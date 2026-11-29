# Servidor do Farol Alto (Cloudflare Worker)

Guarda a chave da OpenAI longe do app e controla quem usa a IA:

- **Código do dono** (`OWNER_CODE`): uso ilimitado, escolhe a qualidade e cria códigos de cliente.
- **Códigos de cliente** (`FA-XXXX-XXXX`): plano Pro ou Super Pro + créditos. Cada foto acesa gasta 1 crédito; detectar faróis é grátis.
- Sem crédito, o servidor recusa **antes** de chamar a OpenAI (não gasta nada).

## Instalação (uma vez, pelo painel da Cloudflare)

1. **Criar o Worker ligado ao GitHub**
   dash.cloudflare.com › **Workers & Pages** › **Create** › **Import a repository** › escolha `farol-vivo`.
   - **Root directory / Diretório raiz:** `worker`
   - **Deploy command:** `npx wrangler deploy` (padrão)
   - Salve. A cada mudança no repositório ele publica sozinho.

2. **Segredos** — no Worker criado › **Settings** › **Variables and Secrets** › **Add** (tipo **Secret**):
   - `OPENAI_API_KEY` = sua chave da OpenAI (`sk-...`)
   - `OWNER_CODE` = uma senha longa que só você sabe (ex.: 20+ letras e números)

3. **Banco dos códigos (KV)** — **Storage & Databases** › **KV** › **Create** › nome `farol-alto-codigos`.
   Copie o **ID** e mande para o Claude (ou edite `worker/wrangler.toml`: tire o `#` das 3 linhas de `kv_namespaces` e cole o ID).
   Sem o KV, só o código do dono funciona.

4. **Endereço do Worker** — aparece no topo do Worker, algo como `https://farol-alto-api.SEU-USUARIO.workers.dev`.
   Mande para o Claude colocar no app (constante `API_DEFAULT` no `index.html`).
   Até lá, dá para testar colando o endereço no app em **Acesso à IA › Modo desenvolvedor › Endereço do servidor**.

5. Teste: abra `https://SEU-WORKER/api/health` — deve mostrar `{"ok":true,"kv":true,"openai":true,"owner":true}`.

## Como vender (por enquanto, manual)

1. Cliente paga por Pix.
2. No app, entre com o código do dono › **Criar código para cliente** › escolha Pro ou Super Pro, créditos e anotação.
3. Mande o código para o cliente digitar em **Acesso à IA**.
4. **Ver códigos** mostra créditos e uso de cada um.

Próximo passo: pagamento automático (Mercado Pago/Pix) chamando `/api/admin/codes` sozinho.
