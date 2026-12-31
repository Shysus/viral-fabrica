"""Estudio 3D. Roda dentro do Blender: a cena escrita em Python monta o mundo uma vez, e cada quadro so' muda o que se move.

Medidas em metros. x cresce para a direita, y para o fundo (a camera olha de y negativo), z para cima. Tempo em segundos.
Tudo que comeca com _ e' interno; o resto pode ser usado direto no codigo da cena, junto com `bpy` e `math`.
"""
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

# Preenchidos por _abrir: valem dentro da cena.
dur, fps, W, H, palavras, cores = 5., 24, 1280, 720, [], {}
_boca, _faixas, _a_cada, _planos, _visual, _balanco, _FONTES = [], [], [], [], 'boneco', 0., Path('.')
_mats = {}


# ===== tempo =====
def quando(palavra, padrao=0.):
    """Segundo em que a palavra e' dita nesta cena."""
    import re
    import unicodedata
    s = lambda p: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFD', p.lower()))  # noqa: E731
    alvo, fala = [s(p) for p in palavra.split()], [s(p['p']) for p in palavras]
    for i in range(len(fala) - len(alvo) + 1):
        if fala[i:i + len(alvo)] == alvo:
            return palavras[i]['de']
    return padrao


def suave(p):
    p = min(1., max(0., p))
    return p * p * (3 - 2 * p)


def _curva(p, jeito):
    p = min(1., max(0., p))
    if jeito == 'linear':
        return p
    if jeito == 'degrau':
        return float(p >= 1)
    if jeito == 'elastico':
        return 1 - math.cos(p * math.pi * 3.5) * (1 - p) ** 2.4 if p < 1 else 1.
    if jeito == 'cai':
        q = 1 - p
        for a, b in ((.36, 1.), (.72, .25), (.9, .06)):
            if p < a:
                k = p / a if b == 1. else (p - {.25: .54, .06: .81}[b]) / {.25: .18, .06: .09}[b]
                return k * k if b == 1. else 1 - b * (1 - k * k)
        return 1 - q * 0
    return suave(p)


def entre(pontos, t, jeito='suave'):
    """Valor em t numa lista [(segundo, valor), ...]. Vale para numeros e para listas de numeros."""
    if t <= pontos[0][0]:
        return pontos[0][1]
    for (a, x), (b, y) in zip(pontos, pontos[1:]):
        if t < b:
            k = _curva((t - a) / max(1e-6, b - a), jeito)
            if isinstance(x, (tuple, list)) or isinstance(y, (tuple, list)):  # Um numero ao lado de uma lista vale para todos.
                x = x if isinstance(x, (tuple, list)) else (x,) * len(y)
                y = y if isinstance(y, (tuple, list)) else (y,) * len(x)
                return tuple(i + (j - i) * k for i, j in zip(x, y))
            return x + (y - x) * k
    return pontos[-1][1]


def a_cada_quadro(f):
    """Chama f(t) antes de cada quadro. Serve para qualquer movimento que as outras funcoes nao facam."""
    _a_cada.append(f)
    return f


def mover(o, pontos, jeito='suave'):
    _a_cada.append(lambda t: setattr(o, 'location', entre(pontos, t, jeito)))
    return o


def girar(o, pontos, jeito='suave'):
    """Angulos em graus: [(0, (0, 0, 0)), (2, (0, 0, 360))]."""
    _a_cada.append(lambda t: setattr(o, 'rotation_euler', [math.radians(a) for a in entre(pontos, t, jeito)]))
    return o


def escalar(o, pontos, jeito='elastico'):
    base = tuple(o.scale)

    def f(t):
        k = entre(pontos, t, jeito)
        k = k if isinstance(k, (tuple, list)) else (k, k, k)
        o.scale = [max(1e-4, b * x) for b, x in zip(base, k)]
    _a_cada.append(f)
    return o


def flutuar(o, altura=.08, periodo=2.4, fase=0.):
    z = o.location.z
    _a_cada.append(lambda t: setattr(o.location, 'z', z + altura * math.sin((t / periodo + fase) * math.tau)))
    return o


# ===== cor e material =====
def _rgb(c):
    if not isinstance(c, str):
        return tuple(c)[:3]
    c = c.lstrip('#')
    c = ''.join(x * 2 for x in c) if len(c) == 3 else c
    return tuple(((v / 255 + .055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in (int(c[i:i + 2], 16) for i in (0, 2, 4)))


def misturar(a, b, k):
    a, b = _rgb(a), _rgb(b)
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def visual(nome):
    """O acabamento do video inteiro: boneco, massinha, cartoon (com contorno), anime (sombra dura e olhos pintados), lowpoly, realista."""
    global _visual
    if nome not in ('boneco', 'massinha', 'cartoon', 'anime', 'lowpoly', 'realista'):
        raise ValueError('visual: use boneco, massinha, cartoon, anime, lowpoly ou realista')
    _visual = nome


def material(cor, tipo=None, luz=0.):
    """tipo: fosco, plastico, massinha, tecido, pele, metal, vidro, madeira, luz. Sem tipo, segue o visual do video."""
    if isinstance(cor, bpy.types.Material):
        return cor
    if _visual == 'anime':
        chave = (tuple(round(x, 4) for x in _rgb(cor)), tipo, luz, _grupo)
        if chave not in _mats:
            _mats[chave] = _mat_anime(cor, tipo, luz)
        return _mats[chave]
    tipo = tipo or {'massinha': 'massinha', 'cartoon': 'cartoon', 'boneco': 'plastico', 'lowpoly': 'fosco', 'realista': 'fosco'}[_visual]
    chave = (tuple(round(x, 4) for x in _rgb(cor)), tipo, luz, _visual)
    if chave in _mats:
        return _mats[chave]
    m = bpy.data.materials.new(tipo)
    m.use_nodes = True
    nos, liga, c = m.node_tree.nodes, m.node_tree.links, (*_rgb(cor), 1)
    b = nos.get('Principled BSDF')
    b.inputs['Base Color'].default_value = c
    if tipo == 'luz' or luz:
        b.inputs['Emission Color'].default_value = c
        b.inputs['Emission Strength'].default_value = luz or 4.
        m.cycles.emission_sampling = 'AUTO' if (luz or 4.) > 6 else 'NONE'  # Enfeite que brilha nao precisa iluminar a sala.
    b.inputs['Roughness'].default_value = {'plastico': .42, 'metal': .22, 'vidro': .05, 'pele': .5, 'massinha': .62}.get(tipo, .9)
    if tipo == 'metal':
        b.inputs['Metallic'].default_value = 1.
    if tipo == 'vidro':
        b.inputs['Transmission Weight'].default_value = 1.
    if tipo == 'pele' or tipo == 'massinha':
        b.inputs['Subsurface Weight'].default_value = .12
        b.inputs['Subsurface Radius'].default_value = (.12, .05, .03)
    if tipo == 'tecido':
        b.inputs['Sheen Weight'].default_value = .5
    if tipo == 'cartoon' and not luz:
        saida = next(n for n in nos if n.type == 'OUTPUT_MATERIAL')
        toon, brilho, soma = nos.new('ShaderNodeBsdfToon'), nos.new('ShaderNodeEmission'), nos.new('ShaderNodeAddShader')
        toon.inputs['Color'].default_value = tuple(x * .72 for x in c[:3]) + (1,)
        toon.inputs['Size'].default_value, toon.inputs['Smooth'].default_value = .82, .04
        brilho.inputs['Color'].default_value, brilho.inputs['Strength'].default_value = c, .34
        liga.new(toon.outputs[0], soma.inputs[0])
        liga.new(brilho.outputs[0], soma.inputs[1])
        liga.new(soma.outputs[0], saida.inputs['Surface'])
    if tipo in ('massinha', 'madeira', 'tecido') or (tipo == 'fosco' and _visual == 'realista'):
        r, rel = nos.new('ShaderNodeTexNoise'), nos.new('ShaderNodeBump')
        co = nos.new('ShaderNodeTexCoord')
        liga.new(co.outputs['Object'], r.inputs['Vector'])
        r.inputs['Scale'].default_value = {'massinha': 5.5, 'madeira': 9., 'tecido': 90.}.get(tipo, 14.)
        r.inputs['Detail'].default_value = 5.
        rel.inputs['Strength'].default_value, rel.inputs['Distance'].default_value = {'massinha': (.55, .05), 'tecido': (.25, .01)}.get(tipo, (.3, .02))
        liga.new(r.outputs[0], rel.inputs['Height'])
        liga.new(rel.outputs['Normal'], b.inputs['Normal'])
    _mats[chave] = m
    return m


def _contorno(o, grossura=.018):
    """Traco preto em volta, como nos desenhos: uma casca maior, vista so' por dentro."""
    if '_traco' not in _mats:
        m = bpy.data.materials.new('traco')
        m.use_nodes = True
        nos, liga = m.node_tree.nodes, m.node_tree.links
        nos.clear()
        geo, trans, cheio, mix, saida = (nos.new(n) for n in ('ShaderNodeNewGeometry', 'ShaderNodeBsdfTransparent', 'ShaderNodeEmission', 'ShaderNodeMixShader', 'ShaderNodeOutputMaterial'))
        cheio.inputs['Color'].default_value = (*_rgb(cores.get('traco', '#15121A')), 1)
        # A casca fica virada do avesso: de frente ela some, atras do objeto ela aparece. Nao faz sombra.
        cam = nos.new('ShaderNodeLightPath')
        conta = nos.new('ShaderNodeMath')
        conta.operation = 'MULTIPLY'
        inv = nos.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.
        liga.new(geo.outputs['Backfacing'], inv.inputs[1])
        liga.new(inv.outputs[0], conta.inputs[0])
        liga.new(cam.outputs['Is Camera Ray'], conta.inputs[1])
        liga.new(conta.outputs[0], mix.inputs[0])
        liga.new(trans.outputs[0], mix.inputs[1])
        liga.new(cheio.outputs[0], mix.inputs[2])
        liga.new(mix.outputs[0], saida.inputs['Surface'])
        _mats['_traco'] = m
    o.data.materials.append(_mats['_traco'])
    s = o.modifiers.new('traco', 'SOLIDIFY')
    s.thickness, s.offset, s.use_flip_normals, s.use_rim = grossura, 1., True, False
    s.material_offset = len(o.data.materials) - 1


def _pronto(o, cor, tipo=None, pai=None, liso=True, traco=True, luz=0.):
    if o.type == 'MESH':
        if liso and _visual != 'lowpoly':
            o.data.shade_smooth()
        o.data.materials.append(material(cor, tipo, luz))
        if _visual in ('cartoon', 'anime') and traco and tipo not in ('vidro', 'luz'):
            _contorno(o, _grossura if _visual == 'anime' else .018)
    elif hasattr(o.data, 'materials'):
        o.data.materials.append(material(cor, tipo, luz))
    if pai:
        o.parent = pai
    return o


# ===== formas =====
def _novo(o):
    return bpy.context.object if o is None else o


def ponto(pos=(0, 0, 0), pai=None):
    """Um eixo invisivel: prenda objetos nele e mova todos juntos."""
    o = bpy.data.objects.new('ponto', None)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.parent = pos, pai
    return o


def esfera(pos=(0, 0, 0), tam=.5, cor='#cccccc', tipo=None, pai=None, traco=True):
    """tam: raio, ou (rx, ry, rz) para um ovo."""
    n = 2 if _visual == 'lowpoly' else 0
    if n:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=n, radius=1, location=pos)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=56, ring_count=32, radius=1, location=pos)
    o = bpy.context.object
    o.scale = tam if isinstance(tam, (tuple, list)) else (tam,) * 3
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _pronto(o, cor, tipo, pai, traco=traco)


def caixa(pos=(0, 0, 0), tam=(1, 1, 1), cor='#cccccc', tipo=None, pai=None, canto=.06, giro=(0, 0, 0), traco=True, luz=0.):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos, rotation=[math.radians(g) for g in giro])
    o = bpy.context.object
    o.scale = tam
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    canto = min(canto, min(tam) * .48)
    if canto > 0 and _visual != 'lowpoly':
        b = o.modifiers.new('canto', 'BEVEL')
        b.width, b.segments = canto, 4
    return _pronto(o, cor, tipo, pai, traco=traco, luz=luz, liso=canto > 0)


def cilindro(pos=(0, 0, 0), raio=.5, altura=1., cor='#cccccc', tipo=None, pai=None, topo=None, canto=.03, giro=(0, 0, 0), traco=True, luz=0.):
    """topo: raio de cima, para um cone cortado; 0 faz um cone."""
    lados = 10 if _visual == 'lowpoly' else 48
    bpy.ops.mesh.primitive_cone_add(vertices=lados, radius1=raio, radius2=raio if topo is None else topo, depth=altura, location=pos, rotation=[math.radians(g) for g in giro])
    o = bpy.context.object
    if canto and _visual != 'lowpoly':
        b = o.modifiers.new('canto', 'BEVEL')
        b.width, b.segments, b.limit_method = min(canto, raio * .4, altura * .4), 3, 'ANGLE'
    _pronto(o, cor, tipo, pai, traco=traco, luz=luz)
    return o


