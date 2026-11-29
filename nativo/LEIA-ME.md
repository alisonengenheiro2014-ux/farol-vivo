# Farol Alto no iPhone

O app nativo empacota o editor da raiz com o Capacitor. O botão **Salvar Live Photo no Fotos** gera um clipe de 2 s e salva a imagem e o vídeo como um único item no Fotos via PhotoKit.

## Executar em um iPhone

Use um Mac com Xcode 26 ou mais recente, Node.js 22 ou mais recente e um iPhone com iOS 17 ou mais recente.

```sh
cd nativo
npm ci
npm run sync:ios
npm run open:ios
```

No Xcode, selecione o target **App**, escolha a equipe em **Signing & Capabilities** e execute no iPhone conectado. Se o identificador padrão estiver indisponível para a equipe de teste, troque o **Bundle Identifier** no Xcode. Depois de editar o editor, rode `npm run sync:ios` antes de compilar novamente.

1. No Farol Alto, selecione o BMW M4. Em **Salvar**, toque em **Salvar Live Photo no Fotos** e permita adicionar ao Fotos.
2. Confira se o Fotos exibe um item com o selo **LIVE** e reproduz o acendimento. Repita com o Audi Estúdio.
3. Em **Ajustes › Imagem de Fundo**, adicione a Live Photo. Confira se o controle de movimento fica disponível e ligado.
4. Bloqueie e desperte a tela duas vezes. O farol precisa aparecer apagado e acender com a tela ainda bloqueada. Registre modelo, versão do iOS e qualquer mensagem exibida.

Se o Fotos reconhecer o item, mas o seletor recusar o movimento, registre a mensagem do seletor e o modelo do iPhone. Os dois testes medem coisas diferentes.
