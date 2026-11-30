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

## Resultados dos testes (29/11/2026, iPhone 18 Pro Max, iOS 27.3)
Salvar por app (PHAssetCreationRequest .photo + .pairedVideo) **funciona**: uma Live Photo da câmera
salva pelo app continua aceita como papel de parede. O que decide é o conteúdo dos arquivos:

| Teste | Resultado | Conclusão |
|---|---|---|
| Foto da câmera + nosso vídeo (T2) | passa | o vídeo não era o problema |
| Nossa foto JPG + vídeo da câmera (T3) | falha | a foto era o problema |
| Foto JPG pequena/em pé, com ou sem metadados da câmera (F1, F2) | falha | metadados não bastam |
| Foto 4032×3024 **gravada deitada + Orientation 6** (G1) | passa | **a foto tem que ser gravada como a câmera grava** |
| Foto 3024×4032 gravada em pé (G2) | falha | |
| Trilha live-photo-info da câmera sem mexer | passa, mas o carro **sacode** | a trilha traz o tremido da mão |
| Trilha live-photo-info com todos os quadros iguais (J1/K3) | passa, sem sacudir | |
| Foto principal no início (0,2 s, farol apagado) (K1) | falha | foto principal tem que ficar no fim |
| **Farol apagado até 1,7 s, acende em ~0,4 s, foto principal acesa em 2,2 s (L1)** | **passa e o farol acende na tela** | **receita** |
| Mesmo, acendendo em 0,25 s (L2) | falha | acendimento rápido demais é recusado |
| L1 com vídeo **sem** as trilhas da câmera (M1, M3) | falha | **o vídeo precisa das trilhas** (live-photo-info etc.) |
| L1 com foto **sem** metadados da câmera, só ContentIdentifier (M2) | passa | **a foto só precisa estar gravada deitada + Orientation 6** |

**Receita final:** vídeo HEVC 1920×1440 gravado deitado (rotação 90°) com as trilhas de metadados
de uma Live Photo da câmera (live-photo-info constante, still-image-time + transform identidade);
foto JPEG 4032×3024 gravada deitada com Orientation 6 e o ContentIdentifier; farol apagado até 1,7 s,
acendendo em ~0,4 s, foto principal acesa em 2,2 s; imagem 9:16 no centro com laterais desfocadas.

Enquadramento: a tela corta as laterais da foto 3:4; a imagem 9:16 inteira vai no centro e as laterais
são preenchidas com o próprio fundo desfocado (I1).

Ferramentas: `tools/livephoto_transplant.py` (monta o vídeo sobre um .MOV de Live Photo da câmera),
`tools/livephoto_flatten_motion.py` (deixa a trilha live-photo-info constante).

## Lapidação do tempo (30/11/2026)
- O iPhone mostra só um trecho curto que **termina na foto principal**: mover farol e foto juntos não muda nada (R0/R2/R4, S1/S2).
- Molde antigo (73 quadros da câmera) tem "buracos" no final: empurrar o farol para lá deixa o acendimento espremido (P12/P13/Q2).
- **Liga-de-uma-vez ("clique") é melhor que acendimento gradual**; a curva do Audi com fade real (S4/S5) foi a pior.
- **Padrão atual = P10**: farol apagado, liga de uma vez ~0,2 s antes da foto principal (a animação base do app acende num único quadro); foto principal com o farol aceso.
  No molde uniforme (`tools/livephoto_build.py`) equivale ao R0: 79 quadros a 30/s, liga no quadro ~68, foto principal no quadro 74.
