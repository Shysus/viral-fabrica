"""O que o codigo de uma cena pode fazer quando ela e' desenhada no PC do dono, e nao em uma maquina descartavel da nuvem.

A cena so' precisa modelar e animar. Aqui ela nao abre arquivos, nao importa bibliotecas e so' usa a parte do Blender que cria objetos.
"""
import ast
import math
import random
from types import SimpleNamespace

#: So' a parte publica: o modulo inteiro daria caminho para o sistema.
BIBLIOTECAS = {'math': math, 'random': SimpleNamespace(**{k: getattr(random, k) for k in random.__all__ if k != 'SystemRandom'})}
DADOS = {'objects', 'meshes', 'materials', 'curves', 'lights', 'collections', 'cameras', 'worlds', 'textures', 'metaballs', 'node_groups', 'armatures', 'lattices', 'shape_keys', 'actions', 'particles'}
OPERACOES = {'mesh', 'object', 'curve', 'surface', 'transform', 'material', 'armature', 'mball'}
#: Atributos que leem ou gravam arquivos, guardam codigo para rodar depois ou abrem caminho para o resto do Python.
NEGADOS = {
    'load', 'save', 'save_render', 'save_as', 'save_as_mainfile', 'write', 'pack', 'unpack', 'filepath', 'filepath_raw', 'filepath_from_user', 'directory', 'files', 'base_path', 'file_slots', 'file_name', 'file_output_items', 'cache_directory', 'filename',
    'driver_add', 'drivers', 'driver', 'expression', 'handlers', 'app', 'utils', 'types', 'msgbus', 'texts', 'libraries', 'blend_data', 'preferences', 'window_manager', 'register_class', 'script', 'script_path', 'bytecode', 'as_module', 'as_string',
    'gi_frame', 'gi_code', 'gi_yieldfrom', 'cr_frame', 'cr_code', 'ag_frame', 'ag_code', 'tb_frame', 'tb_next', 'f_globals', 'f_locals', 'f_builtins', 'f_back', 'f_code', 'format_map', 'mro', 'images', 'sounds', 'movieclips', 'fonts', 'volumes', 'cache_files',
    'bpy', 'sys', 'os', 'json', 'time', 'user_resource', 'temp_override', 'evaluated_depsgraph_get_script',
}
NOMES_NEGADOS = {'eval', 'exec', 'compile', 'open', 'input', 'delattr', 'vars', 'globals', 'locals', 'breakpoint', 'memoryview', 'help', 'sys', 'os', 'json', 'time', 'Path', 'dir', 'type', 'quit', 'exit'}
MAGICOS = {'__init__', '__call__', '__len__', '__iter__', '__getitem__'}


def _ruim(nome):
    return nome.startswith('__') or nome in NEGADOS


def conferir(codigo, onde='cena', tambem=()):
    """Devolve a lista do que a cena nao pode usar. Vazia quando esta' tudo certo."""
    erros, dentro = [], {}
    arvore = ast.parse(codigo, onde)
    for pai in ast.walk(arvore):
        for filho in ast.iter_child_nodes(pai):
            dentro[filho] = pai

    def nao(n, o_que):
        x = f'{onde}, linha {getattr(n, "lineno", "?")}: {o_que}'
        if x not in erros:
            erros.append(x)
    for n in ast.walk(arvore):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in (*BIBLIOTECAS, *tambem) or (a.asname or '').startswith('__'):
                    nao(n, f'"import {a.name}" nao funciona no PC; ja existem math, random e Vector')
        elif isinstance(n, ast.ImportFrom):
            if n.level or n.module not in BIBLIOTECAS or any(a.name.startswith('_') or a.name == '*' for a in n.names):
                nao(n, f'"from {n.module} import" nao funciona no PC; ja existem math, random e Vector')
        elif isinstance(n, ast.Name):
            if n.id in NOMES_NEGADOS or (n.id.startswith('__')):
                nao(n, f'"{n.id}" nao funciona no PC')
            elif n.id == 'bpy':
                _bpy(n, dentro, nao)
        elif isinstance(n, ast.Attribute):
            if _ruim(n.attr):
                nao(n, f'".{n.attr}" nao funciona no PC')
        elif isinstance(n, ast.keyword):
            if n.arg and _ruim(n.arg):
                nao(n, f'"{n.arg}=" nao funciona no PC')
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.name.startswith('__') and n.name not in MAGICOS or n.name == 'bpy':
                nao(n, f'"{n.name}" nao funciona no PC')
        elif isinstance(n, ast.arg):
            if n.arg == 'bpy' or n.arg.startswith('__'):
                nao(n, f'"{n.arg}" nao funciona no PC')
        elif isinstance(n, ast.MatchClass):
            if any(_ruim(k) for k in n.kwd_attrs):
                nao(n, 'este "match" nao funciona no PC')
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            if any(x.startswith('__') or x == 'bpy' for x in n.names):
                nao(n, '"global" nao pode mexer nisso')
    return erros


def _bpy(n, dentro, nao):
    """`bpy` so' vale escrito por inteiro: bpy.data.objects..., bpy.ops.mesh.algo(...), bpy.context..."""
    partes, x = [], n
    while isinstance(dentro.get(x), ast.Attribute) and dentro[x].value is x:
        x = dentro[x]
        partes.append(x.attr)
    if isinstance(n.ctx, ast.Load) and partes[:1] == ['data'] and len(partes) > 1 and partes[1] in DADOS:
        return
    if isinstance(n.ctx, ast.Load) and partes[:1] == ['context'] and len(partes) > 1:
        return
    if isinstance(n.ctx, ast.Load) and partes[:1] == ['ops'] and len(partes) > 2 and partes[1] in OPERACOES and not any(p in partes[2] for p in ('import', 'export', 'bake', 'library', 'link_append', 'file', 'script', 'collection')):
        return
    nao(n, f'"{".".join(["bpy", *partes[:3]])}" nao funciona no PC: use bpy.data, bpy.context ou bpy.ops.mesh, object, curve, material')


def _nome(k):
    if not isinstance(k, str) or _ruim(k):
        raise AttributeError(f'"{k}" nao funciona no PC')
    return k


def basicos(tambem=None):
    """As funcoes do Python que uma cena usa. O resto nao existe para ela."""
    import builtins
    todas = {**BIBLIOTECAS, **(tambem or {})}

    def importar(nome, _g=None, _l=None, _de=(), nivel=0):
        if nivel or nome not in todas:
            raise ImportError(f'"{nome}" nao funciona no PC')
        return todas[nome]
    b = {k: getattr(builtins, k) for k in (
        'abs all any bool callable chr classmethod complex dict divmod enumerate filter float format frozenset hash id int isinstance issubclass iter len list map max min next object ord pow print property range repr reversed round set slice sorted staticmethod str sum super tuple zip '
        'True False None Exception ValueError TypeError KeyError IndexError ZeroDivisionError AttributeError RuntimeError StopIteration ArithmeticError __build_class__').split()}
    return {**b, '__name__': 'cena', '__import__': importar,
            'getattr': lambda o, k, *p: getattr(o, _nome(k), *p), 'setattr': lambda o, k, v: setattr(o, _nome(k), v), 'hasattr': lambda o, k: hasattr(o, _nome(k))}
