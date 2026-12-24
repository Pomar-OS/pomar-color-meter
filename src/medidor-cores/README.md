# Medidor de Cores

O Medidor de Cores Digital do macOS para o Pomar OS (`macbook-medidor-cores`, PyQt5). Nome visível pela chave de
marca `medidorcores` (Pomar: "Medidor de Cores"; Apple: "Medidor de Cores Digital").

- Janela pequena, sempre na frente: lupa com os pixels sob o ponteiro, quadro da abertura e mira; o deslizante
  embaixo muda o tamanho da abertura (1 a 31 pixels; a cor é a média dos pixels dentro dela).
- Valores R, G, B ao vivo, a posição e a trava. Botão de cima: Exibir valores nativos / sRGB / Display P3 (no
  Linux a tela é tratada como sRGB; o P3 é convertido). Botão de baixo ("Mostrar como"): Decimal (0–255),
  Porcentagem, Hexadecimal, 16 bits (0–65535). Clicar nos valores também abre esse menu.
- Visualizar ▸ Travar Posição (⌘L), Travar X (⌘X ou ⇧⌘X), Travar Y (⌘Y ou ⇧⌘Y); travado, as setas movem o ponto
  (⇧ + seta: 10 px). Manter Abertura Bloqueada: a abertura não muda e a trava volta igual ao reabrir.
- Cor ▸ Copiar Cor como Texto (⇧⌘C), Copiar Cor como Imagem (⌥⌘C), Mostrar Cor como Hexadecimal (⇧⌘H).
  Arquivo ▸ Salvar como Imagem (⇧⌘S): a lupa em PNG. Janela ▸ Manter na Frente.
- Leve: no X11 lê só o quadradinho em volta do ponteiro (XGetImage da janela raiz, por ctypes), ~30 Hz quando o
  ponteiro mexe, 1 leitura por segundo parado; o relógio para com a janela minimizada. Pixels reais da tela: vale
  para vários monitores e escala HiDPI. Sem X11: QScreen.grabWindow como reserva.
- Claro/escuro segue o sistema (`~/.config/macbook-aparencia`). Preferências em `~/.config/macbook-medidor-cores.json`.

Opções (capturas): `--posicao X,Y` (mede um ponto fixo, travado), `--formato decimal|porcentagem|hexadecimal|16bits`,
`--espaco nativo|srgb|p3`, `--abertura N`, `--hex`.

Instalar (root): `bash instalar.sh [usuário]`; remover: `bash instalar.sh --remover`.
Testes: `python3 teste_medidor_cores.py [/usr/local/bin/macbook-medidor-cores]` (offscreen, tela e Área de
Transferência falsas).
