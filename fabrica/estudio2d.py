"""Estudio 2D. A cena e' uma funcao quadro(t) que devolve SVG: cada quadro e' desenhado de novo, entao tudo pode se mexer.

Medidas em pixels do quadro (1920x1080 no longo, 1080x1920 no Short). y cresce para baixo. Tempo em segundos.
O que comeca com _ e' interno. Cada cena recebe a sua copia deste modulo: dur, W, H, palavras e cores valem para ela.
"""
import math
import random
import re
import unicodedata
from functools import lru_cache

dur, fps, W, H, palavras, cores, _boca, _t = 5., 15, 1920, 1080, [], {}, [], 0.


# ===== tempo =====
def quando(palavra, padrao=0.):
    """Segundo em que a palavra e' dita nesta cena."""
    s = lambda p: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFD', p.lower()))  # noqa: E731
    alvo, fala = [s(p) for p in palavra.split()], [s(p['p']) for p in palavras]
    for i in range(len(fala) - len(alvo) + 1):
        if fala[i:i + len(alvo)] == alvo:
            return palavras[i]['de']
    return padrao


def curva(p, jeito='suave'):
    p = min(1., max(0., p))
    if jeito == 'linear':
        return p
    if jeito == 'degrau':
        return float(p >= 1)
    if jeito == 'elastico':
        return 1 - math.cos(p * math.pi * 3.5) * (1 - p) ** 2.4 if p < 1 else 1.
    if jeito == 'rapido':
        return 1 - (1 - p) ** 4
    return p * p * (3 - 2 * p)


def entre(pontos, t, jeito='suave'):
    """Valor em t numa lista [(segundo, valor), ...]; vale para numeros e para listas de numeros."""
    if t <= pontos[0][0]:
        return pontos[0][1]
    for (a, x), (b, y) in zip(pontos, pontos[1:]):
        if t < b:
            k = curva((t - a) / max(1e-6, b - a), jeito)
            if isinstance(x, (tuple, list)) or isinstance(y, (tuple, list)):  # Um numero ao lado de uma lista vale para todos.
                x = x if isinstance(x, (tuple, list)) else (x,) * len(y)
                y = y if isinstance(y, (tuple, list)) else (y,) * len(x)
                return tuple(i + (j - i) * k for i, j in zip(x, y))
            return x + (y - x) * k
    return pontos[-1][1]


def passou(t, de, leva=.5, jeito='suave'):
    """De 0 a 1, comecando no segundo `de`."""
    return curva((t - de) / leva, jeito)


def voz(t, de=0., ate=1e9):
    """Quanto a voz esta' forte agora, de 0 a 1. Serve para a boca e para o que pulsa com a fala."""
    return _boca[min(len(_boca) - 1, max(0, round(t * 30)))] if _boca and de <= t <= ate else 0.


# ===== cor =====
def misturar(a, b, k):
    n = lambda c: [int(c.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]  # noqa: E731
    return '#' + ''.join(f'{round(x + (y - x) * k):02x}' for x, y in zip(n(a), n(b)))


escuro = lambda c, k=.22: misturar(c, '#0a0614', k)  # noqa: E731
claro = lambda c, k=.25: misturar(c, '#ffffff', k)  # noqa: E731


# ===== formas =====
def _a(k):
    return ''.join(f' {n.replace("_", "-")}="{round(v, 2) if isinstance(v, float) else v}"' for n, v in k.items() if v is not None)


def _tinta(cor, traco, grossura):
    return f' fill="{cor or "none"}"' + (f' stroke="{traco}" stroke-width="{grossura:.1f}" stroke-linejoin="round" stroke-linecap="round"' if traco else '')


def circulo(x, y, r, cor='#ccc', traco=None, grossura=6, ry=None, **k):
    return f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{max(.1, r):.1f}" ry="{max(.1, r if ry is None else ry):.1f}"{_tinta(cor, traco, grossura)}{_a(k)}/>'


def retangulo(x, y, w, h, cor='#ccc', raio=0, traco=None, grossura=6, **k):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(.1, w):.1f}" height="{max(.1, h):.1f}" rx="{raio}"{_tinta(cor, traco, grossura)}{_a(k)}/>'


def forma(d, cor='#ccc', traco=None, grossura=6, **k):
    """Um caminho SVG qualquer."""
    return f'<path d="{d}"{_tinta(cor, traco, grossura)}{_a(k)}/>'


def linha(pontos, cor='#222', grossura=8, **k):
    return f'<path d="{suavizar(pontos)}" fill="none" stroke="{cor}" stroke-width="{grossura:.1f}" stroke-linecap="round" stroke-linejoin="round"{_a(k)}/>'


