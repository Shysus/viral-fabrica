"""Narracao com as vozes do Google AI Studio, pedidas pelo Viral Engine: a chave nao passa por aqui.

O Google devolve so' o som. O tempo de cada palavra sai da comparacao com a mesma fala dita pela voz da fabrica, que ja' vem marcada.
A cota gratis e' de poucos pedidos por dia, entao varias cenas vao juntas em um pedido e sao separadas depois.
"""
import base64
import hashlib
import io
import json
import time
import wave

import numpy as np

from . import sistema
from .base import Depois, Erro, NO_PC, TRABALHO, ffmpeg
from .voz import JUNTA, TAXA_DA_VOZ, falar, separar, vozes_de

#: nome -> (f ou m, jeito)
VOZES = {
    'achernar': ('f', 'suave'), 'aoede': ('f', 'descontraida'), 'autonoe': ('f', 'brilhante'), 'callirrhoe': ('f', 'tranquila'), 'despina': ('f', 'macia'), 'erinome': ('f', 'clara'), 'gacrux': ('f', 'madura'), 'kore': ('f', 'firme'),
    'laomedeia': ('f', 'animada'), 'leda': ('f', 'jovem'), 'pulcherrima': ('f', 'expressiva'), 'sulafat': ('f', 'calorosa'), 'vindemiatrix': ('f', 'gentil'), 'zephyr': ('f', 'viva'),
    'achird': ('m', 'amigavel'), 'algenib': ('m', 'rouca'), 'algieba': ('m', 'macia'), 'alnilam': ('m', 'firme'), 'charon': ('m', 'informativa'), 'enceladus': ('m', 'sussurrada'), 'fenrir': ('m', 'empolgada'), 'iapetus': ('m', 'clara'),
    'orus': ('m', 'firme'), 'puck': ('m', 'animada'), 'rasalgethi': ('m', 'informativa'), 'sadachbia': ('m', 'viva'), 'sadaltager': ('m', 'de quem entende'), 'schedar': ('m', 'equilibrada'), 'umbriel': ('m', 'tranquila'), 'zubenelgenubi': ('m', 'casual'),
}
BLOCO, ESPACO, PRAZO = 1300, .45, 480
RESERVA = 'reserva.json'


def do_google(voz):
    return str(voz).startswith('gg_') and voz[3:] in VOZES


def local(voz, idioma):
    """A voz da fabrica do mesmo genero: serve de regua para os tempos e de reserva."""
    opcoes, genero = vozes_de(idioma)[1], VOZES[voz[3:]][0]
    return next((v for v in opcoes if v[1] == genero), opcoes[0])


def _pedido(r, c):
    return c['fala'], c.get('voz', r['voz']), c.get('direcao', r.get('direcao', '')) or '', float(c.get('velocidade', r['velocidade']))


def _arquivo(pedido, idioma):
    pasta = TRABALHO / 'voz'
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / ('g' + hashlib.sha256(json.dumps([*pedido, idioma, 1]).encode()).hexdigest()[:20] + '.npy')


def reserva():
    a = TRABALHO / 'voz' / RESERVA
    return json.loads(a.read_text()) if a.exists() else None


def _tom(fala, voz, idioma, vel, tom):
    """A mesma voz mais aguda ou mais grave, sem mudar a pressa: cada personagem soa diferente, mesmo com poucas vozes."""
    if abs(tom - 1) < .01:
        return falar(fala, voz, idioma, vel)
    audio, tempos = falar(fala, voz, idioma, round(vel / tom, 3))
    n = round(len(audio) / tom)
    return np.interp(np.arange(n) * tom, np.arange(len(audio)), audio).astype(np.float32), [{**p, 'de': round(p['de'] / tom, 3), 'ate': round(p['ate'] / tom, 3)} for p in tempos]


