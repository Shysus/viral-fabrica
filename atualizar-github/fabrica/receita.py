"""A receita do video: confere tudo antes de gastar tempo montando e explica cada erro."""
import json
import re

from .base import Erro, TAMANHOS, TRABALHO, limpo, palavras
from .cenas import TIPOS
from .desenho import ENTRADAS, FILTROS, FUNDOS, LETRAS, contraste, cor
from .trilha import CLIMAS, EFEITOS
from . import voz_google
from .voz import escrito, vozes_de

TRANSICOES = ('corte', 'fusao', 'empurra', 'clarao', 'escuro', 'zoom', 'sopro')
PADRAO = {'fundo': '#0B1020', 'texto': '#F4F1E8', 'destaque': '#FFB400', 'apoio': '#2B4C7E', 'fonte_titulo': 'Anton', 'fonte_texto': 'Archivo', 'fonte_legenda': 'Archivo', 'fundo_tipo': 'luz', 'filtro': 'natural', 'grao': True, 'vinheta': True, 'legenda_maiuscula': True,
          'legenda_posicao': 'baixo', 'legenda_cor': '#FFFFFF', 'legenda_fundo': None, 'texto_posicao': None, 'texto_alinhar': 'esquerda', 'texto_fundo': None, 'texto_caixa': 'normal', 'texto_entrada': 'sobe'}
ESCOLHAS = {'legenda': ('palavra', 'frase', 'nenhuma'), 'legenda_posicao': ('baixo', 'meio'), 'texto_posicao': ('cima', 'centro', 'baixo', None), 'texto_alinhar': ('esquerda', 'centro'), 'texto_caixa': ('normal', 'alta'), 'texto_entrada': ENTRADAS}
OBRIGATORIO = {'midia': [], 'titulo': ['texto'], 'numero': ['valor'], 'lista': ['itens'], 'barras': ['itens'], 'linha': ['pontos'], 'comparacao': ['esquerda', 'direita'], 'citacao': ['texto'], 'tempo': ['eventos'], 'desenho': [], 'cena3d': ['codigo'], 'cena2d': ['codigo']}
MUNDOS = {'cena3d': 'mundo3d', 'cena2d': 'mundo2d'}


def ler(caminho=None):
    a = caminho or TRABALHO / 'receita.json'
    if not a.exists():
        raise Erro(f'Escreva a receita em {a}. O modelo esta em RECEITA.md.')
    try:
        return conferir(juntar(json.loads(a.read_text())))
    except json.JSONDecodeError as e:
        raise Erro(f'receita.json nao e um JSON valido: linha {e.lineno}, {e.msg}.') from None


def juntar(r):
    """O codigo das cenas fica em arquivos .py ao lado da receita; aqui ele entra nela, para o video poder ser refeito depois."""
    def abrir(nome, onde):
        a = TRABALHO / str(nome)
        if a.parent != TRABALHO or a.suffix != '.py' or not a.exists():
            raise Erro(f'{onde}: o arquivo "{nome}" nao existe em {TRABALHO}.')
        return a.read_text()
    for m in MUNDOS.values():
        if str(r.get(m) or '').endswith('.py') and '\n' not in r[m]:
            r[m] = abrir(r[m], m)
    for i, c in enumerate(r.get('cenas') or [], 1):
        v = c.get('visual') or {}
        if v.get('arquivo') and v.get('tipo') in MUNDOS:
            v['codigo'] = abrir(v.pop('arquivo'), f'cena {i}')
    return r


def separar(r):
    """O caminho de volta: poe cada codigo em um arquivo, para editar com conforto."""
    for m in MUNDOS.values():
        if r.get(m):
            (TRABALHO / f'{m}.py').write_text(r[m])
            r[m] = f'{m}.py'
    for i, c in enumerate(r.get('cenas') or [], 1):
        v = c.get('visual') or {}
        if v.get('codigo'):
            (TRABALHO / f'cena-{i:02}.py').write_text(v.pop('codigo'))
            v['arquivo'] = f'cena-{i:02}.py'
    return r


def _codigo(codigo, nome):
    try:
        compile(codigo, nome, 'exec')
    except SyntaxError as e:
        return [f'{nome}: {e.msg}, linha {e.lineno}: {(e.text or "").strip()[:80]}']
    return []


