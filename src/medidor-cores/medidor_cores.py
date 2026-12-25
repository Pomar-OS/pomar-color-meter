#!/usr/bin/env python3
"""Medidor de Cores: o Medidor de Cores Digital do macOS (Sequoia/Tahoe).

- Janela pequena, sempre na frente: à esquerda, a lupa com os pixels sob o ponteiro e o quadro da abertura;
  embaixo, o controle do tamanho da abertura (a cor é a média dos pixels dentro dela).
- À direita, os valores R, G e B ao vivo, o espaço de cor (Exibir valores nativos / sRGB / Display P3) e o
  formato ("Mostrar como": decimal 0–255, porcentagem, hexadecimal, 16 bits 0–65535).
- Visualizar ▸ Travar Posição (⌘L), Travar X (⌘X) e Travar Y (⌘Y); com a posição travada, as setas movem o ponto
  (⇧ + seta: 10 pixels). Manter Abertura Bloqueada: a trava e a abertura ficam como estão, também ao reabrir.
- Cor ▸ Copiar Cor como Texto (⇧⌘C), Copiar Cor como Imagem (⌥⌘C), Mostrar Cor como Hexadecimal (⇧⌘H);
  Arquivo ▸ Salvar como Imagem (⇧⌘S) grava a lupa em PNG.
No Linux a tela é tratada como sRGB: "valores nativos" = sRGB; Display P3 é convertido a partir dele.
Leitura leve no X11: só o quadradinho em volta do ponteiro (XGetImage), no máximo ~30 vezes por segundo, e quase
nada quando o ponteiro está parado. Funciona com vários monitores e com escala HiDPI (pixels reais da tela).
"""
import ctypes
import ctypes.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(AQUI, '..', 'comum'),):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
try:
    import marca                      # comum/marca.py: nomes da marca ativa
except ImportError:
    marca = None
try:
    import macmenu                    # menus no estilo do Mac (comum/macmenu.py)
except ImportError:
    macmenu = None

from PyQt5.QtCore import QEvent, QFileSystemWatcher, QPoint, QPointF, QRectF, QSize, QTimer, Qt, pyqtSignal  # noqa: E402
from PyQt5.QtGui import (QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QIcon, QImage,          # noqa: E402
                         QKeySequence, QLinearGradient, QPainter, QPainterPath, QPalette, QPen)
from PyQt5.QtWidgets import (QAbstractButton, QAction, QActionGroup, QApplication, QFileDialog,          # noqa: E402
                             QMainWindow, QMenu, QWidget)

__version__ = '1.0.0'
CONFIG = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'macbook-medidor-cores.json')
APARENCIA = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'macbook-aparencia')
AZUL = QColor('#0a84ff')

# formato: (chave, nome no menu, nome curto no botão)
FORMATOS = [('decimal', 'Decimal (0–255)', 'Decimal'),
            ('porcentagem', 'Porcentagem (0–100%)', 'Porcentagem'),
            ('hexadecimal', 'Hexadecimal (00–FF)', 'Hexadecimal'),
            ('16bits', '16 bits (0–65535)', '16 bits')]
CHAVES_FORMATO = [k for k, _, _ in FORMATOS]
ESPACOS = [('nativo', 'Exibir valores nativos'), ('srgb', 'Exibir em sRGB'), ('p3', 'Exibir em Display P3')]
DICA_NATIVO = 'No Linux a tela é tratada como sRGB: os valores nativos são os mesmos do sRGB.'
INTERVALO = 33                        # ms (~30 Hz) com o ponteiro em movimento
PARADO = 1.0                          # s entre leituras com o ponteiro parado (a tela pode mudar embaixo dele)
INTERVALO_PARADO = 150                # ms entre consultas ao ponteiro depois de 0,5 s parado (economiza CPU)
ABERTURA_MAX = 31


def nome_app():
    return marca.nome('medidorcores', 'Medidor de Cores') if marca else 'Medidor de Cores'


# ---------------------------------------------------------------- cores e formatos (sem Qt)

def _arred(x, casas=0):
    """Arredonda meio para cima (0,5 → 1), sem o erro do float (127,99999 → 128)."""
    q = Decimal(1).scaleb(-casas)
    return Decimal(repr(round(x, 9))).quantize(q, rounding=ROUND_HALF_UP)


def _linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gama(c):
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


# sRGB linear → Display P3 linear (mesmo branco D65; a curva de transferência do P3 é a do sRGB)
_SRGB_P3 = ((0.8224621, 0.1775380, 0.0000000),
            (0.0331941, 0.9668058, 0.0000000),
            (0.0170827, 0.0723974, 0.9105199))


def converter(rgb, espaco):
    """rgb em 0..1 (sRGB, que é o que a tela do Linux entrega) → 0..1 no espaço pedido."""
    if espaco != 'p3':
        return tuple(rgb)
    lin = [_linear(c) for c in rgb]
    return tuple(min(1.0, max(0.0, _gama(sum(m * c for m, c in zip(linha, lin))))) for linha in _SRGB_P3)


def _dec_br(d):
    return str(d).replace('.', ',')


def valor(c, formato):
    """Um canal (0..1) no formato: '128', '50,2%', '80', '32896'."""
    if formato == 'porcentagem':
        return _dec_br(_arred(c * 100, 1)) + '%'
    if formato == 'hexadecimal':
        return f'{int(_arred(c * 255)):02X}'
    if formato == '16bits':
        return str(int(_arred(c * 65535)))
    return str(int(_arred(c * 255)))


def valores(rgb, formato):
    return [valor(c, formato) for c in rgb]


def hexa(rgb):
    """'#FF8000' (8 bits por canal)."""
    return '#' + ''.join(valor(c, 'hexadecimal') for c in rgb)


