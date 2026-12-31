cenario()
a = avo((-1.15, .1, 0), virado=38).gesto('segura').expressao([(0, 'feliz'), (quando('imposto', 1.), 'surpreso')]).olhar((.5, .3))
with grupo('mundo'): cesta((0, -.5, .06), a.tronco, 5, .78)
v = voce((-2.5, .9, 0), virado=30, rosto=dict(iris='#4A5C8C', corado='#DE7A5A')).olhar((.6, .1)).gesto('explica')
c = cobrador((1.0, -.25, 0), virado=-42).expressao('desconfiado').olhar((-.5, -.5)).gesto('cintura').falar()
q = quando('cadê', .7) - .05
for i, (x, y, g) in enumerate([(-3.6, -3.1, 170), (-2.5, -3.9, 200), (2.9, -3.0, 150), (4.0, -2.2, 130), (-4.7, -2.0, 215), (3.4, -4.2, 170)]): gente(x, y, g, 31 + i)
corte(0, (1.0, -10.6, 4.9), (.05, 1.6, 1.35), 36, ate_pos=(-.2, -8.0, 2.9), ate_alvo=(0, 1.0, 1.6), fim=1.1)
corte(q, (-.45, -2.75, .95), (.92, -.2, 1.92), 30, ate_pos=(-.3, -2.5, .95))