def poligono(pontos, cor='#ccc', traco=None, grossura=6, **k):
    return forma('M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pontos) + 'Z', cor, traco, grossura, **k)


def suavizar(p, fechado=False):
    """Uma curva macia que passa por todos os pontos."""
    if len(p) < 3:
        return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in p)
    q = [p[-1], *p, p[0], p[1]] if fechado else [p[0], *p, p[-1]]
    d = f'M{p[0][0]:.1f} {p[0][1]:.1f}'
    for i in range(1, len(q) - 2):
        a, b, c, e = q[i - 1], q[i], q[i + 1], q[i + 2]
        d += f'C{b[0] + (c[0] - a[0]) / 6:.1f} {b[1] + (c[1] - a[1]) / 6:.1f} {c[0] - (e[0] - b[0]) / 6:.1f} {c[1] - (e[1] - b[1]) / 6:.1f} {c[0]:.1f} {c[1]:.1f}'
    return d + ('Z' if fechado else '')


def mancha(x, y, r, cor='#ccc', pontas=9, irregular=.12, semente=1, traco=None, grossura=6, ry=None, **k):
    """Uma bolha irregular: nuvem, copa, poca, fundo organico."""
    s = random.Random(semente)
    return forma(suavizar([(x + math.cos(a) * r * e, y + math.sin(a) * (ry or r) * e) for i in range(pontas) for a, e in [(i / pontas * math.tau, 1 + s.uniform(-irregular, irregular))]], True), cor, traco, grossura, **k)


def grupo(conteudo, x=0., y=0., giro=0., escala=1., eixo=(0, 0), opacidade=1., **k):
    """Move, gira e aumenta um conjunto em volta de `eixo`. escala pode ser (sx, sy); sx negativo espelha."""
    if opacidade <= .004:
        return ''
    sx, sy = escala if isinstance(escala, (tuple, list)) else (escala, escala)
    sx, sy = (v if abs(v) > .002 else .002 for v in (sx, sy))
    ex, ey = eixo
    m = f'translate({x + ex:.2f} {y + ey:.2f}) rotate({giro:.2f}) scale({sx:.4f} {sy:.4f}) translate({-ex:.2f} {-ey:.2f})'
    return f'<g transform="{m}"' + (f' opacity="{min(1., opacidade):.3f}"' if opacidade < 1 else '') + f'{_a(k)}>{"".join(conteudo) if isinstance(conteudo, (list, tuple)) else conteudo}</g>'


def texto(s, x, y, tam=80, cor='#fff', fonte='Archivo', peso=800, alinhar='middle', traco=None, grossura=10, **k):
    s = str(s).replace('&', '&amp;').replace('<', '&lt;')
    base = f'x="{x:.1f}" y="{y:.1f}" font-family="{fonte}" font-weight="{peso}" font-size="{tam:.1f}" text-anchor="{alinhar}"{_a(k)}'
    return (f'<text {base} fill="{traco}" stroke="{traco}" stroke-width="{grossura}" stroke-linejoin="round">{s}</text>' if traco else '') + f'<text {base} fill="{cor}">{s}</text>'


def foto(id, x, y, w, h, **k):
    """Uma imagem baixada com `bash fab baixar`."""
    return f'<image href="{{{{midia:{id}}}}}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"{_a(k)}/>'


def degrade(nome, de, ate, vertical=True):
    """Defina uma vez e use como cor: f'url(#{nome})'."""
    return f'<defs><linearGradient id="{nome}" x1="0" y1="0" x2="{0 if vertical else 1}" y2="{1 if vertical else 0}"><stop offset="0" stop-color="{de}"/><stop offset="1" stop-color="{ate}"/></linearGradient></defs>'


def sombra_de_papel(conteudo, dx=10, dy=14, forca=.28):
    """Papel recortado: a mesma silhueta, preta e deslocada, por baixo. So' para formas cheias."""
    preto = re.sub(r'(fill|stroke)="(?!none)[^"]*"', r'\1="#000"', ''.join(conteudo) if isinstance(conteudo, (list, tuple)) else conteudo)
    return f'<g transform="translate({dx} {dy})" opacity="{forca}">{preto}</g>' + (''.join(conteudo) if isinstance(conteudo, (list, tuple)) else conteudo)