def texto_cor(rgb, formato, como_hex=False):
    """O texto de Copiar Cor como Texto: no formato escolhido (ou #RRGGBB com Mostrar Cor como Hexadecimal)."""
    if como_hex or formato == 'hexadecimal':
        return hexa(rgb)
    return ', '.join(valores(rgb, formato))


def de_255(rgb255):
    return tuple(c / 255 for c in rgb255)


# ---------------------------------------------------------------- posição e trava (sem Qt)

def posicao_efetiva(ponteiro, trava, travada):
    """trava: 'nenhuma' | 'xy' | 'x' | 'y'; travada: a posição guardada quando travou.
    Travar X fixa a coluna (o Y segue o ponteiro); Travar Y fixa a linha."""
    px, py = ponteiro
    if trava == 'nenhuma' or travada is None:
        return (px, py)
    tx, ty = travada
    if trava == 'xy':
        return (tx, ty)
    if trava == 'x':
        return (tx, py)
    return (px, ty)


def alternar_trava(atual, eixo):
    """Liga/desliga uma trava como no Mac: Travar Posição liga as duas; Travar X com Y travado vira as duas, etc."""
    tem = {'nenhuma': set(), 'xy': {'x', 'y'}, 'x': {'x'}, 'y': {'y'}}[atual]
    if eixo == 'xy':
        tem = set() if tem == {'x', 'y'} else {'x', 'y'}
    else:
        tem ^= {eixo}
    return 'xy' if tem == {'x', 'y'} else 'x' if tem == {'x'} else 'y' if tem == {'y'} else 'nenhuma'


