🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Medidor de Cores

O Medidor de Cores Digital do macOS: a cor dos pixels sob o ponteiro, ampliados, em RGB, porcentagem, hexadecimal ou 16 bits.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Medidor de Cores](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/medidor-cores.webp)

## O que faz

- Janela pequena, sempre na frente, com a lupa dos pixels sob o ponteiro e o quadro da abertura
- Abertura de 1 a 31 pixels: a cor é a média dos pixels dentro dela
- Mostrar como Decimal (0–255), Porcentagem, Hexadecimal ou 16 bits (0–65535); valores nativos, sRGB ou Display P3
- Travar Posição, Travar X e Travar Y; travado, as setas movem o ponto pixel a pixel
- Copiar a cor como texto (no formato escolhido ou #RRGGBB) ou como imagem; salvar a lupa em PNG
- Leve: lê só o quadradinho sob o ponteiro, e quase nada com ele parado; vários monitores e HiDPI

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘L | travar posição |
| ⌘X / ⌘Y | travar X / travar Y |
| ← → ↑ ↓ | mover o ponto travado (⇧: 10 px) |
| ⇧⌘C | copiar cor como texto |
| ⌥⌘C | copiar cor como imagem |
| ⇧⌘H | mostrar cor como hexadecimal |
| ⇧⌘S | salvar como imagem |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

