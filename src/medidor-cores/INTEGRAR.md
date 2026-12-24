# Integrar: Medidor de Cores (o Medidor de Cores Digital do macOS)

Tudo está em `scripts/remote/arquivos/medidor-cores/`. Fora desta pasta nada foi alterado. O nome visível vem do
pacote de marca pela chave **`medidorcores`** (proposta abaixo); sem a chave, o app usa "Medidor de Cores".

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Medidor de Cores (o Medidor de Cores Digital): lê só o quadradinho sob o ponteiro (XGetImage), ~30 Hz no máximo
bash "$ARQ/medidor-cores/instalar.sh" "$DESKTOP_USER" || aviso "Medidor de Cores não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/medidor-cores/instalar.sh" --remover || true
```

Sem pacote novo: `python3-pyqt5` e `libx11-6` (já instalados). O `instalar.sh` já roda o `py_compile`.

## 2. Marca (marca/pomar/nomes, marca/apple/nomes, comum/marca.py) — não editei

```
# marca/pomar/nomes
medidorcores=Medidor de Cores
medidorcores.genero=m
medidorcores.en=Color Meter
palavras.medidorcores=conta-gotas;pipeta;digital color meter;
# marca/apple/nomes
medidorcores=Medidor de Cores Digital
medidorcores.genero=m
medidorcores.en=Digital Color Meter
```

Em `comum/marca.py`, `PADRAO`: `'medidorcores': 'Medidor de Cores', 'medidorcores.genero': 'm',
'medidorcores.en': 'Color Meter', 'palavras.medidorcores': 'conta-gotas;pipeta;digital color meter;'`
(o `teste_marca.py` confere PADRAO = marca/pomar/nomes). O `.desktop` já tem `X-Pomar-Nome=medidorcores`, então o
`aplicar-marca.sh` reescreve o `Name=` (na marca apple: "Medidor de Cores Digital"). Se quiser também o inglês e as
palavras pela marca, acrescentar ao `.desktop`: `X-Pomar-Name[en]={medidorcores.en}` e
`X-Pomar-Keywords=cor;cores;rgb;hexadecimal;pixel;{palavras.medidorcores}`.

## 3. Apps (macos/launchpad.py) — não editei

No Mac ele fica em Utilitários. Em `MAPA`: `'macbook-medidor-cores.desktop': UTILITARIOS,` (junto de
`'macbook-captura.desktop': UTILITARIOS`). Não vai para a Dock.

## 4. Testes (85-testes.sh)

```bash
teste_app "Medidor de Cores"     medidor-cores/teste_medidor_cores.py /usr/local/bin/macbook-medidor-cores
```

23 casos, offscreen, HOME falso, tela falsa (imagem 400×300) e Área de Transferência falsa: formatos (arredondamento
meio-para-cima, porcentagem com vírgula, hexadecimal, 16 bits = v×257), sRGB → Display P3, grade da lupa, média da
abertura (fora da tela não conta), leitura só quando o ponteiro mexe e o relógio que desacelera parado, travas
(posição, X, Y, setas), Manter Abertura Bloqueada (lembrada ao reabrir), copiar texto/imagem, salvar PNG, menus e
atalhos, preferências, claro/escuro, nome pela marca.

Checagem:

```bash
chk "Medidor de Cores nos Apps"  "test -f /usr/local/share/applications/macbook-medidor-cores.desktop"
```

Capturas (mede um ponto fixo para a imagem não depender de onde está o ponteiro):

```bash
  app 53-medidor-cores           macbook-medidor-cores --posicao 400,300 --abertura 3