def da_cena(r, c):
    """(audio em 24 kHz, palavras com tempo) da fala de uma cena, seja qual for a voz."""
    fala, voz, direcao, vel = _pedido(r, c)
    if not do_google(voz):
        return _tom(fala, voz, r['idioma'], vel, float(c.get('tom', 1)))
    a = _arquivo((fala, voz, direcao, vel), r['idioma'])
    if a.exists() and not reserva():
        return np.load(a), json.loads(a.with_suffix('.json').read_text())
    return falar(fala, local(voz, r['idioma']), r['idioma'], vel)


def preparar(r, avisar=print):
    """Narra o que ainda falta. Se a cota acabar, o video inteiro passa para a voz da fabrica: trocar no meio chamaria atencao."""
    if reserva():
        return
    faltam = {}
    for c in r['cenas']:
        if c.get('fala') and do_google(c.get('voz', r['voz'])):
            p = _pedido(r, c)
            if not _arquivo(p, r['idioma']).exists():
                faltam.setdefault((p[1], p[2]), dict())[p] = True
    blocos = []
    for (voz, direcao), pedidos in faltam.items():
        atual, tam = [], 0
        for p in pedidos:
            if atual and tam + len(p[0]) > BLOCO:
                blocos.append((voz, direcao, atual))
                atual, tam = [], 0
            atual.append(p)
            tam += len(p[0])
        blocos.append((voz, direcao, atual))
    inicio = time.monotonic()
    for i, (voz, direcao, pedidos) in enumerate(blocos, 1):
        if not NO_PC and time.monotonic() - inicio > PRAZO:
            raise Erro(f'A narracao do Google esta no bloco {i} de {len(blocos)}. O que ja foi feito esta guardado: rode o mesmo comando de novo.')
        avisar(f'Narracao do Google: bloco {i} de {len(blocos)}.')
        try:
            _narrar(voz, direcao, pedidos, r['idioma'])
        except Erro as e:
            dados, motivo = getattr(e, 'dados', {}), str(e)
            if getattr(e, 'codigo', '') == 'trabalho_encerrado':
                raise
            if dados.get('semCota') == 'esperar':
                raise Depois('A cota de voz do Google acabou por hoje, e você pediu para esperar em vez de trocar a voz.', 120) from None
            if NO_PC and getattr(e, 'codigo', None) is None:  # Sem internet: esperar e' melhor que trocar a voz do video.
                raise Depois('Sem internet para gravar a narração.', 5) from None
            (TRABALHO / 'voz' / RESERVA).write_text(json.dumps({'motivo': motivo}, ensure_ascii=False))
            avisar(f'A voz do Google nao veio ({motivo}). Este video segue inteiro com a voz da fabrica. Conte isso ao dono no resumo final.')
            return


def _narrar(voz, direcao, pedidos, idioma):
    ditos, regua, marcas, t = [], [], [], 0.
    for fala, *_ in pedidos:
        ditos.append(separar(fala)[0].replace(JUNTA, ' '))
        som, palavras = falar(fala, local(voz, idioma), idioma)
        marcas.append([{**p, 'de': p['de'] + t, 'ate': p['ate'] + t} for p in palavras])
        regua += [som, np.zeros(int(ESPACO * TAXA_DA_VOZ), np.float32)]
        t += len(som) / TAXA_DA_VOZ + ESPACO
    regua = np.concatenate(regua)
    for tentativa in (1, 2):
        som = _pedir('\n\n'.join(ditos), voz, direcao)
        if .45 < len(som) / len(regua) < 2.3:
            break
        if tentativa == 2:
            raise Erro('a narracao veio com um tamanho que nao combina com o texto')
    for p, (trecho, palavras) in zip(pedidos, separar_cenas(som, regua, marcas)):
        if p[3] != 1:
            trecho = np.frombuffer(_acelerar(trecho, p[3]), '<f4').copy()
            palavras = [{**w, 'de': round(w['de'] / p[3], 3), 'ate': round(w['ate'] / p[3], 3)} for w in palavras]
        a = _arquivo(p, idioma)
        a.with_suffix('.json').write_text(json.dumps(palavras, ensure_ascii=False))
        np.save(a, trecho)


