"""O video final, no PC do dono. O programa do Windows abre isto para cada video: python -m fabrica.pc <trabalho>

Fala com o programa por linhas de texto. Saem linhas com @ na frente e um JSON; entram QUADRO n, PRONTO e ERRO {json}.
"""
import json
import queue
import shutil
import sys
import threading
import time
import traceback
from pathlib import Path

from . import animacao, conferencia, legendas, montagem, sistema, voz_google
from .__main__ import PACOTE, _material, capa, trazer
from .base import Depois, Erro, TRABALHO

#: Voltam sozinhos ou com um clique do dono no painel: o video pronto espera, nada se perde. Em minutos.
ESPERAM = {None: 5, 'youtube_fora_do_ar': 15, 'falha_interna': 10, 'servico_fora_do_ar': 10, 'cota_esgotada': 120, 'youtube_cota_esgotada': 120, 'envios_esgotados': 240, 'limite_de_envios': 240, 'canal_desconectado': 60, 'canal_sem_conexao': 60, 'permissao_incompleta': 60,
           'arquivo_indisponivel': 15, 'migracao_pendente': 30, 'pixabay_fora_do_ar': 15, 'pixabay_cota': 60, 'pixabay_sem_chave': 60}
ACABARAM = {'trabalho_encerrado', 'chave_recusada', 'trabalho_nao_encontrado', 'cena_encerrada'}
#: O Claude consegue corrigir.
DA_RECEITA = {'verificacao_recusada', 'material_recusado', 'ideia_indisponivel', 'receita_grande', 'titulo_invalido', 'descricao_longa'}


class Parar(Exception):
    """Cancelado no painel, ou passado para outro PC."""


_saida = threading.Lock()


def dizer(**k):
    with _saida:
        sys.stdout.write('@' + json.dumps(k, ensure_ascii=False) + '\n')
        sys.stdout.flush()


class Andamento:
    """Conta ao programa na hora, e ao painel a cada 30 segundos. E' pelo painel que se descobre um cancelamento."""

    def __init__(self, de=50, ate=90):
        self.de, self.ate, self.avisado, self.texto, self.comeco, self.base = de, ate, 0., '', None, 0

    def __call__(self, texto, feito=0, total=1):
        agora, parte = time.time(), feito / max(1, total)
        if texto.startswith('Desenhando') or texto == 'Montando as cenas':
            if self.comeco is None:
                self.comeco, self.base = agora, feito
            andou = feito - self.base
            falta = (agora - self.comeco) / andou * (total - feito) if andou > 40 else None
        else:
            falta = None
        dizer(tipo='etapa', texto=texto, parte=round(parte, 4), falta=falta and round(falta))
        if texto != self.texto and agora - self.avisado > 4 or agora - self.avisado > 30:
            self.texto, self.avisado = texto, agora
            contar(texto, self.de + (self.ate - self.de) * parte)


def contar(texto, progresso):
    try:
        sistema.pedir('POST', f'/trabalho/{sistema.ficha()["id"]}/etapa', {'etapa': texto[:180], 'progresso': int(progresso)}, tentativas=1, prazo=20)
    except Erro as e:
        if getattr(e, 'codigo', None) in ACABARAM:
            raise Parar from None
        # Sem internet, o desenho continua: so' o painel deixa de saber.


_entrada = queue.Queue()


def _ouvir():
    for x in sys.stdin:
        _entrada.put(x.strip())
    _entrada.put('FIM')


def desenhista(i, d, n, pasta):
    """Pede ao programa os quadros de uma cena 3D e espera."""
    pasta.mkdir(parents=True, exist_ok=True)
    pedido = pasta / 'dados.json'
    pedido.write_text(json.dumps(d))
    dizer(tipo='desenhar', cena=i + 1, total=n, dados=str(pedido), pasta=str(pasta))
    feitos = 0
    while True:
        try:
            x = _entrada.get(timeout=10)
        except queue.Empty:
            x = ''
        if x.startswith('QUADRO '):
            feitos = int(x[7:])
        elif x == 'PRONTO':
            return
        elif x == 'FIM':
            raise Parar
        elif x.startswith('ERRO '):
            e = json.loads(x[5:])
            if e.get('daCena'):
                raise Erro(e['motivo'])
            raise Depois(e['motivo'], 5)
        animacao.ao_andar(feitos)


def receber(id):
    """A receita vem do sistema uma vez. Reabrir o programa continua do que ja' esta' no disco."""
    sistema_ = TRABALHO / 'trabalho.json'
    if sistema_.exists() and json.loads(sistema_.read_text()).get('id') == id and (TRABALHO / 'pacote.json').exists():
        contar('Continuando', 50)
        return json.loads((TRABALHO / 'pacote.json').read_text())
    shutil.rmtree(TRABALHO, ignore_errors=True)
    TRABALHO.mkdir(parents=True, exist_ok=True)
    r = sistema.pedir('GET', f'/trabalho/{id}/pacote')
    p = r['pacote']
    if p['formato'] != PACOTE:
        raise Depois('Este vídeo precisa de uma versão mais nova do programa.', 60)
    (TRABALHO / 'material.json').write_text(json.dumps(p['material'], ensure_ascii=False))
    (TRABALHO / 'thumb.svg').write_text(p['thumb'])
    (TRABALHO / 'pacote.json').write_text(json.dumps(p, ensure_ascii=False))
    sistema_.write_text(json.dumps(r['trabalho'], ensure_ascii=False))
    return p


