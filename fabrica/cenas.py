"""Cada tipo de cena, do texto da receita aos quadros."""
import math
import re

import cv2
import numpy as np

from .animacao import Tela2D, Tela3D
from .base import Erro, TAMANHOS, TRABALHO, limpo, simples
from .desenho import Camada, colar, filtrar, fonte, fundo, retangulo, rgba_para_camada, suave, svg, texto

TIPOS = ('midia', 'titulo', 'numero', 'lista', 'barras', 'linha', 'comparacao', 'citacao', 'tempo', 'desenho', 'cena3d', 'cena2d')
MOVIMENTOS = ('aproxima', 'afasta', 'esquerda', 'direita', 'parado')


def arquivo_de(codigo):
    achados = [a for a in (TRABALHO / 'midia').glob(f'{codigo}.*') if a.suffix in ('.mp4', '.jpg', '.png')]
    if not achados:
        raise Erro(f'A midia "{codigo}" nao foi baixada. Use: bash fab baixar {codigo}')
    return achados[0]


def cobrir(q, W, H, folga=1.):
    """Corta para preencher o quadro sem deformar."""
    h, w = q.shape[:2]
    k = max(W * folga / w, H * folga / h)
    if k != 1:
        q = cv2.resize(q, (max(W, round(w * k)), max(H, round(h * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    h, w = q.shape[:2]
    alvo_w, alvo_h = min(w, round(W * folga)), min(h, round(H * folga))
    y, x = (h - alvo_h) // 2, (w - alvo_w) // 2
    return q[y:y + alvo_h, x:x + alvo_w]


#: zoom, centro na horizontal, centro na vertical
ENQUADRES = ((1., .5, .5), (1.32, .42, .44), (1.12, .6, .5), (1.5, .56, .42), (1.22, .36, .55))


def enquadrar(q, zoom, cx, cy):
    if zoom == 1:
        return q
    h, w = q.shape[:2]
    M = np.float32([[zoom, 0, w * (.5 - zoom * cx)], [0, zoom, h * (.5 - zoom * cy)]])
    M[0, 2], M[1, 2] = min(0, max(w - w * zoom, M[0, 2])), min(0, max(h - h * zoom, M[1, 2]))
    return cv2.warpAffine(q, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Trecho:
    """Um pedaco de video ou uma foto com movimento de camera."""

    def __init__(self, codigo, W, H, dur, movimento, filtro, estilo, inicio=0.):
        if movimento not in MOVIMENTOS:
            raise Erro(f'Movimento desconhecido: "{movimento}". Use um destes: {", ".join(MOVIMENTOS)}.')
        self.W, self.H, self.dur, self.mov, self.filtro, self.estilo = W, H, max(dur, .1), movimento, filtro, estilo
        a = arquivo_de(codigo)
        self.video = a.suffix == '.mp4'
        if self.video:
            self.cap = cv2.VideoCapture(str(a))
            self.taxa = self.cap.get(cv2.CAP_PROP_FPS) or 30
            self.total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if self.total < 2:
                raise Erro(f'O video "{codigo}" nao abre. Baixe outro.')
            self.inicio, self.n, self.atual = int(inicio * self.taxa) % self.total, -1, None
        else:
            q = cv2.imread(str(a))
            if q is None:
                raise Erro(f'A foto "{codigo}" nao abre. Baixe outra.')
            self.foto = filtrar(cobrir(q, W, H, 1.18), filtro, estilo)

    def quadro(self, t):
        W, H, p = self.W, self.H, min(1., max(0., t / self.dur))
        if self.video:
            i = self.inicio + int(t * self.taxa)
            # Clipe mais curto que a cena: volta de tras para a frente, sem salto.
            i %= 2 * self.total - 2
            i = min(i, 2 * self.total - 2 - i) if i >= self.total else i
            if i != self.n:
                if i != self.n + 1 or self.n < 0:
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
                ok, q = self.cap.read()
                if ok:
                    self.atual = filtrar(cobrir(q, W, H), self.filtro, self.estilo)
                elif self.atual is None:
                    raise Erro('Um dos videos baixados esta danificado. Baixe outro.')
                self.n = i
            return self.atual.copy()
        h, w = self.foto.shape[:2]
        z = {'aproxima': 1.16 - .13 * p, 'afasta': 1.03 + .13 * p}.get(self.mov, 1.08)
        k = z * W / w
        dx = {'esquerda': 1 - 2 * p, 'direita': 2 * p - 1}.get(self.mov, 0) * (w - W / k * 1.) / 2 * .8 if self.mov in ('esquerda', 'direita') else 0
        M = np.float32([[k, 0, W / 2 - k * (w / 2 + dx)], [0, k, H / 2 - k * h / 2]])
        return cv2.warpAffine(self.foto, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Cena:
    def __init__(self, spec, estilo, formato, palavras, dur, indice, receita=None, linha=None):
        self.receita, self.linha = receita, linha
        self.s, self.e, self.dur, self.palavras, self.indice, self.short = spec, estilo, dur, palavras, indice, formato == 'short'
        self.W, self.H = TAMANHOS[formato]
        W, H = self.W, self.H
        # Area util: nos Shorts, o rodape e a lateral direita ficam embaixo dos botoes do YouTube.
        self.x0, self.x1, self.y0, self.y1 = (round(W * .07), round(W * .9), round(H * .11), round(H * .62)) if self.short else (round(W * .085), round(W * .915), round(H * .11), round(H * .89))
        self.lw, self.lh, self.cx, self.cy = self.x1 - self.x0, self.y1 - self.y0, (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2
        self.camadas, self.extras, self.trechos = [], [], []
        v = spec['visual']
        if v['tipo'] not in TIPOS:
            raise Erro(f'cena {indice + 1}: tipo "{v["tipo"]}" nao existe. Use um destes: {", ".join(TIPOS)}.')
        self.fundo = None
        getattr(self, '_' + v['tipo'])(v)
        if v['tipo'] != 'midia' and self.fundo is None:
            self._por_fundo(v.get('fundo'))
        if spec.get('texto'):
            self._rotulo(spec['texto'])
        modo = estilo.get('legenda')
        self.legenda = self._legenda(modo) if modo in ('palavra', 'frase') and palavras else None
        self.pintor = self._pintar_frase if modo == 'frase' else self._pintar_legenda

    # ----- tempo -----
    def hora(self, quando, padrao):
        """Segundos, ou uma palavra da fala: o elemento entra quando ela e' dita."""
        if quando is None:
            return padrao
        if isinstance(quando, (int, float)):
            return max(0., min(float(quando), self.dur - .3))
        alvo, fala = [simples(p) for p in str(quando).split() if simples(p)], [simples(p['p']) for p in self.palavras]
        for i in range(len(fala) - len(alvo) + 1):
            if alvo and fala[i:i + len(alvo)] == alvo:
                return max(0., self.palavras[i]['de'] - .08)
        raise Erro(f'cena {self.indice + 1}: "quando": "{quando}" nao aparece na fala desta cena.')

    def horas(self, itens, de=.35, ate=.72):
        n = len(itens)
        return [self.hora(i.get('quando') if isinstance(i, dict) else None, de + (self.dur * ate - de) * k / max(1, n - 1 if n > 1 else 1)) for k, i in enumerate(itens)]

    # ----- fundos -----
    def _por_fundo(self, f):
        e = self.e
        if isinstance(f, dict) and f.get('midia'):
            tr = Trecho(f['midia'], self.W, self.H, self.dur, f.get('movimento', 'aproxima'), f.get('filtro', e['filtro']), e)
            veu = np.array([int(c, 16) for c in (e['fundo'][5:7], e['fundo'][3:5], e['fundo'][1:3])], np.uint8)
            cheio = np.full((self.H, self.W, 3), veu, np.uint8)
            self.trechos.append(tr)
            self.fundo = lambda t: cv2.addWeighted(cv2.blur(tr.quadro(t), (9, 9)), .3, cheio, .7, 0)
        else:
            self.fundo = fundo(f if isinstance(f, str) else e['fundo_tipo'], e, self.W, self.H, self.indice * 7 + 3)

    # ----- pecas -----
    def letra(self, conteudo, tam, papel='titulo', tinta=None, **k):
        e = self.e
        base = min(self.W, self.H) / 1080
        return texto(conteudo, e['fonte_titulo'] if papel == 'titulo' else e['fonte_texto'], round(tam * base), tinta or e['texto'], cor_destaque=e['destaque'], **k)

    def por(self, img, x, y, de=0., entrada='sobe', ancora='esquerda', **k):
        h, w = img.shape[:2]
        cx = x + w / 2 if ancora == 'esquerda' else x - w / 2 if ancora == 'direita' else x
        self.camadas.append(Camada(img, cx, y + h / 2 if k.pop('topo', True) else y, de, entrada, **k))
        return h

    def _titulo_da_cena(self, titulo):
        if not titulo:
            return self.y0
        return self.y0 + self.por(self.letra(titulo, 92 if self.short else 74, largura=self.lw, altura=self.lh * .3), self.x0, self.y0, .1) + round(self.lh * .04)

    def _rotulo(self, r):
        r = r if isinstance(r, dict) else {'texto': r}
        de = self.hora(r.get('quando'), .35)
        conteudo = r['texto'].upper() if self.e['texto_caixa'] == 'alta' else r['texto']
        img = self.letra(conteudo, 104 if self.short else 88, alinhar=self.e['texto_alinhar'], largura=self.lw * (1 if self.short else .62), altura=self.lh * .36, destaque=r.get('destaque'), sombra=0 if self.e['texto_fundo'] else 14)
        if self.e['texto_fundo']:  # Sem as sobras da letra, a faixa fica igual dos dois lados.
            ys, xs = np.where(img[..., 3].max(1) > 0)[0], np.where(img[..., 3].max(0) > 0)[0]
            img = img[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
        h, w = img.shape[:2]
        lugar, lado = r.get('posicao') or self.e['texto_posicao'] or ('cima' if self.short else 'baixo'), self.e['texto_alinhar']
        # Com legenda na tela, o letreiro de baixo sobe para nao ficar em cima dela.
        fim = self.y1 if self.short or self.e.get('legenda') == 'nenhuma' else self.H * .76
        y = {'cima': self.y0, 'centro': self.cy - h / 2, 'baixo': fim - h}[lugar]
        x = self.x0 if lado == 'esquerda' else self.cx - w / 2
        if self.e['texto_fundo']:
            chapa = retangulo(w + 56, h + 48, self.e['texto_fundo'], raio=6)
            self.camadas.append(Camada(chapa, x + w / 2, y + h / 2, de, 'cortina', .35))
            de += .12
        self.por(img, x, y, de, r.get('entrada', self.e['texto_entrada']))

    # ----- tipos -----
    def _midia(self, v):
        codigos = v.get('midias') or [v.get('midia')]
        if not all(codigos):
            raise Erro(f'cena {self.indice + 1}: uma cena "midia" precisa de "midia" ou "midias".')
        n, corte = len(codigos), self.dur / len(codigos)
        pulos = max(1, round(int(v.get('pulos', 1)) / n))
        if int(v.get('pulos', 1)) > 12:
            raise Erro(f'cena {self.indice + 1}: "pulos" vai ate 12.')
        movs = v.get('movimento') or ['aproxima', 'direita', 'afasta', 'esquerda'][self.indice % 4]
        self.trechos = [Trecho(c, self.W, self.H, corte, movs if k == 0 else MOVIMENTOS[(self.indice + k) % 4], v.get('filtro', self.e['filtro']), self.e, v.get('inicio', 0) if k == 0 else 0) for k, c in enumerate(codigos)]
        escurecer = None
        if self.s.get('texto'):  # Um veu so' do lado do texto, para ele ser lido sobre qualquer imagem.
            g = np.linspace(0, 1, self.H, dtype=np.float32)
            lugar = self.e['texto_posicao'] or ('cima' if self.short else 'baixo')
            g = {'cima': np.clip((.62 - g) / .62, 0, 1), 'baixo': np.clip((g - .38) / .62, 0, 1), 'centro': np.clip(1 - np.abs(g - .4) / .4, 0, 1)}[lugar] ** 1.3 * (.35 if self.e['texto_fundo'] else 1)
            escurecer = np.repeat(np.repeat((255 * (1 - .72 * g)).astype(np.uint8)[:, None, None], self.W, 1), 3, 2)

        def pintar(t):
            k = min(n - 1, int(t / corte))
            q = self.trechos[k].quadro(t - k * corte)
            if pulos > 1:  # Troca de enquadramento dentro do mesmo plano, como quem corta para mais perto.
                q = enquadrar(q, *ENQUADRES[min(pulos - 1, int((t - k * corte) / corte * pulos)) % len(ENQUADRES)])
            return cv2.multiply(q, escurecer, scale=1 / 255) if escurecer is not None else q
        self.fundo = pintar

    def _titulo(self, v):
        img = self.letra(v['texto'], 190 if self.short else 200, largura=self.lw, altura=self.lh * .78, destaque=v.get('destaque'), alinhar=v.get('alinhar', 'esquerda'), entrelinha=1.0)
        x = self.x0 if v.get('alinhar', 'esquerda') == 'esquerda' else self.cx - img.shape[1] / 2
        y = self.cy - img.shape[0] / 2 - (self.lh * .05 if v.get('apoio') else 0)
        self.por(img, x, y, .05, v.get('entrada', 'cortina'), dur=.8, zoom=.006)
        if v.get('apoio'):
            self.por(self.letra(v['apoio'], 54, 'texto', largura=self.lw * .9, altura=self.lh * .2), x + 12, y + img.shape[0] + self.lh * .02, .75, 'surge')

    def _numero(self, v):
        try:
            valor = float(v['valor'])
        except (KeyError, TypeError, ValueError):
            raise Erro(f'cena {self.indice + 1}: "valor" precisa ser um numero, sem texto.') from None
        casas, de, dur = int(v.get('casas', 0)), self.hora(v.get('quando'), .15), min(1.6, self.dur * .5)

        def escrito(x):
            s = f'{x:,.{casas}f}'
            if not self.e['idioma'].startswith('en'):
                s = s.replace(',', '_').replace('.', ',').replace('_', '.')
            if casas == 0 and 1000 <= valor <= 2100 and v.get('ano'):
                s = str(round(x))
            return f'{v.get("prefixo", "")}{s}{v.get("sufixo", "")}'
        final = self.letra(escrito(valor), 420 if not self.short else 330, tinta=self.e['destaque'], largura=self.lw, altura=self.lh * .6)
        tam, y = final.shape[0], self.cy - final.shape[0] / 2 - self.lh * .1
        cache = {}

        def contar(q, t):
            if t < de:
                return
            p = suave((t - de) / dur)
            s = escrito(valor * p if p < 1 else valor)
            if s not in cache:
                if len(cache) > 4:
                    cache.clear()
                cache[s] = final if p >= 1 else self.letra(s, 420 if not self.short else 330, tinta=self.e['destaque'], largura=self.lw, altura=self.lh * .6)
            colar(q, cache[s], self.x0 - 12, y + (tam - cache[s].shape[0]) / 2, min(1., (t - de) / .2))
        self.extras.append(contar)
        if v.get('rotulo'):
            self.por(self.letra(v['rotulo'], 68, 'texto', largura=self.lw * .9, altura=self.lh * .26), self.x0, y + tam - self.lh * .01, de + .3, 'sobe')

    def _lista(self, v):
        itens = [i if isinstance(i, dict) else {'texto': i} for i in v['itens']]
        if not 1 <= len(itens) <= 6:
            raise Erro(f'cena {self.indice + 1}: a lista precisa ter de 1 a 6 itens.')
        y = self._titulo_da_cena(v.get('titulo'))
        cada = min((self.y1 - y) / len(itens), self.lh * .24)
        for k, (i, de) in enumerate(zip(itens, self.horas(itens))):
            topo = y + k * cada
            recuo = 0
            if v.get('numerada'):
                n = self.letra(str(k + 1), 100 if self.short else 82, tinta=self.e['destaque'], altura=cada * .8)
                self.por(n, self.x0, topo + (cada - n.shape[0]) / 2, de, 'cresce')
                recuo = self.lw * (.14 if self.short else .07)
            else:
                self.por(retangulo(10, cada * .5, self.e['destaque']), self.x0, topo + cada * .25, de, 'surge')
                recuo = self.lw * (.06 if self.short else .03)
            img = self.letra(i['texto'], 70 if self.short else 60, 'texto', largura=self.lw - recuo, altura=cada * .86, destaque=i.get('destaque'))
            self.por(img, self.x0 + recuo, topo + (cada - img.shape[0]) / 2, de + .05, 'esquerda')

    def _barras(self, v):
        itens = v['itens']
        if not 2 <= len(itens) <= 7 or not all(isinstance(i.get('valor'), (int, float)) and i['valor'] >= 0 for i in itens):
            raise Erro(f'cena {self.indice + 1}: barras precisam de 2 a 7 itens com "nome" e "valor" numerico, sem negativos.')
        y, maior = self._titulo_da_cena(v.get('titulo')), max(i['valor'] for i in itens) or 1
        cada = (self.y1 - y - (self.lh * .07 if v.get('fonte') else 0)) / len(itens)
        nomes = [self.letra(i['nome'], 50, 'texto', largura=self.lw * (.9 if self.short else .24), altura=cada * (.42 if self.short else .8)) for i in itens]
        esq = 0 if self.short else max(n.shape[1] for n in nomes) + self.lw * .015
        for k, (i, nome, de) in enumerate(zip(itens, nomes, self.horas(itens, .3, .6))):
            topo, forte = y + k * cada, i.get('destaque') or not any(j.get('destaque') for j in itens)
            alto = cada * (.34 if self.short else .56)
            by = topo + (cada * .46 if self.short else (cada - alto) / 2)
            valor = self.letra(self._cifra(i['valor'], v), 52, 'texto', altura=alto * 1.1)
            cheio = max(8, (self.lw - esq - self.lw * .17) * i['valor'] / maior)
            self.por(nome, self.x0 if self.short else self.x0 + esq - nome.shape[1], topo if self.short else topo + (cada - nome.shape[0]) / 2, de, 'surge')
            self.camadas.append(Camada(retangulo(cheio, alto, self.e['destaque'] if forte else self.e['apoio'], raio=4), self.x0 + esq + cheio / 2, by + alto / 2, de, 'cortina', .9))
            self.por(valor, self.x0 + esq + cheio + 6, by + (alto - valor.shape[0]) / 2, de + .55, 'surge')
        self._fonte(v)

    def _cifra(self, x, v):
        s = f'{x:,.0f}' if x == round(x) else f'{x:,.1f}'
        if not self.e['idioma'].startswith('en'):
            s = s.replace(',', '_').replace('.', ',').replace('_', '.')
        return f'{v.get("prefixo", "")}{s}{v.get("sufixo", "")}'

    def _fonte(self, v):
        if v.get('fonte'):
            img = self.letra(f'Fonte: {v["fonte"]}', 26, 'texto', largura=self.lw, altura=self.lh * .07)
            self.por(img, self.x0, self.y1 - img.shape[0], .4, 'surge')

    def _linha(self, v):
        pontos = v['pontos']
        if len(pontos) < 3 or not all(len(p) == 2 and isinstance(p[1], (int, float)) for p in pontos):
            raise Erro(f'cena {self.indice + 1}: o grafico de linha precisa de pelo menos 3 pontos no formato ["2010", 42].')
        y = self._titulo_da_cena(v.get('titulo'))
        baixo, alto = self.y1 - self.lh * .16, y + self.lh * .1
        ys = [p[1] for p in pontos]
        piso, teto = min(0, *ys), max(ys)
        # Quando o eixo de baixo e' numerico, a distancia entre os pontos respeita os numeros.
        numeros = [re.sub(r'[^\d,.-]', '', str(p[0])) for p in pontos]
        try:
            xs = [float(n.replace('.', '').replace(',', '.') if not self.e['idioma'].startswith('en') else n.replace(',', '')) for n in numeros]
        except ValueError:
            xs = []
        if not xs or any(b <= a for a, b in zip(xs, xs[1:])):
            xs = list(range(len(pontos)))
        px = [self.x0 + self.lw * .02 + self.lw * .86 * (q - xs[0]) / (xs[-1] - xs[0]) for q in xs]
        py = [baixo - (baixo - alto) * (q - piso) / ((teto - piso) or 1) for q in ys]
        self.camadas.append(Camada(retangulo(self.lw, 3, self.e['texto'], 90), self.x0 + self.lw / 2, baixo, .1, 'surge'))
        for i in {0, len(pontos) // 2, len(pontos) - 1}:
            self.por(self.letra(str(pontos[i][0]), 34, 'texto'), px[i], baixo + 6, .2, 'surge', ancora='centro')
        ponta = self.letra(self._cifra(ys[-1], v), 60, tinta=self.e['destaque'])
        dur, tinta = min(2.4, self.dur * .6), [int(c, 16) for c in (self.e['destaque'][5:7], self.e['destaque'][3:5], self.e['destaque'][1:3])]
        curva = np.float32(list(zip(px, py)))

        def tracar(q, t):
            p = suave((t - .3) / dur) * (len(curva) - 1)
            if p <= 0:
                return
            i = min(int(p), len(curva) - 2)
            fim = curva[i] + (curva[i + 1] - curva[i]) * (p - i)
            traco = np.vstack([curva[:i + 1], fim])
            cv2.polylines(q, [np.round(traco * 16).astype(np.int32)], False, tinta, 8, cv2.LINE_AA, 4)
            cv2.circle(q, tuple(np.round(fim * 16).astype(int).tolist()), 13 * 16, tinta, -1, cv2.LINE_AA, 4)
        self.extras.append(tracar)
        self.por(ponta, min(px[-1] + 12, self.x1 - ponta.shape[1] + 12), py[-1] - ponta.shape[0], .3 + dur * .8, 'surge')
        self._fonte(v)

    def _comparacao(self, v):
        y = self._titulo_da_cena(v.get('titulo'))
        lados = [v['esquerda'], v['direita']]
        for k, (lado, de) in enumerate(zip(lados, self.horas(lados, .25, .45))):
            w, h = (self.lw, (self.y1 - y) / 2 - 16) if self.short else (self.lw / 2 - 24, self.y1 - y)
            x, topo = (self.x0, y + k * (h + 32)) if self.short else (self.x0 + k * (w + 48), y)
            tinta = self.e['destaque'] if k else self.e['texto']
            self.por(retangulo(w, 6, tinta), x, topo, de, 'cortina', dur=.7)
            d = self.letra(lado['titulo'], 84, tinta=tinta, largura=w, altura=h * .3)
            z = topo + 20 + self.por(d, x, topo + 20, de + .1)
            itens = lado.get('itens', [])[:4]
            cada = min((topo + h - z) / max(1, len(itens)), self.lh * .17)
            for j, i in enumerate(itens):
                img = self.letra(i, 56, 'texto', largura=w, altura=cada * .9)
                self.por(img, x, z + j * cada, de + .35 + j * .25, 'surge')

    def _citacao(self, v):
        self.por(self.letra('“', 300, tinta=self.e['destaque'], altura=self.lh * .5), self.x0 - 12, self.y0 - self.lh * .06, 0, 'cresce')
        img = self.letra(v['texto'], 128, largura=self.lw, altura=self.lh * .55, destaque=v.get('destaque'))
        y = self.y0 + self.lh * .2
        self.por(img, self.x0, y, .2, 'sobe', dur=.7)
        if v.get('autor'):
            self.por(self.letra(v['autor'], 52, 'texto', largura=self.lw, altura=self.lh * .14), self.x0, y + img.shape[0] + self.lh * .02, .8, 'surge')

    def _tempo(self, v):
        ev = v['eventos']
        if not 2 <= len(ev) <= 5:
            raise Erro(f'cena {self.indice + 1}: a linha do tempo precisa de 2 a 5 eventos.')
        y, horas = self._titulo_da_cena(v.get('titulo')), self.horas(ev)
        if self.short:
            cada = (self.y1 - y) / len(ev)
            self.camadas.append(Camada(retangulo(4, self.y1 - y - cada * .4, self.e['apoio']), self.x0 + 12, (y + self.y1 - cada * .4) / 2, .1, 'surge'))
        else:
            cada, eixo = self.lw / len(ev), y + (self.y1 - y) * .42
            self.camadas.append(Camada(retangulo(self.lw, 4, self.e['apoio']), self.x0 + self.lw / 2, eixo, .1, 'cortina', 1.))
        for k, (i, de) in enumerate(zip(ev, horas)):
            data = self.letra(i['data'], 88, tinta=self.e['destaque'], largura=(self.lw * .8 if self.short else cada * .92), altura=cada * .34 if self.short else 200)
            corpo = self.letra(i['texto'], 52, 'texto', largura=(self.lw * .86 if self.short else cada * .88), altura=(cada * .5 if self.short else self.y1 - eixo - 50))
            x = self.x0 + (self.lw * .08 if self.short else k * cada)
            topo = y + k * cada if self.short else eixo
            ponto = retangulo(26, 26, self.e['destaque'], raio=13)
            self.por(ponto, self.x0 - 1 if self.short else x, topo + 22 if self.short else eixo - 13, de, 'cresce')
            self.por(data, x - 12, topo if self.short else eixo - 24 - data.shape[0], de + .05)
            self.por(corpo, x - 12, topo + data.shape[0] - 8 if self.short else eixo + 26, de + .15, 'surge')

    def _desenho(self, v):
        """Ilustracao propria em SVG, por camadas: as de tras andam menos que as da frente."""
        camadas = v.get('camadas') or [{'svg': v.get('svg', '')}]
        if len(camadas) > 8:
            raise Erro(f'cena {self.indice + 1}: use no maximo 8 camadas.')
        for k, c in enumerate(camadas):
            fotos = {m: cv2.imread(str(arquivo_de(m))) for m in re.findall(r'\{\{midia:(\w+)\}\}', c['svg'])}
            try:
                img = svg(c['svg'], self.W, self.H, fotos)
            except Erro as e:
                raise Erro(f'cena {self.indice + 1}, camada {k + 1}: {e}') from None
            prof = float(c.get('profundidade', (k + 1) / len(camadas)))
            mov = c.get('movimento', 'aproxima')
            cheia = bool(k == 0 and (img[..., 3] > 250).mean() > .97)
            if cheia:  # Folga para o movimento nao mostrar a borda.
                img = cv2.resize(img, None, fx=1.08, fy=1.08, interpolation=cv2.INTER_CUBIC)
            passo = self.W * .008 * prof
            deriva = {'esquerda': (-passo, 0), 'direita': (passo, 0), 'sobe': (0, -passo), 'desce': (0, passo)}.get(mov, (0, 0))
            zoom = {'aproxima': .011 * prof, 'afasta': -.006 * prof}.get(mov, 0.)
            self.camadas.append(Camada(img, self.W / 2, self.H / 2, self.hora(c.get('quando'), 0 if k == 0 else .12 * k), 'fixo' if cheia else c.get('entrada', 'surge'), .6, zoom=zoom, deriva=deriva, giro=float(c.get('giro', 0))))

    def _cena3d(self, v):
        self.fundo = Tela3D(v, self.W, self.H).quadro

    def _cena2d(self, v):
        def foto(id):
            a = arquivo_de(id)
            q = cv2.VideoCapture(str(a)).read()[1] if a.suffix == '.mp4' else cv2.imread(str(a), cv2.IMREAD_COLOR)
            if q is None:
                raise Erro(f'A midia "{id}" nao abre. Baixe outra.')
            return q
        self.fundo = Tela2D(v, self.receita, self.linha, self.W, self.H, foto).quadro

    # ----- legenda palavra por palavra -----
    def _legenda(self, modo):
        grupos, atual, maximo = [], [], (44 if self.short else 76) if modo == 'frase' else 16 if self.short else 30
        for p in self.palavras:
            if atual and (sum(len(x['p']) + 1 for x in atual) + len(p['p']) > maximo or p['de'] - atual[-1]['ate'] > .45 or atual[-1]['p'][-1] in ('.!?' if modo == 'frase' else '.!?;:')):
                grupos.append(atual)
                atual = []
            atual.append(p)
        if atual:
            grupos.append(atual)
        pronto = []
        for i, g in enumerate(grupos):
            fim = min(g[-1]['ate'] + .35, grupos[i + 1][0]['de'] if i + 1 < len(grupos) else self.dur)
            pronto.append((g[0]['de'], fim, g, {}))
        return pronto

    def _altura_da_legenda(self):
        return self.H * (.5 if self.e['legenda_posicao'] == 'meio' else .7 if self.short else .87)

    def _pintar_frase(self, q, t):
        for de, ate, g, cache in self.legenda:
            if de - .04 <= t < ate:
                if 0 not in cache:
                    frase = ' '.join(limpo(p['p']) for p in g)
                    if self.e.get('legenda_maiuscula') is True and self.short:
                        frase = frase.upper()
                    chapa = self.e['legenda_fundo']
                    base = min(self.W, self.H) / 1080
                    tam, cabe = round((60 if self.short else 50) * base), self.W * (.84 if self.short else .72)
                    inteira = fonte(self.e['fonte_legenda'], tam, 600).getlength(frase)
                    if inteira > cabe:  # Duas linhas parecidas, em vez de uma cheia e uma palavra solta.
                        cabe = min(cabe, inteira / math.ceil(inteira / cabe) * 1.14)
                    img = texto(frase, self.e['fonte_legenda'], tam, self.e['legenda_cor'], largura=cabe, altura=self.H * .16, alinhar='centro', contorno=0 if chapa else 4, peso=600, entrelinha=1.0)
                    if chapa:
                        h, w = img.shape[:2]
                        fundo_ = retangulo(w + 28, h + 12, chapa, alfa=225, raio=8)
                        colado = fundo_.copy()
                        a = img[..., 3:].astype(np.float32) / 255
                        colado[6:6 + h, 14:14 + w, :3] = (colado[6:6 + h, 14:14 + w, :3] * (1 - a) + img[..., :3] * a).astype(np.uint8)
                        colado[6:6 + h, 14:14 + w, 3] = np.maximum(colado[6:6 + h, 14:14 + w, 3], img[..., 3])
                        img = colado
                    cache[0] = img
                img = cache[0]
                colar(q, img, (self.W - img.shape[1]) / 2, self._altura_da_legenda() - img.shape[0] / 2)
                return

    def _pintar_legenda(self, q, t):
        for de, ate, g, cache in self.legenda:
            if de - .04 <= t < ate:
                k = max([i for i, p in enumerate(g) if p['de'] <= t + .04], default=0)
                if k not in cache:
                    from PIL import Image, ImageDraw
                    from .desenho import cor
                    ps = [limpo(p['p']).strip('"“”').upper() if self.e.get('legenda_maiuscula', True) else limpo(p['p']) for p in g]
                    tam = 104 if self.short else 72
                    while True:
                        f = fonte(self.e['fonte_legenda'], tam, 800)
                        w = f.getlength(' '.join(ps))
                        if w <= self.W * .86 or tam < 40:
                            break
                        tam = int(tam * .93)
                    im = Image.new('RGBA', (int(w) + 60, int(tam * 1.6) + 40), (0, 0, 0, 0))
                    d, x = ImageDraw.Draw(im), 30.
                    for i, p in enumerate(ps):
                        d.text((x, 20), p, font=f, fill=cor(self.e['destaque'] if i == k else self.e['legenda_cor']) + (255,), stroke_width=max(5, tam // 13), stroke_fill=(0, 0, 0, 255))
                        x += f.getlength(p + ' ')
                    cache[k] = rgba_para_camada(np.asarray(im))
                img = cache[k]
                colar(q, img, (self.W - img.shape[1]) / 2, self._altura_da_legenda() - img.shape[0] / 2)
                return

    def quadro(self, t):
        q = self.fundo(t)
        for c in self.camadas:
            c.pintar(q, t)
        for x in self.extras:
            x(q, t)
        if self.legenda:
            self.pintor(q, t)
        return q
