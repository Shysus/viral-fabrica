"""Junta voz, imagem, musica e efeitos em um MP4 pronto para o YouTube."""
import hashlib
import json
import os
import subprocess
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from multiprocessing import get_context

import cv2
import numpy as np

from . import animacao, voz_google
from .base import AJUDANTES, Erro, NO_PC, QUADROS, TAMANHOS, TAXA, TRABALHO, ffmpeg
from .cenas import Cena, enquadrar
from .desenho import suave
from .trilha import efeito, musica

ANTES = .12


def tempos(r, avisar=None, narrar=False):
    """Quanto dura cada cena: a fala manda. Guarda a hora de cada palavra no video inteiro."""
    if narrar:  # So' na montagem final: o rascunho usa a voz da fabrica e nao gasta a cota do Google.
        voz_google.preparar(r)
    linha, t, taxa = [], 0., QUADROS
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


_contador = None


def _ajudante(contador):
    global _contador
    _contador = contador


def _render(tarefa):
    r, linha, i, saida = tarefa
    cv2.setNumThreads(1)
    import imageio_ffmpeg
    (W, H), taxa = TAMANHOS[r['formato']], linha[i].get('taxa', QUADROS)
    # Contorno fino e cor chapada mostram qualquer aperto do arquivo: a animacao sai com mais folga.
    jeito = ('medium', '16' if r['cenas'][i]['visual']['tipo'] in ('cena3d', 'cena2d') else '18') if NO_PC else ('veryfast', '22')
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
            q = dar(q, inicio + n)
            p.stdin.write(q.tobytes())
            if _contador is not None:
                with _contador.get_lock():
                    _contador.value += 1
                if n % 20 == 0:  # Para mostrar o video nascendo na tela do programa.
                    vivo = saida.parent / f'vivo-{os.getpid()}.parte'
                    vivo.write_bytes(cv2.imencode('.jpg', cv2.resize(q, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tobytes())
                    try:
                        os.replace(vivo, saida.parent / 'vivo.jpg')
                    except OSError:  # O programa esta' lendo o anterior.
                        pass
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
    return hashlib.sha256(json.dumps([c, r['estilo'], r['formato'], i, 5, r.get('mundo2d') if r['cenas'][i]['visual']['tipo'] == 'cena2d' else '', r.get('animacao')], sort_keys=True).encode()).hexdigest()[:16]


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


def montar(r, andar=lambda texto, feito, total: None, semente='', conferir=lambda total: None):
    """Faz o video inteiro. `andar(texto, feito, total)` conta os quadros; `conferir(duracao)` diz, antes de desenhar, se vale a pena comecar."""
    pasta, prontas = TRABALHO / 'saida', TRABALHO / 'cenas'
    for p in (pasta, prontas):
        p.mkdir(parents=True, exist_ok=True)
    andar('Gravando a narração', 0, 1)
    linha = tempos(r, lambda i, n: andar('Gravando a narração', i, n), narrar=True)
    duracao = linha[-1]['inicio'] + linha[-1]['dur']
    conferir(duracao)
    r, planos = animacao.planejar(r, linha)
    planos = {p[0]: p for p in planos}
    arquivos = [prontas / f'{i:03}-{_marca(r, linha, i)}.mp4' for i in range(len(linha))]
    falta = [i for i, a in enumerate(arquivos) if not a.exists()]
    usa = lambda i: [k for k in (i - 1, i) if k in planos and (k == i or r['cenas'][i].get('transicao', 'corte') != 'corte')]  # noqa: E731
    # De uma cena ja' montada, a transicao so' precisa do ultimo quadro.
    sobrou = lambda k: k not in falta and (planos[k][4] / f'{planos[k][2] - 1:05}.jpg').exists()  # noqa: E731
    desenhar = sorted({k for i in falta for k in usa(i) if not sobrou(k)})
    # Cada quadro 3D conta mais: e' ele que leva quase todo o tempo.
    peso = 20
    total = sum(linha[i]['quadros'] for i in falta) + peso * sum(planos[k][2] for k in desenhar)
    contador, feito3d, erros, abertas = get_context('spawn').Value('i', 0), 0, [], {}
    andar('Montando as cenas', 0, total)
    with ProcessPoolExecutor(max_workers=max(1, min(AJUDANTES, len(falta) or 1)), mp_context=get_context('spawn'), initializer=_ajudante, initargs=(contador,)) as ex:
        def soltar(quais):
            for i in quais:
                abertas[ex.submit(_render, (r, linha, i, arquivos[i]))] = i

        def colher(feitas):
            for f in feitas:
                i = abertas.pop(f)
                _, erro = f.result()
                if erro:
                    erros.append((i, erro))
                elif i in planos:
                    animacao.esvaziar(planos[i][4])
        try:
            # As cenas sem 3D ocupam o processador enquanto a placa desenha as outras.
            precisa = {i: max((k for k in usa(i) if k in desenhar), default=-1) for i in falta}
            soltar(sorted((i for i in falta if precisa[i] < 0), key=lambda i: -linha[i]['quadros']))
            for n, k in enumerate(desenhar, 1):
                base, texto = feito3d, f'Desenhando a cena {k + 1}, {n} de {len(desenhar)}'
                sinal = lambda x, k=k: andar(texto, contador.value + peso * (base + x), total)  # noqa: E731, B023
                animacao.ao_andar = sinal
                sinal(0)
                animacao.desenhar(planos[k])
                feito3d += planos[k][2]
                soltar([i for i in falta if precisa[i] == k])
                colher([f for f in abertas if f.done()])
                if erros:
                    break
            while abertas:
                feitas, _ = wait(abertas, timeout=1, return_when=FIRST_COMPLETED)
                colher(feitas)
                andar('Montando as cenas', contador.value + peso * feito3d, total)
        except BaseException:
            ex.shutdown(wait=False, cancel_futures=True)
            raise
    if erros:
        raise Erro('Algumas cenas falharam:\n- ' + '\n- '.join(e for _, e in sorted(erros)))
    andar('Mixando o som', total, total)
    sonorizar(r, linha, pasta / 'som.m4a', semente)
    andar('Juntando o vídeo', total, total)
    (pasta / 'lista.txt').write_text(''.join(f"file '{a.as_posix()}'\n" for a in arquivos))
    ffmpeg('-f', 'concat', '-safe', 0, '-i', pasta / 'lista.txt', '-i', pasta / 'som.m4a', '-map', '0:v', '-map', '1:a', '-c', 'copy', '-movflags', '+faststart', '-t', f'{duracao:.3f}', pasta / 'video.mp4')
    for a in (pasta / 'lista.txt', pasta / 'som.m4a'):
        a.unlink()
    (pasta / 'linha.json').write_text(json.dumps(linha, ensure_ascii=False))
    return pasta / 'video.mp4', linha


def previa(r, cenas=None):
    """Uma folha com dois momentos de cada cena, para olhar antes de montar o video inteiro."""
    linha, dar, miudos, momentos = tempos(r), _acabamento(r), [], (.12, .45, .78, .97)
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
