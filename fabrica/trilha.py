"""Musica e efeitos criados por calculo, na hora. Nao ha gravacao de ninguem, entao nao ha direito autoral para reclamar."""
import zlib

import numpy as np

from .base import TAXA, Erro

CLIMAS = {
    # bpm, acordes (semitons a partir da tonica), brilho, pulso, percussao
    'calmo': (72, [[0, 4, 7, 11], [9, 12, 16, 19], [5, 9, 12, 16], [7, 11, 14, 17]], .35, .35, 0),
    'curioso': (96, [[0, 3, 7, 10], [5, 8, 12, 15], [3, 7, 10, 14], [10, 14, 17, 20]], .55, .8, .25),
    'misterio': (66, [[0, 3, 7, 14], [8, 12, 15, 19], [5, 8, 12, 15], [7, 10, 14, 17]], .22, .3, 0),
    'tensao': (84, [[0, 3, 7, 8], [1, 5, 8, 12], [0, 3, 6, 10], [-2, 1, 5, 8]], .3, .7, .4),
    'energia': (118, [[0, 3, 7, 10], [8, 12, 15, 19], [3, 7, 10, 14], [10, 14, 17, 20]], .7, 1, 1),
    'epico': (90, [[0, 3, 7, 12], [8, 12, 15, 20], [3, 7, 10, 15], [10, 14, 17, 22]], .5, .7, .7),
}
EFEITOS = ('impacto', 'sopro', 'toque', 'sobe', 'digital')


def _eco(x, sorte, segundos=2.2, molhado=.35):
    """Reverberacao: ruido que some aos poucos, diferente em cada lado."""
    n = int(segundos * TAXA)
    queda = np.exp(-np.linspace(0, 7, n))
    m = len(x) + n
    saida = np.zeros((m, 2), np.float32)
    for lado in (0, 1):
        r = sorte.normal(size=n) * queda
        r = np.convolve(r, np.ones(9) / 9, 'same')
        r /= np.sqrt((r ** 2).sum()) + 1e-9
        saida[:, lado] = np.fft.irfft(np.fft.rfft(x[:, lado], m) * np.fft.rfft(r, m), m)
    saida[:len(x)] = saida[:len(x)] * molhado + x * (1 - molhado * .5)
    saida[len(x):] *= molhado
    return saida


def _nota(freq, dur, brilho, ataque, soltura):
    t = np.arange(int(dur * TAXA)) / TAXA
    onda = sum((brilho ** h) / (h + 1) * np.sin(2 * np.pi * freq * (h + 1) * t * (1 + .0007 * (h % 2))) for h in range(6))
    env = np.minimum(1, t / ataque) * np.minimum(1, np.maximum(0, dur - t) / soltura)
    return (onda * env).astype(np.float32)


def musica(clima, segundos, semente=''):
    """Um trecho de quatro acordes que se repete, com variacoes, ate' cobrir o video. Cada semente soa diferente."""
    if clima not in CLIMAS:
        raise Erro(f'Clima de musica desconhecido: "{clima}". Use um destes: {", ".join(CLIMAS)}, nenhuma.')
    sorte = np.random.default_rng(zlib.crc32(f'{clima}{semente}'.encode()))
    bpm, acordes, brilho, pulso, percussao = CLIMAS[clima]
    bpm *= sorte.uniform(.94, 1.06)
    tonica = 110 * 2 ** (sorte.integers(-3, 4) / 12)
    batida, compasso = 60 / bpm, 4 * 60 / bpm
    voltas = 4
    n = int(compasso * len(acordes) * 2 * voltas * TAXA)
    x = np.zeros((n + 6 * TAXA, 2), np.float32)

    def por(som, quando, ganho, lado=0.):
        i = int(quando * TAXA)
        som = som[:max(0, len(x) - i)]
        x[i:i + len(som), 0] += som * ganho * (1 - max(0, lado))
        x[i:i + len(som), 1] += som * ganho * (1 + min(0, lado))
    padrao = sorte.permutation(8)
    for volta in range(voltas):
        for a, acorde in enumerate(acordes):
            inicio = (volta * len(acordes) + a) * 2 * compasso
            for i, st in enumerate(acorde):
                por(_nota(tonica * 2 ** (st / 12), 2 * compasso + 1.2, brilho, 1.1, 1.6), inicio, .16, (i - 1.5) * .35)
            por(_nota(tonica / 2 * 2 ** (acorde[0] / 12), 2 * compasso, .25, .05, .5), inicio, .3)
            if pulso > .5 or volta % 2:
                for p in range(16):
                    if padrao[p % 8] < 3 + 4 * pulso:
                        st = acorde[(padrao[p % 8] + p // 8) % len(acorde)]
                        por(_nota(tonica * 4 * 2 ** (st / 12), .5, brilho * .8, .004, .42), inicio + p * batida / 2, .055 * pulso, np.sin(p * 1.7) * .7)
            if percussao and volta:
                for b in range(8):
                    t = np.arange(int(.32 * TAXA)) / TAXA
                    if b % 2 == 0 or percussao > .8:
                        por(np.sin(2 * np.pi * (45 * t + 9 * (1 - np.exp(-t * 28)))) * np.exp(-t * 11), inicio + b * batida, .42 * percussao)
                    r = sorte.normal(size=int(.07 * TAXA))
                    por(np.diff(r, prepend=0) * np.exp(-np.linspace(0, 9, len(r))), inicio + (b + .5) * batida, .05 * percussao, .3)
    x = _eco(x[:n], sorte)
    # A cauda do eco entra no comeco: a repeticao emenda sem estalo.
    laco = x[:n].copy()
    laco[:len(x) - n] += x[n:]
    total = int(segundos * TAXA)
    y = np.tile(laco, (total // n + 1, 1))[:total]
    y /= np.abs(y).max() + 1e-9
    rampa = min(total // 2, int(2.5 * TAXA))
    y[:rampa // 3] *= np.linspace(0, 1, rampa // 3)[:, None]
    y[-rampa:] *= np.linspace(1, 0, rampa)[:, None]
    return y


def efeito(nome):
    if nome not in EFEITOS:
        raise Erro(f'Efeito desconhecido: "{nome}". Use um destes: {", ".join(EFEITOS)}.')
    sorte = np.random.default_rng(zlib.crc32(nome.encode()))
    dur = {'impacto': 1.6, 'sopro': .55, 'toque': .12, 'sobe': 1.4, 'digital': .22}[nome]
    t = np.arange(int(dur * TAXA)) / TAXA
    ruido = np.convolve(sorte.normal(size=len(t)), np.ones(24) / 24, 'same')
    if nome == 'impacto':
        s = np.sin(2 * np.pi * (38 * t + 14 * (1 - np.exp(-t * 16)))) * np.exp(-t * 3.4) + ruido * np.exp(-t * 14) * 2
    elif nome == 'sopro':
        s = ruido * np.sin(np.pi * t / dur) ** 2 * 3
    elif nome == 'toque':
        s = np.sin(2 * np.pi * 1500 * t) * np.exp(-t * 60)
    elif nome == 'sobe':
        s = (np.sin(2 * np.pi * (180 * t + 260 * t ** 2)) * .5 + ruido) * (t / dur) ** 2 * np.minimum(1, (dur - t) / .04)
    else:
        s = np.sin(2 * np.pi * (900 + 700 * (t > .08)) * t) * np.exp(-t * 16)
    s = s / (np.abs(s).max() + 1e-9)
    return np.repeat(s[:, None], 2, 1).astype(np.float32)