def capsula(a, b, raio=.1, cor='#cccccc', tipo=None, pai=None, raio2=None):
    """Um bastao de pontas redondas entre dois pontos. raio2 afina a ponta de b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    L, r2, lados, aneis = max(d.length, 1e-4), raio if raio2 is None else raio2, 8 if _visual == 'lowpoly' else 32, 3 if _visual == 'lowpoly' else 9
    perfil = [(raio * math.sin(math.pi / 2 * i / aneis), -raio * math.cos(math.pi / 2 * i / aneis)) for i in range(1, aneis + 1)] + [(r2 * math.cos(math.pi / 2 * i / aneis), L + r2 * math.sin(math.pi / 2 * i / aneis)) for i in range(aneis)]
    v = [(0, 0, -raio)] + [(r * math.cos(k * math.tau / lados), r * math.sin(k * math.tau / lados), z) for r, z in perfil for k in range(lados)] + [(0, 0, L + r2)]
    f = [(0, 1 + (k + 1) % lados, 1 + k) for k in range(lados)]
    for i in range(len(perfil) - 1):
        f += [(1 + i * lados + k, 1 + i * lados + (k + 1) % lados, 1 + (i + 1) * lados + (k + 1) % lados, 1 + (i + 1) * lados + k) for k in range(lados)]
    u = 1 + (len(perfil) - 1) * lados
    f += [(u + k, u + (k + 1) % lados, len(v) - 1) for k in range(lados)]
    o = malha(v, f, cor, tipo, pai)
    o.location, o.rotation_euler = a, d.to_track_quat('Z', 'Y').to_euler() if d.length > 1e-4 else (0, 0, 0)
    return o


def malha(pontos, faces, cor='#cccccc', tipo=None, pai=None, liso=True, traco=True):
    """Qualquer forma: lista de pontos (x, y, z) e de faces (indices)."""
    m = bpy.data.meshes.new('malha')
    m.from_pydata([tuple(p) for p in pontos], [], [tuple(f) for f in faces])
    m.update()
    o = bpy.data.objects.new('malha', m)
    bpy.context.scene.collection.objects.link(o)
    return _pronto(o, cor, tipo, pai, liso, traco)


def torno(perfil, pos=(0, 0, 0), cor='#cccccc', tipo=None, pai=None, traco=True):
    """Gira um perfil [(raio, altura), ...] em volta do eixo: vaso, garrafa, foguete, sino, taca."""
    n = 12 if _visual == 'lowpoly' else 56
    v = [(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n), z) for r, z in perfil for k in range(n)]
    f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(perfil) - 1) for k in range(n)]
    o = malha(v, f, cor, tipo, pai, traco=traco)
    o.location = pos
    return o


def recorte(contorno, espessura=.1, pos=(0, 0, 0), cor='#cccccc', tipo=None, pai=None, canto=.015, em_pe=True):
    """Uma silhueta [(x, z), ...] com espessura: estrela, coracao, seta, peca de papelao."""
    c = bpy.data.curves.new('recorte', 'CURVE')
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution = '2D', 'BOTH', espessura / 2, canto, 2
    s = c.splines.new('POLY')
    s.points.add(len(contorno) - 1)
    for p, (x, z) in zip(s.points, contorno):
        p.co = (x, z, 0, 1)
    s.use_cyclic_u = True
    return _virar(c, pos, cor, tipo, pai, em_pe)


def _virar(curva, pos, cor, tipo, pai, em_pe=True):
    o = bpy.data.objects.new('forma', curva)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    o = bpy.data.objects.new('forma', m)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    if em_pe:
        o.rotation_euler = (math.pi / 2, 0, 0)
    m.materials.clear()
    return _pronto(o, cor, tipo, pai, liso=False)


def texto3d(texto, pos=(0, 0, 0), tam=.6, cor='#ffffff', espessura=.12, tipo=None, pai=None, fonte='Anton', luz=0.):
    """Letras com volume, em pe', centralizadas em pos."""
    c = bpy.data.curves.new('texto', 'FONT')
    achadas = [a for a in _FONTES.glob('*.ttf') if fonte.replace(' ', '').lower() in a.name.replace(' ', '').lower()]
    if achadas:
        c.font = bpy.data.fonts.load(str(achadas[0]))
    c.body, c.size, c.extrude, c.bevel_depth, c.bevel_resolution, c.align_x, c.align_y = texto, tam, espessura / 2, tam * .012, 2, 'CENTER', 'CENTER'
    o = _virar(c, pos, cor, tipo, pai)
    if luz:
        o.data.materials.clear()
        o.data.materials.append(material(cor, 'luz', luz))
    return o


def tubo(pontos, raio=.05, cor='#cccccc', tipo=None, pai=None, fechado=False):
    """Um fio grosso que passa pelos pontos: rabo, corda, cano, estrada, fumaca."""
    c = bpy.data.curves.new('tubo', 'CURVE')
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u, c.use_fill_caps = '3D', raio, 2 if _visual == 'lowpoly' else 5, 8, True
    s = c.splines.new('NURBS')
    s.points.add(len(pontos) - 1)
    for p, q in zip(s.points, pontos):
        p.co = (*q, 1)
    s.use_endpoint_u, s.order_u, s.use_cyclic_u = not fechado, min(4, len(pontos)), fechado
    return _virar(c, (0, 0, 0), cor, tipo, pai, em_pe=False)


def massa(bolas, cor='#cccccc', tipo=None, pai=None, pos=(0, 0, 0), detalhe=.045):
    """Bolas [(x, y, z, raio), ...] que se fundem em um corpo so': bichos, nuvens, monstros, personagens gordinhos."""
    mb = bpy.data.metaballs.new('massa')
    mb.resolution = mb.render_resolution = detalhe * (2.4 if _visual == 'lowpoly' else 1)
    mb.threshold = .3
    for x, y, z, r in bolas:
        e = mb.elements.new()
        e.co, e.radius = (x, y, z), r * 1.45
    o = _virar(mb, pos, cor, tipo, pai, em_pe=False)
    if _visual != 'lowpoly':
        o.data.shade_smooth()
    return o


def repetir(o, lugares, giro=0, variar=0.):
    """Copias leves do mesmo objeto (dividem a malha): plateia, arvores, pedras."""
    r, novos = random.Random(7), []
    for p in lugares:
        k = o.copy()
        bpy.context.scene.collection.objects.link(k)
        k.location, e = p, 1 + r.uniform(-variar, variar)
        k.scale = [s * e for s in o.scale]
        k.rotation_euler = (o.rotation_euler.x, o.rotation_euler.y, o.rotation_euler.z + math.radians(r.uniform(-giro, giro)))
        novos.append(k)
    return novos


# ===== rosto e personagem =====
EXPRESSOES = {  # sobrancelha (altura, inclinacao), olho aberto, sorriso, boca aberta em repouso
    'neutro': (0, 0, 1, .15, 0), 'feliz': (.25, 0, .92, 1, 0), 'triste': (.1, -.55, .8, -.8, 0), 'bravo': (-.45, .75, .8, -.6, 0), 'surpreso': (.9, 0, 1.25, 0, .55), 'medo': (.6, -.5, 1.2, -.5, .25),
    'desconfiado': (-.2, .35, .55, -.15, 0), 'cansado': (-.1, -.2, .45, -.2, 0), 'animado': (.5, 0, 1.1, 1.2, .5), 'nojo': (-.3, .3, .6, -1, 0), 'dormindo': (0, 0, .04, .2, 0)}


class Rosto:
    """Olhos, sobrancelhas e boca em cima de qualquer forma arredondada. Serve para gente, bicho, fruta ou objeto falante."""

    def __init__(self, pai, raio=(.5, .47, .52), centro=(0, 0, 0), olho=.13, distancia=.36, altura=.08, pupila='#17131A', iris=None, sobrancelha='#2A1B14', boca=-.42, estilo='grande', nariz=None, cilios=False):
        self.pai, self.r, self.c, self.falas, self.expr, self.olhares, self.estilo = pai, raio, centro, [], [(0, 'neutro')], [(0, None)], estilo
        self.semente, self.k = random.Random(len(bpy.data.objects)).uniform(0, 9), olho / .13
        self.olhos, self.sob = [], []
        for l in (-1, 1):
            x, z = l * raio[0] * distancia, raio[2] * altura
            base = ponto(self._na_pele(x, z, -.35 * olho), pai)
            if estilo == 'ponto':
                esfera((0, -olho * .3, 0), (olho * .5, olho * .3, olho * .62), pupila, 'plastico', base, traco=False)
                esfera((-olho * .16, -olho * .62, olho * .22), olho * .13, '#ffffff', 'luz', base, traco=False)
                pupila_ = None
            else:
                esfera((0, 0, 0), (olho, olho * .72, olho * 1.16), '#ffffff', 'plastico', base, traco=_visual == 'cartoon')
                pupila_ = ponto((0, 0, 0), base)
                if iris:
                    esfera((0, -olho * .5, 0), (olho * .58, olho * .3, olho * .64), iris, 'plastico', pupila_, traco=False)
                esfera((0, -olho * (.6 if iris else .52), 0), (olho * (.34 if iris else .48), olho * .26, olho * (.38 if iris else .56)), pupila, 'plastico', pupila_, traco=False)
                esfera((-olho * .18, -olho * .84, olho * .24), olho * .12, '#ffffff', 'luz', pupila_, traco=False)
            if cilios:
                capsula((l * olho * .55, -olho * .5, olho * .95), (l * olho * 1.25, -olho * .35, olho * 1.45), olho * .09, pupila, 'fosco', base)
            self.olhos.append((base, pupila_, x, z))
            s = ponto(self._na_pele(x, z + olho * 1.9, olho * .12), pai)
            capsula((-olho * .85, 0, 0), (olho * .85, 0, 0), olho * .17, sobrancelha, None, s)
            self.sob.append((s, l, s.location.z))
        self.zb = raio[2] * boca
        self.aberta = ponto(self._na_pele(0, self.zb, 0), pai)
        esfera((0, 0, 0), (olho * 1.15, olho * .42, olho), '#4A1420', 'fosco', self.aberta, traco=False)
        esfera((0, -olho * .12, -olho * .55), (olho * .7, olho * .35, olho * .4), '#E0667A', 'plastico', self.aberta, traco=False)
        self.risco = capsula((-1, 0, 0), (1, 0, 0), 1, '#5A1E28', 'fosco', pai)
        bpy.data.objects.remove(self.risco)
        self.risco = self._linha(olho)
        if nariz:
            n = self._na_pele(0, raio[2] * -.16, olho * .15)
            esfera(n, (olho * .5, olho * .5, olho * .42), nariz, 'pele' if _visual != 'cartoon' else None, pai)
        _a_cada.append(self._quadro)

    def _na_pele(self, x, z, fora=0.):
        rx, ry, rz = self.r
        k = max(.02, 1 - (x / rx) ** 2 - (z / rz) ** 2)
        return self.c[0] + x, self.c[1] - ry * math.sqrt(k) - fora, self.c[2] + z

    def _linha(self, olho):
        n, lados = 12, 8
        m = bpy.data.meshes.new('riso')
        m.from_pydata([(0, 0, 0)] * ((n + 1) * lados), [], [(i * lados + k, i * lados + (k + 1) % lados, (i + 1) * lados + (k + 1) % lados, (i + 1) * lados + k) for i in range(n) for k in range(lados)])
        m.shade_smooth()
        m.materials.append(material('#5A1E28', 'fosco'))
        o = bpy.data.objects.new('riso', m)
        bpy.context.scene.collection.objects.link(o)
        o.parent, self.n, self.lados, self.olho = self.pai, n, lados, olho
        return o

    def expressao(self, lista):
        """'feliz' ou [(0, 'neutro'), (2.1, 'surpreso')]."""
        self.expr = [(0, lista)] if isinstance(lista, str) else sorted(lista)
        for _, e in self.expr:
            if e not in EXPRESSOES:
                raise ValueError(f'expressao "{e}" nao existe: use {", ".join(EXPRESSOES)}')
        return self

    def falar(self, de=0., ate=None):
        """Mexe a boca com a voz da narracao, neste intervalo."""
        self.falas.append((de, 1e9 if ate is None else ate))
        return self

    def olhar(self, lista):
        """[(0, None), (1.5, (1, 0))]: para onde a pupila vai, de -1 a 1 na horizontal e na vertical. None olha para a frente."""
        self.olhares = [(0, lista)] if not isinstance(lista, list) else sorted(lista, key=lambda x: x[0])
        return self

    def voz(self, t):
        if not any(a <= t <= b for a, b in self.falas) or not _boca:
            return 0.
        return _boca[min(len(_boca) - 1, max(0, round(t * 30)))]

    def _quadro(self, t):
        atual = [EXPRESSOES[e] for q, e in self.expr if q <= t] or [EXPRESSOES[self.expr[0][1]]]
        quando_ = max([q for q, _ in self.expr if q <= t], default=0)
        k = suave((t - quando_) / .22) if len(atual) > 1 else 1.
        alt, inc, aberto, riso, solta = (a + (b - a) * k for a, b in zip(atual[-2] if len(atual) > 1 else atual[-1], atual[-1]))
        pisca = (t + self.semente) % 3.4
        aberto *= .06 + .94 * abs(pisca - .09) / .09 if pisca < .18 and aberto > .2 else 1
        alvo = [(0., 0.) if v is None else v for q, v in self.olhares if q <= t] or [(0., 0.)]
        for base, pup, *_ in self.olhos:
            base.scale = (1, 1, max(.05, min(1.25, aberto)))
            if pup:
                pup.location = (alvo[-1][0] * self.olho * .38, abs(alvo[-1][0]) * self.olho * .12, alvo[-1][1] * self.olho * .4)
        for s, l, z in self.sob:
            s.location.z = z + alt * self.olho * .75
            s.rotation_euler = (0, -l * inc * .7, 0)
        v = max(self.voz(t), solta if not self.voz(t) else 0)
        fala = v > .1
        for x in self.aberta.children:
            x.hide_render = not fala
        self.risco.hide_render = fala
        if fala:
            self.aberta.scale = (1.05 - .3 * v + .2 * max(0, riso), 1, .22 + .95 * v)
        else:
            larg, r = self.olho * (1.25 + .35 * max(0, riso)), self.olho * .13
            eixo = [self._na_pele(x := larg * (2 * i / self.n - 1), self.zb + riso * self.olho * .75 * ((x / larg) ** 2 - .45), r * .35) for i in range(self.n + 1)]
            co = []
            for i, (x, y, z) in enumerate(eixo):
                e = r * (1 if 0 < i < self.n else .55)
                co += [c for k in range(self.lados) for c in (x, y + e * math.cos(k * math.tau / self.lados), z + e * math.sin(k * math.tau / self.lados))]
            self.risco.data.vertices.foreach_set('co', co)
            self.risco.data.update()


