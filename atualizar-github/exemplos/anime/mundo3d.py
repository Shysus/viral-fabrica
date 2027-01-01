visual('anime')
luz_anime(46, 32)
brilho(.38)
sorteio = random.Random(5)


def casa_porto(x, y, larg=3.2, alto=3., fundo=2.6, parede='#EFE0C2', telha='#2F7F9E', janela='#C8553D', giro=0, semente=1):
    g = ponto((x, y, 0)); g.rotation_euler[2] = math.radians(giro)
    caixa((0, 0, alto / 2), (larg, fundo, alto), parede, 'reboco', g, canto=.03)
    caixa((0, 0, .32), (larg + .1, fundo + .1, .64), '#A7A3AE', 'tijolo', g, canto=.03)
    f = -fundo / 2 - .03
    v = '#6B4630'
    for px in (-larg / 2 + .08, larg / 2 - .08, 0):
        caixa((px, f, alto / 2 + .3), (.14, .1, alto - .6), v, 'tabuas', g, canto=.02)
    for pz in (alto * .56, alto - .08):
        caixa((0, f, pz), (larg, .11, .14), v, 'tabuas', g, canto=.02)
    for lx in (-1, 1):
        capsula((lx * larg * .46, f, alto * .6), (lx * larg * .08, f, alto - .12), .05, v, 'tabuas', g)
        jx = lx * larg * .25
        jz = alto * .78 if lx > 0 else alto * .3
        if lx < 0:
            caixa((jx, f, .75), (.78, .1, 1.5), janela, 'tabuas', g, canto=.03); esfera((jx + .27, f - .09, .75), .05, '#E9B94A', 'liso', g)
        else:
            for z in (jz, alto * .33):
                caixa((jx, f, z), (.62, .1, .62), '#FFF6DE', 'liso', g, canto=.02); caixa((jx, f - .03, z), (.5, .1, .5), '#4B6E93', 'liso', g, canto=.01, traco=False)
                caixa((jx, f - .07, z), (.05, .06, .52), '#FFF6DE', 'liso', g, canto=.01, traco=False)
                for s in (-1, 1): caixa((jx + s * .45, f - .03, z), (.26, .07, .66), janela, 'tabuas', g, canto=.02)
                caixa((jx, f - .16, z - .42), (.8, .24, .16), v, 'tabuas', g, canto=.02)
                massa([(jx + k * .13, f - .18, z - .28 + .03 * (k % 2), .09) for k in range(-2, 3)], '#4F9A4B', None, g, detalhe=.05)
                for k in range(-2, 3): esfera((jx + k * .14, f - .27, z - .23), .045, ('#F2C230', '#E85C7A')[k % 2], 'liso', g, traco=False)
    ta = fundo * .62
    malha([(-larg / 2, -fundo / 2, alto), (-larg / 2, fundo / 2, alto), (-larg / 2, 0, alto + ta), (larg / 2, -fundo / 2, alto), (larg / 2, fundo / 2, alto), (larg / 2, 0, alto + ta)], [(0, 2, 1), (3, 4, 5), (0, 3, 5, 2), (1, 2, 5, 4)], parede, 'reboco', g, liso=False, traco=False)
    telhado(larg, fundo, ta, telha, g, (0, 0, alto + .03), semente=semente)
    caixa((larg * .28, .35, alto + ta * .9), (.42, .42, 1.1), '#B9A79C', 'tijolo', g, canto=.02)
    return g


