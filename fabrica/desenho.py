"""Letras, camadas e fundos. Um quadro e' uma matriz BGR de 8 bits; uma camada tem tambem a transparencia."""
import base64
import math
import re
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .base import Erro, FONTES, limpo, simples

#: nome -> (arquivo, peso padrao). Todas com licenca livre (OFL).
LETRAS = {
    'Anton': ('Anton-Regular.ttf', None), 'Bebas Neue': ('BebasNeue-Regular.ttf', None), 'Archivo': ('Archivo.ttf', 700), 'Oswald': ('Oswald.ttf', 600),
    'Playfair Display': ('PlayfairDisplay.ttf', 700), 'Cormorant Garamond': ('CormorantGaramond.ttf', 600), 'Space Grotesk': ('SpaceGrotesk.ttf', 600),
    'Sora': ('Sora.ttf', 700), 'Bricolage Grotesque': ('BricolageGrotesque.ttf', 700), 'Baloo 2': ('Baloo2.ttf', 700), 'Manrope': ('Manrope.ttf', 600),
}


def cor(h):
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', str(h)):
        raise Erro(f'Cor invalida: "{h}". Use o formato #1A2B3C.')
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def bgr(h):
    r, g, b = cor(h)
    return (b, g, r)


def claridade(h):
    return sum(p * ((c / 255) ** 2.2) for p, c in zip((.2126, .7152, .0722), cor(h)))


def contraste(a, b):
    x, y = sorted((claridade(a), claridade(b)))
    return (y + .05) / (x + .05)


@lru_cache(512)
def fonte(nome, tamanho, peso=None):
    if nome not in LETRAS:
        raise Erro(f'Fonte desconhecida: "{nome}". Use uma destas: {", ".join(LETRAS)}.')
    arquivo, padrao = LETRAS[nome]
    f = ImageFont.truetype(str(FONTES / arquivo), int(tamanho))
    try:
        eixos = f.get_variation_axes()
        valores = []
        for e in eixos:
            rotulo = e['name'].decode() if isinstance(e['name'], bytes) else e['name']
            alvo = (peso or padrao or 600) if 'eight' in rotulo else e['default']
            valores.append(min(e['maximum'], max(e['minimum'], alvo)))
        f.set_variation_by_axes(valores)
    except OSError:
        pass
    return f


def quebrar(texto, f, largura):
    linhas = []
    for bloco in limpo(texto).split('\n'):
        atual = ''
        for p in bloco.split():
            novo = f'{atual} {p}'.strip()
            if atual and f.getlength(novo) > largura:
                linhas.append(atual)
                atual = p
            else:
                atual = novo
        linhas.append(atual)
    return linhas


def texto(conteudo, nome, tamanho, tinta, largura=99999, altura=99999, alinhar='esquerda', destaque=None, cor_destaque=None, peso=None, entrelinha=1.12, sombra=0, minimo=22, contorno=0):
    """Escreve no maior tamanho que cabe na caixa e devolve a imagem ja' aparada."""
    conteudo = limpo(conteudo)
    while True:
        f = fonte(nome, tamanho, peso)
        linhas = quebrar(conteudo, f, largura)
        sobe, desce = f.getmetrics()
        passo = int((sobe + desce) * entrelinha * .92)
        if (passo * len(linhas) <= altura and max(f.getlength(x) for x in linhas) <= largura) or tamanho <= minimo:
            break
        tamanho = max(minimo, int(tamanho * .94))
    margem = 12 + sombra * 3 + contorno
    w = int(max(f.getlength(x) for x in linhas)) + margem * 2
    im = Image.new('RGBA', (w, passo * len(linhas) + desce + margem * 2), cor(tinta) + (0,))
    d = ImageDraw.Draw(im)
    fortes = {simples(p) for p in (destaque or '').split()} - {''}
    for i, linha in enumerate(linhas):
        x = margem if alinhar == 'esquerda' else (w - f.getlength(linha)) / 2 if alinhar == 'centro' else w - margem - f.getlength(linha)
        y = margem + i * passo
        for p in linha.split():
            c = cor(cor_destaque if cor_destaque and simples(p) in fortes else tinta)
            d.text((x, y), p, font=f, fill=c + (255,), stroke_width=contorno, stroke_fill=(0, 0, 0, 255) if contorno else None)
            x += f.getlength(p + ' ')
    m = np.asarray(im).copy()
    if sombra:
        a = cv2.GaussianBlur(m[..., 3], (0, 0), sombra).astype(np.float32) * .85
        cheio = m[..., 3:].astype(np.float32) / 255
        fora = np.maximum(m[..., 3], a)
        m = np.dstack([(m[..., :3] * cheio).astype(np.uint8), fora.astype(np.uint8)])
        # A sombra e' preta: a cor da letra so' vale onde ha' letra.
        with np.errstate(divide='ignore', invalid='ignore'):
            m[..., :3] = np.where(fora[..., None] > 0, np.clip(m[..., :3] * 255. / np.maximum(fora[..., None], 1), 0, 255), 0).astype(np.uint8)
    return rgba_para_camada(m)