# ===== desenho que se faz sozinho =====
@lru_cache(256)
def _trechos(d):
    """Transforma o caminho em segmentos curtos, para saber o comprimento e onde a mao esta'."""
    n = re.findall(r'[MLHVCSQTAZmlhvcsqtaz]|-?\d*\.?\d+(?:e-?\d+)?', d)
    i, x, y, x0, y0, c, ps, saida = 0, 0., 0., 0., 0., 'M', None, []

    def num():
        nonlocal i
        i += 1
        return float(n[i - 1])
    while i < len(n):
        if n[i].isalpha():
            c = n[i]
            i += 1
        r, u = c.islower(), c.upper()
        bx, by = (x, y) if r else (0., 0.)
        if u == 'M':
            x, y = num() + bx, num() + by
            x0, y0, c = x, y, 'l' if r else 'L'
            saida.append([(x, y)])
        elif u == 'Z':
            saida[-1].append((x0, y0))
            x, y = x0, y0
        elif u in 'LHV':
            nx = num() + bx if u != 'V' else x
            ny = num() + by if u != 'H' else y
            saida[-1].append((nx, ny))
            x, y = nx, ny
        elif u in 'CSQT':
            if u == 'C':
                a, b = (num() + bx, num() + by), (num() + bx, num() + by)
            elif u == 'S':
                a, b = (2 * x - ps[0], 2 * y - ps[1]) if ps else (x, y), (num() + bx, num() + by)
            else:
                q = (num() + bx, num() + by) if u == 'Q' else ((2 * x - ps[0], 2 * y - ps[1]) if ps else (x, y))
                a = b = q
            f = (num() + bx, num() + by)
            for k in range(1, 13):
                k /= 12
                if u in 'CS':
                    p = [(1 - k) ** 3 * s + 3 * (1 - k) ** 2 * k * m + 3 * (1 - k) * k * k * o + k ** 3 * z for s, m, o, z in zip((x, y), a, b, f)]
                else:
                    p = [(1 - k) ** 2 * s + 2 * (1 - k) * k * m + k * k * z for s, m, z in zip((x, y), a, f)]
                saida[-1].append(tuple(p))
            ps, (x, y) = b, f
            continue
        else:
            raise ValueError('desenhar() entende M L H V C S Q T Z; troque o arco (A) por curvas C')
        ps = None
    return saida


def _comprimento(p):
    return sum(math.dist(a, b) for a, b in zip(p, p[1:]))


def desenhar(d, p, cor='#1b1b1f', grossura=9, preencher=None, tremer=0., **k):
    """O traco aparece aos poucos, como se alguem desenhasse. p vai de 0 a 1; com `preencher`, a cor entra no fim.
    tremer (2 a 5) faz a linha vibrar um pouco, como desenho a' mao refeito a cada quadro."""
    if p <= 0:
        return ''
    partes = _trechos(d)
    total = sum(map(_comprimento, partes)) or 1.
    falta, saida = total * min(1., p), ''
    if preencher and p > .8:
        saida += forma(d, preencher, opacity=round(min(1., (p - .8) / .2), 3))
    for s in partes:
        c = _comprimento(s)
        if falta <= 0:
            break
        pts, andou = [s[0]], 0.
        for a, b in zip(s, s[1:]):
            L = math.dist(a, b)
            if andou + L > falta:
                m = (falta - andou) / (L or 1)
                pts.append((a[0] + (b[0] - a[0]) * m, a[1] + (b[1] - a[1]) * m))
                break
            pts.append(b)
            andou += L
        falta -= c
        if tremer:
            r = random.Random(int(_t * 7) * 31 + len(pts))
            pts = [(x + r.uniform(-tremer, tremer) * .5, y + r.uniform(-tremer, tremer) * .5) for x, y in pts]
        saida += f'<path d="M{"L".join(f"{x:.1f} {y:.1f}" for x, y in pts)}" fill="none" stroke="{cor}" stroke-width="{grossura}" stroke-linecap="round" stroke-linejoin="round"{_a(k)}/>'
    return saida


def ponta(d, p):
    """Onde a caneta esta' agora: use para por a mao que desenha."""
    partes = _trechos(d)
    falta = sum(map(_comprimento, partes)) * min(1., max(0., p))
    for s in partes:
        for a, b in zip(s, s[1:]):
            L = math.dist(a, b)
            if L >= falta:
                m = falta / (L or 1)
                return a[0] + (b[0] - a[0]) * m, a[1] + (b[1] - a[1]) * m
            falta -= L
    return partes[-1][-1]


def mao(x, y, pele='#F0B48C', manga='#2B4C7E', tam=1.):
    """A mao com a caneta, com a ponta em (x, y)."""
    return grupo([linha([(150, 210), (420, 560)], manga, 150), forma('M40 60C60 30 110 40 130 80L215 190C240 240 190 300 140 280L70 200C40 170 25 90 40 60Z', pele, '#1b1b1f', 6),
                  poligono([(0, 0), (22, 14), (128, 150), (100, 172), (4, 26)], '#22222a'), poligono([(0, 0), (22, 14), (4, 26)], '#e8e8ea'), linha([(60, 96), (112, 92), (136, 130)], '#1b1b1f', 6), linha([(74, 142), (122, 140), (142, 172)], '#1b1b1f', 6)], x, y, escala=tam)


# ===== personagem =====
EXPRESSOES = {  # sobrancelha (altura, inclinacao), olho, sorriso, boca aberta
    'neutro': (0, 0, 1, .2, 0), 'feliz': (.3, 0, 1, 1, 0), 'triste': (.1, -.6, .85, -.9, 0), 'bravo': (-.5, .8, .85, -.7, 0), 'surpreso': (1, 0, 1.3, 0, .6), 'medo': (.6, -.6, 1.25, -.6, .3),
    'desconfiado': (-.2, .35, .5, -.2, 0), 'cansado': (-.1, -.2, .42, -.2, 0), 'animado': (.6, 0, 1.12, 1.2, .55), 'nojo': (-.3, .3, .6, -1, 0), 'dormindo': (0, 0, .05, .2, 0)}
