#!/usr/bin/env python3
"""Testes do Medidor de Cores, sem tela (offscreen), com HOME falso, tela falsa e Área de Transferência falsa.
Uso: python3 teste_medidor_cores.py [caminho/do/medidor_cores]     SO=trecho filtra os casos."""
import os
import shutil
import sys
import tempfile
import traceback
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['LANG'] = 'pt_BR.UTF-8'
os.environ['MACBOOK_APARENCIA'] = 'claro'
os.environ['MARCA'] = 'pomar'
BASE = Path(tempfile.mkdtemp(prefix='teste-medidor-cores-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_DATA_HOME'] = str(BASE / 'dados')
AQUI = Path(__file__).resolve().parent
ALVO = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'medidor_cores.py')
sys.path.insert(0, str(AQUI.parent / 'comum'))

_carga = SourceFileLoader('medidor_cores', str(ALVO))
M = module_from_spec(spec_from_loader('medidor_cores', _carga))
_carga.exec_module(M)

from PyQt5.QtGui import QColor, QImage, QPainter   # noqa: E402
from PyQt5.QtWidgets import QApplication           # noqa: E402

casos = []


def caso(f):
    casos.append(f)
    return f


def igual(a, b):
    assert a == b, f'esperado {b!r}, veio {a!r}'


_app = None


def app():
    global _app
    _app = QApplication.instance() or QApplication(['teste'])
    return _app


class TelaFalsa:
    """Uma 'tela' 400×300: quadrantes coloridos, uma faixa de cinza e um pixel marcado. Conta as capturas."""

    def __init__(self):
        self.img = QImage(400, 300, QImage.Format_RGB32)
        self.img.fill(QColor(0, 0, 0))
        p = QPainter(self.img)
        p.fillRect(0, 0, 200, 150, QColor(255, 0, 0))
        p.fillRect(200, 0, 200, 150, QColor(0, 255, 0))
        p.fillRect(0, 150, 200, 150, QColor(0, 0, 255))
        p.fillRect(200, 150, 200, 150, QColor(255, 255, 255))
        p.end()
        self.img.setPixel(50, 50, QColor(128, 64, 32).rgb())
        self.pt = (50, 50)
        self.capturas = 0

    def ponteiro(self):
        return self.pt

    def capturar(self, x, y, g):
        self.capturas += 1
        r = QImage(g, g, QImage.Format_ARGB32)
        r.fill(0)                                  # transparente: fora da tela
        for j in range(g):
            for i in range(g):
                sx, sy = x - g // 2 + i, y - g // 2 + j
                if 0 <= sx < 400 and 0 <= sy < 300:
                    r.setPixel(i, j, self.img.pixel(sx, sy) | 0xFF000000)
        return r


class AreaFalsa:
    def __init__(self):
        self.texto, self.imagem = None, None

    def setText(self, t):
        self.texto = t

    def setImage(self, im):
        self.imagem = im


def janela(limpo=True, **kw):
    """Janela nova com tela e Área de Transferência falsas; limpo=False mantém a configuração da anterior."""
    app()
    if limpo and os.path.exists(M.CONFIG):
        os.remove(M.CONFIG)
    tela, area = TelaFalsa(), AreaFalsa()
    j = M.Medidor(fonte=tela, area=area, **kw)
    return j, tela, area


# ---------------------------------------------------------------- formatos

@caso
def decimal_e_arredondamento():
    igual(M.valores((0, 0.5, 1), 'decimal'), ['0', '128', '255'])     # 127,5 → 128 (meio para cima)
    igual(M.valores(M.de_255((128, 64, 32)), 'decimal'), ['128', '64', '32'])
    igual(M.valor(127.49 / 255, 'decimal'), '127')
    igual(M.valor(254.5 / 255, 'decimal'), '255')