# ombro e cotovelo de cada braco: (abre para o lado, leva para a frente, dobra o cotovelo, vira para dentro)
GESTOS = {
    'parado': ((8, 6, 12, 0), (8, 6, 12, 0)), 'acena': ((8, 6, 12, 0), (150, 0, 35, 0)), 'aponta': ((8, 6, 12, 0), (12, 88, 4, 0)), 'aponta_lado': ((8, 6, 12, 0), (92, 5, 4, 0)), 'aponta_cima': ((8, 6, 12, 0), (165, 15, 5, 0)),
    'abertos': ((62, 35, 35, 0), (62, 35, 35, 0)), 'cintura': ((42, -8, 95, 60), (42, -8, 95, 60)), 'pensa': ((12, 40, 95, 75), (10, 62, 128, 35)), 'comemora': ((158, 5, 18, 0), (158, 5, 18, 0)), 'segura': ((14, 45, 70, 25), (14, 45, 70, 25)),
    'explica': ((26, 38, 75, 0), (26, 38, 75, 0)), 'cabeca': ((135, 10, 130, 0), (135, 10, 130, 0)), 'cruza': ((16, 48, 105, 80), (16, 44, 105, 80)), 'desanima': ((3, 14, 5, 0), (3, 14, 5, 0))}
CORPOS = {'normal': (1, 1, 1), 'gordo': (1.5, 1.45, .95), 'magro': (.8, .8, 1.08), 'forte': (1.32, 1.1, 1.02), 'crianca': (.86, .86, .7), 'palito': (.34, .34, 1.05)}


class Personagem:
    """Uma pessoa de corpo inteiro. Os pes ficam em `pos`; ela olha para a camera, ou para `virado` graus (90 e' a direita da tela)."""

    def __init__(self, pos=(0, 0, 0), pele='#F0B48C', cabelo='#3A2418', penteado='curto', roupa='#E8503A', calca='#2B4C7E', sapato='#1C1C22', corpo='normal', altura=2.3, cabeca=1., virado=0, manga=None, saia=False, detalhe=None, acessorios=(), rosto=None):
        lx, ly, lz = CORPOS[corpo]
        self.pos, self.virado, self.h, self.caminho, self.gestos, self.pulos, self.senta, self.viradas, self.cenas_de_fala = tuple(pos), virado, altura / 2.3, None, [(0, 'parado')], [], [], [(0, virado)], False
        self.raiz = ponto(self.pos)
        self.raiz.scale = (self.h,) * 3
        self.perna, self.lz = .74 * lz, lz
        fino = corpo == 'palito'
        manga = manga or roupa
        self.quadril = ponto((0, 0, self.perna + .06), self.raiz)
        self.tronco = ponto((0, 0, 0), self.quadril)
        t = .62 * lz
        if fino:
            capsula((0, 0, 0), (0, 0, t), .05, roupa, None, self.tronco)
        else:
            corpo_ = torno([(.02, -.01), (.235 * lx, -.01), (.262 * lx, .02), (.25 * lx, t * .3), (.262 * lx, t * .6), (.27 * lx, t * .76), (.235 * lx, t * .9), (.14 * lx, t * .985), (.02, t)], (0, 0, 0), roupa, 'tecido' if _visual == 'realista' else None, self.tronco)
            corpo_.scale = (1, .82 * ly / lx if corpo != 'gordo' else .95, 1)
            if saia:
                torno([(.24 * lx, .12), (.3 * lx, 0), (.46 * lx, -.34), (.44 * lx, -.35), (.2 * lx, .02)], (0, 0, 0), roupa, None, self.tronco)
            else:
                esfera((0, 0, -.03), (.25 * lx, .21 * ly, .16), calca, None, self.tronco)
        self.bracos, self.pernas = [], []
        for l in (-1, 1):
            ombro = ponto((l * (.07 if fino else .29 * lx), 0, t * .86), self.tronco)
            a, b, rb = .34 * (.8 + .2 * lz), .32 * (.8 + .2 * lz), .045 if fino else .085 * (.75 + .25 * lx)
            capsula((0, 0, 0), (0, 0, -a), rb, manga, None, ombro)
            cot = ponto((0, 0, -a), ombro)
            capsula((0, 0, 0), (0, 0, -b), rb * .95, manga if manga == roupa else pele, None, cot, raio2=rb * .85)
            mao = ponto((0, 0, -b - .05), cot)
            esfera((0, 0, -.02), (.085, .065, .1) if not fino else .07, pele, 'pele' if _visual == 'realista' else None, mao)
            if not fino:
                capsula((-l * .06, -.03, .01), (-l * .1, -.06, -.04), .03, pele, 'pele' if _visual == 'realista' else None, mao)
            self.bracos.append((ombro, cot, mao, l))
            coxa = ponto((l * (.05 if fino else .13 * lx), 0, 0), self.quadril)
            m, rp = self.perna / 2, .05 if fino else .11 * (.8 + .2 * lx)
            capsula((0, 0, 0), (0, 0, -m), rp, calca if not saia else pele, None, coxa)
            joelho = ponto((0, 0, -m), coxa)
            capsula((0, 0, 0), (0, 0, -m + .02), rp * .95, calca if not saia else pele, None, joelho, raio2=rp * .85)
            pe = ponto((0, 0, -m - .01), joelho)
            esfera((0, -.07, .01), (.1, .18, .08) if not fino else (.07, .13, .05), sapato, None, pe)
            self.pernas.append((coxa, joelho, pe, l))
        self.mao_e, self.mao_d = self.bracos[0][2], self.bracos[1][2]
        capsula((0, 0, t * .9), (0, 0, t + .14), .04 if fino else .085, pele, 'pele' if _visual == 'realista' else None, self.tronco)
        self.cabeca = ponto((0, 0, t + (.0 if _visual == 'anime' else .12)), self.tronco)
        k = cabeca
        self.cabeca.scale = (k,) * 3
        self.rx = (.46, .44, .45) if _visual == 'anime' else (.42, .4, .45)
        esfera((0, 0, .42), self.rx, pele, 'pele' if _visual == 'realista' else None, self.cabeca)
        for l in (-1, 1):
            if not fino:
                esfera((l * (.455 if _visual == 'anime' else .41), .02, .36), (.055, .05, .085) if _visual == 'anime' else (.07, .05, .1), pele, 'pele' if _visual == 'realista' else None, self.cabeca)
        if _visual == 'anime':
            self.rosto = RostoAnime(self.cabeca, self.rx, (0, 0, .42), **{'sobrancelha': misturar(cabelo, '#1A1118', .35), 'pele': pele, **(rosto or {})})
            if penteado != 'careca':
                mechas(self.cabeca, cabelo, penteado if penteado in ('curto', 'bagunçado', 'preso', 'liso', 'tigela') else 'curto', self.rx, semente=len(bpy.data.objects))
        else:
            self.rosto = Rosto(self.cabeca, self.rx, (0, 0, .42), **{'olho': .105, 'sobrancelha': cabelo, 'nariz': pele if not fino else None, **(rosto or {})})
            self._cabelo(penteado, cabelo)
        for x in acessorios if not isinstance(acessorios, str) else (acessorios,):
            self._acessorio(x, detalhe or cores.get('destaque', '#FFB400'))
        _a_cada.append(self._quadro)

    def _cabelo(self, p, cor):
        c, (rx, ry, rz) = self.cabeca, self.rx
        calota = lambda fundo=.09, alto=.46, extra=1.07: esfera((0, fundo, alto), (rx * extra, ry * extra * .98, rz * extra), cor, None, c)  # noqa: E731
        if p == 'careca':
            return
        if p in ('franja', 'chanel', 'longo'):
            calota(.045, .495, 1.06)
        elif p == 'curto':
            calota(.075, .5, 1.07)
        elif p in ('topete', 'espetado', 'coque', 'rabo'):
            calota()
        if p in ('franja', 'chanel', 'longo'):
            massa([(math.sin(a) * .39, .02 - math.cos(a) * .4, .785 - .1 * abs(a) - (.03 if i % 2 else 0), .062 + .02 * (i % 2)) for i, a in enumerate([-1.15 + .23 * i for i in range(11)])], cor, None, c, detalhe=.03)
        if p == 'topete':
            massa([(-.24, -.2, .74, .13), (-.12, -.26, .82, .17), (.04, -.27, .88, .19), (.2, -.2, .9, .17), (-.06, -.08, .86, .2), (.14, -.02, .88, .2), (.3, -.1, .84, .12)], cor, None, c, detalhe=.03)
        if p == 'espetado':
            r = random.Random(4)
            for i in range(26):
                a, e = r.uniform(0, math.tau), r.uniform(.25, 1.35)
                d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e) * .9 + .12, math.sin(e)))
                b = Vector((0, .05, .46)) + Vector((d.x * rx, d.y * ry, d.z * rz))
                capsula(b, b + d.normalized() * r.uniform(.12, .2), .075, cor, None, c, raio2=.012)
        if p == 'cacheado':
            r = random.Random(3)
            massa([(math.cos(a) * math.cos(e) * rx * 1.02, math.sin(a) * math.cos(e) * ry + .1, .5 + math.sin(e) * rz * .95, r.uniform(.12, .17)) for i in range(60) for a, e in [(r.uniform(0, math.tau), r.uniform(-.1, 1.5))] if not (math.sin(a) < -.35 and e < .75)], cor, None, c)
        if p == 'longo':
            massa([(l * (.36 + .03 * i), .12 + .02 * i, .5 - i * .15, .15 - .008 * i) for l in (-1, 1) for i in range(6)] + [(x * .13, .3, .45 - i * .15, .16) for x in range(-2, 3) for i in range(5)], cor, None, c)
        if p == 'chanel':
            massa([(l * .38, .08, .5 - i * .11, .14) for l in (-1, 1) for i in range(4)] + [(x * .14, .28, .4 - i * .12, .15) for x in range(-2, 3) for i in range(3)], cor, None, c)
        if p == 'coque':
            esfera((0, .16, 1.0), .2, cor, None, c)
        if p == 'rabo':
            tubo([(0, .4, .7), (0, .62, .72), (0, .7, .45), (0, .64, .15)], .1, cor, None, c)

    def _acessorio(self, x, cor):
        c = self.cabeca
        if x == 'oculos':
            for l in (-1, 1):
                bpy.ops.mesh.primitive_torus_add(major_radius=.135, minor_radius=.018, location=(l * .16, -.43, .455), rotation=(math.pi / 2, 0, 0), major_segments=40, minor_segments=10)
                _pronto(bpy.context.object, '#17131A', 'plastico', c, traco=False)
                capsula((l * .29, -.41, .47), (l * .43, 0, .46), .014, '#17131A', 'plastico', c)
            capsula((-.03, -.45, .47), (.03, -.45, .47), .015, '#17131A', 'plastico', c)
        elif x == 'bone':
            torno([(.445, .5), (.45, .62), (.4, .8), (.25, .92), (0, .96)], (0, .04, .02), cor, None, c)
            esfera((0, -.42, .56), (.34, .3, .03), cor, None, c)
        elif x == 'chapeu':
            torno([(.68, .72), (.7, .735), (.42, .76), (.38, 1.1), (.3, 1.16), (0, 1.17)], (0, .03, .02), cor, None, c)
        elif x == 'coroa':
            r = [(math.cos(a), math.sin(a)) for a in [i * math.tau / 20 for i in range(20)]]
            malha([(p[0] * .33, p[1] * .33, .82) for p in r] + [(p[0] * .36, p[1] * .36, .98 if i % 4 else 1.16) for i, p in enumerate(r)], [(i, (i + 1) % 20, 20 + (i + 1) % 20, 20 + i) for i in range(20)], '#F2B632', 'metal', c, liso=False)
        elif x == 'barba':
            massa([(math.sin(a) * .33, -math.cos(a) * .33, .2 - .06 * math.cos(a), .12) for a in [-1.25 + i * .25 for i in range(11)]] + [(k * .1, -.33, .06, .12) for k in (-1, 0, 1)], '#5A4636', None, c)
        elif x == 'gravata':
            recorte([(-.05, 0), (.05, 0), (.08, -.3), (0, -.4), (-.08, -.3)], .03, (0, -.29, .5 * self.lz), cor, None, self.tronco)
        elif x == 'capa':
            malha([(-.26, .2, .56), (.26, .2, .56), (.5, .5, -.6), (-.5, .5, -.6), (-.2, .28, .5), (.2, .28, .5)], [(0, 1, 2, 3)], cor, 'tecido', self.tronco, traco=False)
        else:
            raise ValueError(f'acessorio "{x}": use oculos, bone, chapeu, coroa, barba, gravata ou capa')

    # ----- o que ela faz -----
    def falar(self, de=0., ate=None):
        self.rosto.falar(de, ate)
        return self

    def expressao(self, lista):
        self.rosto.expressao(lista)
        return self

    def olhar(self, lista):
        self.rosto.olhar(lista)
        return self

    def gesto(self, lista):
        """'explica' ou [(0, 'parado'), (1.2, 'aponta')]."""
        self.gestos = [(0, lista)] if isinstance(lista, str) else sorted(lista)
        for _, g in self.gestos:
            if g not in GESTOS:
                raise ValueError(f'gesto "{g}" nao existe: use {", ".join(GESTOS)}')
        return self

    def ir(self, pontos):
        """[(0, (-3, 0)), (2, (0, 0))]: anda ou corre conforme a velocidade, virada para onde vai. Parada, volta a olhar para `virado`."""
        self.caminho = [(q, (*p, 0) if len(p) == 2 else tuple(p)) for q, p in pontos]
        return self

    def virar(self, lista):
        """[(0, 0), (1.5, 90)]: graus em cada momento."""
        self.viradas = sorted(lista)
        return self

    def pular(self, *tempos):
        self.pulos += tempos
        return self

    def sentar(self, altura=.5, de=0.):
        """Senta em algo com esta altura."""
        self.senta = [(de, altura)]
        return self

    def _braco(self, i, g, vai, t):
        a = [GESTOS[x][i] for q, x in self.gestos if q <= t] or [GESTOS[self.gestos[0][1]][i]]
        q = max([q for q, _ in self.gestos if q <= t], default=0)
        k = _curva((t - q) / .42, 'elastico') if len(a) > 1 else 1.
        return [x + (y - x) * k for x, y in zip(a[-2] if len(a) > 1 else a[-1], a[-1])]

    def _quadro(self, t):
        p, vel, rumo, fase = self.pos, 0., None, 0.
        if self.caminho:
            p, d = entre(self.caminho, t, 'linear'), .04
            a, b = Vector(entre(self.caminho, t - d, 'linear')), Vector(entre(self.caminho, t + d, 'linear'))
            vel = (b - a).length / (2 * d) if t < self.caminho[-1][0] else 0.
            if vel > .05:
                rumo = math.degrees(math.atan2((b - a).x, -(b - a).y))
            andou, ant = 0., Vector(self.caminho[0][1])
            for (q0, x0), (q1, x1) in zip(self.caminho, self.caminho[1:]):
                andou += (Vector(x1) - Vector(x0)).length * min(1., max(0., (t - q0) / max(1e-6, q1 - q0)))
            fase = andou / self.h / (1.15 * self.lz) * math.pi
        corre = suave((vel / self.h - 2.2) / 1.2)
        anda = suave(vel / self.h / .6)
        vira = rumo if rumo is not None else entre(self.viradas, t)
        self.vira = getattr(self, 'vira', vira) if t > 0 else vira
        dif = (vira - self.vira + 180) % 360 - 180
        self.vira += dif * (1 if len(_faixas) else min(1., 9 / fps))
        s, voz = math.sin(fase), self.rosto.voz(t)
        z = abs(math.cos(fase)) * (.045 + .07 * corre) * anda
        dobra = 0.
        for q in self.pulos:
            k = (t - q) / .62
            if -.3 < k < 0:
                dobra = max(dobra, math.sin((k + .3) / .3 * math.pi) * .6)
            elif 0 <= k <= 1:
                z += 4 * k * (1 - k) * .55
            elif 1 < k < 1.3:
                dobra = max(dobra, math.sin((k - 1) / .3 * math.pi) * .7)
        sentada = suave((t - self.senta[0][0]) / .5) if self.senta else 0.
        self.raiz.location = (p[0], p[1], p[2] + z * self.h)
        self.raiz.rotation_euler = (0, 0, math.radians(self.vira))
        respira = math.sin(t * 2.1 + self.rosto.semente)
        baixa = dobra * .2 + (1 - math.cos(anda * .28)) * .3
        self.quadril.location.z = (self.perna + .06 - baixa) * (1 - sentada) + sentada * (self.senta[0][1] / self.h + .1 if self.senta else 0)
        self.tronco.rotation_euler = (math.radians(4 * anda + 14 * corre + 10 * dobra - 1.2 * respira * .3), 0, math.radians(7 * s * anda))
        self.tronco.scale = (1 + .006 * respira, 1 + .012 * respira, 1 - .1 * dobra)
        n = math.sin(t * 5.3 + 1) * math.sin(t * 1.7)
        self.cabeca.rotation_euler = (math.radians(5 * voz * abs(n) + 1.5 * respira), math.radians(3.2 * math.sin(t * 1.3 + self.rosto.semente) * (1 if voz else .5)), math.radians(4 * math.sin(t * .9)) - self.tronco.rotation_euler.z)
        for i, (ombro, cot, _, l) in enumerate(self.bracos):
            lado, frente, dob, dentro = self._braco(i, None, None, t)
            if self.gestos and [g for q, g in self.gestos if q <= t][-1:] == ['acena'] and l > 0:
                lado += 16 * math.sin(t * 11)
            solto = max(0., 1 - lado / 60)
            frente += (-l * s) * (30 + 32 * corre) * anda * solto + voz * 7 * math.sin(t * 6 + i)
            dob += (18 + 62 * corre) * anda * solto + voz * 9 * abs(math.sin(t * 4.1 + i * 2))
            ombro.rotation_euler = (-math.radians(frente), -l * math.radians(lado + 1.5 * respira), 0)
            cot.rotation_euler = (-math.radians(dob), 0, -l * math.radians(dentro))
        for coxa, joelho, pe, l in self.pernas:
            f = l * s * (26 + 24 * corre) * anda
            j = max(0., -math.cos(fase + (0 if l > 0 else math.pi)) * (34 + 48 * corre)) * anda + 6 * anda
            coxa.rotation_euler = (-math.radians(f + 38 * dobra + 88 * sentada), 0, 0)
            joelho.rotation_euler = (math.radians(j + 76 * dobra + 86 * sentada), 0, 0)
            pe.rotation_euler = (-math.radians(-f * .3 + j * .35 + 38 * dobra), 0, 0)