# De cada braco: angulo do ombro (0 para baixo, 90 para fora, 180 para cima) e dobra do cotovelo (positivo fecha para cima).
GESTOS = {
    'parado': ((10, 12), (10, 12)), 'acena': ((10, 12), (140, 38)), 'aponta': ((10, 12), (88, 0)), 'aponta_cima': ((10, 12), (168, 6)), 'abertos': ((62, 40), (62, 40)), 'cintura': ((48, -112), (48, -112)), 'pensa': ((14, 20), (22, 150)),
    'comemora': ((142, 14), (142, 14)), 'segura': ((28, -100), (28, -100)), 'explica': ((34, 70), (34, 70)), 'cabeca': ((128, 120), (128, 120)), 'desanima': ((3, 2), (3, 2))}


class Boneco:
    """Uma pessoa em 2D, com os pes em (x, y). estilo: plano (sem contorno), contorno (traco grosso), palito (so' linhas), papel (recorte com sombra).
    As acoes sao dadas uma vez, fora de quadro(t); dentro dele, chame b.desenho(t)."""

    def __init__(self, x, y, altura=620, estilo='plano', pele='#F0B48C', cabelo='#3A2418', penteado='curto', roupa='#E8503A', calca='#2B4C7E', sapato='#1C1C22', traco='#1B1522', corpo=1., cabeca=1., saia=False, acessorios=(), olhos='#1B1522', virado=1):
        self.x, self.y, self.k, self.e, self.pele, self.cab, self.pent, self.roupa, self.calca, self.sap = x, y, altura / 620, estilo, pele, cabelo, penteado, roupa, calca, sapato
        self.tinta, self.corpo, self.tc, self.saia, self.ac, self.olhos, self.lado = traco, corpo, cabeca, saia, (acessorios,) if isinstance(acessorios, str) else acessorios, olhos, virado
        self.expr, self.gestos, self.caminho, self.pulos, self.falas, self.olhares, self.sentado = [(0, 'neutro')], [(0, 'parado')], None, [], [], [(0, (0, 0))], None
        self.sem = (x * 7 + altura) % 9

    def falar(self, de=0., ate=1e9):
        self.falas.append((de, ate))
        return self

    def _lista(self, l, tabela):
        l = [(0, l)] if isinstance(l, str) else sorted(l)
        for _, n in l:
            if n not in tabela:
                raise ValueError(f'"{n}" nao existe: use {", ".join(tabela)}')
        return l

    def expressao(self, l):
        self.expr = self._lista(l, EXPRESSOES)
        return self

    def gesto(self, l):
        self.gestos = self._lista(l, GESTOS)
        return self

    def olhar(self, l):
        """[(0, (0, 0)), (1, (1, 0))]: pupila de -1 a 1."""
        self.olhares = [(0, l)] if isinstance(l, tuple) else sorted(l)
        return self

    def ir(self, pontos):
        """[(0, 200), (2, 900)] ou com (x, y): anda na velocidade que os pontos pedem."""
        self.caminho = [(q, p if isinstance(p, (tuple, list)) else (p, self.y)) for q, p in pontos]
        return self

    def pular(self, *tempos):
        self.pulos += tempos
        return self

    def sentar(self, altura=170):
        self.sentado = altura
        return self

    def _agora(self, l, tabela, t, leva):
        v = [tabela[n] for q, n in l if q <= t] or [tabela[l[0][1]]]
        q = max([q for q, _ in l if q <= t], default=0)
        return (v[-2] if len(v) > 1 else v[-1]), v[-1], (t - q) / leva if len(v) > 1 else 1.

    def _membro(self, pts, larg, cor):
        """Um braco ou perna: contorno por baixo, cor por cima."""
        if self.e == 'palito':
            return linha(pts, self.tinta, 13)
        d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
        base = f'<path d="{d}" fill="none" stroke-linecap="round" stroke-linejoin="round" '
        return (base + f'stroke="{self.tinta}" stroke-width="{larg + 14}"/>' if self.e == 'contorno' else '') + base + f'stroke="{cor}" stroke-width="{larg}"/>'

    def _cheia(self, d, cor):
        return forma(d, cor, self.tinta if self.e in ('contorno', 'palito') else None, 7)

    def desenho(self, t):
        x, y, vel, fase, lado = self.x, self.y, 0., 0., self.lado
        if self.caminho:
            x, y = entre(self.caminho, t, 'linear')
            a, b = entre(self.caminho, t - .04, 'linear'), entre(self.caminho, t + .04, 'linear')
            vel = math.dist(a, b) / .08 / self.k if t < self.caminho[-1][0] else 0.
            if abs(b[0] - a[0]) > .5:
                lado = 1 if b[0] > a[0] else -1
            andou = sum(math.dist(p, q) * min(1., max(0., (t - a) / max(1e-6, b - a))) for (a, p), (b, q) in zip(self.caminho, self.caminho[1:]))
            fase = andou / self.k / 300 * math.pi
        anda, corre = curva(vel / 160), curva((vel - 620) / 300)
        s = math.sin(fase)
        fala = max([voz(t, *f) for f in self.falas], default=0.)
        sobe, dobra = abs(math.cos(fase)) * (10 + 16 * corre) * anda, 0.
        for q in self.pulos:
            k = (t - q) / .6
            dobra = max(dobra, math.sin((k + .3) / .3 * math.pi) if -.3 < k < 0 else math.sin((k - 1) / .3 * math.pi) if 1 < k < 1.3 else 0)
            sobe += 4 * k * (1 - k) * 150 if 0 <= k <= 1 else 0
        resp, c = math.sin(t * 2.2 + self.sem) * 2.4, self.corpo
        palito, larg = self.e == 'palito', 44 * (.8 + .2 * c)
        q_y, coxa, canela = -225 + 46 * dobra, 112, 108
        if self.sentado:
            q_y = -self.sentado / self.k
        # pernas
        def perna(l):
            f = l * s * (26 + 22 * corre) * anda
            j = max(0., -math.cos(fase + (0 if l > 0 else math.pi))) * (38 + 44 * corre) * anda
            px = l * (13 if palito else 34 * c) * (1 - .55 * anda)
            if self.sentado:
                a, b = math.radians(78), math.radians(4)
            else:
                a, b = math.radians(f + 34 * dobra), math.radians(f - j - 34 * dobra)
            k1 = (px + math.sin(a) * coxa, q_y + math.cos(a) * coxa)
            k2 = (k1[0] + math.sin(b) * canela, k1[1] + math.cos(b) * canela)
            fim = k2 if palito else (k1[0] + math.sin(b) * (canela - 16), k1[1] + math.cos(b) * (canela - 16))
            pe = self._cheia(f'M{k2[0] - 25:.1f} {k2[1] - 22:.1f}h50c24 0 38 16 38 34h-88z', self.sap) if not palito else linha([k2, (k2[0] + 34, k2[1] + 2)], self.tinta, 13)
            return self._membro([(px, q_y), k1, fim], larg, self.calca if not self.saia else self.pele) + pe
        # bracos
        g0, g1, k = self._agora(self.gestos, GESTOS, t, .4)
        k = curva(k, 'elastico')
        ox, oy = (0 if palito else 62 * c), q_y - (180 if palito else 168) + resp

        def braco(i, l):
            omb, cot = (a + (b - a) * k for a, b in zip(g0[i], g1[i]))
            if self.gestos and [n for q, n in self.gestos if q <= t][-1:] == ['acena'] and i:
                omb += 14 * math.sin(t * 11)
            solto = max(0., 1 - omb / 60)
            omb += -s * (30 + 26 * corre) * anda * solto + fala * 6 * math.sin(t * 6 + i)
            cot += (16 + 60 * corre) * anda * solto + fala * 10 * abs(math.sin(t * 4 + i * 2))
            a = math.radians(omb)
            m1 = (l * ox + l * math.sin(a) * 88, oy + math.cos(a) * 88)
            b = a + math.radians(cot)
            m2 = (m1[0] + l * math.sin(b) * 84, m1[1] + math.cos(b) * 84)
            self.mao = (m2[0], m2[1])
            return self._membro([(l * ox, oy), m1, m2], larg * .82, self.roupa) + (circulo(*m2, 21, self.pele, self.tinta if self.e == 'contorno' else None, 7) if not palito else '')
        # tronco
        w, topo = 66 * c, q_y - 192 + resp
        if palito:
            tronco = linha([(0, q_y), (0, topo + 4)], self.tinta, 13)
        else:
            tronco = self._cheia(f'M{-w * .98:.1f} {topo + 34:.1f}C{-w * .9:.1f} {topo - 2:.1f} {-w * .5:.1f} {topo:.1f} 0 {topo:.1f}S{w * .9:.1f} {topo - 2:.1f} {w * .98:.1f} {topo + 34:.1f}L{w * .92:.1f} {q_y + 14:.1f}C{w * .5:.1f} {q_y + 26:.1f} {-w * .5:.1f} {q_y + 26:.1f} {-w * .92:.1f} {q_y + 14:.1f}Z', self.roupa)
            if self.saia:
                tronco = self._cheia(f'M{-w * .85:.1f} {q_y - 26:.1f}L{w * .85:.1f} {q_y - 26:.1f}L{w * 1.45:.1f} {q_y + 92:.1f}Q0 {q_y + 116:.1f} {-w * 1.45:.1f} {q_y + 92:.1f}Z', self.roupa) + tronco
            if 'gravata' in self.ac:
                tronco += poligono([(-9, topo + 6), (9, topo + 6), (15, topo + 96), (0, topo + 120), (-15, topo + 96)], cores.get('destaque', '#FFB400'))
        bal = math.sin(t * 1.4 + self.sem) * 2 + fala * 3.2 * math.sin(t * 5)
        cab = grupo(self._cabeca(t, fala), 0, topo + 8, giro=bal, escala=self.tc)
        nuca = '' if palito else grupo(self._cabelo_atras(-102, 92, self.tinta if self.e == 'contorno' else None), 0, topo + 8, giro=bal * .6, escala=self.tc)
        e_, d_ = braco(0, -1), braco(1, 1)
        dentro = [nuca, e_, perna(-1), perna(1), '' if palito else self._membro([(0, topo + 16), (0, topo - 14)], 40, self.pele), tronco, d_, cab]
        corpo = grupo(dentro, 0, 0, giro=lado * 0 + 4 * anda + 7 * corre)
        if self.e == 'papel':
            corpo = sombra_de_papel(corpo, 9, 12)
        chao = circulo(0, 10, 118 * c * (1 - min(.5, sobe / 400)), '#000', ry=17, opacity=.16) if not palito else ''
        return grupo([chao, grupo(corpo, 0, -sobe)], x, y, escala=(self.k * lado, self.k))

    def _cabeca(self, t, fala):
        T, r = self.tinta, 92
        g0, g1, k = self._agora(self.expr, EXPRESSOES, t, .2)
        alt, inc, olho, riso, solta = (a + (b - a) * curva(k) for a, b in zip(g0, g1))
        pisca = (t + self.sem) % 3.2
        olho *= .05 + .95 * abs(pisca - .08) / .08 if pisca < .16 and olho > .2 else 1
        ox, oy = entre(self.olhares, t) if len(self.olhares) > 1 else self.olhares[0][1]
        cy, tr = -r - 10, T if self.e in ('contorno', 'palito') else None
        palito = self.e == 'palito'
        cor = '#ffffff' if palito else self.pele
        s = '' if palito else circulo(-r * .98, cy + 8, 17, escuro(cor, .08), tr, 7) + circulo(r * .98, cy + 8, 17, escuro(cor, .08), tr, 7)
        s += circulo(0, cy, r, cor, tr, 11 if palito else 7, ry=r * 1.04)
        for l in (-1, 1):
            x, y = l * 34 + 8, cy - 2
            if palito or self.e == 'plano':
                s += circulo(x + ox * 7, y + oy * 6, 11, self.olhos, ry=max(1.4, 15 * olho))
            else:
                s += circulo(x, y, 23, '#fff', tr, 5, ry=max(2, 27 * olho)) + (circulo(x + ox * 9 + 2, y + oy * 9, 11, self.olhos, ry=min(13, max(2, 24 * olho))) if olho > .25 else '')
            sy, d = y - 40 - alt * 13, l * inc * 13
            s += linha([(x - 20, sy - d if l > 0 else sy - d), (x + 20, sy + d if l > 0 else sy + d)] if l < 0 else [(x - 20, sy + abs(d) * (1 if inc > 0 else -1)), (x + 20, sy - abs(d) * (1 if inc > 0 else -1))], T if palito else escuro(self.cab, .1), 9)
        if not palito:
            s += linha([(8, cy + 22), (16, cy + 32), (6, cy + 35)], escuro(self.pele, .3), 6)
        v, by = max(fala, solta if fala < .08 else 0), cy + 56
        if v > .1:
            w, h = 25 - 6 * v + 5 * max(0, riso), 6 + 22 * v
            s += circulo(8, by, w, '#4A1420', T if palito else None, 5, ry=h) + circulo(8, by + h * .5, w * .6, '#E0667A', ry=h * .38)
        else:
            s += linha([(-18, by - riso * 9), (8, by + riso * 9), (34, by - riso * 9)], T if palito else '#5A1E28', 8)
        if 'barba' in self.ac:
            s += forma(f'M{-r * .95} {cy + 18}C{-r * .9} {cy + r * 1.35} {r * .9} {cy + r * 1.35} {r * .95} {cy + 18}C{r * .6} {cy + 34} 50 {cy + 30} 8 {cy + 34}C-34 {cy + 30} {-r * .6} {cy + 34} {-r * .95} {cy + 18}Z', self.cab, tr, 6, opacity=.96) + (circulo(8, by, 20, '#4A1420', ry=6 + 18 * v) if v > .1 else linha([(-10, by), (8, by + riso * 5), (26, by)], '#E9C9B4', 7))
        if not palito or self.pent != 'careca' and self.pent != 'curto':
            s += self._cabelo_frente(cy, r, tr)
        if 'oculos' in self.ac:
            s += ''.join(circulo(l * 34 + 8, cy - 2, 33, None, '#1B1522', 7) for l in (-1, 1)) + linha([(7, cy - 4), (9, cy - 4)], '#1B1522', 7)
        a = cores.get('destaque', '#FFB400')
        if 'bone' in self.ac:
            s += forma(f'M{-r * 1.04} {cy - 26}C{-r} {cy - r * 1.5} {r} {cy - r * 1.5} {r * 1.04} {cy - 26}L{r * 1.7} {cy - 16}L{r * 1.6} {cy - 34}Z', a, tr, 7)
        if 'coroa' in self.ac:
            s += poligono([(-62, cy - 76), (-70, cy - 150), (-32, cy - 112), (0, cy - 164), (32, cy - 112), (70, cy - 150), (62, cy - 76)], '#F2B632', tr, 7)
        if 'chapeu' in self.ac:
            s += self._cheia(f'M{-r * 1.5} {cy - 60}Q0 {cy - 96} {r * 1.5} {cy - 60}Q0 {cy - 34} {-r * 1.5} {cy - 60}Z', a) + self._cheia(f'M-62 {cy - 72}C-60 {cy - 176} 60 {cy - 176} 62 {cy - 72}Q0 {cy - 90} -62 {cy - 72}Z', a)
        return s

    def _cabelo_atras(self, cy, r, tr):
        if self.pent in ('longo', 'chanel'):
            f = r * (1.9 if self.pent == 'longo' else 1.0)
            return forma(f'M{-r * 1.1} {cy - 10}C{-r * 1.25} {cy - r * 1.5} {r * 1.25} {cy - r * 1.5} {r * 1.1} {cy - 10}C{r * 1.25} {cy + f * .5} {r * 1.2} {cy + f} {r * .8} {cy + f}L{-r * .8} {cy + f}C{-r * 1.2} {cy + f} {-r * 1.25} {cy + f * .5} {-r * 1.1} {cy - 10}Z', escuro(self.cab, .12), tr, 7)
        if self.pent == 'coque':
            return circulo(0, cy - r * 1.22, 40, self.cab, tr, 7)
        if self.pent == 'rabo':
            return forma(f'M{-r * .8} {cy - 40}C{-r * 1.9} {cy - 70} {-r * 1.9} {cy + 60} {-r * 1.35} {cy + 100}C{-r * 1.5} {cy + 20} {-r * 1.2} {cy} {-r * .8} {cy + 6}Z', self.cab, tr, 7)
        if self.pent == 'cacheado':
            return ''.join(circulo(math.cos(a) * r * 1.02, cy - 14 + math.sin(a) * r * .98, 34, self.cab, tr, 7) for a in [math.pi * (.92 + i * .1287) for i in range(10)])
        return ''

    def _cabelo_frente(self, cy, r, tr):
        p, c = self.pent, self.cab
        if p == 'careca':
            return ''
        if p == 'espetado':
            pts = [(-r * 1.02, cy - 4)]
            for i in range(8):
                a = math.pi * (1.04 + i * .131)
                pts += [(math.cos(a) * r * 1.42, cy + math.sin(a) * r * 1.42), (math.cos(a + .2) * r * 1.0, cy + math.sin(a + .2) * r * 1.0)]
            return poligono([*pts, (r * 1.0, cy - 10), (r * .5, cy - 46), (0, cy - 38), (-r * .5, cy - 48)], c, tr, 7)
        if p == 'topete':
            return forma(f'M{-r * 1.03} {cy - 4}C{-r * 1.1} {cy - r * 1.3} {-10} {cy - r * 1.35} {r * .5} {cy - r * 1.42}C{r * 1.1} {cy - r * 1.45} {r * 1.25} {cy - r * .9} {r * 1.02} {cy - 6}C{r * .8} {cy - 60} {r * .2} {cy - 40} {-r * .6} {cy - 52}C{-r * .85} {cy - 46} {-r * .95} {cy - 24} {-r * 1.03} {cy - 4}Z', c, tr, 7)
        if p == 'cacheado':
            return ''.join(circulo(-r * .75 + i * r * .3, cy - r * .74 + 7 * math.sin(i * 2), 25, c, tr if i in (0, 5) else None, 7) for i in range(6))
        franja = 34 if p in ('franja', 'chanel', 'longo') else 52
        return forma(f'M{-r * 1.04} {cy}C{-r * 1.12} {cy - r * 1.42} {r * 1.12} {cy - r * 1.42} {r * 1.04} {cy}C{r * .92} {cy - 34} {r * .7} {cy - franja - 8} {r * .3} {cy - franja - 6}C{0} {cy - franja + 6} {-r * .3} {cy - franja + 6} {-r * .55} {cy - franja}C{-r * .85} {cy - franja + 6} {-r * .95} {cy - 24} {-r * 1.04} {cy}Z', c, tr, 7)