def rgba_para_camada(m):
    return cv2.cvtColor(m, cv2.COLOR_RGBA2BGRA)


def retangulo(w, h, tinta, alfa=255, raio=0):
    im = Image.new('RGBA', (max(1, int(w)), max(1, int(h))), cor(tinta) + (0,))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), raio, fill=cor(tinta) + (alfa,))
    return rgba_para_camada(np.asarray(im))


FORA = re.compile(r'''<!ENTITY|(?:href|src)\s*=(?!\s*["']\s*(?:#|data:image/))|url\((?!\s*["']?\s*#)|@import''', re.I)


def svg(codigo, largura, altura, midias=None):
    """Transforma um SVG em imagem. {{midia:ID}} vira a foto baixada com aquele codigo."""
    import resvg_py
    if '<svg' not in codigo or '</svg>' not in codigo:
        raise Erro('O SVG precisa comecar com <svg ...> e terminar com </svg>.')

    def trocar(m):
        if not midias or m[1] not in midias:
            raise Erro(f'O SVG usa a midia {m[1]}, que nao foi baixada.')
        ok, b = cv2.imencode('.jpg', midias[m[1]], [cv2.IMWRITE_JPEG_QUALITY, 90])
        return 'data:image/jpeg;base64,' + base64.b64encode(b).decode()
    codigo = re.sub(r'\{\{midia:(\w+)\}\}', trocar, codigo)
    # So' imagens que vem dentro do proprio desenho: ele nao abre arquivos da maquina.
    if FORA.search(codigo):
        raise Erro('O SVG aponta para um arquivo de fora. Use {{midia:ID}} ou desenhe a forma.')
    try:
        png = resvg_py.svg_to_bytes(svg_string=codigo, width=int(largura), height=int(altura), font_dirs=[str(FONTES)], skip_system_fonts=False, sans_serif_family='Archivo', serif_family='Playfair Display')
    except Exception as e:
        raise Erro(f'O SVG tem um erro: {e}') from None
    m = cv2.imdecode(np.frombuffer(bytes(png), np.uint8), cv2.IMREAD_UNCHANGED)
    if m.shape[2] == 3:
        m = cv2.cvtColor(m, cv2.COLOR_BGR2BGRA)
    if m.shape[:2] != (altura, largura):  # O desenho tem outra proporcao: centraliza sem esticar.
        k = min(largura / m.shape[1], altura / m.shape[0])
        r = cv2.resize(m, (round(m.shape[1] * k), round(m.shape[0] * k)), interpolation=cv2.INTER_AREA)
        m = np.zeros((altura, largura, 4), np.uint8)
        y, x = (altura - r.shape[0]) // 2, (largura - r.shape[1]) // 2
        m[y:y + r.shape[0], x:x + r.shape[1]] = r
    return m


def suave(x):
    x = min(1., max(0., x))
    return 1 - (1 - x) ** 3


def mola(x):
    x = min(1., max(0., x))
    return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2


