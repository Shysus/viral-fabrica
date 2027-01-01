f = max(p['ate'] for p in palavras) + .1
ap, fim_ = f + .08, f + 1.15
cenario(ceu=False)
dia = ceu_pintado(nuvens=11, semente=8, altura=52, base=-4)
raiva = ceu_pintado('#0B1240', '#3E6FB8', '#C9E6FF', '#5F7FC0', '#232C66', 13, 21, 69., altura=52, base=-4)
c = cobrador((1.0, -.25, 0), virado=-12).expressao('medo').olhar((-.25, -.35)).gesto([(0, 'parado'), (.15, 'segura')]).falar()
a = avo((-1.9, 1.6, 0), virado=20).expressao('surpreso').olhar((.5, .1))
a_cada_quadro(lambda t: setattr(a.raiz.location, 'z', -.46))
v = voce((-.2, -.6, 0), virado=0, rosto=dict(iris='#1D2233', corado='#DE7A5A', olhos_com_cor=True)).expressao('bravo').gesto([(0, 'desanima'), (ap + .1, 'abertos')])
v.rosto.acender([(0, 1)], '#35D9FF')
v.rosto.semente = 2.6
with grupo('cobrador'):
    gota = torno([(.004, .1), (.014, .06), (.03, .02), (.038, -.01), (.032, -.035), (.016, -.05), (.002, -.054)], (0, 0, 0), '#E4F6FF', 'liso', c.cabeca)
mover(gota, [(0, (-.37, -.29, .5)), (ap, (-.385, -.29, .3))], 'linear')
with grupo('efeito'):
    def raio_(x, y, sem, ramos=3, grosso=.07, topo=16.):
        r, g = random.Random(sem), ponto((x, y, 0))
        def risco(p, alvo, n, gr):
            pts = [Vector(p).lerp(Vector(alvo), i / n) + Vector((r.uniform(-.45, .45), r.uniform(-.2, .2), 0)) * (0 < i < n) for i in range(n + 1)]
            for q0, q1 in zip(pts, pts[1:]):
                capsula(q0, q1, gr * .5, '#F2FDFF', 'luz', g); o = capsula(q0, q1, gr, '#45CFFF', 'luz', g); o.scale = (1.0, 1.0, 1.0); o.location.y += .12
            return pts
        tr = risco((r.uniform(-2, 2), 0, topo), (0, 0, 0), 17, grosso)
        for i in range(ramos): q = tr[3 + i * 3]; risco(q, q + Vector((r.choice((-1, 1)) * r.uniform(1.4, 2.8), 0, -r.uniform(1.5, 3))), 5, grosso * .45)
        return g
    raios = [(raio_(-3.4, 14, 3, 3, .13), ap + .12, .22), (raio_(4.6, 15, 9, 3, .15), ap + .42, .24), (raio_(-.6, 12, 12, 3, .16), ap + .74, .26), (raio_(-.2, .3, 7, 4, .2, 26.), fim_ + .05, 9)]
    for g, em, dura in raios: a_cada_quadro(lambda t, g=g, em=em, dura=dura: setattr(g.location, 'z', 0 if em <= t < em + dura else -60))
    def anel(em, cor, ate, z=.06, esp=.05):
        n = 72; o = malha([(math.cos(i / n * math.tau) * q, math.sin(i / n * math.tau) * q, 0) for q in (1 - esp, 1) for i in range(n)], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], cor, 'luz', traco=False); o.location = (-.2, -.6, -9)
        a_cada_quadro(lambda t: (setattr(o, 'scale', [max(.01, ate * (1 - (1 - min(1, max(0, (t - em) / .7))) ** 2))] * 2 + [1]), setattr(o.location, 'z', z if em < t < em + .7 else -9)))
    for k in range(3): anel(ap + .1 + k * .3, '#BDF3FF', 6.5, .05 + k * .01); anel(ap + .16 + k * .3, '#45CFFF', 5.8, .05 + k * .01, .025)
    for k in range(3): anel(fim_ + .05 + k * .18, '#DDF9FF', 17, .3, .05)
r = random.Random(2)
for i in range(26):  # pedrinhas e paes que sobem
    d, an = r.uniform(.8, 3.4), r.uniform(-.5, math.pi + .5) if i % 5 else r.uniform(-.5, 1.7)
    o = pao((0, 0, -5), .11, None, i % 2 == 0) if i % 5 == 0 else caixa((0, 0, -5), (r.uniform(.06, .17),) * 3, '#CDB88F', None, canto=.02)
    a_cada_quadro(lambda t, o=o, d=d, an=an, s=r.uniform(.6, 1.9), g=r.uniform(-3, 3): (setattr(o, 'location', (-.2 + math.cos(an) * d, -.2 + math.sin(an) * d, .05 + s * 1.5 * suave((t - ap) / 1.2) if t > ap else -5)), setattr(o, 'rotation_euler', (g * t, g * t * .7, 0))))


@a_cada_quadro
def clima(t):
    dia.hide_render, raiva.hide_render = t >= ap, t < ap
    _vento[0] = 0 if t < ap else -.9 + .25 * math.sin(t * 23)
    if t < ap: v.raiz.rotation_euler[2] = math.radians(152)
    c.raiz.location.x += .018 * math.sin(t * 60) if t < ap else 0
    if t >= ap:
        v.raiz.location.z = .28 * suave((t - ap - .1) / .7); c.raiz.location = (2.6, 2.6, 0); a.raiz.location.x = -2.6
        v.cabeca.rotation_euler = (math.radians(-4), 0, math.radians(2 * math.sin(t * 9)))


for nome in ('mundo', 'cobrador', 'voce', 'avo'): sem_cor(nome, [(0, 1 if nome != 'avo' else 0), (ap, 1 if nome != 'avo' else 0), (ap + .01, 0)])
clarao(ap, .4, '#DDF6FF'); clarao(fim_, .3, '#ffffff', .85)
camera((-.35, -2.7, 1.3), (.85, -.25, 2.0), 32)
corte(0, (-.35, -2.7, 1.25), (.85, -.25, 1.98), 33, ate_pos=(-.2, -2.35, 1.25), ate_lente=38)
corte(ap, (-.55, -3.5, .3), (-.2, -.5, 1.05), 27, ate_pos=(-.4, -2.8, .35), ate_alvo=(-.2, -.5, 1.25), fim=fim_)
corte(fim_, (.25, -5.6, .55), (-.1, 0, 2.15), 25, ate_pos=(.45, -7.6, .7), jeito='linear')