# ===== mundo =====
def ceu(cima='#5AA9E6', baixo='#DDEFFA', forca=.8):
    """O fundo infinito, que tambem ilumina."""
    w = bpy.context.scene.world or bpy.data.worlds.new('mundo')
    bpy.context.scene.world = w
    w.use_nodes = True
    nos, liga = w.node_tree.nodes, w.node_tree.links
    nos.clear()
    fundo, saida, co, sep, faixa = (nos.new(n) for n in ('ShaderNodeBackground', 'ShaderNodeOutputWorld', 'ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeValToRGB'))
    faixa.color_ramp.elements[0].position, faixa.color_ramp.elements[0].color = .02, (*_rgb(baixo), 1)
    faixa.color_ramp.elements[1].position, faixa.color_ramp.elements[1].color = .55, (*_rgb(cima), 1)
    fundo.inputs[1].default_value = forca
    liga.new(co.outputs['Generated'], sep.inputs[0])
    liga.new(sep.outputs['Z'], faixa.inputs[0])
    liga.new(faixa.outputs[0], fundo.inputs[0])
    liga.new(fundo.outputs[0], saida.inputs[0])


def lampada(pos, forca=200., cor='#ffffff', tam=1., alvo=(0, 0, 1)):
    d = bpy.data.lights.new('luz', 'AREA')
    d.energy, d.color, d.size = forca, _rgb(cor), tam
    o = bpy.data.objects.new('luz', d)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(alvo) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return o


def sol(altura=50, lado=35, forca=3.4, cor='#FFF4E0', suavidade=.1):
    d = bpy.data.lights.new('sol', 'SUN')
    d.energy, d.color, d.angle = forca, _rgb(cor), suavidade
    o = bpy.data.objects.new('sol', d)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (math.radians(90 - altura), 0, math.radians(lado))
    return o


def luz(clima='dia', forca=1.):
    """dia, tarde, noite, nublado, estudio, drama, neon."""
    f = forca
    if _visual == 'anime':
        climas = {'dia': (), 'tarde': (20, 55, '#A884B8', '#FFD9A8'), 'noite': (50, -40, '#4A4F92', '#8FA6E8', .7), 'nublado': (65, 20, '#C2C4D8', '#EEF0F6', .9), 'estudio': (52, 25, '#C4B6D4'), 'drama': (38, -60, '#5A4A78'), 'neon': (40, 60, '#4B2F86', '#FF9BE0')}
        if clima not in climas:
            raise ValueError('luz: use dia, tarde, noite, nublado, estudio, drama ou neon')
        return luz_anime(*climas[clima])
    if clima == 'dia':
        ceu('#2F8AE0', '#BFE4FC', .9 * f), sol(50, 35, 3.4 * f)
    elif clima == 'tarde':
        ceu('#6E5AA8', '#FFB37A', .7 * f), sol(16, 58, 4.2 * f, '#FFB26B', .06)
    elif clima == 'noite':
        ceu('#070B1E', '#1B2A55', .55 * f), sol(48, -40, 1.1 * f, '#8FB1FF', .05)
    elif clima == 'nublado':
        ceu('#A9B8C6', '#DDE4EA', 1.15 * f), sol(65, 20, .8 * f, '#ffffff', .6)
    elif clima == 'estudio':
        ceu('#F2F2F4', '#ffffff', .42 * f), lampada((-3.4, -4.4, 5), 380 * f, '#FFF6EA', 3), lampada((4.4, -3, 3), 130 * f, '#DCE9FF', 3), lampada((0, 2.4, 5.2), 90 * f, '#ffffff', 2, (0, 0, 1.8))
    elif clima == 'drama':
        ceu('#08080C', '#101018', .3 * f), lampada((-3.4, -2.2, 4.4), 520 * f, '#FFE2BD', .8), lampada((3.6, 3, 3), 260 * f, '#6E8CFF', 1)
    elif clima == 'neon':
        ceu('#0A0618', '#1A0F35', .4 * f), lampada((-4, -2.4, 3), 420 * f, '#FF3FA4', 1.6), lampada((4, -2, 3), 420 * f, '#26C6FF', 1.6), lampada((0, 4, 4), 240 * f, '#9B5CFF', 2)
    else:
        raise ValueError('luz: use dia, tarde, noite, nublado, estudio, drama ou neon')


def neblina(cor='#CFE0EE', densidade=.02):
    w = bpy.context.scene.world
    n = w.node_tree.nodes.new('ShaderNodeVolumeScatter')
    n.inputs['Color'].default_value, n.inputs['Density'].default_value = (*_rgb(cor), 1), densidade
    w.node_tree.links.new(n.outputs[0], next(x for x in w.node_tree.nodes if x.type == 'OUTPUT_WORLD').inputs['Volume'])


def chao(cor='#7FB069', tam=60, tipo='fosco'):
    bpy.ops.mesh.primitive_plane_add(size=tam)
    return _pronto(bpy.context.object, cor, tipo, traco=False)