def produzir(id):
    from . import receita as receitas
    dizer(tipo='etapa', texto='Recebendo a receita', parte=0, falta=None)
    p, andar = receber(id), Andamento()
    if shutil.disk_usage(TRABALHO).free < 6e9:
        raise Depois('Falta espaço no disco. Libere pelo menos 6 GB.', 20)
    r, t, base, saida = receitas.conferir(p['receita']), sistema.ficha(), f'/trabalho/{id}', TRABALHO / 'saida'
    video = saida / 'video.mp4'
    if not (saida / 'ficha.json').exists():
        fotos = r.get('creditos', [])
        for n, m in enumerate(fotos):
            andar('Baixando as imagens', n, len(fotos))
            trazer(m)
        saida.mkdir(parents=True, exist_ok=True)
        capa(r['formato'])
        _, linha = montagem.montar(r, andar, semente=id, conferir=lambda s: sistema.pedir('POST', f'{base}/conferir', {'receita': r, 'material': {**p['material'], 'narracao': receitas.narracao(r)}, 'duracao': round(s, 2)}))
        (saida / 'legenda.srt').write_text(legendas.srt(linha))
        andar('Conferindo o vídeo', 1, 1)
        f = conferencia.conferir()
        if f['problemas']:
            dizer(tipo='aviso', texto='; '.join(f['problemas']))
        (saida / 'ficha.json').write_text(json.dumps(f))
    f = json.loads((saida / 'ficha.json').read_text())
    feito = json.loads((TRABALHO / 'envio.json').read_text()) if (TRABALHO / 'envio.json').exists() else None
    if not feito:
        contar('Abrindo o envio', 90)
        feito = sistema.pedir('POST', f'{base}/publicacao', {'receita': r, 'material': _material(r), 'ficha': f, 'tamanho': video.stat().st_size, 'comThumb': True}, tentativas=1)
        (TRABALHO / 'envio.json').write_text(json.dumps(feito))
    ultimo = [0.]

    def subir(x):
        parte = int(x.split(':')[1].strip(' %')) / 100
        dizer(tipo='etapa', texto='Enviando para o YouTube', parte=parte, falta=None)
        if time.time() - ultimo[0] > 20:
            ultimo[0] = time.time()
            contar('Enviando para o YouTube', 90 + 8 * parte)
    if not feito.get('video'):
        try:
            feito['video'] = sistema.enviar_video(feito['id'], video, subir)
        except Erro as e:
            if getattr(e, 'codigo', '') == 'envio_vencido':  # O endereco de envio vale uma semana.
                (TRABALHO / 'envio.json').unlink()
                raise Depois('O envio venceu. Vou abrir outro.', 1) from None
            raise
        (TRABALHO / 'envio.json').write_text(json.dumps(feito))
    avisos = []
    for nome, caminho, corpo, tipo in (('thumbnail', 'thumb', (saida / 'thumb.jpg').read_bytes(), 'image/jpeg'), ('legenda', 'legenda', (saida / 'legenda.srt').read_bytes(), 'text/plain; charset=utf-8')):
        try:
            sistema.pedir('POST', f'/publicacao/{feito["id"]}/{caminho}', bruto=corpo, cabecalhos={'content-type': tipo})
        except Erro as e:  # O video ja' subiu: a falta da legenda nao desfaz isso.
            avisos.append(f'{nome}: {e}')
    if t['tipo'] != 'edicao' or not t['canal']['piloto'].get('estilo'):
        e = {k: v for k, v in r['estilo'].items() if k not in ('idioma', 'legenda')}
        sistema.pedir('POST', f'{base}/estilo', {'estilo': {**e, 'voz': r['voz'], 'velocidade': r['velocidade'], 'clima': r['musica']['clima']}})
    sistema.pedir('POST', f'{base}/fim', {'publicacao': feito['id']})
    reserva = voz_google.reserva()
    dizer(tipo='fim', resultado='pronto', titulo=p['material']['titulos'][0], canal=t['canal']['nome'], youtube=feito['video'], publicarEm=feito.get('publicarEm'), video=str(video), capa=str(saida / 'thumb.jpg'), duracao=f['duracao'], formato=r['formato'],
          avisos=[*avisos, *([f'A narração usou a voz da fábrica: {reserva["motivo"]}.'] if reserva else [])])


def main(id):
    threading.Thread(target=_ouvir, daemon=True).start()
    animacao.desenhista = desenhista
    try:
        produzir(id)
    except Parar:
        dizer(tipo='fim', resultado='parado')
    except Depois as e:
        dizer(tipo='fim', resultado='depois', motivo=str(e), minutos=e.minutos)
    except Erro as e:
        codigo = getattr(e, 'codigo', None)
        if codigo in ACABARAM:
            dizer(tipo='fim', resultado='parado')
        elif codigo in ESPERAM and (codigo or str(e).startswith('Sem resposta')):
            dizer(tipo='fim', resultado='depois', motivo=str(e), minutos=ESPERAM[codigo])
        elif codigo is None or codigo in DA_RECEITA:
            encerrar('devolver', str(e), 'devolvido')
        else:
            encerrar('falha', str(e), 'falha')
    except OSError as e:  # Disco cheio, arquivo preso pelo antivirus: nao e' culpa da receita.
        dizer(tipo='fim', resultado='depois', motivo=f'O Windows não deixou gravar: {e}', minutos=10)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        encerrar('falha', f'O programa do PC parou em {Path(traceback.extract_tb(e.__traceback__)[-1].filename).name}: {type(e).__name__}: {e}', 'falha')


def encerrar(caminho, motivo, resultado):
    try:
        sistema.pedir('POST', f'/trabalho/{sistema.ficha()["id"]}/{caminho}', {'motivo': motivo})
    except Erro as e:
        if getattr(e, 'codigo', None) not in ACABARAM:
            return dizer(tipo='fim', resultado='depois', motivo=str(e), minutos=5)
    dizer(tipo='fim', resultado=resultado, motivo=motivo)


if __name__ == '__main__':
    main(sys.argv[1])