def colar(quadro, img, x, y, forca=1.):
    """Poe a imagem sobre o quadro, respeitando a transparencia."""
    H, W = quadro.shape[:2]
    h, w = img.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1 or forca <= .004:
        return
    peca = img[y0 - y:y1 - y, x0 - x:x1 - x]
    a = peca[..., 3:].astype(np.uint16)
    a = (a + (a >> 7)) if forca >= .996 else (a * forca * 256 / 255).astype(np.uint16)
    roi = quadro[y0:y1, x0:x1]
    roi[:] = ((roi.astype(np.uint16) * (256 - a) + peca[..., :3].astype(np.uint16) * a) >> 8).astype(np.uint8)


ENTRADAS = ('surge', 'sobe', 'desce', 'esquerda', 'direita', 'cresce', 'cortina', 'fixo')


class Camada:
    """Uma imagem com hora para entrar, jeito de entrar e, se quiser, movimento continuo."""

    def __init__(self, img, cx, cy, de=0., entrada='sobe', dur=.5, ate=None, zoom=0., deriva=(0, 0), giro=0.):
        if entrada not in ENTRADAS:
            raise Erro(f'Entrada desconhecida: "{entrada}". Use uma destas: {", ".join(ENTRADAS)}.')
        linhas, colunas = np.where(img[..., 3].max(1) > 0)[0], np.where(img[..., 3].max(0) > 0)[0]
        if len(linhas) and len(colunas):  # Apara o vazio: menos pontos para calcular em cada quadro.
            y0, y1, x0, x1 = linhas[0], linhas[-1] + 1, colunas[0], colunas[-1] + 1
            cx, cy = cx + (x0 + x1 - img.shape[1]) / 2, cy + (y0 + y1 - img.shape[0]) / 2
            img = img[y0:y1, x0:x1]
        self.img, self.cx, self.cy, self.de, self.entrada, self.dur, self.ate, self.zoom, self.deriva, self.giro = img, cx, cy, de, entrada, dur, ate, zoom, deriva, giro

    def pintar(self, quadro, t):
        if t < self.de or (self.ate is not None and t > self.ate + .25):
            return
        if self.entrada == 'fixo':
            p = 1.
        else:
            p = suave((t - self.de) / self.dur)
        forca, img, dx, dy, escala = p, self.img, 0., 0., 1.
        H, W = quadro.shape[:2]
        passo = min(H, W) * .055 * (1 - p)
        if self.entrada == 'sobe':
            dy = passo
        elif self.entrada == 'desce':
            dy = -passo
        elif self.entrada == 'esquerda':
            dx = -passo * 2
        elif self.entrada == 'direita':
            dx = passo * 2
        elif self.entrada == 'cresce':
            escala, forca = .6 + .4 * mola((t - self.de) / self.dur), min(1., p * 1.6)
        elif self.entrada == 'cortina':
            img, forca = img.copy() if p < 1 else img, 1.
            if p < 1:
                img[:, int(img.shape[1] * p):, 3] = 0
        if self.ate is not None and t > self.ate:
            forca *= max(0., 1 - (t - self.ate) / .25)
        vivo = t - self.de
        escala *= 1 + self.zoom * vivo
        dx, dy, giro = dx + self.deriva[0] * vivo, dy + self.deriva[1] * vivo, self.giro * vivo
        h, w = img.shape[:2]
        if abs(escala - 1) < 1e-4 and abs(giro) < 1e-3 and dx == round(dx) and dy == round(dy):
            colar(quadro, img, self.cx - w / 2 + dx, self.cy - h / 2 + dy, forca)
            return
        # Meio ponto de precisao: movimento lento nao treme.
        nw, nh = math.ceil(w * escala + abs(giro) * h * .02) + 4, math.ceil(h * escala + abs(giro) * w * .02) + 4
        x, y = self.cx + dx - nw / 2, self.cy + dy - nh / 2
        M = cv2.getRotationMatrix2D((w / 2, h / 2), giro, escala)
        M[0, 2] += nw / 2 - w / 2 + (x - math.floor(x))
        M[1, 2] += nh / 2 - h / 2 + (y - math.floor(y))
        colar(quadro, cv2.warpAffine(img, M, (nw, nh), flags=cv2.INTER_LINEAR), math.floor(x), math.floor(y), forca)