```

(Na VM tirei com uma janela colorida atrás; ver o relatório. Para as páginas: `docs/imagens/medidor-cores.png` e
`docs/imagens/medidor-cores-escuro.png`.)

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Medidor de Cores próprio (`macbook-medidor-cores`, PyQt5) no lugar de conta-gotas do KDE/GNOME (KColorChooser, gpick) | O Medidor de Cores Digital do Mac: lupa com abertura, valores ao vivo, travas de posição/X/Y, copiar como texto/imagem; nenhum do Linux tem esse visual e uso |
| 2026-12-24 | Leitura pela libX11 (ctypes): XQueryPointer + XGetImage só do quadradinho (11 a 43 px) da janela raiz | Muito mais leve que capturar a tela; pixels reais em qualquer monitor e escala HiDPI. ~30 Hz com o ponteiro mexendo, 150 ms entre consultas e 1 leitura/s parado, nada minimizado. VM: ~0,4% de CPU parado, ~5% mexendo sem parar |
| 2026-12-24 | "Valores nativos" = sRGB; Display P3 convertido (matriz sRGB→P3, D65) | O X11 não informa o perfil da tela; tratamos como sRGB e dizemos isso na dica do botão |
| 2026-12-24 | Travar X/Y em ⌘X/⌘Y (como no Mac), com ⇧⌘X/⇧⌘Y como alternativas | O app não tem campos de texto, então ⌘X/⌘Y não conflitam com Recortar/Refazer |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-color-meter', nome='Medidor de Cores', en='Color Meter', pagina='medidor-cores',
         papel='Medidor de Cores Digital', papel_en='Digital Color Meter-like colour picker',
         fontes=['medidor-cores'], bin='macbook-medidor-cores',
         imagens=['medidor-cores', 'medidor-cores-escuro'],
         resumo='O Medidor de Cores Digital do macOS: a cor dos pixels sob o ponteiro, ampliados, em RGB, porcentagem, hexadecimal ou 16 bits.',
         resumo_en='The macOS Digital Color Meter: the colour of the pixels under the pointer, magnified, as RGB, percentage, hexadecimal or 16-bit.',
         itens=['Janela pequena, sempre na frente, com a lupa dos pixels sob o ponteiro e o quadro da abertura',
                'Abertura de 1 a 31 pixels: a cor é a média dos pixels dentro dela',
                'Mostrar como Decimal (0–255), Porcentagem, Hexadecimal ou 16 bits (0–65535); valores nativos, sRGB ou Display P3',
                'Travar Posição, Travar X e Travar Y; travado, as setas movem o ponto pixel a pixel',
                'Copiar a cor como texto (no formato escolhido ou #RRGGBB) ou como imagem; salvar a lupa em PNG',
                'Leve: lê só o quadradinho sob o ponteiro, e quase nada com ele parado; vários monitores e HiDPI'],
         itens_en=['Small always-on-top window with a magnifier of the pixels under the pointer and the aperture box',
                   'Aperture from 1 to 31 pixels: the colour is the average of the pixels inside it',
                   'Show as Decimal (0–255), Percentage, Hexadecimal or 16-bit (0–65535); native values, sRGB or Display P3',
                   'Lock Position, Lock X and Lock Y; while locked, the arrow keys move the point pixel by pixel',
                   'Copy the colour as text (in the chosen format or #RRGGBB) or as an image; save the magnifier as PNG',
                   'Light: reads only the small square under the pointer, and almost nothing while it is still; multiple monitors and HiDPI'],
         atalhos=[('⌘L', 'travar posição', 'lock position'), ('⌘X / ⌘Y', 'travar X / travar Y', 'lock X / lock Y'),
                  ('← → ↑ ↓', 'mover o ponto travado (⇧: 10 px)', 'move the locked point (⇧: 10 px)'),
                  ('⇧⌘C', 'copiar cor como texto', 'copy colour as text'),
                  ('⌥⌘C', 'copiar cor como imagem', 'copy colour as image'),
                  ('⇧⌘H', 'mostrar cor como hexadecimal', 'show colour as hexadecimal'),
                  ('⇧⌘S', 'salvar como imagem', 'save as image')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Medidor de Cores Digital → Medidor de Cores (`macbook-medidor-cores`) | Digital Color Meter → Medidor de Cores (`macbook-medidor-cores`) |
| Medidor de Cores Digital ▸ Visualizar ▸ Mostrar Valores → Visualizar ▸ Mostrar como (ou o botão embaixo dos valores) | Digital Color Meter ▸ View ▸ Display Values → Visualizar ▸ Mostrar como (or the button under the values) |
| Medidor de Cores Digital ▸ Exibir valores nativos / em sRGB / em Display P3 → os mesmos (a tela do Linux é tratada como sRGB) | Digital Color Meter ▸ Display native values / in sRGB / in Display P3 → the same (the Linux screen is treated as sRGB) |
| Visualizar ▸ Travar Posição / Travar X / Travar Y → os mesmos (⌘L / ⌘X / ⌘Y) | View ▸ Lock Position / Lock X / Lock Y → the same (⌘L / ⌘X / ⌘Y) |
| Cor ▸ Copiar Cor como Texto / como Imagem → os mesmos (⇧⌘C / ⌥⌘C) | Color ▸ Copy Color as Text / as Image → the same (⇧⌘C / ⌥⌘C) |
| Arquivo ▸ Salvar como Imagem → o mesmo (⇧⌘S, PNG) | File ▸ Save as Image → the same (⇧⌘S, PNG) |

## 7. Capturas da VM

Tiradas sobre uma janela colorida de teste (escalas do arco-íris com quadradinhos brancos):
claro (Display P3, porcentagem, #hex) e escuro (16 bits, abertura 3, posição travada por ⌘L). Os arquivos estão
no relatório do agente; copiar para `docs/imagens/medidor-cores.png` e `medidor-cores-escuro.png`.
