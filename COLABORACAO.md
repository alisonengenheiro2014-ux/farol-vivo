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
- [ ] App nativo iPhone/Android com Capacitor + plugin de Live Photo (`PHAssetCreationRequest`) e papel de parede Android
- [ ] Publicar o servidor `worker/` na Cloudflare (chave da OpenAI como secret)
- [ ] Pagamento (Pix/Mercado Pago) + liberação do Pro + créditos de IA
- [ ] Foto acesa realista por IA (OpenAI) no fluxo pago
- [ ] Trocar fotos dos carros de exemplo por fotos próprias
- [ ] Mais carros de exemplo

## Em andamento
- 2026-11-29 — ChatGPT: exportação web de Live Photo para iPhone, na branch `chatgpt/live-photo-web`. Falta testar a importação no Fotos e o movimento na tela bloqueada.

## Feito
- App PWA completo (ver PROJETO.md §5)

## Recados
- (vazio)

## Diário
- 2026-11-29 — Claude: criou PROJETO.md e este arquivo. Estado do app descrito em PROJETO.md.
- 2026-11-29 — ChatGPT: a aba Salvar prepara JPG e MOV pareados em ZIP e oferece compartilhamento conjunto onde o navegador aceita. Testar no iPhone pelo botão de compartilhar ou por Arquivos › selecionar JPG e MOV › Compartilhar › Salvar 2 Itens. Confirmar o selo LIVE e o movimento em Ajustes › Imagem de Fundo.
