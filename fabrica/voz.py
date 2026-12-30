"""Narracao por IA (Kokoro, licenca Apache 2.0), com o tempo exato de cada palavra."""
import hashlib
import json
import re

import numpy as np

from .base import Erro, TRABALHO, VOZES, palavras

TAXA_DA_VOZ = 24_000
#: idioma -> (codigo do motor, vozes). A primeira e' a padrao.
IDIOMAS = {
    'pt': ('pt-br', ['pm_alex', 'pf_dora', 'pm_santa']),
    'en': ('en-us', ['am_michael', 'af_heart', 'af_bella', 'am_fenrir', 'am_puck', 'bm_george', 'bf_emma']),
    'es': ('es', ['em_alex', 'ef_dora', 'em_santa']),
    'fr': ('fr-fr', ['ff_siwis']),
    'it': ('it', ['im_nicola', 'if_sara']),
    'hi': ('hi', ['hm_omega', 'hf_alpha', 'hf_beta', 'hm_psi']),
}
_motor = None


def vozes_de(idioma):
    base = (idioma or 'pt').split('-')[0]
    if base not in IDIOMAS:
        raise Erro(f'Ainda nao ha voz para o idioma "{idioma}". Idiomas com voz: {", ".join(IDIOMAS)}.')
    return IDIOMAS[base]


def motor():
    global _motor
    if _motor is None:
        modelo = VOZES / 'kokoro-v1.0.onnx'
        if not modelo.exists():
            raise Erro('Faltam os arquivos de voz. Rode: bash preparar.sh')
        from kokoro_onnx import Kokoro
        _motor = Kokoro(str(modelo), str(VOZES / 'voices-v1.0.bin'))
    return _motor


JUNTA = '\ue000'
FALADO = re.compile(r'\[([^\]|]+)\|([^\]|]+)\]')


def separar(fala):
    """[SETI|séti] aparece como SETI na legenda e e' dito como séti."""
    troca = {}

    def f(m):
        dito = JUNTA.join(m[2].split())
        troca[dito] = m[1].strip()
        return dito
    return FALADO.sub(f, fala), troca


def escrito(fala):
    return FALADO.sub(lambda m: m[1].strip(), fala)


def frases(texto):
    """Uma frase por vez: o ritmo fica natural e o tempo das palavras nao desliza."""
    partes = re.split(r'(?<=[.!?…])\s+(?=\S)', texto.strip())
    saida = []
    for p in partes:
        if saida and len(palavras(saida[-1])) < 3:
            saida[-1] += ' ' + p
        else:
            saida.append(p)
    return saida


def tempos_das_palavras(k, frase, codigo, marcas, inicio):
    """Casa o texto escrito com os sons falados. Numeros viram varias palavras faladas, por isso a conta e' por quantidade de sons."""
    lista = palavras(frase)
    sons = [m for m in marcas if m.phoneme.strip() and m.phoneme not in ',.!?;:…—"()“”']
    if not sons:
        return [{'p': p, 'de': inicio, 'ate': inicio} for p in lista]
    pesos = [max(1, len(re.sub(r'[\s,.!?;:…—"()“”]', '', k.tokenizer.phonemize(p.replace(JUNTA, ' '), codigo)))) for p in lista]
    total, soma, saida = sum(pesos), 0, []
    for p, peso in zip(lista, pesos):
        a = min(len(sons) - 1, round(soma / total * len(sons)))
        soma += peso
        b = min(len(sons) - 1, max(a, round(soma / total * len(sons)) - 1))
        saida.append({'p': p, 'de': round(inicio + sons[a].start, 3), 'ate': round(inicio + sons[b].end, 3)})
    return saida


def falar(texto, voz, idioma, velocidade=1.0, pausa=0.28):
    """Devolve (audio em 24 kHz, palavras com tempo). Guarda em disco: refazer uma cena nao refaz as outras."""
    codigo, _ = vozes_de(idioma)
    chave = hashlib.sha256(json.dumps([texto, voz, codigo, velocidade, pausa, 3]).encode()).hexdigest()[:20]
    pasta = TRABALHO / 'voz'
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo, ficha = pasta / f'{chave}.npy', pasta / f'{chave}.json'
    if arquivo.exists() and ficha.exists():
        return np.load(arquivo), json.loads(ficha.read_text())
    k, blocos, tempos, t = motor(), [], [], 0.0
    if voz not in k.get_voices():
        raise Erro(f'A voz "{voz}" nao existe. Vozes deste idioma: {", ".join(vozes_de(idioma)[1])}.')
    texto, troca = separar(texto)
    for f in frases(texto):
        audio, taxa, marcas = k.create_timed(f.replace(JUNTA, ' '), voice=voz, lang=codigo, speed=velocidade)
        assert taxa == TAXA_DA_VOZ
        tempos += tempos_das_palavras(k, f, codigo, marcas, t)
        silencio = np.zeros(int(pausa * taxa), np.float32)
        blocos += [audio.astype(np.float32), silencio]
        t += (len(audio) + len(silencio)) / taxa
    for p in tempos:
        for dito, visto in troca.items():
            if dito in p['p']:
                p['p'] = p['p'].replace(dito, visto)
    audio = np.concatenate(blocos[:-1])
    np.save(arquivo, audio)
    ficha.write_text(json.dumps(tempos, ensure_ascii=False))
    return audio, tempos
