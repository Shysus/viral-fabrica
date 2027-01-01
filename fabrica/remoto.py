"""Cenas 3D desenhadas no PC do dono. Se ele estiver desligado ou sair no meio, a nuvem desenha o que faltar."""
import base64
import hashlib
import json
import time
from pathlib import Path

import cv2

from . import seguro, sistema
from .base import Erro

ESPERA = 6


def situacao():
    """Se o PC pode desenhar agora, e se ele tem placa de video. Nunca atrapalha: sem resposta, a nuvem trabalha."""
    motor = hashlib.sha256((Path(__file__).parent / 'estudio3d.py').read_bytes()).hexdigest()
    try:
        s = sistema.pedir('GET', f'/pc?motor={motor}', tentativas=1, prazo=20)
    except Erro:
        return None
    return s if s and s.get('ligado') else None


def _guardar(cena, destino, n):
    """O PC devolve um video com todos os quadros. Aqui ele volta a ser uma imagem por quadro."""
    destino.mkdir(parents=True, exist_ok=True)
    a = destino / 'cena.mp4'
    with a.open('wb') as f:
        for k in range(cena['partes']):
            f.write(base64.b64decode(sistema.pedir('GET', f'/cena/{cena["id"]}/parte/{k}', resposta='bytes')))
    meta = dict(cena['meta'] or {})
    if meta.pop('sha256', None) != hashlib.sha256(a.read_bytes()).hexdigest():
        raise Erro('o video da cena chegou incompleto')
    v, feitos = cv2.VideoCapture(str(a)), 0
    while feitos < n:
        ok, q = v.read()
        if not ok:
            break
        cv2.imwrite(str(destino / f'{feitos:05}.jpg'), q, [cv2.IMWRITE_JPEG_QUALITY, 98])
        feitos += 1
    v.release()
    a.unlink()
    if feitos < n:
        raise Erro(f'vieram {feitos} de {n} quadros')
    (destino / 'meta.json').write_text(json.dumps(meta))
    sistema.pedir('DELETE', f'/cena/{cena["id"]}')


def desenhar(planos, avisar, prazo, falta):
    """planos: (numero da cena, dados, total de quadros, pasta). Devolve os que o PC nao fez, para a nuvem fazer."""
    erros = [e for i, d, _, _ in planos for nome, c in ((f'cena {i + 1}', d['codigo']), ('mundo3d', d['mundo'])) for e in seguro.conferir(c, nome)]
    if erros:
        raise Erro('Este video sera desenhado no PC do dono, que so aceita cenas que criam e movem objetos:\n- ' + '\n- '.join(dict.fromkeys(erros)))
    base = f'/trabalho/{sistema.ficha()["id"]}'
    abertos = {}
    for i, d, n, p in planos:
        sistema.pedir('POST', f'{base}/cenas', {'chave': p.name, 'cena': i + 1, 'total': n, 'dados': d})
        abertos[p.name] = (i, d, n, p)
    total, prontos, sobram, inicio, aviso = sum(x[2] for x in planos), 0, [], time.time(), 0
    while abertos:
        r = sistema.pedir('GET', f'{base}/cenas')
        parcial = 0
        for c in r['cenas']:
            if c['chave'] not in abertos:
                continue
            i, d, n, p = abertos[c['chave']]
            if c['estado'] == 'falhou' and c['daCena']:
                sistema.pedir('DELETE', f'/cena/{c["id"]}')
                raise Erro(f'cena {i + 1}: {c["erro"]}')
            if c['estado'] == 'falhou':
                avisar(f'O PC nao desenhou a cena {i + 1} ({c["erro"]}). A nuvem assume.')
            elif c['estado'] == 'pronto':
                try:
                    _guardar(c, p, n)
                    prontos += n
                    del abertos[c['chave']]
                    continue
                except Erro as e:
                    avisar(f'Cena {i + 1}: {e}. A nuvem assume.')
            else:
                parcial += c['feitos']
                continue
            sistema.pedir('DELETE', f'/cena/{c["id"]}')
            sobram.append(abertos.pop(c['chave']))
        if not abertos:
            break
        if not r['online']:  # Tres minutos sem sinal: o PC foi desligado, pausado ou perdeu a internet.
            avisar('O PC do dono saiu. A nuvem continua as cenas que faltam.')
            for c in r['cenas']:
                if c['chave'] in abertos:
                    sistema.pedir('DELETE', f'/cena/{c["id"]}')
            sobram += abertos.values()
            break
        feitos = prontos + parcial
        if time.time() - aviso > 45:
            aviso = time.time()
            resta = (time.time() - inicio) / parcial * (total - feitos) / 60 if parcial and not prontos else 0
            avisar(f'3D no seu PC: {feitos} de {total} quadros' + (f', faltam uns {max(1, round(resta))} min.' if resta else '.'))
        if time.time() > prazo:
            raise falta(f'O PC do dono esta desenhando: {feitos} de {total} quadros 3D prontos.')
        time.sleep(ESPERA)
    return sobram
