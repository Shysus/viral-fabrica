"""Junta voz, imagem, musica e efeitos em um MP4 pronto para o YouTube."""
import hashlib
import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import cv2
import numpy as np

from . import animacao, voz_google
from .base import Erro, QUADROS, TAMANHOS, TAXA, TRABALHO, ffmpeg
from .cenas import Cena, enquadrar
from .desenho import suave
from .trilha import efeito, musica

ANTES = .12


def tempos(r, avisar=None, narrar=False):
    """Quanto dura cada cena: a fala manda. Guarda a hora de cada palavra no video inteiro."""
    if narrar:  # So' na montagem final: a previa usa a voz da fabrica e nao gasta a cota do Google.
        voz_google.preparar(r)
    linha, t, taxa = [], 0., animacao.taxa(r)
    for i, c in enumerate(r['cenas']):
        palavras, falado, extra = [], 0., {}
        if c['fala']:
            audio, palavras = voz_google.da_cena(r, c)
            falado = len(audio) / 24_000
            if c['visual']['tipo'] in ('cena3d', 'cena2d'):
                extra = {'boca': animacao.boca(audio, falado, ANTES)}
            palavras = [{'p': p['p'], 'de': p['de'] + ANTES, 'ate': p['ate'] + ANTES} for p in palavras]
        dur = max(falado + ANTES + float(c.get('pausa', .3)) if falado else 0, float(c.get('dur', 0)), .8)
        n0, n1 = round(t * taxa), round((t + dur) * taxa)
        linha.append({'inicio': n0 / taxa, 'dur': (n1 - n0) / taxa, 'quadros': n1 - n0, 'taxa': taxa, 'palavras': palavras, **extra})
        t += dur
        if avisar:
            avisar(i + 1, len(r['cenas']))
    return linha


