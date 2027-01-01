cenario()
f = max(p['ate'] for p in palavras) + .12
chute, pb, olho_ = f, f + .95, f + 2.15
a = avo((-1.15, .1, 0), virado=22).gesto('segura').expressao([(0, 'triste'), (chute, 'medo'), (pb, 'triste')]).olhar([(0, (.45, .35)), (pb, (0, -.6))]).falar()
v = voce((-2.05, .75, 0), virado=25, rosto=dict(iris='#1D2233', corado='#DE7A5A', olhos_com_cor=True)).expressao([(0, 'neutro'), (pb, 'neutro'), (olho_ + .45, 'bravo')]).olhar([(0, (.6, .25)), (pb, (0, 0))])
v.rosto.acender([(olho_ + .4, 0), (olho_ + .75, 1)], '#35D9FF')
v.rosto.semente = .6
c = cobrador((1.0, -.25, 0), virado=-42).expressao('desconfiado').olhar((-.5, -.5)).gesto('cintura')
b = ponto((-.93, -.42, .7)); ct = cesta((0, 0, 0), b, 5, .74)


@a_cada_quadro
def joga(t):
    k = t - chute - .3
    a.raiz.location.z = -.46 * suave((t - chute - .5) / .35) if t < pb else -.46
    if t < pb: 
        a.raiz.location.x += -.12 * suave((t - chute - .3) / .3)
    else:
        a.raiz.location.x, a.raiz.location.y = -.35, .3
        a.raiz.rotation_euler[2] = math.radians(-14)
        a.cabeca.rotation_euler = (math.radians(16 + 1.5 * math.sin(t * 2)), 0, 0)
        v.raiz.location = (-1.75, -1.25, 0); v.raiz.rotation_euler[2] = math.radians(160)
    if t >= olho_: v.raiz.location = (0, -6, 0); v.raiz.rotation_euler[2] = 0; v.cabeca.rotation_euler = (math.radians(9 * (1 - suave((t - olho_) / .5))), 0, 0)
    if k > 0:
        b.location = (-.93 - .75 * k, -.42 - 1.5 * k, max(.33, .7 + 2.4 * k - 5.2 * k * k)); b.rotation_euler = (min(2.1, 4.2 * k), min(1.7, 3 * k), 0)


# os paes voam em direcao a camera
r = random.Random(4)
for i in range(11):
    g = pao((0, 0, -5), r.uniform(.11, .15), None, i % 3 == 0)
    d = (r.uniform(-1.6, 1.3), r.uniform(-1.5, -.3), r.uniform(1.6, 3.4)); gira = [r.uniform(-9, 9) for _ in range(3)]
    def voa(t, g=g, d=d, gira=gira):
        k = t - chute - .3
        if k < 0: g.location.z = -5; return
        z = .9 + d[2] * k - 5.5 * k * k; kk = k
        if z < .1: kk = (d[2] + math.sqrt(d[2] ** 2 + 4 * 5.5 * .8)) / 11; z = .1
        g.location = (-.9 + d[0] * kk, -.45 + d[1] * kk, z); g.rotation_euler = [x * kk for x in gira] if z > .1 else (0, 0, gira[2])
    a_cada_quadro(voa)
# a bota
with grupo('cobrador'):
    j = ponto((.72, -.52, .92)); capsula((0, 0, .0), (0, 0, -.75), .13, '#2B2A3A', None, j, raio2=.1)
    capsula((0, 0, -.62), (0, 0, -1.02), .125, '#17141C', 'liso', j); esfera((-.1, 0, -1.08), (.24, .11, .1), '#17141C', 'liso', j); torno([(.13, -.68), (.15, -.66), (.15, -.6), (.13, -.58)], (0, 0, 0), '#E9B94A', 'liso', j)
a_cada_quadro(lambda t: (setattr(j, 'rotation_euler', (0, math.radians(entre([(chute, -50), (chute + .14, -58), (chute + .32, 84), (chute + .7, 66)], t)), 0)), setattr(j.location, 'z', .92 if chute <= t < pb else -9)))
for nome in ('mundo', 'cobrador', 'voce'): sem_cor(nome, [(pb, 0), (pb + .12, 1)])
with grupo('avo'):  # lagrimas
    for l in (-1, 1):
        g = esfera((0, 0, 0), (.02, .012, .032), '#DFF4FF', 'liso', a.cabeca)
        a_cada_quadro(lambda t, g=g, l=l: (setattr(g, 'hide_render', t < pb + .25), setattr(g, 'location', a.rosto._na_pele(l * .2, -.15 - .17 * ((t * 1.1 + (l > 0) * .4) % 1), .004))))
corte(0, (-.55, -3.0, 1.36), (-1.4, .2, 1.24), 34, ate_pos=(-.7, -2.7, 1.36), fim=chute)
corte(chute, (-1.35, -3.6, .42), (-.45, -.3, .95), 24, ate_pos=(-1.27, -3.4, .4))
corte(pb, (-1.05, -4.5, 1.5), (-.15, .3, .98), 33, ate_pos=(-.85, -3.7, 1.3), fim=olho_)
corte(olho_, (0, -8.0, 1.10), (0, -6, 1.14), 36, ate_pos=(0, -7.3, 1.12), ate_alvo=(0, -6, 1.12), ate_lente=56)
