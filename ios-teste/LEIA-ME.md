# Farol Teste — app de teste de Live Photo (iPhone)

Objetivo: descobrir que tipo de arquivo o iOS aceita como **papel de parede animado**.
Live Photos da câmera passam; Live Photos convertidas de vídeo dão "Movimento incompatível".
Diferença encontrada no `.MOV`: a câmera grava trilhas de dados extras
(`live-photo-info` quadro a quadro, `video-orientation`, `still-image-transform`...);
conversores gravam só `still-image-time`.

O app tem 3 botões:
1. **Farol com as trilhas da câmera** — nosso vídeo montado sobre o `.MOV` de uma Live Photo da câmera (`tools/livephoto_transplant.py`).
2. **Farol simples** — mesmo vídeo, só com `still-image-time` (como um conversor). Comparação.
3. **Escolher foto + vídeo nos Arquivos** — para testar novos pares sem recompilar.

## Como instalar (Windows, grátis, sem Mac)
1. Baixe o `FarolTeste.ipa` em **Releases › farol-teste** deste repositório.
2. Instale o **iTunes** (versão do site da Apple, não a da Microsoft Store) e o **Sideloadly** (sideloadly.io).
3. Ligue o iPhone no PC pelo cabo e toque em **Confiar** no iPhone.
4. No Sideloadly: arraste o `.ipa`, coloque seu e-mail da conta Apple e clique em **Start** (ele pede a senha da conta Apple).
5. No iPhone: **Ajustes › Geral › VPN e Gerenciamento de Dispositivo** › toque no seu e-mail › **Confiar**.
6. iOS 16 ou mais novo: **Ajustes › Privacidade e Segurança › Modo de Desenvolvedor** › ligar (o iPhone reinicia).

Com conta Apple grátis o app vale 7 dias; depois é só repetir o passo 4.

## Como testar
Abra o Farol Teste › botão 1 › permita acesso ao Fotos › no Fotos, abra a Live Photo › Compartilhar ›
Usar como Imagem de Fundo › confira o botão de Live Photo › **Adicionar**. Repita com o botão 2.
