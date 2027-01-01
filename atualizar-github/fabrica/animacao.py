"""Liga a receita aos dois estudios de animacao: o 3D (Blender) e o 2D (SVG quadro a quadro)."""
import hashlib
import json
import math
import os
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

from . import remoto, sistema
from .base import Erro, FONTES, QUADROS, RAIZ, TAMANHOS, TRABALHO

BLENDER = Path(os.environ.get('FABRICA_BLENDER', '/opt/fabrica3d/bin/python'))
#: parte do tamanho final e amostras de luz por ponto, na nuvem
QUALIDADES = {'rapida': (.5, 3), 'normal': (.6667, 4), 'alta': (.8334, 10)}
#: com placa de video, o PC do dono desenha cada ponto do quadro final, em mais quadros
QUALIDADES_DO_PC, QUADROS_DO_PC = {'rapida': 10, 'normal': 14, 'alta': 20}, 35
VERSAO = 2


class Falta(Exception):
    """A parte 3D nao coube no tempo deste comando. Rodar de novo continua de onde parou."""


def boca(audio, dur, antes=0.):
    """A forca da voz, 30 vezes por segundo, de 0 a 1: e' o que abre a boca dos personagens."""
    passo = 800  # 24 kHz / 30
    n = len(audio) // passo
    if not n:
        return []
    v = np.sqrt((np.asarray(audio[:n * passo], np.float32).reshape(n, passo) ** 2).mean(1))
    v = np.clip(v / (np.percentile(v, 92) or 1), 0, 1) ** .8
    v[v < .1] = 0
    v = np.convolve(np.pad(v, 1, mode='edge'), [.2, .6, .2], 'valid')
    return [0.] * round(antes * 30) + [round(float(x), 2) for x in v]


def ajustes(r, v, placa=False):
    """Quadros por segundo e qualidade, com o que a receita pede."""
    a, tres, short = {**(r.get('animacao') or {}), **{k: v[k] for k in ('quadros', 'qualidade') if v.get(k)}}, v['tipo'] == 'cena3d', r['formato'] == 'short'
    pedidos = int(a.get('quadros') or 0)
    # Ate' 12 e' escolha de estilo, como na massinha. O resto era economia, e com a placa nao precisa.
    quadros = (pedidos if 0 < pedidos <= 12 else QUADROS_DO_PC) if placa and tres else min(30, pedidos or ((24 if short else 15) if tres else 15))
    return quadros, a.get('qualidade') or ('normal' if short or placa else 'rapida')


def taxa(r):
    """Quadros por segundo do video pronto. Decidida uma vez por trabalho: se ela mudasse no meio, as cenas prontas seriam perdidas."""
    if not any(c['visual']['tipo'] == 'cena3d' for c in r['cenas']):
        return QUADROS
    guardada = TRABALHO / 'taxa.json'
    try:
        quem = sistema.ficha()['id']
    except Exception:  # noqa: BLE001 - receita feita a' mao, sem trabalho do sistema
        quem = ''
    antes = json.loads(guardada.read_text()) if guardada.exists() else {}
    if quem and antes.get('trabalho') == quem:
        return antes['taxa']
    pc = remoto.situacao()
    t = QUADROS_DO_PC if pc and pc['placa'] else QUADROS
    if quem:
        TRABALHO.mkdir(parents=True, exist_ok=True)
        guardada.write_text(json.dumps({'trabalho': quem, 'taxa': t}))
    return t


def _dados(r, c, l, rascunho, placa=False):
    v, (W, H) = c['visual'], TAMANHOS[r['formato']]
    fps, qualidade = ajustes(r, v, placa)
    parte, amostras = (.25 if W > H else .3334, 3) if rascunho else QUALIDADES[qualidade]
    if placa:
        parte, amostras = 1., QUALIDADES_DO_PC[qualidade]
    e = r['estilo']
    return {'dur': l['dur'], 'fps': fps, 'W': round(W * parte / 2) * 2, 'H': round(H * parte / 2) * 2, 'palavras': l['palavras'], 'cores': {k: e[k] for k in ('fundo', 'texto', 'destaque', 'apoio')},
            'boca': l.get('boca', []), 'amostras': amostras, 'mundo': r.get('mundo3d') or '', 'codigo': v['codigo'], 'fontes': str(FONTES), 'caprichado': qualidade == 'alta' and not rascunho}