def _acelerar(som, k):
    pasta = TRABALHO / 'voz'
    som.astype('<f4').tofile(pasta / 'a.f32')
    ffmpeg('-f', 'f32le', '-ar', TAXA_DA_VOZ, '-ac', 1, '-i', pasta / 'a.f32', '-af', f'atempo={k}', '-f', 'f32le', pasta / 'b.f32')
    return (pasta / 'b.f32').read_bytes()


def _pedir(texto, voz, direcao):
    esperas = 0
    while True:
        try:
            r = sistema.pedir('POST', f'/trabalho/{sistema.ficha()["id"]}/voz', {'texto': texto, 'voz': voz, 'direcao': direcao}, tentativas=3)
            break
        except Erro as e:
            # Tres pedidos por minuto: o Google diz quanto falta.
            if getattr(e, 'codigo', '') != 'ia_devagar' or esperas >= 6:
                raise
            esperas += 1
            time.sleep(getattr(e, 'dados', {}).get('espera', 30) + 1)
    som = [x for s in r.get('steps', []) if s.get('type') == 'model_output' for x in s.get('content', []) if x.get('type') == 'audio' and x.get('data')]
    if not som:
        raise Erro('o Google respondeu sem audio')
    return decodificar(base64.b64decode(som[-1]['data']))