FUNDOS = ('luz', 'grade', 'pontos', 'papel', 'liso')


def fundo(tipo, estilo, W, H, semente=0):
    """Fundo proprio, nas cores do canal, com movimento lento. Devolve uma funcao tempo -> quadro."""
    if tipo not in FUNDOS:
        raise Erro(f'Fundo desconhecido: "{tipo}". Use um destes: {", ".join(FUNDOS)}.')
    sorte = np.random.default_rng(semente)
    base = np.array(bgr(estilo['fundo']), np.float32)
    apoio, destaque = np.array(bgr(estilo['apoio']), np.float32), np.array(bgr(estilo['destaque']), np.float32)
    w, h = W // 20, H // 20
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yy, xx = yy / min(w, h), xx / min(w, h)
    focos = [(sorte.uniform(0, w / min(w, h)), sorte.uniform(0, h / min(w, h)), sorte.uniform(.45, .8), c, sorte.uniform(0, 6)) for c in (apoio, destaque, apoio)]
    fixo = None
    if tipo in ('grade', 'pontos'):
        passo, fixo = round(min(W, H) / 18), np.zeros((H, W), np.uint8)
        if tipo == 'grade':
            fixo[::passo] = fixo[:, ::passo] = 255
            fixo[1::passo] = fixo[:, 1::passo] = 255
        else:
            for y in range(passo // 2, H, passo):
                for x in range(passo // 2, W, passo):
                    cv2.circle(fixo, (x, y), 3, 255, -1, cv2.LINE_AA)
        # Somar uma malha fraca e' bem mais rapido do que misturar ponto a ponto.
        fixo = (fixo[..., None] * (np.array(bgr(estilo['texto'])) / 255 * .11)).astype(np.uint8)
    elif tipo == 'papel':
        r = cv2.GaussianBlur(sorte.normal(size=(H, W)).astype(np.float32), (0, 0), 2) + cv2.resize(cv2.GaussianBlur(sorte.normal(size=(h, w)).astype(np.float32), (0, 0), 7) * 5, (W, H))
        fixo = np.repeat(np.clip(128 + r * 40, 0, 255).astype(np.uint8)[..., None], 3, 2)

    def pintar(t):
        campo = np.tile(base, (h, w, 1))
        if tipo != 'liso':
            for x, y, raio, c, fase in focos:
                d = np.exp(-((xx - x - .16 * math.sin(t * .23 + fase)) ** 2 + (yy - y - .12 * math.cos(t * .19 + fase)) ** 2) / raio ** 2)[..., None]
                campo += (c - campo) * d * (.42 if tipo == 'luz' else .16)
        q = cv2.resize(np.clip(campo, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
        if tipo in ('grade', 'pontos'):
            q = cv2.add(q, fixo)
        elif tipo == 'papel':
            q = cv2.addWeighted(q, 1, fixo, .12, -15.4)
        return q
    return pintar


FILTROS = ('natural', 'frio', 'quente', 'pb', 'duotom', 'noite')


def filtrar(q, filtro, estilo):
    """Da' a mesma cara as imagens de fontes diferentes."""
    if filtro == 'natural':
        return q
    if filtro == 'pb':
        return cv2.cvtColor(cv2.convertScaleAbs(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY), alpha=1.12, beta=-14), cv2.COLOR_GRAY2BGR)
    if filtro == 'duotom':
        g = np.linspace(0, 1, 256)[:, None]
        escuro, claro = np.array(bgr(estilo['fundo'])) * .6, np.array(bgr(estilo['destaque'])) * .55 + 255 * .45
        return cv2.LUT(cv2.cvtColor(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), (escuro + (claro - escuro) * g).clip(0, 255).astype(np.uint8)[:, None])
    ganhos = {'frio': (1.1, 1.0, .88), 'quente': (.86, .99, 1.1), 'noite': (.82, .66, .58)}[filtro]
    x = np.arange(256)[:, None]
    return cv2.LUT(q, np.clip((x * 1.06 - 7) * np.array(ganhos), 0, 255).astype(np.uint8)[:, None])