def grade_para(abertura, lado):
    """(tamanho de cada pixel na lupa, quantos pixels de lado são lidos) para a abertura e o lado da lupa."""
    cel = max(4, min(15, round(lado / (abertura + 10))))
    g = -(-lado // cel)
    return cel, g + (1 - g % 2)       # ímpar: o pixel do ponteiro fica no meio


def media(img, abertura):
    """Média (0..255) dos pixels dentro da abertura, no centro de uma QImage; pixels fora da tela (alfa 0) não
    contam. Sem pixel válido, None."""
    w, h = img.width(), img.height()
    cx, cy = w // 2, h // 2
    m = abertura // 2
    s = [0, 0, 0]
    n = 0
    for y in range(max(0, cy - m), min(h, cy + m + 1)):
        for x in range(max(0, cx - m), min(w, cx + m + 1)):
            p = img.pixel(x, y)
            if (p >> 24) & 0xFF == 0:
                continue
            s[0] += (p >> 16) & 0xFF
            s[1] += (p >> 8) & 0xFF
            s[2] += p & 0xFF
            n += 1
    return tuple(v / n for v in s) if n else None


# ---------------------------------------------------------------- fontes de pixels

class FonteQt:
    """Reserva (Wayland, sem libX11): QCursor.pos() e QScreen.grabWindow(0, ...) da tela sob o ponteiro."""

    def ponteiro(self):
        p = QCursor.pos()
        scr = QGuiApplication.screenAt(p)
        r = scr.devicePixelRatio() if scr else 1.0
        return (round(p.x() * r), round(p.y() * r))

    def capturar(self, x, y, g):
        """QImage ARGB32 g×g centrada em (x, y); fora das telas: transparente."""
        r = QImage(g, g, QImage.Format_ARGB32)
        r.fill(Qt.transparent)
        x0, y0 = x - g // 2, y - g // 2
        p = QPainter(r)
        for scr in QGuiApplication.screens():
            dpr = scr.devicePixelRatio()
            geo = scr.geometry()
            gx, gy = round(geo.x() * dpr), round(geo.y() * dpr)
            gw, gh = round(geo.width() * dpr), round(geo.height() * dpr)
            ix0, iy0 = max(x0, gx), max(y0, gy)
            ix1, iy1 = min(x0 + g, gx + gw), min(y0 + g, gy + gh)
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            pm = scr.grabWindow(0, round((ix0 - gx) / dpr), round((iy0 - gy) / dpr),
                                max(1, round((ix1 - ix0) / dpr)), max(1, round((iy1 - iy0) / dpr)))
            im = pm.toImage()
            p.drawImage(QRectF(ix0 - x0, iy0 - y0, ix1 - ix0, iy1 - iy0), im)
        p.end()
        return r


class _XImage(ctypes.Structure):
    _fields_ = [('width', ctypes.c_int), ('height', ctypes.c_int), ('xoffset', ctypes.c_int),
                ('format', ctypes.c_int), ('data', ctypes.c_void_p), ('byte_order', ctypes.c_int),
                ('bitmap_unit', ctypes.c_int), ('bitmap_bit_order', ctypes.c_int), ('bitmap_pad', ctypes.c_int),
                ('depth', ctypes.c_int), ('bytes_per_line', ctypes.c_int), ('bits_per_pixel', ctypes.c_int),
                ('red_mask', ctypes.c_ulong), ('green_mask', ctypes.c_ulong), ('blue_mask', ctypes.c_ulong)]


class FonteX11:
    """X11 direto (libX11 por ctypes): XQueryPointer e XGetImage só do quadradinho, em pixels reais da tela (a
    janela raiz cobre todos os monitores, com qualquer escala)."""
    _erro = None

    def __init__(self):
        nome = ctypes.util.find_library('X11') or 'libX11.so.6'
        x = self.x = ctypes.cdll.LoadLibrary(nome)
        vp, ul, ui, i = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_uint, ctypes.c_int
        P = ctypes.POINTER
        x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = vp, [ctypes.c_char_p]
        x.XDefaultRootWindow.restype, x.XDefaultRootWindow.argtypes = ul, [vp]
        x.XQueryPointer.restype = i
        x.XQueryPointer.argtypes = [vp, ul, P(ul), P(ul), P(i), P(i), P(i), P(i), P(ui)]
        x.XGetGeometry.restype = i
        x.XGetGeometry.argtypes = [vp, ul, P(ul), P(i), P(i), P(ui), P(ui), P(ui), P(ui)]
        x.XGetImage.restype = P(_XImage)
        x.XGetImage.argtypes = [vp, ul, i, i, ui, ui, ul, i]
        x.XFree.argtypes = [vp]
        x.XSync.argtypes = [vp, i]
        # um erro do X (área fora da raiz) não pode derrubar o app
        if FonteX11._erro is None:
            FonteX11._erro = ctypes.CFUNCTYPE(i, vp, vp)(lambda d, e: 0)
            x.XSetErrorHandler(FonteX11._erro)
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise OSError('sem conexão com o X')
        self.raiz = x.XDefaultRootWindow(self.d)

    def _tamanho(self):
        r, xx, yy = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_int()
        w, h, b, dp = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
        self.x.XGetGeometry(self.d, self.raiz, r, xx, yy, w, h, b, dp)
        return w.value, h.value

    def ponteiro(self):
        r, f = ctypes.c_ulong(), ctypes.c_ulong()
        rx, ry, wx, wy, m = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_uint()
        self.x.XQueryPointer(self.d, self.raiz, r, f, rx, ry, wx, wy, m)
        return (rx.value, ry.value)

    def capturar(self, x, y, g):
        r = QImage(g, g, QImage.Format_ARGB32)
        r.fill(Qt.transparent)
        W, H = self._tamanho()
        x0, y0 = x - g // 2, y - g // 2
        ix0, iy0, ix1, iy1 = max(0, x0), max(0, y0), min(W, x0 + g), min(H, y0 + g)
        if ix1 <= ix0 or iy1 <= iy0:
            return r
        im = self.x.XGetImage(self.d, self.raiz, ix0, iy0, ix1 - ix0, iy1 - iy0, 0xFFFFFFFF, 2)   # ZPixmap
        if not im:
            return r
        try:
            c = im.contents
            if c.bits_per_pixel != 32 or c.byte_order != 0:
                return r
            dados = ctypes.string_at(c.data, c.bytes_per_line * c.height)
            q = QImage(dados, c.width, c.height, c.bytes_per_line, QImage.Format_RGB32)
            p = QPainter(r)
            p.drawImage(ix0 - x0, iy0 - y0, q)
            p.end()
        finally:
            self.x.XFree(im.contents.data)
            self.x.XFree(im)
        return r


def fonte_padrao():
    if os.environ.get('DISPLAY') and QGuiApplication.platformName() == 'xcb':
        try:
            return FonteX11()
        except (OSError, AttributeError):
            pass
    return FonteQt()


# ---------------------------------------------------------------- aparência

def tema_escuro():
    """MACBOOK_APARENCIA (testes e capturas) > ~/.config/macbook-aparencia > paleta do sistema."""
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


class Cores:
    def __init__(self, escuro):
        self.escuro = escuro
        if escuro:
            self.fundo, self.texto, self.sub = QColor('#262628'), QColor('#f5f5f7'), QColor('#98989d')
            self.botao, self.borda, self.trilho = QColor('#4a4a4d'), QColor(0, 0, 0, 150), QColor('#4b4b4f')
            self.lupa_borda, self.vazio = QColor(255, 255, 255, 40), QColor('#1b1b1d')
        else:
            self.fundo, self.texto, self.sub = QColor('#ececec'), QColor('#1d1d1f'), QColor('#86868b')
            self.botao, self.borda, self.trilho = QColor('#ffffff'), QColor(0, 0, 0, 40), QColor('#d3d3d6')
            self.lupa_borda, self.vazio = QColor(0, 0, 0, 60), QColor('#d8d8db')


def paleta(escuro):
    c = Cores(escuro)
    p = QPalette()
    for papel, cor in ((QPalette.Window, c.fundo), (QPalette.WindowText, c.texto), (QPalette.Text, c.texto),
                       (QPalette.Base, QColor('#1e1e1e') if escuro else QColor('#ffffff')),
                       (QPalette.Button, c.botao), (QPalette.ButtonText, c.texto),
                       (QPalette.Highlight, AZUL), (QPalette.HighlightedText, QColor('#ffffff')),
                       (QPalette.ToolTipBase, QColor('#2c2c2e') if escuro else QColor('#ffffff')),
                       (QPalette.ToolTipText, c.texto)):
        p.setColor(papel, cor)
    p.setColor(QPalette.Disabled, QPalette.WindowText, c.sub)
    p.setColor(QPalette.Disabled, QPalette.Text, c.sub)
    return p


def _fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(px)
    f.setWeight(peso)
    return f


# ---------------------------------------------------------------- componentes desenhados

class Lupa(QWidget):
    """O quadrado ampliado: os pixels lidos (sem suavizar), o quadro da abertura com contorno duplo (aparece em
    qualquer cor) e a mira em volta dele."""
    LADO = 168

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setFixedSize(self.LADO, self.LADO)
        self.img = None
        self.abertura, self.cel = 1, 15
        self.cores = Cores(False)
        self.setToolTip('Pixels sob o ponteiro, ampliados; o quadro é a abertura medida')

    def definir(self, img, abertura, cel):
        self.img, self.abertura, self.cel = img, abertura, cel
        self.update()

    def renderizar(self):
        """A lupa como imagem (para Salvar como Imagem)."""
        im = QImage(self.LADO, self.LADO, QImage.Format_ARGB32)
        im.fill(Qt.transparent)
        p = QPainter(im)
        self._pintar(p, borda=False)
        p.end()
        return im

    def paintEvent(self, _):
        p = QPainter(self)
        self._pintar(p)

    def _pintar(self, p, borda=True):
        L = self.LADO
        caixa = QPainterPath()
        caixa.addRoundedRect(QRectF(0.5, 0.5, L - 1, L - 1), 6, 6)
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipPath(caixa)
        p.fillRect(self.rect(), self.cores.vazio)
        cel = self.cel
        if self.img is not None:
            g = self.img.width()
            desloc = (L - g * cel) / 2          # o pixel do meio fica exatamente no centro
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.setRenderHint(QPainter.Antialiasing, False)
            p.drawImage(QRectF(desloc, desloc, g * cel, g * cel), self.img)
        # abertura: quadro escuro por fora e claro por dentro
        p.setRenderHint(QPainter.Antialiasing, False)
        a = self.abertura * cel
        r = QRectF((L - a) / 2, (L - a) / 2, a, a)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 200), 1))
        p.drawRect(r.adjusted(-2, -2, 1, 1))
        p.setPen(QPen(QColor(255, 255, 255, 235), 1))
        p.drawRect(r.adjusted(-1, -1, 0, 0))
        # mira: quatro traços que saem do quadro em direção às bordas
        c = L / 2
        t = max(10.0, L * 0.12)
        for x1, y1, x2, y2 in ((c, r.top() - 3 - t, c, r.top() - 4), (c, r.bottom() + 4, c, r.bottom() + 3 + t),
                               (r.left() - 3 - t, c, r.left() - 4, c), (r.right() + 4, c, r.right() + 3 + t, c)):
            p.setPen(QPen(QColor(0, 0, 0, 150), 3))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            p.setPen(QPen(QColor(255, 255, 255, 230), 1))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.setClipping(False)
        if borda:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(self.cores.lupa_borda, 1))
            p.drawPath(caixa)