def barraca(x, y, a='#E4572E', b='#FFF3DC', larg=2.4, giro=0):
    g = ponto((x, y, 0)); g.rotation_euler[2] = math.radians(giro)
    for sx in (-1, 1):
        for sy in (-1, 1): cilindro((sx * larg / 2, sy * .6, 1.15), .05, 2.3, '#8A5A36', 'tabuas', g)
    caixa((0, -.35, .48), (larg + .1, .8, .9), '#A8703F', 'tabuas', g, canto=.03); caixa((0, -.38, .96), (larg + .3, .95, .08), '#8A5A36', 'tabuas', g, canto=.02)
    n, p, f, t = 10, [], [], []
    for i in range(n):
        for u in (0, 1):
            X = -larg / 2 - .2 + (i + u) * (larg + .4) / n
            for yy, zz in ((.7, 2.75), (0, 2.68), (-.75, 2.3), (-1.05, 2.12), (-1.08, 1.92)): p.append((X, yy, zz)); t.append(a if i % 2 else b)
        k = i * 10
        f += [(k + j, k + 5 + j, k + 6 + j, k + 1 + j) for j in range(4)]
    o = malha_cores(p, f, t, g, traco=False)
    for i in range(n): esfera((-larg / 2 - .2 + (i + .5) * (larg + .4) / n, -1.08, 1.92), ((larg + .4) / n / 2, .02, .1), a if i % 2 else b, 'liso', g, traco=False)
    return g


def pao(pos, tam=.13, pai=None, comprido=False):
    g = ponto(pos, pai)
    esfera((0, 0, 0), (tam * (1.9 if comprido else 1.15), tam, tam * .78), '#D98B3A', None, g)
    for k in (-1, 0, 1): capsula((k * tam * .5 - tam * .15, -tam * .55, tam * .5), (k * tam * .5 + tam * .15, tam * .35, tam * .62), tam * .13, '#F6D9A0', 'liso', g)
    return g


def cesta(pos=(0, 0, 0), pai=None, paes=5, k=1.):
    g = ponto(pos, pai); g.scale = (k,) * 3
    torno([(.0, 0), (.26, .0), (.31, .1), (.35, .27), (.38, .29), (.35, .31), (.3, .28), (.25, .06), (0, .05)], (0, 0, 0), '#C48B45', 'palha', g)
    tubo([(-.35, 0, .28), (-.3, 0, .52), (0, 0, .66), (.3, 0, .52), (.35, 0, .28)], .028, '#A8703F', 'palha', g)
    malha([(math.cos(i / 24 * math.tau) * r, math.sin(i / 24 * math.tau) * r, z + .02 * math.sin(i * 2.6)) for r, z in ((.02, .27), (.3, .3), (.4, .27), (.43, .17)) for i in range(24)], [(j * 24 + i, j * 24 + (i + 1) % 24, (j + 1) * 24 + (i + 1) % 24, (j + 1) * 24 + i) for j in range(3) for i in range(24)], '#F7EFE2', None, g)
    for i in range(paes): a = i * 2.4; pao((math.cos(a) * .16 * (i > 0), math.sin(a) * .15 * (i > 0), .34 + .06 * (i == 0)), .13, g, i % 2 == 1).rotation_euler = (.2 * math.sin(i), .2, a)
    return g


def bandeirinhas(a, b, n=14, cai=.6):
    cor = ('#F2C230', '#E4572E', '#2F9E9A', '#FFF3DC', '#6C5BB0')
    p = lambda k: (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k - cai * 4 * k * (1 - k))
    tubo([p(i / 16) for i in range(17)], .012, '#5B4636', 'liso')
    for i in range(n):
        e = ponto(p((i + .5) / n))
        d = math.atan2(b[1] - a[1], b[0] - a[0]); e.rotation_euler[2] = d
        malha([(-.13, 0, 0), (.13, 0, 0), (0, .01, -.32)], [(0, 1, 2)], cor[i % 5], 'liso', e, liso=False, traco=False)
        a_cada_quadro(lambda t, e=e, i=i: setattr(e, 'rotation_euler', (.35 * math.sin(t * 5 + i * .8) + vento(t), 0, d)))


_vento = [0.]
def vento(t): return _vento[0]