def decodificar(b):
    taxa = TAXA_DA_VOZ
    if b[:4] == b'RIFF':
        with wave.open(io.BytesIO(b)) as w:
            taxa, canais, b = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    else:
        canais = 1
    x = np.frombuffer(b[:len(b) // 2 * 2], '<i2').astype(np.float32) / 32768
    if canais > 1:
        x = x[:len(x) // canais * canais].reshape(-1, canais).mean(1)
    if taxa != TAXA_DA_VOZ:
        n = int(len(x) * TAXA_DA_VOZ / taxa)
        x = np.interp(np.arange(n) * taxa / TAXA_DA_VOZ, np.arange(len(x)), x).astype(np.float32)
    return x


# ===== o tempo de cada palavra =====
PASSO = 240  # 10 ms


def _tracos(x):
    """Como cada instante soa, sem depender de quem fala: cepstro de 12 valores, energia e a variacao deles."""
    j, n = 600, max(1, (len(x) - 600) // PASSO + 1)
    if len(x) < j:
        x = np.pad(x, (0, j - len(x)))
    x = np.append(x[0], x[1:] - .95 * x[:-1])
    q = np.lib.stride_tricks.sliding_window_view(x, j)[::PASSO][:n] * np.hanning(j)
    p = np.abs(np.fft.rfft(q, 1024)) ** 2
    mel, hz = lambda f: 2595 * np.log10(1 + f / 700), np.fft.rfftfreq(1024, 1 / TAXA_DA_VOZ)
    cortes = np.linspace(mel(120), mel(7500), 28)
    m = mel(hz)
    banco = np.stack([np.clip(np.minimum((m - a) / (b - a), (c - m) / (c - b)), 0, None) for a, b, c in zip(cortes, cortes[1:], cortes[2:])])
    e = np.log(p @ banco.T + 1e-6)
    k = np.cos(np.pi / 26 * (np.arange(26) + .5) * np.arange(1, 13)[:, None])
    f = np.concatenate([e @ k.T, np.log(p.sum(1) + 1e-6)[:, None]], 1)
    f = (f - f.mean(0)) / (f.std(0) + 1e-6)
    f[:, -1] *= 2.2
    d = np.gradient(f, axis=0) * 2
    return np.concatenate([f, d], 1).astype(np.float32)


def alinhar(a, b):
    """Para cada instante de a (10 ms), o primeiro e o ultimo instante de b que lhe correspondem."""
    A, B = _tracos(a), _tracos(b)
    n, m = len(A), len(B)
    veio, multa = np.zeros((n, m), np.uint8), .6
    ant2, ant1 = np.full(n + 1, np.inf, np.float32), np.full(n + 1, np.inf, np.float32)  # diagonais anteriores, indice i + 1
    for d in range(n + m - 1):
        i = np.arange(max(0, d - m + 1), min(n, d + 1))
        custo = np.sqrt(((A[i] - B[d - i]) ** 2).sum(1))
        op = np.stack([ant2[i] if d else np.zeros(1, np.float32), ant1[i] + multa, ant1[i + 1] + multa])
        if d == 0:
            op[:] = 0
        k = op.argmin(0)
        veio[i, d - i] = k
        atual = np.full(n + 1, np.inf, np.float32)
        atual[i + 1] = op[k, np.arange(len(i))] + custo
        ant2, ant1 = ant1, atual
    de, ate = np.full(n, m), np.zeros(n, int)
    i, j = n - 1, m - 1
    while True:
        de[i], ate[i] = min(de[i], j), max(ate[i], j)
        if i == 0 and j == 0:
            break
        k = veio[i, j]
        if i == 0:
            j -= 1
        elif j == 0:
            i -= 1
        else:
            i, j = (i - 1, j - 1) if k == 0 else (i - 1, j) if k == 1 else (i, j - 1)
    return de, ate


def separar_cenas(som, regua, marcas):
    """Leva os tempos da regua para o som novo e corta no silencio entre uma cena e outra."""
    de, ate = alinhar(regua, som)
    q = lambda t: min(len(de) - 1, max(0, round(t * TAXA_DA_VOZ / PASSO)))  # noqa: E731
    forca = np.sqrt(np.convolve(som ** 2, np.ones(480) / 480, 'same') + 1e-12)
    piso = max(np.percentile(forca, 95) * .03, 1e-4)
    novas = [[{**p, 'de': float(de[q(p['de'])]) * .01, 'ate': float(ate[q(p['ate'])]) * .01} for p in cena] for cena in marcas]
    cortes = [0]
    for x, y in zip(novas, novas[1:]):
        a, b = int((x[-1]['ate'] - .12) * TAXA_DA_VOZ), int((y[0]['de'] + .12) * TAXA_DA_VOZ)
        a, b = max(cortes[-1], min(a, b)), min(len(som), max(a, b) + 1)
        j = forca[a:b]
        baixo = j <= max(piso, j.min() * 1.3)  # O meio do silencio mais comprido.
        bordas = np.flatnonzero(np.diff(np.concatenate([[0], baixo.astype(int), [0]])))
        ini, fim = max(zip(bordas[::2], bordas[1::2]), key=lambda p: p[1] - p[0]) if len(bordas) else (0, len(j))
        cortes.append(a + (ini + fim) // 2)
    cortes.append(len(som))
    saida = []
    for cena, a, b in zip(novas, cortes, cortes[1:]):
        alto = np.flatnonzero(forca[a:b] > piso)
        x, y = (max(a, a + alto[0] - 1200), min(b, a + alto[-1] + 2400)) if len(alto) else (a, b)
        t0, dur, ult, palavras = x / TAXA_DA_VOZ, (y - x) / TAXA_DA_VOZ, 0., []
        for p in cena:
            i = min(dur, max(ult, p['de'] - t0))
            f = min(dur, max(i + .04, p['ate'] - t0))
            palavras.append({**p, 'de': round(i, 3), 'ate': round(f, 3)})
            ult = i
        for p, s in zip(palavras, palavras[1:]):
            p['ate'] = min(p['ate'], max(s['de'], p['de'] + .02))
        trecho = som[x:y].copy()
        r = min(240, len(trecho) // 2)
        if r:
            trecho[:r] *= np.linspace(0, 1, r)
            trecho[-r:] *= np.linspace(1, 0, r)
        saida.append((trecho.astype(np.float32), palavras))
    return saida
