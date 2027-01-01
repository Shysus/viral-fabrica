"""Caminhos, tamanhos e o que todas as partes da fabrica usam."""
import os
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / 'fontes'
VOZES = Path(os.environ.get('FABRICA_VOZES', '/opt/fabrica-vozes'))
TRABALHO = Path(os.environ.get('FABRICA_TRABALHO', RAIZ / 'trabalho'))
#: O PC do dono faz o video final; a nuvem, so' rascunhos.
NO_PC, PLACA, AJUDANTES = os.environ.get('FABRICA_PC') == '1', os.environ.get('FABRICA_PLACA') == '1', int(os.environ.get('FABRICA_AJUDANTES') or os.cpu_count() or 1)
QUADROS = 30
TAXA = 48_000
TAMANHOS = {'longo': (1920, 1080), 'short': (1080, 1920)}


class Erro(Exception):
    """Problema que o Claude consegue corrigir: a mensagem diz o que mudar."""


class Depois(Exception):
    """Nada errado com o video: falta algo que volta sozinho, como internet ou cota."""

    def __init__(self, motivo, minutos=10):
        super().__init__(motivo)
        self.minutos = minutos


def ffmpeg(*args, entrada=None):
    import imageio_ffmpeg
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-nostdin' if entrada is None else '-y', '-y', *map(str, args)], input=entrada, capture_output=True)
    if r.returncode:
        raise Erro('ffmpeg falhou: ' + r.stderr.decode(errors='replace')[-800:])
    return r.stderr.decode(errors='replace')


def limpo(texto):
    """As fontes nao tem emoji: eles sairiam como quadrados."""
    return re.sub('[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]', '', str(texto)).strip()


def palavras(texto):
    return re.findall(r'\S+', texto)


def simples(p):
    """Compara palavras sem acento, caixa nem pontuacao."""
    import unicodedata
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFD', p.lower()))