def fundo_infinito(cor='#F2D7C4', largura=26, fundo=4.2, altura=11):
    """O papel curvo dos estudios de foto: chao e parede sem quina."""
    n, r = 16, 2.2
    perfil = [(-14, 0)] + [(fundo - r + r * math.sin(i / n * math.pi / 2), r - r * math.cos(i / n * math.pi / 2)) for i in range(n + 1)] + [(fundo, altura)]
    return malha([(x, y, z) for y, z in perfil for x in (-largura, largura)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(perfil) - 1)], cor, 'fosco', traco=False)


def sala(parede='#F3D9B1', piso='#B98455', largura=8, fundo=3.2, altura=6.5, janela=True, rodape='#ffffff'):
    caixa((0, fundo + .05, altura / 2), (largura, .1, altura), parede, 'fosco', canto=0, traco=False)
    for l in (-1, 1):
        caixa((l * largura / 2, fundo - 5, altura / 2), (.1, 10, altura), parede, 'fosco', canto=0, traco=False)
    caixa((0, fundo - 5, -.05), (largura, 10, .1), piso, 'madeira' if _visual == 'realista' else 'fosco', canto=0, traco=False)
    caixa((0, fundo - .03, .12), (largura, .06, .24), rodape, 'fosco', canto=.01, traco=False)
    if janela:
        x = largura * .24
        caixa((x, fundo - .02, 2.4), (1.7, .08, 1.7), '#ffffff', None, canto=.03)
        caixa((x, fundo - .07, 2.4), (1.46, .04, 1.46), '#BFE4FF', 'luz', canto=0, luz=1.3, traco=False)
        caixa((x, fundo - .1, 2.4), (.06, .04, 1.5), '#ffffff', None, canto=.01, traco=False)
        caixa((x, fundo - .1, 2.4), (1.5, .04, .06), '#ffffff', None, canto=.01, traco=False)


def arvore(pos=(0, 0, 0), altura=2.6, folha='#4E9A51', tronco='#7A4E32', jeito='redonda'):
    g = ponto(pos)
    capsula((0, 0, 0), (0, 0, altura * .5), altura * .045, tronco, None, g, raio2=altura * .03)
    if jeito == 'pinheiro':
        for i in range(3):
            cilindro((0, 0, altura * (.42 + .2 * i)), altura * (.27 - .06 * i), altura * .34, folha, None, g, topo=0)
    else:
        r = altura * .2
        massa([(0, 0, 0, r * 1.25), (r, 0, -r * .3, r), (-r, r * .3, -r * .2, r), (0, -r * .7, r * .1, r), (r * .3, r * .5, r * .8, r)], folha, None, g, (0, 0, altura * .72), .07)
    return g


def nuvem(pos=(0, 6, 5), tam=1., cor='#ffffff'):
    return massa([(0, 0, 0, .55 * tam), (.6 * tam, 0, -.08, .42 * tam), (-.6 * tam, .05, -.1, .4 * tam), (.2 * tam, 0, .3 * tam, .4 * tam), (1.05 * tam, 0, -.18, .26 * tam), (-1.0 * tam, 0, -.2, .26 * tam)], cor, 'fosco', None, pos, .08)


def montanhas(cor='#6F8FAF', distancia=18, quantas=7, altura=6, semente=1):
    r = random.Random(semente)
    return [cilindro((x, distancia + r.uniform(0, 3), 0), r.uniform(3, 5), altura * r.uniform(.6, 1.1) * 2, misturar(cor, '#ffffff', r.uniform(0, .18)), 'fosco', topo=0, canto=0, traco=False) for x in [(-quantas / 2 + i) * 4.2 for i in range(quantas)]]


def casa(pos=(0, 4, 0), parede='#F6E7CB', telhado='#C8553D', porta='#5B7DB1', tam=1.):
    g = ponto(pos)
    g.scale = (tam,) * 3
    caixa((0, 0, .9), (2.2, 1.8, 1.8), parede, None, g)
    malha([(-1.3, -1.1, 1.75), (1.3, -1.1, 1.75), (1.3, 1.1, 1.75), (-1.3, 1.1, 1.75), (-1.3, 0, 2.8), (1.3, 0, 2.8)], [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)], telhado, None, g, liso=False)
    caixa((-.5, -.92, .55), (.5, .06, 1.1), porta, None, g, canto=.03)
    caixa((.5, -.92, 1.05), (.6, .06, .6), '#FFE9A8', 'luz', g, canto=.02, luz=.8, traco=False)
    return g


def predio(pos=(0, 6, 0), tam=(1.6, 1.6, 5), cor='#8C9BB5', janela='#FFE08A', acesas=.55, semente=0):
    g, r = ponto(pos), random.Random(semente + pos[0] * 31)
    caixa((0, 0, tam[2] / 2), tam, cor, 'fosco', g, canto=.03)
    nx, nz = max(2, round(tam[0] / .45)), max(3, round(tam[2] / .6))
    for i in range(nx):
        for j in range(nz):
            aceso = r.random() < acesas
            caixa(((i + .5) / nx * tam[0] - tam[0] / 2, -tam[1] / 2 - .01, (j + .6) / nz * tam[2]), (tam[0] / nx * .55, .02, tam[2] / nz * .5), janela if aceso else '#3A465E', 'luz' if aceso else 'fosco', g, canto=0, luz=1.1 if aceso else 0, traco=False)
    return g


def mesa(pos=(0, 0, 0), tam=(1.8, .9), altura=1., cor='#A8703F'):
    g = ponto(pos)
    caixa((0, 0, altura), (tam[0], tam[1], .09), cor, 'madeira' if _visual == 'realista' else None, g, canto=.03)
    for x in (-1, 1):
        for y in (-1, 1):
            capsula((x * (tam[0] / 2 - .1), y * (tam[1] / 2 - .1), 0), (x * (tam[0] / 2 - .1), y * (tam[1] / 2 - .1), altura - .05), .05, cor, None, g)
    return g


def cadeira(pos=(0, 0, 0), cor='#D9694A', altura=.55):
    g = ponto(pos)
    caixa((0, 0, altura), (.7, .7, .1), cor, None, g)
    caixa((0, .32, altura + .5), (.7, .1, .95), cor, None, g)
    for x in (-.28, .28):
        for y in (-.28, .28):
            capsula((x, y, 0), (x, y, altura), .04, '#5A4636', None, g)
    return g


# ===== anime: 3D com acabamento de desenho japones =====
# Sem rebote de luz: cada cor tem um tom claro e um tom de sombra, com borda dura entre os dois. Fica nitido e rapido.
_SOL = math.tau * (1 - math.cos(math.radians(74.7)))  # Com esta forca, o tom claro sai exatamente na cor pedida.
_grupo, _grupos, _grossura, _brilho, _claroes = 'mundo', {}, .009, 0., []


class grupo:
    """with grupo('vo'): ... Tudo que nasce aqui dentro pode perder ou ganhar cor separado do resto. Veja sem_cor."""

    def __init__(self, nome):
        self.nome = nome

    def __enter__(self):
        global _grupo
        self.antes, _grupo = _grupo, self.nome

    def __exit__(self, *_):
        global _grupo
        _grupo = self.antes


def sem_cor(nome, pontos):
    """Deixa um grupo em preto e branco: sem_cor('mundo', [(1, 0), (1.2, 1)]). 0 e' com cor, 1 e' sem. So' no visual anime."""
    n = _cinza(nome).nodes['quanto'].outputs[0]
    _a_cada.append(lambda t: setattr(n, 'default_value', entre(pontos, t)))


def brilho(forca=.5):
    """Halo em volta do que e' muito claro, como nos animes."""
    global _brilho
    _brilho = forca


def clarao(t, dura=.35, cor='#ffffff', forca=1.):
    """A tela estoura de luz em t e volta."""
    _claroes.append([t, dura, *[round(x * 255) for x in _srgb(cor)], forca])


def _srgb(c):
    c = c.lstrip('#')
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def _cinza(nome):
    if nome not in _grupos:
        g = bpy.data.node_groups.new('cinza ' + nome, 'ShaderNodeTree')
        g.interface.new_socket('Cor', in_out='INPUT', socket_type='NodeSocketColor')
        g.interface.new_socket('Cor', in_out='OUTPUT', socket_type='NodeSocketColor')
        e, s, q, pb, mix, cont = (g.nodes.new(x) for x in ('NodeGroupInput', 'NodeGroupOutput', 'ShaderNodeValue', 'ShaderNodeRGBToBW', 'ShaderNodeMix', 'ShaderNodeMath'))
        q.name, q.outputs[0].default_value = 'quanto', 0.
        mix.data_type, cont.operation, cont.inputs[1].default_value = 'RGBA', 'POWER', 1.12
        g.links.new(e.outputs[0], pb.inputs[0])
        g.links.new(pb.outputs[0], cont.inputs[0])
        g.links.new(q.outputs[0], mix.inputs['Factor'])
        g.links.new(e.outputs[0], mix.inputs[6])
        g.links.new(cont.outputs[0], mix.inputs[7])
        g.links.new(mix.outputs[2], s.inputs[0])
        _grupos[nome] = g
    return _grupos[nome]


def _textura(nome):
    """Imagem que se repete sem emenda, em tons de cinza: 0.588 deixa a cor como foi pedida."""
    if '_tx' + nome in _mats:
        return _mats['_tx' + nome]
    import numpy as np
    A, r = 1024, np.random.default_rng(7)
    y, x = np.mgrid[0:A, 0:A].astype(np.float32) / A

    def ruido(nx, ny=None, oitavas=4, sem=0):
        ny, total, peso = ny or nx, 0., 0.
        for o in range(oitavas):
            a, b = nx * 2 ** o, ny * 2 ** o
            g = np.random.default_rng(sem * 97 + o).random((b, a)).astype(np.float32)
            u, v = x * a, y * b
            i, j = u.astype(int) % a, v.astype(int) % b
            fx, fy = u % 1, v % 1
            fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
            i1, j1 = (i + 1) % a, (j + 1) % b
            total = total + ((g[j, i] * (1 - fx) + g[j, i1] * fx) * (1 - fy) + (g[j1, i] * (1 - fx) + g[j1, i1] * fx) * fy) / 2 ** o
            peso += 1 / 2 ** o
        return total / peso - .5

    def fiadas(alturas, larg, varia, junta, canto, torto):
        """Pedras em fiadas: devolve o quanto cada ponto esta' dentro da pedra e o tom dela."""
        X, Y = x + ruido(9, sem=1) * torto, (y + ruido(9, sem=2) * torto) % 1
        cortes = np.cumsum(np.array(alturas) / sum(alturas))
        dentro, tom = np.zeros((A, A), np.float32), np.zeros((A, A), np.float32)
        ini = 0.
        for h in cortes:
            n = max(1, round(1 / larg))
            w = 1 + r.uniform(-varia, varia, n)
            c = np.concatenate([[0], np.cumsum(w / w.sum())])
            fila = (Y >= ini) & (Y < h)
            u = (X + r.random()) % 1
            k = np.clip(np.searchsorted(c, u.ravel(), 'right').reshape(u.shape) - 1, 0, n - 1)
            dx, dy = np.minimum(u - c[k], c[k + 1] - u), np.minimum(Y - ini, h - Y)
            qx, qy = np.maximum(canto + junta - dx, 0), np.maximum(canto + junta - dy, 0)
            d = canto - np.hypot(qx, qy)
            dentro, tom = np.where(fila, d, dentro), np.where(fila, r.random(n)[k], tom)
            ini = h
        return dentro, tom
    if nome in ('pedra', 'tijolo'):
        d, tom = fiadas([1, 1.35, .9, 1.2, 1.05, 1.4, .85], .15, .38, .0035, .02, .03) if nome == 'pedra' else fiadas([1, .9, 1.1, 1, 1.05, .95, 1], .2, .25, .007, .022, .012)
        k = 1 + (tom - .5) * .3 + ruido(6, sem=3) * .4 + ruido(40, sem=4, oitavas=3) * .16
        k *= 1 - .16 * np.clip(1 - d / .012, 0, 1)
        k = k * np.clip(d / .003, 0, 1) + (.42 if nome == 'pedra' else .55) * (1 - np.clip(d / .003, 0, 1))
        rachado = np.abs(ruido(5, sem=9, oitavas=5))
        k = np.where((rachado < .0035) & (tom > .6), k * .72, k)
    elif nome == 'tabuas':
        d, tom = fiadas([1, 1.1, .9, 1.05, 1, .95, 1.1, .9], .5, .1, .002, .004, .004)
        k = 1 + (tom - .5) * .28 + ruido(4, 60, sem=5) * .5 + ruido(2, 9, sem=6) * .3
        k *= .45 + .55 * np.clip(d / .003, 0, 1)
    elif nome == 'reboco':
        m = ruido(4, sem=7, oitavas=5)
        k = 1 + m * .34 + ruido(50, sem=8, oitavas=3) * .1 - .1 * np.clip((ruido(7, sem=9, oitavas=4) - .13) / .03, 0, 1)
    elif nome == 'palha':
        k = 1 + ruido(6, 90, sem=5) * .9 + ruido(90, 6, sem=6) * .7
    else:
        k = 1 + ruido(4, sem=11, oitavas=5) * .3 + ruido(3, 40, sem=12, oitavas=3) * .1
    k = np.clip(k * .588, 0, 1).astype(np.float32)
    im = bpy.data.images.new('tx ' + nome, A, A)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.repeat(k[..., None], 4, 2).ravel())
    im.update()
    _mats['_tx' + nome] = im
    return im


