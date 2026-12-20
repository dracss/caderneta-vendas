# Caderneta de Vendas

Aplicativo Android para quem vende por conta própria (roupas, cosméticos, joias, perfumes, bijuterias) e precisa controlar quem comprou, quanto deve e quando vence cada parcela. Funciona sem internet. Os dados ficam no próprio celular.

## O que o app faz

- Cadastro de clientes com telefone, endereço e observações. A lista mostra o saldo de cada um e marca em vermelho quem tem parcela atrasada.
- Venda com vários produtos, quantidade, categoria e desconto. Pagamento à vista ou parcelado (fiado), com entrada opcional e de 1 a 24 parcelas mensais. As datas de vencimento podem ser trocadas uma a uma no calendário. A prévia das parcelas aparece antes de salvar.
- Baixa de parcela com valor total ou parcial, data (escolhida no calendário) e meio de pagamento. Dá para desfazer um pagamento lançado por engano e mudar o vencimento de uma parcela.
- Recebimento de qualquer valor: na tela do cliente, "Receber pagamento" aceita um valor livre e abate das parcelas mais antigas para as mais novas, mesmo que sejam de compras diferentes. Na baixa de uma parcela, o que passar do valor dela vai para as próximas.
- Recibo e cobrança pelo WhatsApp: o app abre a conversa do cliente com a mensagem pronta (parcelas em aberto, total e chave Pix).
- Cupom de venda com a sua logo, nome da loja, itens, parcelas e Pix. Sai em PDF (página estreita, tipo bobina), como imagem ou como texto, à escolha.
- Relatórios: geral (a receber, em atraso, vendas e recebimentos dos últimos 6 meses, maiores devedores), contas a receber, extrato por cliente, vendas por período (com totais por categoria e maiores compradores) e recebimentos por período (separados por meio de pagamento). Cada relatório pode ser enviado em PDF (folha A4 com a logo e número de página), como imagem ou como texto.
- Planilhas CSV de vendas, parcelas e clientes, que abrem no Excel ou no Google Planilhas.
- Backup em um arquivo .zip (dados e logo), para guardar no Drive ou trocar de celular.

## Personalização (dentro do app)

Em Configurações a vendedora define o nome da loja, o próprio nome, telefone, Instagram ou endereço, chave Pix, a mensagem do fim do cupom, a logo (escolhida da galeria), a cor do aplicativo (12 opções) e as listas de categorias e meios de pagamento.

O ícone que aparece na tela inicial do celular vem do arquivo `data/icon.png` (PNG quadrado, 512 x 512). Para usar a logo da cliente como ícone, troque esse arquivo antes de gerar o APK. O nome do ícone é o `title` no `buildozer.spec`.

## Como gerar o APK (pelo GitHub, de graça)

A compilação para Android baixa o SDK do Google e leva uns 25 minutos. O GitHub faz isso nos servidores dele.

1. Crie uma conta em github.com, se ainda não tiver.
2. Clique em "New repository", dê o nome `caderneta-vendas`, marque "Public" e crie.
3. Na página do repositório vazio, clique em "uploading an existing file" e arraste todo o conteúdo desta pasta (os arquivos `main.py`, `db.py`, `buildozer.spec` e as pastas `data` e `androidstorage4kivy`). Clique em "Commit changes".
4. A pasta `.github` costuma ficar oculta no computador. Se ela não subir, crie o arquivo pelo site: "Add file" > "Create new file", digite o nome `.github/workflows/gerar-apk.yml`, cole o conteúdo do arquivo de mesmo nome desta pasta e confirme.
5. Abra a aba "Actions". A compilação começa sozinha a cada envio (ou clique em "Gerar APK" > "Run workflow"). Espere ficar verde.
6. Abra a seção "Releases" na página inicial do repositório. Lá estará o arquivo `CadernetaDeVendas.apk`, com link fixo que pode ser aberto direto no navegador do celular.

Se a compilação ficar vermelha, abra o passo que falhou, copie as últimas linhas do log e me mande.

## Como instalar no celular

1. Abra o link do Release no celular e baixe o `CadernetaDeVendas.apk`.
2. Toque no arquivo baixado. O Android vai pedir para permitir "instalar apps desconhecidos" para o navegador ou o app Arquivos. Permita e volte.
3. Toque em "Instalar". O Play Protect pode avisar que o app não é conhecido; escolha "Instalar mesmo assim".

Para atualizar, instale o APK novo por cima. Os dados continuam lá, desde que o `package.domain` e o `package.name` do `buildozer.spec` não mudem.

## Estrutura

- `main.py`: telas e integração com o Android (logo, compartilhar, WhatsApp, backup).
- `pdfmini.py` e `documentos.py`: geração dos PDFs em Python puro, sem biblioteca externa.
- `db.py`: banco SQLite, cálculo de parcelas, relatórios e planilhas. Valores guardados em centavos.
- `androidstorage4kivy/`: biblioteca (licença MIT) para escolher arquivos e compartilhar no Android.
- `buildozer.spec`: configuração do APK (nome, ícone, versões do Android).
- `.github/workflows/gerar-apk.yml`: compilação automática no GitHub.

Funciona em Android 7 ou mais novo, em celulares de 32 e 64 bits.
