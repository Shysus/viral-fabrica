"""Conversa com o Viral Engine. Na nuvem, a chave nao aparece aqui: o proprio Claude Code a coloca no pedido, do lado de fora."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from .base import Erro, RAIZ, TRABALHO

PEDACO = 8 * 1024 * 1024
#: Sai do ambiente na hora: nenhum processo que desenha as cenas chega a ve^-la.
_CHAVE = os.environ.pop('FABRICA_CHAVE', None)
FRASES = {
    'chave_recusada': 'O Viral Engine nao reconheceu a chave da fabrica. O dono precisa gerar outra em Ajustes e atualizar o segredo do ambiente.',
    'trabalho_encerrado': 'Este trabalho ja terminou, foi cancelado ou passou do prazo. Pare aqui.',
    'piloto_desligado': 'O dono desligou o piloto deste canal enquanto o video era feito. Pare aqui.',
    'publicacao_nao_autorizada': 'O piloto deste canal mudou de modo no meio do trabalho. Rode "entregar" de novo.',
    'video_ja_publico': 'O video ja esta publico e o YouTube nao troca o arquivo de um video no ar. Mude so textos ou thumbnail, com "entregar --textos".',
    'pixabay_sem_chave': 'Nao ha banco de imagens configurado. Use desenhos em SVG, graficos e letreiros.',
    'voz_sem_cota': 'a cota de voz do Google acabou por hoje',
    'ia_sem_chave': 'o dono tirou a chave do Google AI Studio',
    'ia_chave_recusada': 'o Google nao aceita mais a chave do dono',
    'ia_sem_permissao': 'a chave do dono nao tem acesso as vozes',
    'ia_devagar': 'o Google pediu para ir mais devagar',
    'ia_fora_do_ar': 'o Google AI Studio nao respondeu',
    'voz_recusada': 'o Google recusou este texto',
    'pesquisas_esgotadas': 'As 4 pesquisas deste trabalho acabaram. Decida com o que ja tem.',
    'permissao_incompleta': 'O canal foi conectado sem esta permissao. O dono precisa clicar em Conectar de novo.',
    'canal_desconectado': 'O Google encerrou o acesso ao canal. O dono precisa conectar de novo.',
    'migracao_pendente': 'O banco do Viral Engine esta desatualizado. O dono precisa executar as migracoes.',
}


def endereco():
    a = os.environ.get('VIRAL_ENGINE') or json.loads((RAIZ / 'sistema.json').read_text())['endereco']
    return a.rstrip('/')


def pedir(metodo, caminho, corpo=None, bruto=None, cabecalhos=None, tentativas=4, resposta='json', prazo=180):
    url = caminho if caminho.startswith('http') else f'{endereco()}/api/oficina{caminho}'
    dados, cab = bruto, {'user-agent': 'viral-engine-fabrica/1.1', **(cabecalhos or {})}
    if corpo is not None:
        dados, cab['content-type'] = json.dumps(corpo).encode(), 'application/json'
    if _CHAVE:
        cab['authorization'] = f'Bearer {_CHAVE}'
    if dados is None and metodo != 'GET':
        dados = b''
    for n in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, dados, cab, method=metodo), timeout=prazo) as r:
                b = r.read()
                return b if resposta == 'bytes' else json.loads(b) if b else None
        except urllib.error.HTTPError as e:
            texto = e.read()
            try:
                d = json.loads(texto)
            except ValueError:
                d = {}
            if e.code >= 500 and not d.get('erro', '').startswith(('pixabay', 'arquivo_', 'migracao')) and n + 1 < tentativas:
                time.sleep(3 * 2 ** n)
                continue
            codigo = d.get('erro') or f'HTTP {e.code}'
            if codigo == 'HTTP 403' and not d:
                raise Erro(f'A rede deste ambiente nao deixa chegar em {endereco()}. O endereco precisa estar em Network secrets do ambiente.') from None
            erro = Erro(FRASES.get(codigo, f'O Viral Engine recusou: {codigo}') + ''.join(f'\n- {p}' for p in d.get('problemas', [])))
            erro.codigo, erro.dados = codigo, d
            raise erro from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if n + 1 == tentativas:
                raise Erro(f'Sem resposta de {endereco()}: {e}') from None
            time.sleep(3 * 2 ** n)


def baixar(url, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(pedir('GET', f'/arquivo?u={urllib.parse.quote(url, safe="")}', resposta='bytes', prazo=300))


def ficha():
    a = TRABALHO / 'trabalho.json'
    if not a.exists():
        raise Erro('Nenhum trabalho aberto. Rode: bash fab pegar')
    return json.loads(a.read_text())


def sessao():
    s = (os.environ.get('CLAUDE_CODE_REMOTE_SESSION_ID') or '').replace('cse_', 'session_', 1)
    return f'https://claude.ai/code/{s}' if s.startswith('session_') else None


def etapa(texto, progresso):
    pedir('POST', f'/trabalho/{ficha()["id"]}/etapa', {'etapa': texto, 'progresso': int(progresso), 'sessao': sessao()})


def enviar_video(pub, arquivo, avisar=print):
    """Manda em partes. Se a conexao cair, pergunta ate' onde chegou e continua."""
    total, feito, quedas = arquivo.stat().st_size, 0, 0
    with arquivo.open('rb') as f:
        while True:
            f.seek(feito)
            parte = f.read(PEDACO)
            try:
                r = pedir('PUT', f'/publicacao/{pub}/parte', bruto=parte, cabecalhos={'content-type': 'application/octet-stream', 'content-range': f'bytes {feito}-{feito + len(parte) - 1}/{total}'}, tentativas=1, prazo=300)
            except Erro as e:
                if getattr(e, 'codigo', None) not in (None, 'youtube_fora_do_ar', 'falha_interna', 'servico_fora_do_ar') or quedas >= 6:
                    raise
                quedas += 1
                time.sleep(2 * quedas)
                r = pedir('GET', f'/publicacao/{pub}/parte')
            if r.get('videoId'):
                avisar('Envio: 100%')
                return r['videoId']
            feito = r['recebido']
            avisar(f'Envio: {feito * 100 // total}%')