# ===== cenarios prontos =====
def ceu(cima='#5AB0EE', baixo='#D9F0FC', horizonte=.72):
    return degrade('ceu', cima, baixo) + retangulo(0, 0, W, H * horizonte + 2, 'url(#ceu)') + retangulo(0, H * horizonte, W, H, baixo)


def papel(cor='#F3ECDD', linhas=None):
    """Folha de caderno, quadro branco ou papel pardo."""
    s = retangulo(0, 0, W, H, cor)
    if linhas:
        s += ''.join(linha([(0, y), (W, y)], linhas, 3) for y in range(90, H, 74))
    return s


def colinas(cor='#6DB65B', y=None, ondas=3, altura=90, semente=2):
    s, y = random.Random(semente), y if y is not None else H * .72
    p = [(W * i / ondas / 2 - 60, y + (altura if i % 2 else -altura) * s.uniform(.5, 1)) for i in range(ondas * 2 + 2)]
    return forma(suavizar(p) + f'L{W + 80} {H + 20}L-80 {H + 20}Z', cor)


def nuvem(x, y, tam=1., cor='#ffffff', **k):
    return grupo([circulo(0, 0, 70, cor), circulo(82, 14, 54, cor), circulo(-80, 16, 50, cor), circulo(30, -36, 58, cor), retangulo(-120, 14, 250, 52, cor, 26)], x, y, escala=tam, **k)