def _mat_anime(cor, tipo, luz, imagem=None):
    """tipo: None (pintado), liso, pedra, tijolo, tabuas, reboco, palha, cores (cor por ponto da malha), luz."""
    m = bpy.data.materials.new('anime')
    m.use_nodes = True
    nos, liga = m.node_tree.nodes, m.node_tree.links
    nos.clear()
    N = nos.new

    def conta(op, a, b=None, c=None):
        n = N('ShaderNodeMath')
        n.operation = op
        for i, x in enumerate((a, b, c)):
            if x is not None:
                n.inputs[i].default_value = x if isinstance(x, (int, float)) else 0
                if not isinstance(x, (int, float)):
                    liga.new(x, n.inputs[i])
        return n.outputs[0]

    def vezes(a, b, modo='MULTIPLY'):
        n = N('ShaderNodeMix')
        n.data_type, n.blend_type, n.inputs['Factor'].default_value, n.clamp_result = 'RGBA', modo, 1., False
        for i, x in ((6, a), (7, b)):
            if isinstance(x, tuple):
                n.inputs[i].default_value = (*x, 1)
            else:
                liga.new(x, n.inputs[i])
        return n.outputs[2]

    def pinta(o):
        g = N('ShaderNodeGroup')
        g.node_tree = _cinza(_grupo)
        liga.new(o, g.inputs[0])
        return g.outputs[0]
    base = N('ShaderNodeRGB')
    base.outputs[0].default_value = (*_rgb(cor), 1)
    c = base.outputs[0]
    co = N('ShaderNodeTexCoord').outputs['Object']
    if imagem:
        im = N('ShaderNodeTexImage')
        im.image, im.extension = imagem, 'EXTEND'
        liga.new(N('ShaderNodeTexCoord').outputs['UV'], im.inputs[0])
        c = im.outputs[0]
    if tipo == 'cores':
        a = N('ShaderNodeAttribute')
        a.attribute_name = 'cor'
        c = a.outputs['Color']
    elif not imagem and tipo not in ('liso', 'luz') and not luz:  # A mao do pintor. Sai de uma imagem pronta: calcular na hora custa 4 vezes mais.
        im, (metros, nome) = N('ShaderNodeTexImage'), {'pedra': (4.2, 'pedra'), 'tijolo': (2.6, 'tijolo'), 'tabuas': (2.4, 'tabuas'), 'reboco': (4., 'reboco'), 'palha': (1., 'palha')}.get(tipo, (2.2, 'pintado'))
        im.image, im.projection, im.projection_blend = _textura(nome), 'BOX', .12
        esc = N('ShaderNodeVectorMath')
        esc.operation, esc.inputs[1].default_value = 'SCALE', (0, 0, 0)
        esc.inputs['Scale'].default_value = 1 / metros
        liga.new(co, esc.inputs[0])
        liga.new(esc.outputs[0], im.inputs[0])
        c = vezes(c, vezes(im.outputs[0], (1.7, 1.7, 1.7)))
    saida = N('ShaderNodeOutputMaterial')
    if tipo == 'luz' or luz or imagem:
        e = N('ShaderNodeEmission')
        liga.new(pinta(c), e.inputs[0])
        liga.new(conta('MULTIPLY', N('ShaderNodeLightPath').outputs['Is Camera Ray'], luz or 1.), e.inputs[1])
        liga.new(e.outputs[0], saida.inputs[0])
        m.cycles.emission_sampling = 'NONE'
        return m
    geo, sep = N('ShaderNodeNewGeometry'), N('ShaderNodeSeparateXYZ')
    liga.new(geo.outputs['Normal'], sep.inputs[0])
    claro = pinta(c)
    fundo = N('ShaderNodeRGB')
    fundo.outputs[0].default_value = (*cores_sombra, 1)
    escuro = pinta(vezes(vezes(c, fundo.outputs[0]), conta('ADD', conta('MULTIPLY', sep.outputs[2], .13), .95)))
    toon, e, soma = N('ShaderNodeBsdfToon'), N('ShaderNodeEmission'), N('ShaderNodeAddShader')
    toon.inputs['Size'].default_value, toon.inputs['Smooth'].default_value = .81, .02
    liga.new(vezes(claro, escuro, 'SUBTRACT'), toon.inputs['Color'])
    liga.new(escuro, e.inputs[0])
    liga.new(N('ShaderNodeLightPath').outputs['Is Camera Ray'], e.inputs[1])  # Brilha so' para a camera: iluminar os vizinhos deixaria a sombra granulada.
    liga.new(toon.outputs[0], soma.inputs[0])
    liga.new(e.outputs[0], soma.inputs[1])
    liga.new(soma.outputs[0], saida.inputs[0])
    m.cycles.emission_sampling = 'NONE'
    return m


cores_sombra = (.36, .27, .44)


def luz_anime(altura=48, lado=30, sombra='#AFA0CC', cor='#ffffff', forca=1.):
    """O sol do visual anime. sombra: a cor que tinge tudo que esta' na sombra. Chame antes de criar os objetos."""
    global cores_sombra
    cores_sombra = _rgb(sombra)
    w = bpy.data.worlds.new('mundo')
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.
    return sol(altura, lado, _SOL * forca, cor, 0.)