def gente(x, y, giro=0, semente=0):
    """Figurante: gente da vila."""
    r = random.Random(semente); g = ponto((x, y, 0)); g.rotation_euler[2] = math.radians(giro)
    pele = r.choice(['#F0C09A', '#D79A6C', '#A8693F', '#F4CDB0']); roupa = r.choice(['#7E4B8C', '#3E7C9B', '#A8483F', '#4E7F56', '#C9A35A', '#5A6A8C']); k = r.uniform(.85, 1.08); g.scale = (k,) * 3
    torno([(.02, .1), (.34, .1), (.3, .5), (.24, .8), (.2, .95), (.02, 1.)], (0, 0, 0), roupa, None, g)
    torno([(.345, .1), (.355, .14), (.345, .2)], (0, 0, 0), misturar(roupa, '#ffffff', .4), 'liso', g, traco=False)
    for l in (-1, 1): capsula((l * .2, 0, .85), (l * .3, -.08, .5), .075, roupa, None, g); esfera((l * .31, -.09, .43), .075, pele, None, g); esfera((l * .12, -.06, .06), (.1, .16, .08), '#3A2A2A', None, g)
    c = ponto((0, 0, .95), g); esfera((0, 0, .36), (.4, .38, .39), pele, None, c)
    mechas(c, r.choice(['#5A3420', '#2B2030', '#B5652D', '#D9B25A', '#8A8792']), r.choice(['curto', 'tigela', 'liso', 'bagunçado']), (.4, .38, .39), (0, 0, .36), semente)
    if r.random() < .4: torno([(.62, .55), (.63, .57), (.36, .62), (.33, .84), (.02, .9)], (0, .02, .02), '#D9B25A', 'palha', c)
    for l in (-1, 1): esfera((l * .14, -.36, .33), (.035, .02, .055), '#1A1118', 'liso', c, traco=False)
    a_cada_quadro(lambda t: (setattr(g.location, 'z', abs(math.sin(t * 3 + semente)) * .02), setattr(c, 'rotation_euler', (0, .06 * math.sin(t * 2 + semente), .12 * math.sin(t * 1.3 + semente * 2)))))
    return g