def arvore(x, y, tam=1., folha='#3F9152', tronco='#7A4E32', traco=None):
    return grupo([retangulo(-17, -170, 34, 180, tronco, 8, traco), mancha(0, -270, 128, folha, 11, .1, 3, traco), mancha(-34, -300, 62, claro(folha, .16), 8, .1, 5)], x, y, escala=tam)


def casa(x, y, tam=1., parede='#F6E7CB', telhado='#C8553D', porta='#5B7DB1', traco=None):
    return grupo([retangulo(-150, -210, 300, 210, parede, 4, traco), poligono([(-184, -204), (0, -346), (184, -204)], telhado, traco), retangulo(-94, -132, 74, 132, porta, 6, traco), retangulo(34, -150, 82, 76, '#FFE9A8', 4, traco)], x, y, escala=tam)


def predios(y, cor='#33415E', janela='#FFD777', semente=3, alto=520, largura=(110, 210)):
    s, x, r = random.Random(semente), -30, ''
    while x < W:
        w, h = s.uniform(*largura), s.uniform(.45, 1) * alto
        r += retangulo(x, y - h, w, h + 4, cor)
        for i in range(int(w // 44)):
            for j in range(int(h // 62)):
                if s.random() < .42:
                    r += retangulo(x + 16 + i * 42, y - h + 24 + j * 60, 20, 30, janela)
        x += w + s.uniform(6, 26)
    return r


def balao(x, y, frase, tam=52, cor='#ffffff', letra='#1B1522', ponta_=(0, 120), traco='#1B1522'):
    """Balao de fala, com a ponta apontando para o deslocamento dado."""
    linhas_ = frase.split('\n')
    w, h = max(map(len, linhas_)) * tam * .56 + 70, len(linhas_) * tam * 1.18 + 50
    s = poligono([(-26, h / 2 - 12), (ponta_[0], h / 2 + ponta_[1] - 40), (34, h / 2 - 12)], cor, traco, 7) + retangulo(-w / 2, -h / 2, w, h, cor, 40, traco, 7) + poligono([(-20, h / 2 - 16), (0, h / 2 + 2), (28, h / 2 - 16)], cor)
    return grupo([s] + [texto(l, 0, -h / 2 + 38 + tam * (.72 + i * 1.18), tam, letra) for i, l in enumerate(linhas_)], x, y)


# ===== uso interno =====
def _abrir(dados, codigos):
    """Uma copia deste modulo para cada cena, para uma nao mexer na outra."""
    import types
    from types import SimpleNamespace

    from . import seguro
    m = types.ModuleType('estudio2d_cena')
    exec(compile(_FONTE, 'estudio2d', 'exec'), m.__dict__)  # noqa: S102
    m.__dict__.update({k: dados[k] for k in ('dur', 'fps', 'W', 'H', 'palavras', 'cores')}, _boca=dados['boca'])
    # A cena so' alcanca o que serve para desenhar: nada de arquivos, rede ou outras bibliotecas.
    livres = SimpleNamespace(**{k: getattr(re, k) for k in ('sub', 'findall', 'finditer', 'match', 'search', 'fullmatch', 'split', 'escape', 'compile', 'I', 'S', 'M')})
    cena = {k: v for k, v in m.__dict__.items() if not k.startswith('_') and k != 'unicodedata'}
    cena.update(seguro.BIBLIOTECAS, re=livres, __name__='cena', __builtins__=seguro.basicos({'re': livres}))
    for nome, codigo in codigos:
        if erros := seguro.conferir(codigo, nome, ('re',)):
            raise ValueError('; '.join(erros[:8]))
        exec(compile(codigo, nome, 'exec'), cena)  # noqa: S102 - o codigo e' da propria receita
    if not callable(cena.get('quadro')):
        raise ValueError('a cena 2D precisa definir quadro(t), que devolve o SVG daquele instante')
    m.quadro, m.camera = cena['quadro'], cena.get('camera')
    return m


_FONTE = open(__file__, encoding='utf-8').read() if '__file__' in globals() else ''
