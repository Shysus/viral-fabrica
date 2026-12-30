"""Conferencia tecnica do arquivo final. O sistema recusa o envio de um video que nao passe aqui."""
import re

import cv2
import numpy as np

from .base import TRABALHO, ffmpeg


def conferir(video=None):
    a = video or TRABALHO / 'saida' / 'video.mp4'
    cap = cv2.VideoCapture(str(a))
    w, h, taxa, n = (cap.get(p) for p in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT, cv2.CAP_PROP_FPS, cv2.CAP_PROP_FRAME_COUNT))
    # O filtro mede o arquivo inteiro: volume, trechos pretos, imagem congelada e silencio.
    s = ffmpeg('-i', a, '-vf', 'scale=320:-2,blackdetect=d=1.2:pix_th=0.06,freezedetect=n=0.0004:d=6', '-af', 'silencedetect=n=-48dB:d=3,ebur128=peak=true', '-f', 'null', '-')
    achar = lambda p, padrao=None: (lambda m: float(m[-1]) if m else padrao)(re.findall(p, s))  # noqa: E731
    somar = lambda p: round(sum(float(x) for x in re.findall(p, s)), 2)  # noqa: E731
    f = {'duracao': round(n / taxa, 2) if taxa else 0, 'largura': int(w), 'altura': int(h), 'quadros': round(taxa), 'volume': achar(r'I:\s+(-?[\d.]+) LUFS'), 'pico': achar(r'Peak:\s+(-?[\d.]+) dBFS'),
         'preto': somar(r'black_duration:([\d.]+)'), 'congelado': somar(r'freeze_duration: ([\d.]+)'), 'silencio': somar(r'silence_duration: ([\d.]+)'), 'tamanho': a.stat().st_size}
    problemas = []
    if f['volume'] is None or not -18 <= f['volume'] <= -11:
        problemas.append(f'volume fora do padrao do YouTube: {f["volume"]} LUFS')
    if f['preto'] > 2:
        problemas.append(f'{f["preto"]} s de tela preta')
    if f['congelado'] > f['duracao'] * .15:
        problemas.append(f'{f["congelado"]} s com a imagem parada')
    if f['silencio'] > f['duracao'] * .1 + 3:
        problemas.append(f'{f["silencio"]} s de silencio')
    f['problemas'] = problemas
    return f