def cenario(cheio=True, ceu=True):
    if ceu: ceu_pintado(nuvens=11, semente=8, altura=52, base=-4)
    chao('#D3BF97', 70, 'pedra')
    caixa((0, 60, .02), (300, 90, .04), '#3C9FC4', 'pintado', canto=0, traco=False)
    for i in range(26): caixa((sorteio.uniform(-40, 40), 17 + i * 1.1, .06), (sorteio.uniform(1, 5), .05, .02), '#DDF6FA', 'liso', canto=0, traco=False)
    for x, y, r, h in ((-34, 58, 20, 7), (-16, 64, 16, 5), (30, 60, 22, 8), (46, 56, 16, 6)): esfera((x, y, -1), (r, 8, h), '#6FA87A', None, traco=False)
    g = ponto((11, 34, 0)); esfera((0, 0, 0), (5, 4, 1.8), '#8E8A92', 'tijolo', g, traco=False)
    torno([(1.1, 1), (.75, 7), (1.1, 7.05), (1.1, 7.3), (.6, 7.3), (.6, 8.3), (.95, 8.35), (0, 9.4)], (0, 0, 0), '#FFF6E6', 'liso', g); 
    for z in (2.2, 4.4): torno([(1.03 - (z - 1) * .058, z), (.98 - (z - 1) * .058, z + 1)], (0, 0, 0), '#E4572E', 'liso', g, traco=False).scale = (1.02, 1.02, 1)
    casa_porto(-6.4, 7.6, 3.6, 3.2, 2.8, '#F1DFBE', '#2F7F9E', '#2F8F83', 14, 1); casa_porto(-2.2, 10.4, 3.2, 3.6, 2.6, '#F3C9A6', '#7A5AA6', '#3E6FA0', 3, 2)
    casa_porto(6.6, 7.4, 3.6, 3.1, 2.8, '#E9E3D6', '#C8553D', '#3C7A5A', -16, 3); casa_porto(9.8, 3, 3.4, 3.4, 2.8, '#F1D59A', '#2F7F9E', '#A8483F', -58, 4); casa_porto(-9.8, 3, 3.4, 3.2, 2.8, '#D9E2E6', '#C8553D', '#C78A2C', 58, 5)
    barraca(-3.3, 2.6, giro=10)
    for i in range(7): pao((-4.2 + i * .3, 2.12 + (i % 2) * .12 + (i * .05), 1.08), .12, None, i % 3 == 0)
    cesta((-2.5, 1.95, 1.)); barraca(4.3, 4.2, '#2F9E9A', '#FFF3DC', giro=-12)
    for i in range(12): esfera((3.5 + (i % 6) * .24, 3.6 - (i // 6) * .2 - (i % 6) * .05, 1.12), .1, ('#E4572E', '#F2C230', '#7FB04F')[i % 3], None)
    for x, y in ((-1.4, 4.9), (2.2, 5.6), (5.9, 1.9)): torno([(.02, 0), (.3, 0), (.37, .35), (.37, .5), (.3, .85), (.02, .85)], (x, y, 0), '#9A6A3E', 'tabuas'); torno([(.375, .2), (.375, .27)], (x, y, 0), '#55525E', 'liso'); torno([(.375, .6), (.375, .67)], (x, y, 0), '#55525E', 'liso')
    for x in (-7.5, 0.4, 7.5): cilindro((x, 5.8, 2.4), .07, 4.8, '#8A5A36', 'tabuas'); esfera((x, 5.8, 4.85), .13, '#E9B94A', 'liso')
    bandeirinhas((-7.5, 5.8, 4.6), (.4, 5.8, 4.6)); bandeirinhas((.4, 5.8, 4.6), (7.5, 5.8, 4.6)); bandeirinhas((-7, .6, 4.9), (.4, 5.8, 4.6), 12)
    if cheio:
        for i, (x, y, a) in enumerate([(-5.6, 3.8, 40), (-4.9, 4.9, 20), (-.9, 5.4, 5), (.1, 6.3, -4), (1.2, 5.2, -8), (2.1, 6.4, -10), (3., 5.6, -20), (5.7, 3.1, -45), (-2.1, 6.2, 8), (6.4, 4.4, -40)]): gente(x, y, a, i + 1)


def voce(pos, **k):
    with grupo('voce'):
        p = Personagem(pos, pele='#E5A67C', cabelo='#2A3566', penteado='bagunçado', roupa='#EFAE1E', calca='#3E4A63', sapato='#7A3B22', corpo='crianca', altura=1.62, cabeca=1.42, **k)
        t = .62 * p.lz
        torno([(.24, .1), (.27, .0), (.36, -.26), (.35, -.27), (.2, .05)], (0, 0, 0), '#EFAE1E', None, p.tronco)
        torno([(.2, t * .82), (.31, t * .86), (.35, t * .98), (.3, t * 1.12), (.22, t * 1.06)], (0, .05, 0), '#D9930F', None, p.tronco)
        for z in (.1, .26): capsula((-.05, -.245, z), (.05, -.245, z), .022, '#8A5A36', 'liso', p.tronco)
        # a mecha branca, em forma de raio
        recorte([(x * .72, z * .78) for x, z in [(-.02, .16), (.09, .12), (.045, .04), (.12, .02), (-.03, -.17), (.01, -.04), (-.07, -.02)]], .016, (.12, -.445, .71), '#F4FBFF', 'liso', p.cabeca, canto=.008).rotation_euler[0] += -.72
    return p



def avo(pos, **k):
    with grupo('avo'):
        p = Personagem(pos, pele='#F2BE9A', cabelo='#D4D0DC', penteado='preso', roupa='#2F7D8A', calca='#5A3A5E', sapato='#5A3420', altura=1.8, cabeca=1.45, saia=True, rosto=dict(iris='#7A5230', corado='#E88F7C', sobrancelha='#B5B0C0', olho=.08, alto=1.25, cilios=.85), **k)
        c = p.cabeca
        esfera((0, .18, .95), (.2, .19, .18), '#D4D0DC', None, c)
        for i in range(7): a = i / 7 * math.tau; capsula((math.cos(a) * .19, .18 + math.sin(a) * .18, .88), (math.cos(a + .9) * .07, .18 + math.sin(a + .9) * .07, 1.11), .035, '#C2BDCC', None, c)
        capsula((-.27, .16, 1.02), (.27, .2, .93), .016, '#E4572E', 'liso', c); esfera((.28, .2, .93), .04, '#F2C230', 'liso', c)
        torno([(.12, .66), (.2, .63), (.31, .5), (.4, .33), (.41, .31), (.36, .33), (.2, .56)], (0, 0, 0), '#8C3B5E', 'palha', p.tronco)
        for i in range(26): a = i / 26 * math.tau; capsula((math.cos(a) * .405, math.sin(a) * .405, .33), (math.cos(a) * .42, math.sin(a) * .42, .25), .013, '#E9B7C4', 'liso', p.tronco)
        n = 9
        malha([(math.sin((i / n - .5) * 1.5) * (.27 + .2 * j / 5), -math.cos((i / n - .5) * 1.5) * (.255 + .215 * j / 5) - .012, .16 - .5 * j / 5) for j in range(6) for i in range(n + 1)], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(5) for i in range(n)], '#FBF1DF', None, p.tronco)
    return p


def cobrador(pos, **k):
    with grupo('cobrador'):
        p = Personagem(pos, pele='#F3D2BC', cabelo='#1F1A24', penteado='curto', roupa='#1F7A5C', calca='#2B2A3A', sapato='#1A1720', corpo='magro', altura=2.45, cabeca=1.16, rosto=dict(iris='#3F9A6A', olho=.075, alto=1.15, cilios=1.15, sobrancelha='#1F1A24'), **k)
        c, t = p.cabeca, .62 * p.lz
        torno([(.2, .06), (.225, 0), (.36, -.62), (.35, -.63), (.17, 0)], (0, 0, 0), '#1F7A5C', None, p.tronco); torno([(.352, -.6), (.37, -.66), (.36, -.67)], (0, 0, 0), '#E9B94A', 'liso', p.tronco)
        capsula((0, -.215, -.02), (0, -.17, t * .82), .022, '#E9B94A', 'liso', p.tronco)
        for i in range(4):
            for l in (-1, 1): esfera((l * .075, -.21 + .008 * i, .06 + i * .13), .024, '#F4D27A', 'liso', p.tronco)
        for l in (-1, 1): esfera((l * .235, 0, t * .86), (.13, .13, .07), '#E9B94A', None, p.tronco)
        n = 22  # gola de babados
        malha([(math.cos(i / (2 * n) * math.tau) * r, math.sin(i / (2 * n) * math.tau) * r, t * .97 + z + (.045 if i % 2 else -.02) * (r > .2)) for r, z in ((.1, .03), (.24, .02), (.4, .0), (.4, -.03), (.12, -.03)) for i in range(2 * n)], [(j * 2 * n + i, j * 2 * n + (i + 1) % (2 * n), (j + 1) * 2 * n + (i + 1) % (2 * n), (j + 1) * 2 * n + i) for j in range(4) for i in range(2 * n)], '#FBF7F0', None, p.tronco)
        chapeu = ponto((0, .03, .72), c); chapeu.rotation_euler = (-.12, .1, 0)
        torno([(.62, .0), (.64, .03), (.43, .06), (.4, .2), (.44, .62), (.42, .66), (0, .66)], (0, 0, 0), '#17553F', None, chapeu); torno([(.415, .07), (.408, .2)], (0, 0, 0), '#E9B94A', 'liso', chapeu)
        e = [(.4, -.12, .12), (.62, -.05, .42), (.72, .12, .72), (.6, .3, .86)]
        for i in range(9): k_ = i / 9; q = Vector(e[0]).lerp(Vector(e[1]), k_ * 2) if k_ < .5 else Vector(e[1]).lerp(Vector(e[2]), k_ * 2 - 1); capsula(q, q + Vector((.12 + .1 * k_, .06, .22)), .055, '#FFF1D8', None, chapeu, raio2=.012)
        p.bigode = []
        for l in (-1, 1): p.bigode.append(tubo([(l * .012, -.452, .225), (l * .09, -.452, .205), (l * .18, -.43, .215), (l * .235, -.405, .27), (l * .215, -.42, .305)], .016, '#1F1A24', 'liso', c))
    return p