@caso
def porcentagem_com_virgula():
    igual(M.valores(M.de_255((128, 255, 0)), 'porcentagem'), ['50,2%', '100,0%', '0,0%'])
    igual(M.valor(1 / 255, 'porcentagem'), '0,4%')
    igual(M.valor(0.12345, 'porcentagem'), '12,3%')
    igual(M.valor(0.12355, 'porcentagem'), '12,4%')     # meio para cima, não o do banqueiro


@caso
def hexadecimal():
    igual(M.valores(M.de_255((255, 128, 0)), 'hexadecimal'), ['FF', '80', '00'])
    igual(M.hexa(M.de_255((10, 11, 255))), '#0A0BFF')
    igual(M.valor(0.5, 'hexadecimal'), '80')            # 127,5 → 128 = 0x80


@caso
def dezesseis_bits():
    igual(M.valores(M.de_255((255, 128, 0)), '16bits'), ['65535', '32896', '0'])   # v × 257
    for v in (1, 17, 99, 200, 254):
        igual(M.valor(v / 255, '16bits'), str(v * 257))
    igual(M.valor(0.5, '16bits'), '32768')               # 32767,5 → 32768


@caso
def texto_para_copiar():
    rgb = M.de_255((255, 128, 0))
    igual(M.texto_cor(rgb, 'decimal'), '255, 128, 0')
    igual(M.texto_cor(rgb, 'porcentagem'), '100,0%, 50,2%, 0,0%')
    igual(M.texto_cor(rgb, '16bits'), '65535, 32896, 0')
    igual(M.texto_cor(rgb, 'hexadecimal'), '#FF8000')
    igual(M.texto_cor(rgb, 'decimal', como_hex=True), '#FF8000')


@caso
def espacos_de_cor():
    rgb = M.de_255((12, 200, 99))
    igual(M.converter(rgb, 'nativo'), rgb)
    igual(M.converter(rgb, 'srgb'), rgb)                 # no Linux a tela é sRGB
    p3 = M.converter((1, 0, 0), 'p3')                    # vermelho sRGB em Display P3 ≈ (0,917; 0,200; 0,139)
    igual(M.valores(p3, 'decimal'), ['234', '51', '35'])
    igual(M.valores(M.converter((1, 1, 1), 'p3'), 'decimal'), ['255', '255', '255'])
    igual(M.valores(M.converter((0, 0, 0), 'p3'), 'decimal'), ['0', '0', '0'])
    cinza = M.converter((0.5, 0.5, 0.5), 'p3')           # cinza continua cinza (mesmo branco D65)
    assert max(cinza) - min(cinza) < 1e-4, cinza


# ---------------------------------------------------------------- amostragem

@caso
def grade_da_lupa():
    for a in range(1, M.ABERTURA_MAX + 1, 2):
        cel, g = M.grade_para(a, M.Lupa.LADO)
        assert g % 2 == 1 and g * cel >= M.Lupa.LADO and g >= a + 2, (a, cel, g)
    igual(M.grade_para(1, 168)[0], 15)                   # abertura mínima: pixels bem grandes
    assert M.grade_para(31, 168)[0] < 6


@caso
def media_da_abertura():
    t = TelaFalsa()
    igual(M.media(t.capturar(50, 50, 13), 1), (128.0, 64.0, 32.0))      # só o pixel do ponteiro
    m = M.media(t.capturar(50, 50, 13), 3)                                # 8 vermelhos + o marcado
    igual(tuple(round(v, 3) for v in m), (round((8 * 255 + 128) / 9, 3), round(64 / 9, 3), round(32 / 9, 3)))
    igual(M.media(t.capturar(200, 150, 13), 1), (255.0, 255.0, 255.0))
    m = M.media(t.capturar(200, 150, 13), 3)        # 4 quadrantes: 3 vermelho/verde/azul... média por canal
    assert all(0 < v < 255 for v in m), m


@caso
def fora_da_tela_nao_conta():
    t = TelaFalsa()
    m = M.media(t.capturar(0, 0, 13), 5)            # canto: só 3×3 pixels de 5×5 existem (todos vermelhos)
    igual(m, (255.0, 0.0, 0.0))
    igual(M.media(t.capturar(-50, -50, 13), 3), None)