def _acabamento(r):
    W, H = TAMANHOS[r['formato']]
    e, passos = r['estilo'], []
    if e['vinheta']:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((x / W - .5) * 1.5) ** 2 + ((y / H - .5) * 1.5) ** 2)
        m = np.repeat((255 * np.clip(1.12 - .42 * d ** 2.2, .55, 1)).astype(np.uint8)[..., None], 3, 2)
        passos.append(lambda q, n: cv2.multiply(q, m, scale=1 / 255))
    if e['grao']:
        s = np.random.default_rng(5)
        ruido = [cv2.resize(np.repeat(np.clip(s.normal(128, 26, (H // 2, W // 2, 1)), 0, 255).astype(np.uint8), 3, 2), (W, H), interpolation=cv2.INTER_LINEAR) for _ in range(5)]
        passos.append(lambda q, n: cv2.addWeighted(q, 1, ruido[(n // 2) % 5], .09, -11.5))

    def dar(q, n):
        for p in passos:
            q = p(q, n)
        return q
    return dar


def _abrir_cena(r, linha, i):
    return Cena(r['cenas'][i], r['estilo'], r['formato'], linha[i]['palavras'], linha[i]['dur'], i, r, linha[i])


def _transicao(nome, antes, q, p):
    W = q.shape[1]
    if nome == 'fusao':
        return cv2.addWeighted(antes, 1 - p, q, p, 0)
    if nome == 'empurra':
        x = int(W * suave(p))
        return np.hstack([antes[:, x:], q[:, :x]]) if 0 < x < W else (q if x else antes)
    if nome == 'zoom':  # A cena de antes se aproxima e a nova chega assentando.
        return enquadrar(antes, 1 + p * 1.1, .5, .5) if p < .5 else enquadrar(q, 1 + (1 - p) * .9, .5, .5)
    if nome == 'sopro':
        lado = max(1, int(W * .22 * (1 - abs(p * 2 - 1))))
        return cv2.blur(antes if p < .5 else q, (lado, 1))
    if nome == 'clarao':
        return cv2.addWeighted(q, 1, np.full_like(q, 255), (1 - p) ** 2 * .85, 0)
    if nome == 'escuro':
        return cv2.convertScaleAbs(antes, alpha=1 - p * 2) if p < .5 else cv2.convertScaleAbs(q, alpha=p * 2 - 1)
    return q


def _render(tarefa):
    r, linha, i, saida = tarefa
    cv2.setNumThreads(1)
    import imageio_ffmpeg
    (W, H), taxa = TAMANHOS[r['formato']], linha[i].get('taxa', QUADROS)
    # Contorno fino e cor chapada mostram qualquer aperto do arquivo: a animacao 3D sai com folga.
    jeito = ('fast', '17') if r['cenas'][i]['visual']['tipo'] == 'cena3d' else ('veryfast', '22')
    try:
        cena, dar = _abrir_cena(r, linha, i), _acabamento(r)
        nome, antes = r['cenas'][i].get('transicao', 'corte'), None
        if nome != 'corte' and i:
            antes = _abrir_cena(r, linha, i - 1).quadro(linha[i - 1]['dur'])
        # `ultrafast` nao: o YouTube recomprime, e o arquivo de entrada precisa estar limpo.
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(taxa), '-i', '-', '-an',
               '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', jeito[0], '-crf', jeito[1], '-threads', '2', '-g', str(taxa * 2), '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-f', 'mp4', f'{saida}.parte']
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        inicio, passo = round(linha[i]['inicio'] * taxa), .38 if nome != 'escuro' else .6
        for n in range(linha[i]['quadros']):
            q = cena.quadro(n / taxa)
            if nome != 'corte' and (antes is not None or nome == 'clarao') and n / taxa < passo:
                q = _transicao(nome, antes, q, n / taxa / passo)
            p.stdin.write(dar(q, inicio + n).tobytes())
        p.stdin.close()
        erro = p.stderr.read().decode(errors='replace')
        if p.wait():
            return i, f'cena {i + 1}: {erro[-300:]}'
        os.replace(f'{saida}.parte', saida)
        return i, None
    except Erro as e:
        return i, str(e) if str(e).startswith('cena') else f'cena {i + 1}: {e}'
    except Exception as e:  # noqa: BLE001 - a mensagem volta para quem escreveu a receita
        return i, f'cena {i + 1}: {type(e).__name__}: {e}'


def _marca(r, linha, i):
    """Muda quando muda algo que aparece na cena. Cena igual nao e' montada de novo: editar e' rapido, e uma parada no meio continua de onde estava."""
    c = [r['cenas'][i], linha[i]]
    if i and r['cenas'][i].get('transicao', 'corte') != 'corte':
        c += [r['cenas'][i - 1], linha[i - 1]]
    return hashlib.sha256(json.dumps([c, r['estilo'], r['formato'], i, 4, r.get('mundo2d') if r['cenas'][i]['visual']['tipo'] == 'cena2d' else '', r.get('animacao')], sort_keys=True).encode()).hexdigest()[:16]


def _dobrar(a):
    """24 kHz para 48 kHz sem perder qualidade."""
    n = len(a)
    f = np.fft.rfft(a, n + n % 2)
    return (np.fft.irfft(f, 2 * (n + n % 2)) * 2)[:2 * n].astype(np.float32)


def sonorizar(r, linha, saida, semente):
    total = linha[-1]['inicio'] + linha[-1]['dur']
    n = round(total * TAXA)
    voz, sons = np.zeros(n + TAXA, np.float32), np.zeros((n + 3 * TAXA, 2), np.float32)
    for c, l in zip(r['cenas'], linha):
        if c['fala']:
            a = _dobrar(voz_google.da_cena(r, c)[0])
            i = round((l['inicio'] + ANTES) * TAXA)
            voz[i:i + len(a)] += a[:len(voz) - i]
        for s in c.get('sons', []):
            e, i = efeito(s['efeito']), round((l['inicio'] + min(max(0, float(s.get('em', 0))), l['dur'])) * TAXA)
            sons[i:i + len(e)] += e[:len(sons) - i] * .35 * float(s.get('volume', 1))
    pasta = saida.parent
    np.repeat(voz[:n, None], 2, 1).astype('<f4').tofile(pasta / 'voz.f32')
    cru = ['-f', 'f32le', '-ar', TAXA, '-ac', 2]
    # A voz ganha corpo e fica pareja; a musica abaixa sozinha enquanto alguem fala.
    ffmpeg(*cru, '-i', pasta / 'voz.f32', '-af', 'highpass=f=75,equalizer=f=180:t=q:w=1:g=1.5,equalizer=f=3400:t=q:w=1.1:g=2,acompressor=threshold=-20dB:ratio=3:attack=6:release=120:makeup=2,loudnorm=I=-16:TP=-2:LRA=7,aresample=48000', '-f', 'f32le', pasta / 'voz2.f32')
    v = np.fromfile(pasta / 'voz2.f32', '<f4').reshape(-1, 2)[:n]
    mix = np.zeros((n, 2), np.float32)
    mix[:len(v)] = v
    m = r['musica']
    if m['clima'] != 'nenhuma':
        nivel = np.abs(mix).max(1)
        bloco = TAXA // 50
        nivel = nivel[:n // bloco * bloco].reshape(-1, bloco).max(1)
        cheio, ganho = 0., np.empty(len(nivel), np.float32)
        for k, x in enumerate(nivel):
            alvo = 1. if x > .02 else 0.
            cheio += (alvo - cheio) * (.35 if alvo > cheio else .035)
            ganho[k] = 1 - .62 * cheio
        g = np.interp(np.arange(n), np.arange(len(ganho)) * bloco, ganho).astype(np.float32)
        mix += musica(m["clima"], n / TAXA + .01, semente)[:n] * g[:, None] * .3 * float(m['volume'])
    mix += sons[:n]
    mix.astype('<f4').tofile(pasta / 'mix.f32')
    ffmpeg(*cru, '-i', pasta / 'mix.f32', '-af', 'alimiter=limit=0.9,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000', '-c:a', 'aac', '-b:a', '256k', saida)
    for nome in ('voz.f32', 'voz2.f32', 'mix.f32'):
        (pasta / nome).unlink()


def montar(r, avisar=print, semente='', prazo=None):
    pasta = TRABALHO / 'saida'
    prontas = TRABALHO / 'cenas'
    for p in (pasta, prontas):
        p.mkdir(parents=True, exist_ok=True)
    linha = tempos(r)
    total = linha[-1]['inicio'] + linha[-1]['dur']
    avisar(f'Narracao pronta: {total / 60:.1f} min em {len(linha)} cenas.')
    r = animacao.preparar(r, linha, avisar, prazo)
    arquivos = [prontas / f'{i:03}-{_marca(r, linha, i)}.mp4' for i in range(len(linha))]
    tarefas = [(r, linha, i, a) for i, a in enumerate(arquivos) if not a.exists()]
    if len(tarefas) < len(linha):
        avisar(f'{len(linha) - len(tarefas)} cenas ja estavam prontas.')
    # As mais longas primeiro: os processadores terminam juntos.
    ordem, erros, feitas = sorted(tarefas, key=lambda t: -linha[t[2]]['quadros']), [], 0
    with ProcessPoolExecutor(max_workers=max(1, os.cpu_count() or 1), mp_context=get_context('spawn')) as ex:
        for i, erro in ex.map(_render, ordem):
            feitas += 1
            if erro:
                erros.append((i, erro))
            if feitas % max(1, len(tarefas) // 5) == 0:
                avisar(f'Imagem: {feitas} de {len(tarefas)} cenas.')
    if erros:
        raise Erro('Algumas cenas falharam:\n- ' + '\n- '.join(e for _, e in sorted(erros)))
    sonorizar(r, linha, pasta / 'som.m4a', semente)
    (pasta / 'lista.txt').write_text(''.join(f"file '{a}'\n" for a in arquivos))
    ffmpeg('-f', 'concat', '-safe', 0, '-i', pasta / 'lista.txt', '-i', pasta / 'som.m4a', '-map', '0:v', '-map', '1:a', '-c', 'copy', '-movflags', '+faststart', '-t', f'{total:.3f}', pasta / 'video.mp4')
    for a in [*(x for x in prontas.iterdir() if x not in arquivos), pasta / 'lista.txt', pasta / 'som.m4a']:
        a.unlink()
    (pasta / 'linha.json').write_text(json.dumps(linha, ensure_ascii=False))
    return pasta / 'video.mp4', linha


def previa(r, cenas=None):
    """Uma folha com dois momentos de cada cena, para olhar antes de montar o video inteiro."""
    linha, dar, miudos, momentos = tempos(r, narrar=True), _acabamento(r), [], (.12, .45, .78, .97)
    r = animacao.preparar(r, linha, so=None if cenas is None else set(cenas), momentos=momentos)
    W, H = TAMANHOS[r['formato']]
    w = 480 if W > H else 270
    h = round(w * H / W)
    for i in (cenas or range(len(linha))):
        try:
            c = _abrir_cena(r, linha, i)
        except Erro as e:
            raise Erro(str(e) if str(e).startswith('cena') else f'cena {i + 1}: {e}') from None
        # Animacao se confere em movimento: quatro instantes em vez de dois.
        for k_, f in enumerate(momentos if r['cenas'][i]['visual']['tipo'] in ('cena3d', 'cena2d') else (.45, .93)):
            q = cv2.resize(dar(c.quadro(linha[i]['dur'] * f), 0), (w, h), interpolation=cv2.INTER_AREA)
            cv2.rectangle(q, (0, 0), (74, 26), (0, 0, 0), -1)
            cv2.putText(q, f'{i + 1}{"abcd"[k_]}', (6, 19), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1, cv2.LINE_AA)
            miudos.append(q)
    colunas, folhas = 4 if W > H else 8, []
    por_folha = colunas * (6 if W > H else 3)
    (TRABALHO / 'previa').mkdir(parents=True, exist_ok=True)
    for a in (TRABALHO / 'previa').glob('*.jpg'):
        a.unlink()
    for k in range(0, len(miudos), por_folha):
        lote = miudos[k:k + por_folha]
        lote += [np.zeros((h, w, 3), np.uint8)] * (-len(lote) % colunas)
        folha = np.vstack([np.hstack([cv2.copyMakeBorder(q, 3, 3, 3, 3, cv2.BORDER_CONSTANT) for q in lote[j:j + colunas]]) for j in range(0, len(lote), colunas)])
        a = TRABALHO / 'previa' / f'folha-{k // por_folha + 1}.jpg'
        cv2.imwrite(str(a), folha, [cv2.IMWRITE_JPEG_QUALITY, 82])
        folhas.append(a)
    return folhas, linha