def conferir(r):
    erros = []
    formato = r.get('formato')
    if formato not in TAMANHOS:
        raise Erro('"formato" precisa ser "longo" ou "short".')
    idioma = r.setdefault('idioma', 'pt')
    vozes = vozes_de(idioma)[1]
    r.setdefault('voz', vozes[0])
    for onde, v in [('', r['voz'])] + [(f'cena {i}: ', c['voz']) for i, c in enumerate(r.get('cenas') or [], 1) if c.get('voz')]:
        if v not in vozes and not voz_google.do_google(v):
            erros.append(f'{onde}a voz "{v}" nao fala {idioma}; use {", ".join(vozes)} ou uma do Google, como gg_kore')
    if any(not isinstance(x, str) or len(x) > 300 for x in [r.get('direcao', ''), *(c.get('direcao', '') for c in r.get('cenas') or [])]):
        erros.append('"direcao" e um texto de ate 300 caracteres')
    r['velocidade'] = float(r.get('velocidade', 1.0))
    if not .75 <= r['velocidade'] <= 1.35:
        erros.append('"velocidade" vai de 0.75 a 1.35')
    e = r['estilo'] = {**PADRAO, 'legenda': 'palavra' if formato == 'short' else 'nenhuma', **r.get('estilo', {}), 'idioma': idioma}
    for c in ('fundo', 'texto', 'destaque', 'apoio'):
        cor(e[c])
    if contraste(e['texto'], e['fundo']) < 4.5:
        erros.append('o texto some no fundo: escolha cores com mais contraste entre "texto" e "fundo"')
    if contraste(e['destaque'], e['fundo']) < 3:
        erros.append('o destaque some no fundo: escolha uma cor mais clara ou mais escura')
    for f in ('fonte_titulo', 'fonte_texto', 'fonte_legenda'):
        if e[f] not in LETRAS:
            erros.append(f'{f} "{e[f]}" nao existe; use {", ".join(LETRAS)}')
    if e['fundo_tipo'] not in FUNDOS:
        erros.append(f'fundo_tipo: use {", ".join(FUNDOS)}')
    if e['filtro'] not in FILTROS:
        erros.append(f'filtro: use {", ".join(FILTROS)}')
    for k, validos in ESCOLHAS.items():
        if e[k] not in validos:
            erros.append(f'{k}: use {", ".join(x for x in validos if x)}')
    for k in ('legenda_cor', 'legenda_fundo', 'texto_fundo'):
        if e[k]:
            cor(e[k])
    if e['legenda_fundo'] and contraste(e['legenda_cor'], e['legenda_fundo']) < 4.5:
        erros.append('a legenda some no fundo dela: mude legenda_cor ou legenda_fundo')
    if e['texto_fundo'] and contraste(e['texto'], e['texto_fundo']) < 4.5:
        erros.append('o letreiro some no texto_fundo: escolha cores com mais contraste')
    m = r['musica'] = {'clima': 'calmo', 'volume': .5, **(r.get('musica') or {})}
    if m['clima'] not in (*CLIMAS, 'nenhuma'):
        erros.append(f'musica.clima: use {", ".join(CLIMAS)} ou nenhuma')
    an = r.get('animacao') or {}
    if an.get('quadros') is not None and an['quadros'] not in (8, 10, 12, 15, 24, 30, 35):
        erros.append('animacao.quadros: use 8, 10, 12, 15, 24, 30 ou 35 por segundo')
    if an.get('qualidade') not in (None, 'rapida', 'normal', 'alta'):
        erros.append('animacao.qualidade: use rapida, normal ou alta')
    for m in MUNDOS.values():
        erros += _codigo(r.get(m) or '', m)
    cenas = r.get('cenas') or []
    if not 2 <= len(cenas) <= 200:
        erros.append('a receita precisa ter de 2 a 200 cenas')
    for i, c in enumerate(cenas, 1):
        v = c.get('visual') or {}
        if v.get('tipo') not in TIPOS:
            erros.append(f'cena {i}: visual.tipo precisa ser {", ".join(TIPOS)}')
        else:
            erros += [f'cena {i}: falta "{k}" em visual ({v["tipo"]})' for k in OBRIGATORIO[v['tipo']] if v.get(k) in (None, '', [])]
        if v.get('codigo') and v.get('tipo') in MUNDOS:
            erros += _codigo(v['codigo'], f'cena {i}')
            if v['tipo'] == 'cena3d':  # Cada corte() da camera e' uma troca de imagem.
                v.setdefault('pulos', 1 + len(re.findall(r'^\s*corte\(', v['codigo'], re.M)))
        c['fala'] = limpo(c.get('fala', ''))
        if not c['fala'] and not c.get('dur'):
            erros.append(f'cena {i}: precisa de "fala" ou de "dur" em segundos')
        if len(palavras(c['fala'])) > 75:
            erros.append(f'cena {i}: a fala tem {len(palavras(c["fala"]))} palavras; divida em cenas de ate 75, senao a imagem fica parada')
        if c.get('transicao', 'corte') not in TRANSICOES:
            erros.append(f'cena {i}: transicao: use {", ".join(TRANSICOES)}')
        for s in c.get('sons', []):
            if s.get('efeito') not in EFEITOS:
                erros.append(f'cena {i}: efeito: use {", ".join(EFEITOS)}')
    if erros:
        raise Erro('Corrija a receita:\n- ' + '\n- '.join(erros[:25]))
    return r


def cortes(r):
    """A mesma conta que o sistema faz: cada midia e cada pulo de enquadramento e' uma troca de imagem."""
    return sum(max(1, len(c['visual'].get('midias') or []), int(c['visual'].get('pulos', 1))) for c in r['cenas'])


def narracao(r):
    return '\n'.join(escrito(c['fala']) for c in r['cenas'] if c['fala'])