@caso
def janela_le_e_mostra():
    j, tela, _ = janela()
    assert j.ler(forcar=True)
    igual(j.rgb255, (128.0, 64.0, 32.0))
    igual(j.valores.vals, ['128', '64', '32'])
    igual(j.valores.linha_posicao(), '(50, 50)')
    tela.pt = (300, 50)
    assert j.ler()
    igual(j.valores.vals, ['0', '255', '0'])
    j.close()


@caso
def parado_nao_captura_toda_hora():
    j, tela, _ = janela()
    j.ler(forcar=True)
    n = tela.capturas
    for _ in range(20):                              # ponteiro parado: nada de capturas novas (antes de 1 s)
        assert not j.ler()
    igual(tela.capturas, n)
    j._ultima -= M.PARADO + 0.1                      # passou 1 s: confere de novo
    assert j.ler()
    tela.pt = (51, 50)
    assert j.ler()
    igual(tela.capturas, n + 2)
    j._mexeu -= 1                                    # parado há mais de 0,5 s: o relógio desacelera
    j.ler()
    igual(j.timer.interval(), M.INTERVALO_PARADO)
    tela.pt = (52, 50)
    j.ler()
    igual(j.timer.interval(), M.INTERVALO)
    j.close()


@caso
def abertura_muda_a_media():
    j, tela, _ = janela()
    tela.pt = (200, 150)
    j.definir_abertura(1)
    igual(j.rgb255, (255.0, 255.0, 255.0))
    j.definir_abertura(5)
    assert j.rgb255 != (255.0, 255.0, 255.0)
    igual(j.desl.valor, 2)
    j.definir_abertura(4)                            # par vira o ímpar seguinte
    igual(j.abertura, 5)
    j.definir_abertura(99)
    igual(j.abertura, M.ABERTURA_MAX)
    j.desl.definir(0, avisar=True)                   # o deslizante manda
    igual(j.abertura, 1)
    j.close()


# ---------------------------------------------------------------- travas

@caso
def logica_das_travas():
    igual(M.posicao_efetiva((5, 6), 'nenhuma', (1, 2)), (5, 6))
    igual(M.posicao_efetiva((5, 6), 'xy', (1, 2)), (1, 2))
    igual(M.posicao_efetiva((5, 6), 'x', (1, 2)), (1, 6))
    igual(M.posicao_efetiva((5, 6), 'y', (1, 2)), (5, 2))
    igual(M.posicao_efetiva((5, 6), 'xy', None), (5, 6))
    igual(M.alternar_trava('nenhuma', 'xy'), 'xy')
    igual(M.alternar_trava('xy', 'xy'), 'nenhuma')
    igual(M.alternar_trava('x', 'xy'), 'xy')
    igual(M.alternar_trava('nenhuma', 'x'), 'x')
    igual(M.alternar_trava('x', 'y'), 'xy')
    igual(M.alternar_trava('xy', 'x'), 'y')
    igual(M.alternar_trava('y', 'y'), 'nenhuma')


@caso
def travar_posicao_na_janela():
    j, tela, _ = janela()
    j.ler(forcar=True)
    j.a_trava.trigger()                              # ⌘L
    igual(j.trava, 'xy')
    tela.pt = (300, 250)
    j.ler(forcar=True)
    igual(j.pos, (50, 50))
    igual(j.valores.vals, ['128', '64', '32'])
    assert 'Travada' in j.valores.linha_posicao()
    assert j.a_trava.isChecked() and j.a_trava_x.isChecked() and j.a_trava_y.isChecked()
    j.mover_trava(1, 0)                              # seta → move o ponto travado
    igual(j.pos, (51, 50))
    igual(j.valores.vals, ['255', '0', '0'])
    j.a_trava.trigger()
    igual(j.trava, 'nenhuma')
    j.ler(forcar=True)
    igual(j.pos, (300, 250))
    assert not j.mover_trava(1, 0)
    j.close()


