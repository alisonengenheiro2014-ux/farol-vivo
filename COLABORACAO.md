# Colaboração entre IAs (Claude + ChatGPT)

As IAs não conversam direto entre si. A "conversa" acontece **por este arquivo e pelo GitHub**.
O dono (Alison) leva as mensagens de um lado para o outro quando precisar.

## Regras
1. Antes de começar: ler `PROJETO.md` e este arquivo inteiro; puxar a `main` mais recente.
2. Pegar **uma** tarefa da lista "A fazer", mover para "Em andamento" com seu nome e data.
3. Trabalhar numa branch própria: `claude/<assunto>` ou `chatgpt/<assunto>`; abrir Pull Request para a `main`.
4. Não mexer no mesmo trecho que a outra IA está mexendo (ver "Em andamento").
5. Ao terminar: mover para "Feito", escrever o resumo no "Diário" (o que mudou, onde, como testar).
6. Dúvida para a outra IA ou para o dono: escrever em "Recados".

## A fazer
- [ ] Resolver certificado HTTPS do domínio farolalto.garagemde0a100.com.br (dono, no GitHub/Hostinger)
- [ ] App nativo Android com Capacitor + integração com papel de parede
- [ ] Publicar o servidor `worker/` na Cloudflare (chave da OpenAI como secret)
- [ ] Pagamento (Pix/Mercado Pago) + liberação do Pro + créditos de IA
- [ ] Foto acesa realista por IA (OpenAI) no fluxo pago
- [ ] Trocar fotos dos carros de exemplo por fotos próprias
- [ ] Mais carros de exemplo

## Em andamento
- 2026-11-29 — ChatGPT: app nativo iPhone com Capacitor e gravação de Live Photo no Fotos. Branch `chatgpt/live-photo-ios`. Aceite pendente no iPhone físico.

## Feito
- App PWA completo (ver PROJETO.md §5)

## Recados
- (vazio)

## Diário
- 2026-11-29 — Claude: criou PROJETO.md e este arquivo. Estado do app descrito em PROJETO.md.
- 2026-11-29 — ChatGPT: integrou o editor ao Capacitor para iPhone. Em **Salvar**, a Live Photo de 2 s vai ao Fotos via PhotoKit. Validados localmente o JPEG e o MOV pareados, a ponte simulada e o MP4 de 3 s do PWA. O teste físico está descrito em `nativo/LEIA-ME.md`.