def pasta(d):
    motor = (Path(__file__).parent / 'estudio3d.py').read_bytes()
    return TRABALHO / '3d' / hashlib.sha256(json.dumps(d, sort_keys=True).encode() + motor + bytes([VERSAO])).hexdigest()[:16]


def instalar(avisar=print):
    if (BLENDER.parent.parent / 'pronto').exists():
        return
    avisar('Instalando o Blender. So na primeira cena 3D, leva cerca de 1 minuto.')
    p = subprocess.run(['bash', str(RAIZ / 'preparar.sh'), '3d'], capture_output=True, text=True)
    if p.returncode:
        raise Erro('O Blender nao instalou neste ambiente: ' + (p.stdout + p.stderr)[-500:])


def _rodar(d, quadros, destino, prazo, contar):
    """Desenha os quadros que faltam. Devolve falso se o prazo acabou antes."""
    destino.mkdir(parents=True, exist_ok=True)
    pedido = destino / 'pedido.json'
    pedido.write_text(json.dumps({**d, 'quadros': quadros, 'saida': str(destino)}))
    # O codigo da cena roda sem as variaveis do ambiente: ele so' precisa desenhar.
    limpo = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'TMPDIR') if k in os.environ}
    p = subprocess.Popen([str(BLENDER), str(Path(__file__).parent / 'estudio3d.py'), str(pedido)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=limpo, cwd=destino)
    fim, inteiro, ultimas = False, False, []
    try:
        for x in p.stdout:
            if x.startswith('QUADRO'):
                contar()
                if time.time() > prazo:
                    fim = True
                    break
            elif x.startswith('FALHA'):
                raise Erro(x[6:].strip())
            else:
                ultimas = [*ultimas[-12:], x.rstrip()]
        inteiro = not fim
    finally:  # Prazo, erro ou Ctrl+C: o Blender nao pode ficar rodando sozinho.
        if not inteiro:
            p.kill()
        p.stdout.close()
        p.wait()
    if not fim and p.returncode:
        raise Erro('o Blender parou: ' + ' | '.join(u for u in ultimas if u)[-400:])
    return not fim


def preparar(r, linha, avisar=print, prazo=None, so=None, momentos=None):
    """Garante os quadros de todas as cenas 3D e devolve a receita com o lugar de cada uma. Com `momentos`, faz so' um rascunho deles."""
    tres = [i for i, c in enumerate(r['cenas']) if c['visual']['tipo'] == 'cena3d' and (so is None or i in so)]
    if not tres:
        return r
    pc = remoto.situacao() if not momentos else None
    if not pc:
        instalar(avisar)
    r = {**r, 'cenas': [{**c, 'visual': dict(c['visual'])} for c in r['cenas']]}
    planos = []
    for i in tres:
        d = _dados(r, r['cenas'][i], linha[i], bool(momentos))
        n = max(1, math.ceil(linha[i]['dur'] * d['fps']))
        if not momentos:  # Cena que o PC ja' entregou vale mesmo que ele tenha sido desligado depois.
            melhor = _dados(r, r['cenas'][i], linha[i], False, True)
            if (pc and pc['placa']) or all((pasta(melhor) / a).exists() for a in ('meta.json', f'{n - 1:05}.jpg')):
                d = melhor
        quais = sorted({min(n - 1, int(linha[i]['dur'] * m * d['fps'])) for m in momentos}) if momentos else list(range(n))
        p = pasta(d)
        r['cenas'][i]['visual']['_quadros'] = str(p)
        r['cenas'][i]['visual']['_fps'] = d['fps']
        faltam = [q for q in quais if not (p / f'{q:05}.jpg').exists()]
        if faltam or not (p / 'meta.json').exists():
            planos.append((i, d, faltam or quais[:1], p))
    if pc and planos:
        sobram = remoto.desenhar([(i, d, max(1, math.ceil(linha[i]['dur'] * d['fps'])), p) for i, d, _, p in planos], avisar, prazo or math.inf, Falta)
        planos = []
        if sobram:
            instalar(avisar)
        for i, *_ in sobram:  # Na nuvem, no tamanho que cabe no tempo dela.
            d = _dados(r, r['cenas'][i], linha[i], False)
            p = pasta(d)
            r['cenas'][i]['visual']['_quadros'] = str(p)
            planos.append((i, d, [q for q in range(max(1, math.ceil(linha[i]['dur'] * d['fps']))) if not (p / f'{q:05}.jpg').exists()] or [0], p))
    total, estado = sum(len(x[2]) for x in planos), {'feitos': 0, 'inicio': time.time(), 'aviso': time.time()}

    def contar():
        estado['feitos'] += 1
        if not momentos and time.time() - estado['aviso'] > 45:
            estado['aviso'] = time.time()
            falta = (time.time() - estado['inicio']) / estado['feitos'] * (total - estado['feitos'])
            avisar(f'3D: {estado["feitos"]} de {total} quadros, faltam uns {max(1, round(falta / 60))} min.')
    for i, d, faltam, p in planos:
        try:
            pronto = _rodar(d, faltam, p, prazo or math.inf, contar)
        except Erro as e:
            raise Erro(f'cena {i + 1}: {e}') from None
        if not pronto:
            falta = (time.time() - estado['inicio']) / max(1, estado['feitos']) * (total - estado['feitos'])
            raise Falta(f'{estado["feitos"]} quadros 3D prontos agora, faltam {total - estado["feitos"]}: cerca de {max(1, round(falta / 60))} min.')
    return r


class Tela3D:
    """Le os quadros prontos de uma cena 3D e os leva ao tamanho do video."""

    def __init__(self, v, W, H):
        self.pasta, self.fps, self.W, self.H, self.n, self.q = Path(v.get('_quadros') or '.'), v.get('_fps', 24), W, H, None, None
        self.tem = sorted(int(a.stem) for a in self.pasta.glob('[0-9]*.jpg') if a.stem.isdigit()) if v.get('_quadros') else []
        meta = json.loads((self.pasta / 'meta.json').read_text()) if (self.pasta / 'meta.json').exists() else {}
        self.brilho, self.claroes, self.cru = meta.get('brilho', 0), meta.get('claroes', []), None
        if not self.tem:
            raise Erro('os quadros 3D desta cena ainda nao foram feitos')

    def quadro(self, t):
        alvo = int(t * self.fps + 1e-6)
        n = alvo if (self.pasta / f'{alvo:05}.jpg').exists() else min(self.tem, key=lambda k: abs(k - alvo))
        if n != self.n:
            q = cv2.imread(str(self.pasta / f'{n:05}.jpg'))
            inteiro = q.shape[1] == self.W
            if not inteiro:
                q = cv2.resize(q, (self.W, self.H), interpolation=cv2.INTER_CUBIC)
            if self.brilho:  # Halo: so' o que ja' esta' muito claro se espalha.
                p = cv2.resize(q, (self.W // 4, self.H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
                p *= np.clip((p.max(2, keepdims=True) - 205) / 50, 0, 1)
                halo = cv2.GaussianBlur(p, (0, 0), self.W / 240) * .6 + cv2.GaussianBlur(p, (0, 0), self.W / 70) * .5
                halo = cv2.resize(halo, (self.W, self.H)) * self.brilho
                q = (255 - (255 - q.astype(np.float32)) * (1 - np.clip(halo, 0, 255) / 255)).astype(np.uint8)
                self.q, self.n = q, n
            elif inteiro:  # Ja' veio no tamanho final: mexer aqui so' criaria degraus nas bordas.
                self.q, self.n = q, n
            else:  # Devolve a nitidez que o aumento tira.
                self.q, self.n = cv2.addWeighted(q, 1.45, cv2.GaussianBlur(q, (0, 0), 2.2), -.45, 0), n
        q = self.q.copy()
        for em, dura, r, g, b, forca in self.claroes:
            k = (t - em) / dura
            if 0 <= k < 1:
                k = forca * (1 - k) ** 1.6
                q = cv2.addWeighted(q, 1 - k, np.full_like(q, (b, g, r)), k, 0)
        return q


class Tela2D:
    """Desenha a cena 2D na hora, um SVG por quadro."""

    def __init__(self, v, r, l, W, H, foto):
        import re
        from . import estudio2d
        self.W, self.H, self.v = W, H, v
        self.fps = ajustes(r, v)[0]
        self.pixel = max(1, int(v.get('pixel', 1)))
        d = {'dur': l['dur'], 'fps': self.fps, 'W': W, 'H': H, 'palavras': l['palavras'], 'cores': {k: r['estilo'][k] for k in ('fundo', 'texto', 'destaque', 'apoio')}, 'boca': l.get('boca', [])}
        self.fotos, self.foto, self.re, self.n, self.q = {}, foto, re, None, None
        try:
            self.m = estudio2d._abrir(d, [('mundo', r.get('mundo2d') or ''), ('cena', v['codigo'])])
        except Exception as e:  # noqa: BLE001
            raise Erro(explicar(e)) from None

    def _imagem(self, m):
        if m[1] not in self.fotos:
            import base64
            q = self.foto(m[1])
            k = min(1., 1400 / max(q.shape[:2]))
            ok, b = cv2.imencode('.jpg', cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
            self.fotos[m[1]] = 'data:image/jpeg;base64,' + base64.b64encode(b).decode()
        return self.fotos[m[1]]

    def quadro(self, t):
        from .desenho import svg
        n = int(t * self.fps + 1e-6)
        if n != self.n:
            t = self.m._t = n / self.fps
            try:
                s = self.m.quadro(t)
            except Exception as e:  # noqa: BLE001
                raise Erro(f'no segundo {t:.1f}, {explicar(e)}') from None
            s = self.re.sub(r'\{\{midia:(\w+)\}\}', self._imagem, s if isinstance(s, str) else ''.join(s))
            w, h = self.W // self.pixel, self.H // self.pixel
            q = svg(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.W} {self.H}">{s}</svg>', w, h)
            a = q[..., 3:].astype(np.float32) / 255
            base = np.float32([int(self.m.cores['fundo'][i:i + 2], 16) for i in (5, 3, 1)])
            q = (q[..., :3] * a + base * (1 - a)).astype(np.uint8)
            if self.pixel > 1:
                q = cv2.resize(q, (self.W, self.H), interpolation=cv2.INTER_NEAREST)
            c = getattr(self.m, 'camera', None)
            if callable(c):
                z, x, y = c(t)
                M = np.float32([[z, 0, self.W / 2 - z * x], [0, z, self.H / 2 - z * y]])
                if z >= 1:
                    M[0, 2], M[1, 2] = min(0, max(self.W - self.W * z, M[0, 2])), min(0, max(self.H - self.H * z, M[1, 2]))
                q = cv2.warpAffine(q, M, (self.W, self.H), flags=cv2.INTER_NEAREST if self.pixel > 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            self.q, self.n = q, n
        return self.q.copy()


def explicar(e):
    """O erro do codigo da cena, com a linha onde aconteceu."""
    import traceback
    if isinstance(e, SyntaxError):
        return f'{e.msg} ({e.filename} linha {e.lineno})'
    onde = [f'{q.filename} linha {q.lineno}' for q in traceback.extract_tb(e.__traceback__) if q.filename in ('mundo', 'cena')]
    return f'{type(e).__name__}: {e}' + (f' ({onde[-1]})' if onde else '')