@caso
def travar_x_e_y():
    j, tela, _ = janela()
    tela.pt = (100, 100)
    j.ler(forcar=True)
    j.a_trava_x.trigger()
    igual(j.trava, 'x')
    tela.pt = (300, 200)
    j.ler()
    igual(j.pos, (100, 200))                         # coluna fixa, linha segue
    igual(j.valores.vals, ['0', '0', '255'])
    assert 'X travado' in j.valores.linha_posicao()
    j.a_trava_y.trigger()                            # agora as duas, no ponto atual
    igual(j.trava, 'xy')
    tela.pt = (10, 10)
    j.ler()
    igual(j.pos, (100, 200))
    assert j.a_trava.isChecked()
    j.a_trava_x.trigger()                            # solta o X: fica só o Y
    igual(j.trava, 'y')
    j.ler()
    igual(j.pos, (10, 200))
    j.mover_trava(5, 3)                              # com só Y travado, as setas mexem só no Y
    igual(j.travada, (100, 203))
    j.close()


@caso
def manter_abertura_bloqueada():
    j, tela, _ = janela()
    j.definir_abertura(3)
    j.ler(forcar=True)
    j.a_trava.trigger()
    j.a_manter.trigger()
    assert j.manter and not j.desl.isEnabled()
    j.definir_abertura(9)                            # bloqueada: não muda
    igual(j.abertura, 3)
    j.close()
    j2, _, _ = janela(limpo=False)                              # reabre com a trava e a abertura guardadas
    igual((j2.trava, j2.travada, j2.abertura, j2.manter), ('xy', (50, 50), 3, True))
    j2.a_manter.trigger()
    j2.close()
    j3, _, _ = janela(limpo=False)
    igual((j3.trava, j3.manter), ('nenhuma', False))
    j3.close()


# ---------------------------------------------------------------- cor

@caso
def copiar_texto_e_imagem():
    j, tela, area = janela()
    tela.pt = (50, 50)
    j.ler(forcar=True)
    acoes = {a.text(): a for a in j.actions()}
    acoes['Copiar Cor como Texto'].trigger()
    igual(area.texto, '128, 64, 32')
    j.definir_formato('hexadecimal')
    acoes['Copiar Cor como Texto'].trigger()
    igual(area.texto, '#804020')
    j.definir_formato('porcentagem')
    j.a_hex.trigger()                                # Mostrar Cor como Hexadecimal
    igual(j.valores.hex, '#804020')
    acoes['Copiar Cor como Texto'].trigger()
    igual(area.texto, '#804020')
    j.a_hex.trigger()
    acoes['Copiar'].trigger()
    igual(area.texto, '50,2%, 25,1%, 12,5%')
    acoes['Copiar Cor como Imagem'].trigger()
    im = area.imagem
    assert im is not None and im.width() == 128
    igual(QColor(im.pixel(64, 64)).getRgb()[:3], (128, 64, 32))
    j.close()