class Deslizante(QWidget):
    """Controle deslizante do macOS: trilho fino e botão redondo branco com sombra; quadradinhos nas pontas."""
    mudou = pyqtSignal(int)

    def __init__(self, minimo, maximo, valor, pai=None):
        super().__init__(pai)
        self.minimo, self.maximo, self.valor = minimo, maximo, valor
        self.cores = Cores(False)
        self.setFixedHeight(22)
        self.setCursor(Qt.ArrowCursor)
        self.setFocusPolicy(Qt.NoFocus)

    def definir(self, v, avisar=False):
        v = max(self.minimo, min(self.maximo, int(v)))
        if v != self.valor:
            self.valor = v
            self.update()
            if avisar:
                self.mudou.emit(v)

    def _trilho(self):
        return QRectF(22, self.height() / 2 - 2, self.width() - 44, 4)

    def _do_x(self, x):
        t = self._trilho()
        f = (x - t.left()) / max(1.0, t.width())
        self.definir(round(self.minimo + f * (self.maximo - self.minimo)), avisar=True)

    def mousePressEvent(self, e):
        if self.isEnabled() and e.button() == Qt.LeftButton:
            self._do_x(e.pos().x())

    def mouseMoveEvent(self, e):
        if self.isEnabled() and e.buttons() & Qt.LeftButton:
            self._do_x(e.pos().x())

    def wheelEvent(self, e):
        if self.isEnabled():
            self.definir(self.valor + (1 if e.angleDelta().y() > 0 else -1), avisar=True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        on = self.isEnabled()
        cy = self.height() / 2
        # pontas: quadrado pequeno e grande (abertura menor / maior)
        p.setPen(QPen(c.sub, 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(5.5, cy - 2.5, 5, 5))
        p.drawRect(QRectF(self.width() - 15.5, cy - 5.5, 11, 11))
        t = self._trilho()
        p.setPen(Qt.NoPen)
        p.setBrush(c.trilho)
        p.drawRoundedRect(t, 2, 2)
        f = (self.valor - self.minimo) / max(1, self.maximo - self.minimo)
        x = t.left() + f * t.width()
        cheio = QRectF(t.left(), t.top(), x - t.left(), t.height())
        p.setBrush(AZUL if on else c.sub)
        p.drawRoundedRect(cheio, 2, 2)
        # botão
        for k, a in ((3.0, 18), (2.0, 26)):
            p.setBrush(QColor(0, 0, 0, a))
            p.drawEllipse(QPointF(x, cy + 0.8), 8 + k / 3, 8 + k / 3)
        p.setBrush(QColor('#ffffff') if not c.escuro else QColor('#e9e9ec'))
        p.setPen(QPen(QColor(0, 0, 0, 35), 0.6))
        p.drawEllipse(QPointF(x, cy), 8, 8)


class Popup(QAbstractButton):
    """Botão de menu do macOS: cápsula com o texto e as setinhas ⌃⌄ num quadradinho azul à direita."""

    def __init__(self, pai=None, compacto=False):
        super().__init__(pai)
        self.compacto = compacto
        self.cores = Cores(False)
        self.opcoes, self.atual, self.ao_escolher = [], None, None
        self.setFixedHeight(22 if not compacto else 20)
        self.setFocusPolicy(Qt.NoFocus)
        self.clicked.connect(self.abrir)

    def definir(self, opcoes, atual, ao_escolher):
        self.opcoes, self.atual, self.ao_escolher = list(opcoes), atual, ao_escolher
        self.update()

    def escolher(self, chave):
        self.atual = chave
        self.update()

    def texto(self):
        return next((t for k, t in self.opcoes if k == self.atual), '')

    def menu(self):
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        for k, t in self.opcoes:
            a = QAction(t, m)
            a.setCheckable(True)
            a.setChecked(k == self.atual)
            a.triggered.connect(lambda _=False, k=k: self.ao_escolher and self.ao_escolher(k))
            m.addAction(a)
        return m

    def abrir(self):
        m = self.menu()
        # como no Mac: o item marcado abre por cima do botão
        marc = next((a for a in m.actions() if a.isChecked()), None)
        pos = self.mapToGlobal(QPoint(0, 0))
        if marc is not None:
            pos -= QPoint(4, m.actionGeometry(marc).top())
        m.exec_(pos)

    def sizeHint(self):
        f = _fonte(12 if not self.compacto else 11)
        return QSize(int(QFontMetricsF(f).horizontalAdvance(self.texto())) + 40, self.height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -1.5)
        if not self.compacto:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 30 if not c.escuro else 80))
            p.drawRoundedRect(r.translated(0, 0.8), 5.5, 5.5)
            fundo = c.botao.darker(108) if self.isDown() else c.botao
            p.setBrush(fundo)
            p.setPen(QPen(c.borda if not c.escuro else QColor(255, 255, 255, 25), 0.6))
            p.drawRoundedRect(r, 5.5, 5.5)
        # setinhas
        s = r.height() - 6 if not self.compacto else 14
        q = QRectF(r.right() - s - 3, r.center().y() - s / 2, s, s)
        if not self.compacto:
            p.setPen(Qt.NoPen)
            g = QLinearGradient(q.topLeft(), q.bottomLeft())
            g.setColorAt(0, AZUL.lighter(112))
            g.setColorAt(1, AZUL)
            p.setBrush(g)
            p.drawRoundedRect(q, 4, 4)
            cor_seta = QColor('white')
        else:
            cor_seta = c.sub
        p.setPen(QPen(cor_seta, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        cx, cy, k = q.center().x(), q.center().y(), s * 0.16
        p.drawPolyline(*(QPointF(cx - k, cy - k * 0.6), QPointF(cx, cy - k * 1.7), QPointF(cx + k, cy - k * 0.6)))
        p.drawPolyline(*(QPointF(cx - k, cy + k * 0.6), QPointF(cx, cy + k * 1.7), QPointF(cx + k, cy + k * 0.6)))
        p.setFont(_fonte(12 if not self.compacto else 11, QFont.Normal))
        p.setPen(c.texto if self.isEnabled() else c.sub)
        tr = QRectF(r.left() + (9 if not self.compacto else 0), r.top(), q.left() - r.left() - 12, r.height())
        al = Qt.AlignVCenter | (Qt.AlignLeft if not self.compacto else Qt.AlignRight)
        p.drawText(tr, al, QFontMetricsF(p.font()).elidedText(self.texto(), Qt.ElideRight, tr.width()))


class Valores(QWidget):
    """R:, G:, B: com os números grandes, a posição (e a trava) e, se ligado, o #RRGGBB."""
    clicado = pyqtSignal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self.cores = Cores(False)
        self.vals, self.pos, self.trava, self.hex = ['—'] * 3, None, 'nenhuma', None
        self.setCursor(Qt.ArrowCursor)
        self.setToolTip('Clique para escolher como mostrar os valores')

    def definir(self, vals, pos, trava, hexa_=None):
        if (vals, pos, trava, hexa_) != (self.vals, self.pos, self.trava, self.hex):
            self.vals, self.pos, self.trava, self.hex = list(vals), pos, trava, hexa_
            self.update()

    def linha_posicao(self):
        if self.pos is None:
            return ''
        t = f'({self.pos[0]}, {self.pos[1]})'
        return t + {'nenhuma': '', 'xy': '  ·  Travada', 'x': '  ·  X travado', 'y': '  ·  Y travado'}[self.trava]

    def mousePressEvent(self, e):
        if e.button() in (Qt.LeftButton, Qt.RightButton):
            self.clicado.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        c = self.cores
        W = self.width()
        rot = _fonte(17, QFont.Medium)
        num = _fonte(21, QFont.Normal)
        y = 2
        for letra, v in zip('RGB', self.vals):
            r = QRectF(0, y, W, 28)
            p.setFont(rot)
            p.setPen(c.sub)
            p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, letra + ':')
            p.setFont(num)
            p.setPen(c.texto)
            p.drawText(r, Qt.AlignRight | Qt.AlignVCenter, v)
            y += 28
        y += 4
        p.setFont(_fonte(11))
        if self.hex:
            p.setPen(c.texto)
            p.drawText(QRectF(0, y, W, 16), Qt.AlignRight | Qt.AlignVCenter, self.hex)
            y += 16
        p.setPen(c.sub)
        p.drawText(QRectF(0, y, W, 16), Qt.AlignRight | Qt.AlignVCenter, self.linha_posicao())


# ---------------------------------------------------------------- janela

class Medidor(QMainWindow):
    def __init__(self, fonte=None, area=None):
        super().__init__(None, Qt.Window | Qt.WindowStaysOnTopHint)
        self.setWindowTitle(nome_app())
        self.fonte = fonte                         # None: escolhida na primeira leitura (X11 ou Qt)
        self.area = area                           # Área de Transferência (os testes passam uma falsa)
        self.cfg = self._ler_cfg()
        self.formato = self.cfg.get('formato') if self.cfg.get('formato') in CHAVES_FORMATO else 'decimal'
        self.espaco = self.cfg.get('espaco') if self.cfg.get('espaco') in dict(ESPACOS) else 'nativo'
        self.abertura = self._abertura_valida(self.cfg.get('abertura', 1))
        self.como_hex = bool(self.cfg.get('hex', False))
        self.manter = bool(self.cfg.get('manter', False))
        self.trava, self.travada = 'nenhuma', None
        if self.manter and self.cfg.get('trava') in ('xy', 'x', 'y') and self.cfg.get('travada'):
            self.trava, self.travada = self.cfg['trava'], tuple(self.cfg['travada'])
        self.ponteiro = None                       # última posição real do ponteiro
        self.pos = None                            # posição medida (com a trava)
        self.img, self.rgb255 = None, None
        self._ultima = 0.0
        self.escuro = None

        central = QWidget()
        central.setObjectName('central')
        self.setCentralWidget(central)
        self.lupa = Lupa(central)
        self.lupa.move(16, 14)
        self.desl = Deslizante(0, ABERTURA_MAX // 2, self.abertura // 2, central)
        self.desl.setGeometry(12, 14 + Lupa.LADO + 8, Lupa.LADO + 8, 22)
        self.desl.setToolTip('Tamanho da abertura')
        self.desl.mudou.connect(lambda v: self.definir_abertura(2 * v + 1))
        xd = 16 + Lupa.LADO + 18
        ld = 380 - xd
        self.p_espaco = Popup(central)
        self.p_espaco.definir(ESPACOS, self.espaco, self.definir_espaco)
        self.p_espaco.setGeometry(xd, 14, ld, 22)
        self.p_espaco.setToolTip(DICA_NATIVO)
        self.valores = Valores(central)
        self.valores.setGeometry(xd + 2, 46, ld - 4, 130)
        self.valores.clicado.connect(lambda: self.p_formato.abrir())
        self.p_formato = Popup(central, compacto=True)
        self.p_formato.definir([(k, t) for k, _, t in FORMATOS], self.formato, self.definir_formato)
        self.p_formato.setGeometry(xd, 14 + Lupa.LADO + 9, ld, 20)
        self.p_formato.setToolTip('Mostrar como')
        self.setFixedSize(380 + 16, 14 + Lupa.LADO + 8 + 22 + 12)

        self._menus()
        self._aplicar_manter()
        self._aparencia()
        if self.cfg.get('pos'):
            x, y = self.cfg['pos']
            if QApplication.screenAt(QPoint(x + 20, y + 20)) is not None:
                self.move(x, y)
        self.timer = QTimer(self)
        self.timer.setInterval(INTERVALO)
        self.timer.timeout.connect(self.ler)
        self.vigia = QFileSystemWatcher(self)
        self._vigiar()
        self.vigia.fileChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia.directoryChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self._mostrar()

    # ---------- configuração
    @staticmethod
    def _abertura_valida(a):
        try:
            a = int(a)
        except (TypeError, ValueError):
            a = 1
        a = max(1, min(ABERTURA_MAX, a))
        return a if a % 2 else a + 1

    def _ler_cfg(self):
        try:
            with open(CONFIG, encoding='utf-8') as f:
                d = json.load(f)
                return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def salvar_cfg(self):
        self.cfg.update(formato=self.formato, espaco=self.espaco, abertura=self.abertura, hex=self.como_hex,
                        manter=self.manter, pos=[self.x(), self.y()],
                        trava=self.trava if self.manter else 'nenhuma',
                        travada=list(self.travada) if (self.manter and self.travada) else None)
        try:
            os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
            with open(CONFIG + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=1)
            os.replace(CONFIG + '.tmp', CONFIG)
        except OSError:
            pass

    # ---------- aparência
    def _vigiar(self):
        for p in (APARENCIA, os.path.dirname(APARENCIA)):
            if os.path.exists(p) and p not in self.vigia.files() + self.vigia.directories():
                self.vigia.addPath(p)

    def _aparencia(self):
        escuro = tema_escuro()
        if escuro == self.escuro:
            return
        self.escuro = escuro
        c = Cores(escuro)
        self.setPalette(paleta(escuro))
        self.centralWidget().setStyleSheet(f'QWidget#central {{ background: {c.fundo.name()}; }}')
        for w in (self.lupa, self.desl, self.p_espaco, self.p_formato, self.valores):
            w.cores = c
            w.update()

    def changeEvent(self, e):
        if e.type() == QEvent.ApplicationPaletteChange and not getattr(self, '_pintando', False):
            self._pintando = True
            esc, self.escuro = self.escuro, None
            self._aparencia() if tema_escuro() != esc else setattr(self, 'escuro', esc)
            self._pintando = False
        elif e.type() == QEvent.WindowStateChange:
            self._mostrar()
        super().changeEvent(e)

    # ---------- leitura
    def _mostrar(self):
        """O relógio só corre com a janela visível e não minimizada."""
        if not hasattr(self, 'timer'):
            return
        if self.isVisible() and not self.isMinimized():
            if not self.timer.isActive():
                self.timer.start()
                self._ultima = 0.0
        else:
            self.timer.stop()

    def showEvent(self, e):
        super().showEvent(e)
        self._mostrar()
        QTimer.singleShot(0, self.ler)

    def hideEvent(self, e):
        super().hideEvent(e)
        self._mostrar()

    def ler(self, forcar=False):
        """Uma volta do relógio: lê o ponteiro (barato) e só captura se a posição mudou, ou de tempos em tempos
        com ele parado. Devolve True se capturou."""
        if self.fonte is None:
            self.fonte = fonte_padrao()
        try:
            self.ponteiro = tuple(self.fonte.ponteiro())
        except Exception:                          # noqa: BLE001 — X fechou, etc.: tenta na próxima
            return False
        pos = posicao_efetiva(self.ponteiro, self.trava, self.travada)
        agora = time.monotonic()
        # ponteiro parado há meio segundo: consulta mais devagar; mexeu: volta aos ~30 Hz
        if self.ponteiro != getattr(self, '_pont_ant', None):
            self._pont_ant, self._mexeu = self.ponteiro, agora
            if self.timer.interval() != INTERVALO:
                self.timer.setInterval(INTERVALO)
        elif agora - getattr(self, '_mexeu', 0) > 0.5 and self.timer.interval() != INTERVALO_PARADO:
            self.timer.setInterval(INTERVALO_PARADO)
        if not forcar and pos == self.pos and agora - self._ultima < PARADO:
            return False
        self.pos, self._ultima = pos, agora
        cel, g = grade_para(self.abertura, Lupa.LADO)
        try:
            self.img = self.fonte.capturar(pos[0], pos[1], g)
        except Exception:                          # noqa: BLE001
            return False
        self.rgb255 = media(self.img, self.abertura)
        self.lupa.definir(self.img, self.abertura, cel)
        self.atualizar()
        return True

    def rgb(self):
        """A cor medida (0..1) no espaço escolhido, ou None."""
        return converter(de_255(self.rgb255), self.espaco) if self.rgb255 else None

    def atualizar(self):
        rgb = self.rgb()
        vals = valores(rgb, self.formato) if rgb else ['—'] * 3
        self.valores.definir(vals, self.pos, self.trava, hexa(rgb) if (rgb and self.como_hex) else None)

    # ---------- opções
    def definir_formato(self, f):
        if f not in CHAVES_FORMATO:
            return
        self.formato = f
        self.p_formato.escolher(f)
        for k, a in self.a_formatos.items():
            a.setChecked(k == f)
        self.atualizar()
        self.salvar_cfg()

    def definir_espaco(self, e):
        if e not in dict(ESPACOS):
            return
        self.espaco = e
        self.p_espaco.escolher(e)
        for k, a in self.a_espacos.items():
            a.setChecked(k == e)
        self.atualizar()
        self.salvar_cfg()

    def definir_abertura(self, a):
        if self.manter:
            return
        a = self._abertura_valida(a)
        self.abertura = a
        self.desl.definir(a // 2)
        self.ler(forcar=True)
        self.salvar_cfg()

    def alternar_trava(self, eixo):
        """eixo: 'xy' (Travar Posição), 'x' ou 'y'. Ao travar, guarda o ponto medido agora."""
        nova = alternar_trava(self.trava, eixo)
        if nova != 'nenhuma':
            if self.trava == 'nenhuma' or self.travada is None:
                p = self.pos or self.ponteiro
                if p is None and self.fonte is not None:
                    p = tuple(self.fonte.ponteiro())
                self.travada = tuple(p) if p else (0, 0)
            else:                                  # a parte que estava solta passa a valer o ponto atual
                self.travada = tuple(self.pos or self.travada)
        else:
            self.travada = None
        self.trava = nova
        self._marcar_travas()
        self.ler(forcar=True)
        if self.manter:
            self.salvar_cfg()

    def travar_em(self, x, y):
        self.trava, self.travada = 'xy', (int(x), int(y))
        self._marcar_travas()
        self.ler(forcar=True)

    def mover_trava(self, dx, dy):
        if self.trava == 'nenhuma' or self.travada is None:
            return False
        x, y = self.travada
        self.travada = (x + (dx if self.trava in ('xy', 'x') else 0), y + (dy if self.trava in ('xy', 'y') else 0))
        self.ler(forcar=True)
        return True

    def _marcar_travas(self):
        if hasattr(self, 'a_trava'):
            self.a_trava.setChecked(self.trava == 'xy')
            self.a_trava_x.setChecked(self.trava in ('xy', 'x'))
            self.a_trava_y.setChecked(self.trava in ('xy', 'y'))

    def alternar_manter(self):
        self.manter = not self.manter
        self._aplicar_manter()
        self.salvar_cfg()

    def _aplicar_manter(self):
        self.a_manter.setChecked(self.manter)
        self.desl.setEnabled(not self.manter)
        self.desl.setToolTip('Tamanho da abertura' + (' (bloqueada)' if self.manter else ''))
        self.desl.update()

    def alternar_hex(self):
        self.como_hex = not self.como_hex
        self.a_hex.setChecked(self.como_hex)
        self.atualizar()
        self.salvar_cfg()

    # ---------- cor
    def _area(self):
        return self.area if self.area is not None else QApplication.clipboard()

    def texto(self):
        rgb = self.rgb()
        return texto_cor(rgb, self.formato, self.como_hex) if rgb else ''

    def copiar_texto(self):
        t = self.texto()
        if t:
            self._area().setText(t)
        return t

    def imagem_cor(self, lado=128):
        """Amostra quadrada da cor (sRGB, como a tela mostra)."""
        im = QImage(lado, lado, QImage.Format_RGB32)
        r, g, b = (int(_arred(c)) for c in self.rgb255)
        im.fill(QColor(r, g, b))
        return im

    def copiar_imagem(self):
        if not self.rgb255:
            return None
        im = self.imagem_cor()
        self._area().setImage(im)
        return im

    def nome_sugerido(self):
        agora = datetime.now()
        return f'Cor {agora:%Y-%m-%d} às {agora:%H.%M.%S}.png'

    def pasta_imagens(self):
        for p in (subprocess_saida(['xdg-user-dir', 'PICTURES']), os.path.expanduser('~/Imagens'),
                  os.path.expanduser('~/Pictures')):
            if p and os.path.isdir(p) and os.path.abspath(p) != os.path.expanduser('~'):
                return p
        return os.path.expanduser('~')

    def escolher_arquivo(self, sugestao):
        """Diálogo Salvar (os testes trocam esta função)."""
        f, _ = QFileDialog.getSaveFileName(self, 'Salvar como Imagem', sugestao, 'Imagem PNG (*.png)')
        return f

    def salvar_imagem(self, caminho=None):
        if self.img is None:
            return None
        caminho = caminho or self.escolher_arquivo(os.path.join(self.pasta_imagens(), self.nome_sugerido()))
        if not caminho:
            return None
        if not caminho.lower().endswith('.png'):
            caminho += '.png'
        return caminho if self.lupa.renderizar().save(caminho, 'PNG') else None

    # ---------- menus
    def _menus(self):
        def acao(menu, nome, atalhos, f, marcavel=False):
            a = QAction(nome, self)
            if atalhos:
                a.setShortcuts([QKeySequence(x) for x in (atalhos if isinstance(atalhos, (list, tuple)) else [atalhos])])
                a.setShortcutContext(Qt.WindowShortcut)
            a.setCheckable(marcavel)
            a.triggered.connect(lambda *_: f())
            menu.addAction(a)
            self.addAction(a)
            return a
        b = self.menuBar()
        m = b.addMenu('Arquivo')
        acao(m, 'Salvar como Imagem…', 'Ctrl+Shift+S', self.salvar_imagem)
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        acao(m, f'Sair do {nome_app()}', 'Ctrl+Q', self.close)
        m = b.addMenu('Editar')
        acao(m, 'Copiar', ['Ctrl+C', 'Ctrl+Insert'], self.copiar_texto)
        m = b.addMenu('Visualizar')
        sub = m.addMenu('Mostrar como')
        g = QActionGroup(self)
        self.a_formatos = {}
        for k, t, _ in FORMATOS:
            a = acao(sub, t, None, lambda k=k: self.definir_formato(k), marcavel=True)
            a.setChecked(k == self.formato)
            g.addAction(a)
            self.a_formatos[k] = a
        sub = m.addMenu('Espaço de Cor')
        g = QActionGroup(self)
        self.a_espacos = {}
        for k, t in ESPACOS:
            a = acao(sub, t, None, lambda k=k: self.definir_espaco(k), marcavel=True)
            a.setChecked(k == self.espaco)
            g.addAction(a)
            self.a_espacos[k] = a
        m.addSeparator()
        self.a_trava = acao(m, 'Travar Posição', 'Ctrl+L', lambda: self.alternar_trava('xy'), marcavel=True)
        self.a_trava_x = acao(m, 'Travar X', ['Ctrl+X', 'Shift+Delete', 'Ctrl+Shift+X'], lambda: self.alternar_trava('x'), marcavel=True)
        self.a_trava_y = acao(m, 'Travar Y', ['Ctrl+Y', 'Ctrl+Shift+Y'], lambda: self.alternar_trava('y'), marcavel=True)
        self.a_manter = acao(m, 'Manter Abertura Bloqueada', None, self.alternar_manter, marcavel=True)
        self._marcar_travas()
        m = b.addMenu('Cor')
        acao(m, 'Copiar Cor como Texto', 'Ctrl+Shift+C', self.copiar_texto)
        acao(m, 'Copiar Cor como Imagem', 'Ctrl+Alt+C', self.copiar_imagem)
        m.addSeparator()
        self.a_hex = acao(m, 'Mostrar Cor como Hexadecimal', 'Ctrl+Shift+H', self.alternar_hex, marcavel=True)
        self.a_hex.setChecked(self.como_hex)
        m = b.addMenu('Janela')
        acao(m, 'Minimizar', 'Ctrl+M', self.showMinimized)
        self.a_frente = acao(m, 'Manter na Frente', None, self.alternar_frente, marcavel=True)
        self.a_frente.setChecked(True)
        if macmenu:
            for menu in b.findChildren(QMenu):
                macmenu.sem_icones(menu)

    def alternar_frente(self):
        na_frente = self.a_frente.isChecked()
        geo = self.geometry()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, na_frente)
        self.setGeometry(geo)
        self.show()

    # ---------- teclado
    def keyPressEvent(self, e):
        passo = 10 if e.modifiers() & Qt.ShiftModifier else 1
        d = {Qt.Key_Left: (-passo, 0), Qt.Key_Right: (passo, 0), Qt.Key_Up: (0, -passo), Qt.Key_Down: (0, passo)}
        if e.key() in d and self.mover_trava(*d[e.key()]):
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        self.timer.stop()
        self.salvar_cfg()
        super().closeEvent(e)


def subprocess_saida(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def main():
    if '--version' in sys.argv:
        print(f'macbook-medidor-cores {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    if macmenu:
        macmenu.instalar(app)
    app.setApplicationName(nome_app())
    app.setDesktopFileName('macbook-medidor-cores')
    app.setWindowIcon(QIcon.fromTheme('macbook-medidor-cores', QIcon.fromTheme('color-picker')))
    j = Medidor()
    args = sys.argv[1:]
    for i, a in enumerate(args):
        prox = args[i + 1] if i + 1 < len(args) else ''
        if a == '--posicao' and ',' in prox:          # capturas: mede um ponto fixo (posição travada)
            x, _, y = prox.partition(',')
            j.travar_em(int(x), int(y))
        elif a == '--formato':
            j.definir_formato(prox)
        elif a == '--espaco':
            j.definir_espaco(prox)
        elif a == '--abertura' and prox.isdigit():
            j.definir_abertura(int(prox))
        elif a == '--hex' and not j.como_hex:
            j.alternar_hex()
    j.show()
    if shutil.which('wmctrl'):
        QTimer.singleShot(250, lambda: subprocess.call(['wmctrl', '-ia', hex(int(j.winId()))], stderr=subprocess.DEVNULL))
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