def malha_cores(pontos, faces, tons, pai=None, traco=False, tipo='cores', sombra=True):
    """Malha com uma cor por ponto (lista de (r, g, b) ou '#rrggbb')."""
    o = malha(pontos, faces, '#ffffff', tipo, pai, traco=traco)
    a = o.data.attributes.new('cor', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', [x for c in tons for x in (*(_rgb(c) if isinstance(c, str) else c), 1.)])
    o.visible_shadow = sombra
    return o


def ceu_pintado(cima='#1E6FD0', baixo='#BFE6F7', claro='#FFFBF0', meio='#D9E2F4', escuro='#94A9D6', nuvens=9, semente=3, distancia=70., volta=170, altura=46., base=-3.):
    """Ceu de fundo de anime: nuvens gordas pintadas em tres tons, num painel curvo atras de tudo."""
    import numpy as np
    r = np.random.default_rng(semente)
    A, L = 1000, 3600
    y, x = np.mgrid[0:A, 0:L].astype(np.float32)
    v = 1 - y / A
    q = np.array(_srgb(baixo))[None, None] * (1 - v[..., None] ** .7) + np.array(_srgb(cima))[None, None] * v[..., None] ** .7

    def ruido(n, sem):
        g = np.random.default_rng(sem).random((n * A // L + 3, n + 3)).astype(np.float32)
        fx, fy = x / L * n, y / L * n
        i, j = fx.astype(int), fy.astype(int)
        a, b = fx - i, fy - j
        a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
        return (g[j, i] * (1 - a) + g[j, i + 1] * a) * (1 - b) + (g[j + 1, i] * (1 - a) + g[j + 1, i + 1] * a) * b
    fino = sum(ruido(n, semente + n) / 2 ** i for i, n in enumerate((40, 80, 160, 320))) / 1.875 - .5
    largo = sum(ruido(n, semente + n) / 2 ** i for i, n in enumerate((12, 24, 48))) / 1.75 - .5
    dx, dy = (ruido(60, semente + 1) - .5) * 30 + (ruido(200, semente + 2) - .5) * 14, (ruido(60, semente + 3) - .5) * 30 + (ruido(200, semente + 4) - .5) * 14
    tons = [np.array(_srgb(c)) for c in (escuro, meio, claro)]
    luz_ = np.array([-.5, -.68, .54])
    lugares = sorted([((i + r.uniform(.15, .85)) / nuvens * L, r.uniform(.3, .97), r.uniform(.55, 1.25)) for i in range(nuvens)], key=lambda p: p[1])
    for cx, cy, tam in lugares:
        cy, larg = cy * A * .92, 330 * tam * (.55 + .6 * cy)
        alt = larg * r.uniform(.55, .85)
        x0, x1, y0, y1 = int(max(0, cx - larg * 1.5)), int(min(L, cx + larg * 1.5)), int(max(0, cy - alt * 1.7)), int(min(A, cy + alt * .6))
        if x1 - x0 < 9 or y1 - y0 < 9:
            continue
        X, Y = x[y0:y1, x0:x1] + dx[y0:y1, x0:x1], y[y0:y1, x0:x1] + dy[y0:y1, x0:x1]
        h, nx, ny, nz = np.full(X.shape, -1e9, np.float32), np.zeros_like(X), np.zeros_like(X), np.ones_like(X)
        for _ in range(150):
            u = r.normal(0, .42)
            teto = max(.06, 1 - (abs(u) / 1.05) ** 1.6)
            px, py, pr = cx + u * larg, cy - r.random() ** .8 * teto * alt, larg * r.uniform(.09, .25) * (.5 + .6 * teto)
            d2 = ((X - px) ** 2 + (Y - py) ** 2) / pr ** 2
            alto = np.where(d2 < 1, np.sqrt(np.clip(1 - d2, 0, 1)) * pr + r.uniform(0, .25) * larg, -1e9)
            k = alto > h
            h[k], nx[k], ny[k] = alto[k], ((X - px) / pr)[k], ((Y - py) / pr)[k]
            nz[k] = np.sqrt(np.clip(1 - d2, 0, 1))[k]
        mar = np.where(h > -1e8, h, 0)
        for passo in (5, 5, 3, 3):  # Amacia o relevo para as bolas virarem uma nuvem so'.
            mar = (mar * 2 + np.roll(mar, passo, 0) + np.roll(mar, -passo, 0) + np.roll(mar, passo, 1) + np.roll(mar, -passo, 1)) / 6
        gy, gx = np.gradient(mar)
        m = np.sqrt(gx * gx + gy * gy + 1)
        nx, ny, nz = (nx * .35 - gx / m * .65), (ny * .35 - gy / m * .65), (nz * .35 + .65 / m)
        s = nx * luz_[0] + ny * luz_[1] + nz * luz_[2] + fino[y0:y1, x0:x1] * .55 + largo[y0:y1, x0:x1] * .5 - np.clip((Y - cy + alt * .42) / alt, -.4, 1) * .55
        a, b = np.clip((s + .12) / .2, 0, 1), np.clip((s - .36) / .22, 0, 1)
        cor_ = tons[0] + (tons[1] - tons[0]) * a[..., None]
        cor_ = cor_ + (tons[2] - cor_) * b[..., None]
        cobre = (h > -1e8).astype(np.float32)
        cobre = (cobre + np.roll(cobre, 1, 0) + np.roll(cobre, -1, 0) + np.roll(cobre, 1, 1) + np.roll(cobre, -1, 1)) / 5
        cobre *= np.clip((cy + alt * .3 + fino[y0:y1, x0:x1] * alt * .5 - Y) / (alt * .3), 0, 1)
        longe = np.clip((y[y0:y1, x0:x1] / A - .62) / .5, 0, 1)[..., None] * .5
        cor_ = cor_ * (1 - longe) + np.array(_srgb(baixo)) * longe
        q[y0:y1, x0:x1] = q[y0:y1, x0:x1] * (1 - cobre[..., None]) + cor_ * cobre[..., None]
    q = np.clip(q * (1 + largo[..., None] * .06), 0, 1)
    im = bpy.data.images.new('ceu', L, A, float_buffer=False)
    im.pixels.foreach_set(np.concatenate([q[::-1], np.ones((A, L, 1))], 2).astype(np.float32).ravel())
    im.update()
    w = bpy.context.scene.world or bpy.data.worlds.new('mundo')  # Acima do painel, a mesma cor segue ate' o alto.
    bpy.context.scene.world, w.use_nodes = w, True
    nos, liga = w.node_tree.nodes, w.node_tree.links
    f, g, r_, v_ = nos['Background'], nos.new('ShaderNodeGroup'), nos.new('ShaderNodeRGB'), nos.new('ShaderNodeLightPath')
    g.node_tree, r_.outputs[0].default_value = _cinza(_grupo), (*_rgb(cima), 1)
    liga.new(r_.outputs[0], g.inputs[0])
    liga.new(g.outputs[0], f.inputs[0])
    liga.new(v_.outputs['Is Camera Ray'], f.inputs[1])
    return painel(im, distancia, volta, altura, base)


def painel(imagem, distancia=70., volta=170, altura=46., base=-3.):
    n = 48
    ang = [math.radians(-volta / 2 + volta * i / n) for i in range(n + 1)]
    o = malha([(math.sin(a) * distancia, math.cos(a) * distancia, z) for a in ang for z in (base, base + altura)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], '#ffffff', 'luz', traco=False)
    uv = o.data.uv_layers.new(name='uv')
    for f in o.data.polygons:
        for k in f.loop_indices:
            i = o.data.loops[k].vertex_index
            uv.data[k].uv = (i // 2 / n, i % 2)
    o.data.materials[0] = _mat_anime('#ffffff', None, 1., imagem)
    o.visible_shadow = False
    return o


def mechas(pai, cor='#3A2418', jeito='curto', raio=(.46, .44, .45), centro=(0, 0, .42), semente=1, claro=None):
    """Cabelo em laminas grossas, como escultura. curto, bagunçado, preso, liso, tigela. Devolve o objeto."""
    r, base = random.Random(semente), _rgb(cor)
    claro = _rgb(claro) if claro else misturar(cor, '#ffffff', .28)
    pts, faces, tons = [], [], []
    J = {'curto': (.36, .02, -.62, .05), 'bagunçado': (.3, -.1, -.6, .16), 'preso': (.62, .12, -.35, .02), 'liso': (.42, -.95, -1.15, .04), 'tigela': (.3, -.28, -.55, .03)}
    frente, lado, atras, solta = J[jeito]

    def linha(a):  # ate' onde o cabelo desce em cada direcao; a = 0 e' a testa
        k = abs((a + math.pi) % math.tau - math.pi) / math.pi
        return frente + (lado - frente) * suave((k - .2) / .22) if k < .42 else lado + (atras - lado) * suave((k - .42) / .4)

    def no(a, e, f):
        return Vector((centro[0] + math.sin(a) * math.cos(e) * raio[0] * f, centro[1] - math.cos(a) * math.cos(e) * raio[1] * f, centro[2] + math.sin(e) * raio[2] * f))
    n, m = 40, 12
    for i in range(n):
        for j in range(m + 1):
            a = i / n * math.tau
            pts.append(no(a, 1.57 + (linha(a) + .1 - 1.57) * j / m, 1.025))
            tons.append(tuple(x * .55 for x in base))
    faces += [(i * (m + 1) + j, ((i + 1) % n) * (m + 1) + j, ((i + 1) % n) * (m + 1) + j + 1, i * (m + 1) + j + 1) for i in range(n) for j in range(m)]
    for camada, (quantas, folga, larg) in enumerate(((26, 1.045, .115), (22, 1.075, .125), (13, 1.105, .12))):
        for i in range(quantas):
            a = (i + r.uniform(-.25, .25) + camada * .5) / quantas * math.tau
            fim = linha(a) + r.uniform(-.09, .09) + (camada * .1 if camada < 2 else .02)
            ini, torce = 1.57 + .42 * math.cos(a) - r.uniform(0, .08), r.uniform(-.16, .16) + (.3 * math.sin(a) if jeito == 'preso' else 0)
            L, tom, passo = larg * r.uniform(.75, 1.2), r.uniform(.82, 1.12), 14
            eixo = [no(a + torce * (s / passo) ** 1.4, ini + (fim - ini) * s / passo, folga + solta * (s / passo) ** 3 * r.uniform(.6, 1.2) + .035 * math.sin(math.pi * s / passo)) for s in range(passo + 1)]
            b0 = len(pts)
            for s, p in enumerate(eixo):
                T = (eixo[min(passo, s + 1)] - eixo[max(0, s - 1)]).normalized()
                q = s / passo
                R = (p - Vector(centro)).normalized()
                S = T.cross(R).normalized()
                w = L * (.35 + .65 * math.sin(min(1., q / .55) * math.pi / 2)) * (1 - max(0., (q - .55) / .45) ** 1.7) + .004
                g = .035 * (1 - q ** 3) + .004
                for k, (x, z) in enumerate(((-1, 0), (-.55, .75), (0, 1), (.55, .75), (1, 0), (0, -.8))):
                    pts.append(p + S * x * w + R * z * g)
                    banda = math.exp(-((q - .42) / .09) ** 2) * (.75 if k in (1, 2, 3) else .1)
                    esc = tom * (.62 + .5 * math.sin(math.pi * min(1, q * 1.15) * .9)) * (.72 if k in (0, 4, 5) else 1.)
                    tons.append(tuple(x * esc + (y - x * esc) * banda * .7 for x, y in zip(base, claro)))
            for s in range(passo):
                faces += [(b0 + s * 6 + k, b0 + s * 6 + (k + 1) % 6, b0 + (s + 1) * 6 + (k + 1) % 6, b0 + (s + 1) * 6 + k) for k in range(6)]
            faces += [tuple(b0 + k for k in range(5, -1, -1)), tuple(b0 + passo * 6 + k for k in range(6))]
    return malha_cores(pts, faces, tons, pai, traco=True)


class RostoAnime(Rosto):
    """Olhos grandes pintados na pele. iris: a cor; olho: meia largura; alto: quanto o olho e' mais alto que largo."""

    def __init__(self, pai, raio=(.46, .44, .45), centro=(0, 0, .42), olho=.092, alto=1.35, distancia=.42, altura=-.1, iris='#6B4A2F', pupila='#120D16', sobrancelha='#2A1B14', boca=-.5, pele='#F0B48C', corado=None, cilios=1., branco='#FFFDF8', nariz=True, olhos_com_cor=False, **_):
        import numpy as np
        self.np = np
        self.pai, self.r, self.c, self.falas, self.expr, self.olhares, self.brilhos = pai, raio, centro, [], [(0, 'neutro')], [(0, None)], None
        self.semente, self.o, self.alto, self.d, self.z0, self.zb = random.Random(len(bpy.data.objects)).uniform(0, 9), olho, alto, distancia * raio[0], altura * raio[2], boca * raio[2]
        self.iris, self.pupila, self.pele_ = np.array(_rgb(iris)), np.array(_rgb(pupila)), _rgb(pele)
        # olho: uma grade polar para o branco e outra para a iris
        self.an, self.va = 30, 72
        rr, aa = np.meshgrid(np.linspace(0, 1, self.an) ** .8, np.linspace(0, math.tau, self.va, endpoint=False), indexing='ij')
        self.rr, self.aa = rr.ravel(), aa.ravel()
        f = [(i * self.va + k, i * self.va + (k + 1) % self.va, (i + 1) * self.va + (k + 1) % self.va, (i + 1) * self.va + k) for i in range(self.an - 1) for k in range(self.va)]
        nada, escuro = [(0, 0, 0)] * (self.an * self.va), '#1A1118'
        self.partes = []
        for l in (-1, 1):
            br = malha_cores(nada, f, [branco] * len(nada), pai, sombra=False)
            with grupo(_grupo + ' olhos' if olhos_com_cor else _grupo):  # A iris pode continuar colorida quando o resto perde a cor.
                ir = malha_cores(nada, f, [iris] * len(nada), pai, sombra=False)
            self.partes.append((l, br, ir, self._fita(18, escuro), self._fita(10, misturar(pele, escuro, .45)), self._fita(12, sobrancelha), self._fita(10, misturar(pele, escuro, .55))))
        self.boca_ = malha_cores(nada, f, ['#4A1420'] * len(nada), pai, sombra=False)
        self.risco = self._fita(16, '#3A1A20')
        self.contorno_ = self._fita(40, '#3A1A20')
        if nariz:
            n_ = self._fita(6, misturar(pele, '#7A3020', .5))
            self._por(n_, *self._traca([(-.012, -.27 * raio[2]), (.014, -.285 * raio[2]), (.022, -.265 * raio[2])], [.004, .007, .003], 6))
        if corado:
            for l in (-1, 1):
                t_ = [misturar(corado, pele, min(1., (q / .95) ** 1.3)) for q in self.rr]
                b = malha_cores(nada, f, t_, pai, sombra=False)
                self._por(b, l * raio[0] * .62 + self.rr * np.cos(self.aa) * .085, -.36 * raio[2] + self.rr * np.sin(self.aa) * .05, .0015)
        self.cilios = cilios
        self._pinta_iris(0.)
        _a_cada.append(self._quadro)

    def acender(self, pontos, cor='#3FE3FF'):
        """Os olhos acendem: [(1.2, 0), (1.5, 1)]."""
        self.brilhos = (pontos, self.np.array(_rgb(cor)))
        return self

    def _fita(self, n, cor):
        o = malha_cores([(0, 0, 0)] * ((n + 1) * 2), [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], [cor] * ((n + 1) * 2), self.pai, sombra=False)
        o['n'] = n
        return o

    def _traca(self, eixo, larg, n):
        """Um traco de pincel: pontos por onde passa e a meia largura em cada um."""
        np = self.np
        e, u = np.array(eixo, float), np.linspace(0, 1, len(eixo))
        v = np.linspace(0, 1, n + 1)
        x, z = np.interp(v, u, e[:, 0]), np.interp(v, u, e[:, 1])
        if len(eixo) > 2:
            for _ in range(2):
                x[1:-1], z[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4, (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
        w = np.interp(v, np.linspace(0, 1, len(larg)), larg)
        tx, tz = np.gradient(x), np.gradient(z)
        k = np.hypot(tx, tz) + 1e-9
        X, Z = np.stack([x - tz / k * w, x + tz / k * w], 1).ravel(), np.stack([z + tx / k * w, z - tx / k * w], 1).ravel()
        return X, Z, .007

    def _por(self, o, x, z, fora=.004):
        np, (rx, ry, rz) = self.np, self.r
        k = np.sqrt(np.clip(1 - (x / rx) ** 2 - (z / rz) ** 2, .02, 1))
        n = np.stack([x / rx ** 2, -k / ry, z / rz ** 2], 1)
        n /= np.linalg.norm(n, axis=1)[:, None]
        p = np.stack([self.c[0] + x, self.c[1] - ry * k, self.c[2] + z], 1) + n * fora
        o.data.vertices.foreach_set('co', p.astype(np.float32).ravel())
        o.data.update()

    def _pinta_iris(self, k):
        np, r, a = self.np, self.rr, self.aa
        x, z = r * np.cos(a), r * np.sin(a)
        cor = self.iris if not self.brilhos else self.iris * (1 - k) + self.brilhos[1] * k * 1.6
        raios = .84 + .16 * np.sin(a * 23) * np.clip((r - .35) * 3, 0, 1)
        base = cor[None] * ((.42 + .95 * np.clip(.5 - z * .62, 0, 1)) * raios)[:, None]
        lua = np.exp(-(((r - .72) / .16) ** 2)) * np.clip(-z - .05, 0, 1)
        base = base + (cor * .8 + .22)[None] * lua[:, None] * 1.25
        escuro = self.pupila * (1 - .6 * k)
        pup = np.clip((.42 - np.hypot(x, z * .9)) / .05, 0, 1)[:, None] * (1 - .55 * k)
        borda = np.clip((r - .87) / .05, 0, 1)[:, None] * (1 - .7 * k)
        base = base * (1 - pup) + escuro[None] * pup
        base = base * (1 - borda) + (cor * .16)[None] * borda
        for hx, hz, hr in ((-.32, .42, .27), (.36, -.4, .13)):
            h = np.clip((hr - np.hypot(x - hx, z - hz)) / .045, 0, 1)[:, None]
            base = base * (1 - h) + 1.05 * h
        for _, _, ir, *_ in self.partes:
            ir.data.attributes['cor'].data.foreach_set('color', np.concatenate([base, np.ones((len(base), 1))], 1).astype(np.float32).ravel())
        self.k = k

    def _quadro(self, t):
        np = self.np
        lista = [EXPRESSOES[e] for q, e in self.expr if q <= t] or [EXPRESSOES[self.expr[0][1]]]
        desde = max([q for q, _ in self.expr if q <= t], default=0)
        k = suave((t - desde) / .16) if len(lista) > 1 else 1.
        alt, inc, aberto, riso, solta = (a + (b - a) * k for a, b in zip(lista[-2] if len(lista) > 1 else lista[-1], lista[-1]))
        pisca = (t + self.semente) % 3.1
        if pisca < .2 and aberto > .2:
            aberto *= .03 + .97 * abs(pisca - .1) / .1
        alvo = ([(0., 0.) if v is None else v for q, v in self.olhares if q <= t] or [(0., 0.)])[-1]
        if self.brilhos:
            b = entre(self.brilhos[0], t)
            if abs(b - self.k) > .004:
                self._pinta_iris(b)
        w, h = self.o, self.o * self.alto
        for l, br, ir, cil, dobra, sob, baixo in self.partes:
            cx = l * self.d
            cosa, sena = np.cos(self.aa), np.sin(self.aa)
            # palpebras: a de cima desce, e inclina com a raiva ou a tristeza
            teto = lambda x: h * (min(1.12, aberto) * 1.92 - .92) * np.sqrt(np.clip(1 - np.abs(x / (w * 1.03)) ** 2.6, 0, 1)) + x * l * inc * .42 * min(1, aberto)  # noqa: E731
            piso = lambda x: -h * np.sqrt(np.clip(1 - np.abs(x / (w * 1.03)) ** 2.3, 0, 1)) * (1 - .35 * max(0, riso - .9))  # noqa: E731
            X, Z = self.rr * cosa * w, self.rr * sena * h
            self._por(br, cx + X, self.z0 + np.clip(Z, piso(X), np.maximum(teto(X), piso(X))), .003)
            iw, ih = w * .8, h * .92
            X, Z = self.rr * cosa * iw + alvo[0] * w * .26, self.rr * sena * ih + alvo[1] * h * .2 - h * .03
            X = np.clip(X, -w, w)
            self._por(ir, cx + X, self.z0 + np.clip(Z, piso(X), np.maximum(teto(X), piso(X))), .0045)
            x = np.linspace(-1.02, 1.02, 11) * w
            z = np.maximum(teto(x), piso(x)) + w * .02
            fora = 10 if l > 0 else 0
            e = list(zip(cx + x, self.z0 + z))
            ponta = (cx + l * w * 1.3, self.z0 + z[fora] + w * .16)
            e = [*e, ponta] if l > 0 else [ponta, *e]
            g = [w * .03, w * .07, w * .1, w * .115, w * .12, w * .13, w * .15, w * .16, w * .16, w * .15, w * .12, w * .01]
            self._por(cil, *self._traca(e, [v * self.cilios for v in (g if l > 0 else g[::-1])], 18))
            x = np.linspace(-.7, .85, 7) * w * l
            z = np.maximum(teto(x), piso(x)) + w * .36
            self._por(dobra, *self._traca(list(zip(cx + x, self.z0 + z)), [.001, w * .025, w * .03, w * .025, .001], 10))
            x = np.linspace(-.5, .75, 5) * w * l
            self._por(baixo, *self._traca(list(zip(cx + x, self.z0 + piso(x) - w * .02)), [.0005, w * .03, w * .035, w * .02], 10))
            sx = np.linspace(-1.0, 1.05, 7) * w * l
            sz = h + w * (.62 + alt * .6) + w * .2 * (1 - ((sx * l / w - .1) / 1.0) ** 2) + sx * l * inc * .55
            self._por(sob, *self._traca(list(zip(cx + sx, self.z0 + sz)), [w * .05, w * .12, w * .14, w * .11, w * .02], 12))
        v = self.voz(t)
        v = max(v, solta) if not v else v
        fala = v > .1
        for o in (self.boca_, self.contorno_):
            o.hide_render = not fala
        self.risco.hide_render = fala
        if fala:
            bw, bh = w * (.72 + .22 * max(0, riso) - .18 * v), w * (.22 + .85 * v)
            c_, s_ = np.cos(self.aa), np.sin(self.aa)
            forma = lambda q, c_, s_: (q * np.sign(c_) * np.abs(c_) ** .8 * bw, q * np.where(s_ > 0, s_ * bh * .34, s_ * bh))  # noqa: E731
            X, Z = forma(self.rr, c_, s_)
            Z = Z + (X / bw) ** 2 * w * .16 * riso
            self._por(self.boca_, X, self.zb + Z, .004)
            cor = np.where((Z < -bh * .42)[:, None], np.array(_rgb('#E8707E'))[None], np.array(_rgb('#5A1622'))[None])
            cor = np.where(((Z > bh * .06) & (bh > w * .4))[:, None], np.array(_rgb('#FFFDF8'))[None], cor)
            self.boca_.data.attributes['cor'].data.foreach_set('color', np.concatenate([cor, np.ones((len(cor), 1))], 1).astype(np.float32).ravel())
            a = np.linspace(0, math.tau, 41)
            X, Z = forma(1., np.cos(a), np.sin(a))
            Z = Z + (X / bw) ** 2 * w * .16 * riso
            self._por(self.contorno_, *self._traca(list(zip(X, self.zb + Z)), [w * .05] * 2, 40))
        else:
            x = np.linspace(-1, 1, 9) * w * (.42 + .25 * max(0, riso))
            z = riso * w * .3 * ((x / x[-1]) ** 2 - .45)
            self._por(self.risco, *self._traca(list(zip(x, self.zb + z)), [w * .02, w * .06, w * .065, w * .06, w * .02], 16))


def telhado(larg, fundo, alto, cor='#C8553D', pai=None, pos=(0, 0, 0), beira=.24, semente=1):
    """Duas aguas cobertas de telhas arredondadas, cada uma num tom."""
    r, pts, faces, tons = random.Random(semente), [], [], []
    L, meia = larg + beira * 2, fundo / 2 + beira
    desce = math.hypot(meia, alto * (meia / (fundo / 2)))
    nf, nt = max(4, round(desce / .2)), max(5, round(L / .2))
    zt = alto
    inc = math.atan2(alto, fundo / 2)
    for agua in (-1, 1):
        for i in range(nf):
            for j in range(nt + i % 2):
                x = -L / 2 + (j + (.5 if i % 2 == 0 else 0)) * L / nt
                c = misturar(misturar(cor, '#2A1430', r.uniform(0, .2)), '#FFD9A0', r.uniform(0, .12))
                s0, s1, b0, gira = i * desce / nf - .02, (i + 1.35) * desce / nf, len(pts), r.uniform(-.012, .012)
                for q in range(6):
                    s = s0 + (s1 - s0) * q / 5
                    lg = L / nt * .5 * (1. if q < 4 else (.86 if q == 4 else .45))
                    ergue = .02 + .045 * q / 5
                    for k in (-1, 0, 1):
                        up = ergue + (.028 if k == 0 else 0)
                        yy, zz = s * math.cos(inc) - 0 + up * math.sin(inc), zt - s * math.sin(inc) + up * math.cos(inc)
                        pts.append((pos[0] + x + k * lg + gira * q, pos[1] + agua * yy, pos[2] + zz))
                        tons.append(tuple(v * (.8 + .25 * q / 5) for v in c))
                for q in range(5):
                    for k in range(2):
                        f = (b0 + q * 3 + k, b0 + q * 3 + k + 1, b0 + q * 3 + k + 4, b0 + q * 3 + k + 3)
                        faces.append(f if agua < 0 else f[::-1])
    return malha_cores(pts, faces, tons, pai, traco=False)


# ===== camera =====
def camera(pos=(0, -7, 1.7), alvo=(0, 0, 1.4), lente=45, foco=None, abertura=0.):
    """O plano que abre a cena. abertura > 0 desfoca o fundo: 2.8 desfoca bem, 8 quase nada. foco: ponto nitido."""
    _planos[:] = [p for p in _planos if p['t'] > 0]
    return corte(0, pos, alvo, lente, foco, abertura)


def corte(t, pos, alvo=(0, 0, 1.4), lente=45, foco=None, abertura=0., ate_pos=None, ate_alvo=None, ate_lente=None, fim=None, jeito='suave'):
    """Troca de plano no segundo t. ate_pos, ate_alvo e ate_lente fazem a camera andar durante o plano, ate' `fim`."""
    _planos.append({'t': t, 'pos': pos, 'alvo': alvo, 'lente': lente, 'foco': foco, 'abertura': abertura, 'ate_pos': ate_pos or pos, 'ate_alvo': ate_alvo or alvo, 'ate_lente': ate_lente or lente, 'fim': fim, 'jeito': jeito})
    _planos.sort(key=lambda p: p['t'])


def balanco(forca=.03):
    """Camera na mao."""
    global _balanco
    _balanco = forca


def _camera(t):
    i = max(k for k, p in enumerate(_planos) if p['t'] <= t + 1e-6 or not k)
    p, fim = _planos[i], _planos[i + 1]['t'] if i + 1 < len(_planos) else dur
    k = _curva((t - p['t']) / max(.05, (p['fim'] or fim) - p['t']), p['jeito'])
    pos = Vector(p['pos']).lerp(Vector(p['ate_pos']), k)
    alvo = Vector(p['alvo']).lerp(Vector(p['ate_alvo']), k)
    if _balanco:
        alvo += Vector((math.sin(t * 2.3) + math.sin(t * 5.1) * .4, 0, math.sin(t * 2.9 + 1) + math.sin(t * 6.3) * .3)) * _balanco
    c = bpy.context.scene.camera
    c.location, c.rotation_euler = pos, (alvo - pos).to_track_quat('-Z', 'Y').to_euler()
    c.data.lens = p['lente'] + (p['ate_lente'] - p['lente']) * k
    c.data.dof.use_dof = p['abertura'] > 0
    if p['abertura'] > 0:
        c.data.dof.aperture_fstop = p['abertura'] / 6
        c.data.dof.focus_distance = (Vector(p['foco'] or alvo) - pos).length


# ===== quadros =====
def _abrir(j):
    global dur, fps, W, H, palavras, cores, _boca, _FONTES
    dur, fps, W, H, palavras, cores, _boca, _FONTES = j['dur'], j['fps'], j['W'], j['H'], j['palavras'], j['cores'], j['boca'], Path(j['fontes'])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module='cycles')
    s = bpy.context.scene
    c = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    s.collection.objects.link(c)
    s.camera = c
    # A lente vale para o lado maior do quadro: a mesma camera mostra a mesma altura no longo e no Short.
    c.data.sensor_fit, c.data.sensor_width = 'HORIZONTAL' if W > H else 'VERTICAL', 36
    c.data.sensor_height = 36
    r = s.render
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = 'CYCLES', W, H, 100
    r.image_settings.file_format, r.image_settings.quality, r.use_persistent_data = 'JPEG', 96, True
    y = s.cycles
    y.device, y.samples, y.use_denoising, y.use_adaptive_sampling, y.adaptive_threshold = 'CPU', j['amostras'], True, True, .06
    y.denoising_quality, y.denoising_prefilter = 'FAST', 'FAST'
    y.max_bounces, y.diffuse_bounces, y.glossy_bounces, y.transmission_bounces, y.transparent_max_bounces, y.caustics_reflective, y.caustics_refractive = 6, 2, 2, 5, 12, False, False
    y.use_light_tree = False
    if not j.get('caprichado'):  # Troca os rebotes seguintes por sombra de contato: metade do tempo, quase a mesma imagem.
        y.use_fast_gi, y.ao_bounces, y.ao_bounces_render, y.max_bounces, y.diffuse_bounces, y.glossy_bounces = True, 1, 1, 4, 1, 1
    return s


def _tudo(t):
    for f in _a_cada:
        f(t)
    _camera(t)


def _rodar(caminho):
    j = json.loads(Path(caminho).read_text())
    s = _abrir(j)
    g = {k: v for k, v in globals().items() if not k.startswith('_')}
    ambiente = {**g, '__name__': 'cena', 'bpy': bpy, 'math': math, 'random': random, 'Vector': Vector}
    for nome, codigo in (('mundo', j['mundo']), ('cena', j['codigo'])):
        exec(compile(codigo, nome, 'exec'), ambiente)  # noqa: S102 - o codigo e' da propria receita
    if not _planos:
        camera()
    if not s.world:
        luz_anime() if _visual == 'anime' else luz('estudio')
    if _visual == 'anime':  # Luz direta e mais nada: poucas amostras, sem ruido para limpar.
        y = s.cycles
        y.use_denoising, y.use_adaptive_sampling, y.samples = False, False, max(4, round(j['amostras'] * .5))
        y.use_fast_gi, y.max_bounces, y.diffuse_bounces, y.glossy_bounces, y.transparent_max_bounces = False, 0, 0, 0, 24
    s.view_settings.view_transform = 'AgX' if _visual == 'realista' else 'Standard'
    saida = Path(j['saida'])
    (saida / 'meta.json').write_text(json.dumps({'cortes': len([p for p in _planos if .05 < p['t'] < dur - .1]) + 1, 'objetos': len(bpy.data.objects), 'brilho': _brilho, 'claroes': _claroes}))
    # Quem anda guarda para onde estava virado: comecar no meio pede passar pelo que veio antes.
    _tudo(0.)
    feito, inicio = -1, time.time()
    for n in j['quadros']:
        for k in range(feito + 1, n):
            for f in _a_cada:
                f(k / fps)
        _tudo(n / fps)
        feito = n
        a = saida / f'{n:05}.jpg'
        if a.exists():
            continue
        s.render.filepath = str(saida / f'{n:05}.parte.jpg')
        bpy.ops.render.render(write_still=True)
        (saida / f'{n:05}.parte.jpg').rename(a)
        print(f'QUADRO {n} {time.time() - inicio:.1f}', flush=True)


if __name__ == '__main__':
    import traceback
    try:
        _rodar(sys.argv[1])
    except Exception as e:  # noqa: BLE001 - a mensagem volta para quem escreveu a cena
        linhas = [f'{q.filename} linha {q.lineno}' for q in traceback.extract_tb(e.__traceback__) if q.filename in ('mundo', 'cena')]
        print(f'FALHA {type(e).__name__}: {e}' + (f' ({linhas[-1]})' if linhas else ''), flush=True)
        if not linhas:
            traceback.print_exc()
        sys.exit(3)
    sys.stdout.flush()
    import os
    os._exit(0)  # O Blender as vezes trava ao fechar.