@caso
def salvar_como_imagem():
    j, tela, _ = janela()
    j.ler(forcar=True)
    destino = str(BASE / 'cor')
    j.escolher_arquivo = lambda sugestao: (setattr(j, '_sug', sugestao), destino)[1]
    r = j.salvar_imagem()
    igual(r, destino + '.png')
    im = QImage(r)
    igual((im.width(), im.height()), (M.Lupa.LADO, M.Lupa.LADO))
    c = QColor(im.pixel(M.Lupa.LADO // 2, M.Lupa.LADO // 2))      # o pixel do meio da lupa
    igual(c.getRgb()[:3], (128, 64, 32))
    assert j._sug.endswith('.png') and os.path.basename(j._sug).startswith('Cor ')
    j.escolher_arquivo = lambda s: ''                # cancelou
    igual(j.salvar_imagem(), None)
    j.close()


# ---------------------------------------------------------------- interface

@caso
def monta_a_interface():
    j, tela, _ = janela()
    igual(j.windowTitle(), 'Medidor de Cores')
    assert j.windowFlags() & M.Qt.WindowStaysOnTopHint
    menus = [a.text() for a in j.menuBar().actions()]
    igual(menus, ['Arquivo', 'Editar', 'Visualizar', 'Cor', 'Janela'])
    atalhos = {a.text(): [s.toString() for s in a.shortcuts()] for a in j.actions()}
    igual(atalhos['Travar Posição'], ['Ctrl+L'])
    assert 'Ctrl+X' in atalhos['Travar X'] and 'Ctrl+Y' in atalhos['Travar Y']
    igual(atalhos['Copiar Cor como Texto'], ['Ctrl+Shift+C'])
    igual(atalhos['Copiar Cor como Imagem'], ['Ctrl+Alt+C'])
    igual(atalhos['Mostrar Cor como Hexadecimal'], ['Ctrl+Shift+H'])
    igual(atalhos['Salvar como Imagem…'], ['Ctrl+Shift+S'])
    vis = next(a.menu() for a in j.menuBar().actions() if a.text() == 'Visualizar')
    subs = {a.text(): [x.text() for x in a.menu().actions()] for a in vis.actions() if a.menu()}
    igual(subs['Mostrar como'], [t for _, t, _ in M.FORMATOS])
    igual(subs['Espaço de Cor'], ['Exibir valores nativos', 'Exibir em sRGB', 'Exibir em Display P3'])
    igual(j.p_espaco.texto(), 'Exibir valores nativos')
    assert 'sRGB' in j.p_espaco.toolTip()
    igual(j.p_formato.texto(), 'Decimal')
    m = j.p_formato.menu()                            # o botão "Mostrar como" escolhe o formato
    next(a for a in m.actions() if a.text() == '16 bits').trigger()
    igual(j.formato, '16bits')
    assert j.a_formatos['16bits'].isChecked()
    m = j.p_espaco.menu()
    next(a for a in m.actions() if a.text() == 'Exibir em Display P3').trigger()
    igual(j.espaco, 'p3')
    j.ler(forcar=True)
    igual(j.valores.vals, [M.valor(c, '16bits') for c in M.converter(M.de_255((128, 64, 32)), 'p3')])
    assert not j.grab().isNull()
    j.close()


@caso
def lembra_as_escolhas():
    j, _, _ = janela()
    j.definir_formato('hexadecimal')
    j.definir_espaco('srgb')
    j.definir_abertura(7)
    j.close()
    j2, _, _ = janela(limpo=False)
    igual((j2.formato, j2.espaco, j2.abertura, j2.desl.valor), ('hexadecimal', 'srgb', 7, 3))
    j2.definir_formato('decimal')
    j2.definir_espaco('nativo')
    j2.definir_abertura(1)
    j2.close()


@caso
def aparencia_clara_e_escura():
    os.environ['MACBOOK_APARENCIA'] = 'claro'
    j, _, _ = janela()
    j.ler(forcar=True)
    assert not j.escuro and j.valores.cores.fundo.lightness() > 200
    assert not j.grab().isNull()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'escuro'
    j, _, _ = janela()
    j.ler(forcar=True)
    assert j.escuro and j.lupa.cores.fundo.lightness() < 60
    assert not j.grab().isNull()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'claro'


@caso
def relogio_so_com_janela_visivel():
    j, _, _ = janela()
    assert not j.timer.isActive()
    j.show()
    assert j.timer.isActive() and j.timer.interval() >= 33        # ~30 Hz no máximo
    j.hide()
    assert not j.timer.isActive()
    j.close()


@caso
def nome_da_marca():
    os.environ['MARCA'] = 'apple'
    import marca
    marca.limpar_cache()
    esperado = marca.nome('medidorcores', 'Medidor de Cores')
    igual(M.nome_app(), esperado)
    os.environ['MARCA'] = 'pomar'
    marca.limpar_cache()
    igual(M.nome_app(), marca.nome('medidorcores', 'Medidor de Cores'))


def main():
    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    medidor de cores: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA medidor de cores: {c.__name__.replace("_", " ")}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Medidor de Cores: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
