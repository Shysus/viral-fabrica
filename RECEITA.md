# Receita do vídeo

`trabalho/receita.json`. A fala manda no tempo: cada cena dura o que a voz durar.

```json
{
  "formato": "longo", "idioma": "pt", "voz": "pm_alex", "velocidade": 1.0, "sintetico": false,
  "estilo": { "fundo": "#0B1020", "texto": "#F4F1E8", "destaque": "#FFB400", "apoio": "#2B4C7E", "fonte_titulo": "Anton", "fonte_texto": "Archivo", "fonte_legenda": "Archivo",
              "fundo_tipo": "luz", "filtro": "natural", "grao": true, "vinheta": true, "legenda": "nenhuma" },
  "musica": { "clima": "misterio", "volume": 0.5 },
  "cenas": [
    { "fala": "Em 1977, um radiotelescópio captou um sinal de 72 segundos.", "nota": "contador grande sobre o céu",
      "visual": { "tipo": "numero", "valor": 72, "sufixo": " s", "rotulo": "foi quanto durou o sinal", "quando": "72" },
      "sons": [{ "efeito": "impacto", "em": 0.1 }], "transicao": "corte" }
  ]
}
```

**Vozes.** pt: `pm_alex` (masculina), `pf_dora` (feminina), `pm_santa` (grave). en: `am_michael`, `af_heart`, `af_bella`, `am_fenrir`, `am_puck`, `bm_george`, `bf_emma`. es: `em_alex`, `ef_dora`, `em_santa`. fr: `ff_siwis`. it: `im_nicola`, `if_sara`. hi: `hm_omega`, `hf_alpha`, `hf_beta`, `hm_psi`. Para diálogo, uma cena pode ter a própria `"voz"`.

**Vozes do Google.** Só quando `pegar` disser que estão disponíveis; aí, prefira uma delas, porque soam bem mais naturais e falam qualquer idioma. Femininas: `gg_achernar` (suave), `gg_aoede` (descontraida), `gg_autonoe` (brilhante), `gg_callirrhoe` (tranquila), `gg_despina` (macia), `gg_erinome` (clara), `gg_gacrux` (madura), `gg_kore` (firme), `gg_laomedeia` (animada), `gg_leda` (jovem), `gg_pulcherrima` (expressiva), `gg_sulafat` (calorosa), `gg_vindemiatrix` (gentil), `gg_zephyr` (viva). Masculinas: `gg_achird` (amigavel), `gg_algenib` (rouca), `gg_algieba` (macia), `gg_alnilam` (firme), `gg_charon` (informativa), `gg_enceladus` (sussurrada), `gg_fenrir` (empolgada), `gg_iapetus` (clara), `gg_orus` (firme), `gg_puck` (animada), `gg_rasalgethi` (informativa), `gg_sadachbia` (viva), `gg_sadaltager` (de quem entende), `gg_schedar` (equilibrada), `gg_umbriel` (tranquila), `gg_zubenelgenubi` (casual). `"direcao"` na receita ou na cena diz como interpretar, em uma frase: `"direcao": "curiosa, como quem conta um segredo, sem pressa"`. Se o dono escolheu a voz, ela é a principal. No automático, escolha pelo tom do canal e pela referência, e mantenha a mesma nos próximos vídeos.
A cota grátis é de poucos pedidos por dia, então: a prévia usa a voz da fábrica, e a do Google só é pedida no `montar`, com várias cenas em cada pedido. Feche o texto antes de montar, use no máximo 3 vozes por vídeo e evite uma `direcao` diferente para cada cena: cada par de voz e direção é um pedido a mais. Se a cota acabar, o próprio `montar` resolve: segue com a voz da fábrica ou manda parar, como o dono escolheu.

**Fontes.** Anton, Bebas Neue, Archivo, Oswald, Playfair Display, Cormorant Garamond, Space Grotesk, Sora, Bricolage Grotesque, Baloo 2, Manrope.

**fundo_tipo:** luz, grade, pontos, papel, liso. **filtro** (imagens): natural, frio, quente, pb, duotom, noite. **legenda:** `palavra` (uma a uma; padrão no Short), `frase` (a frase inteira, parada) ou `nenhuma` (padrão no longo; a legenda do próprio YouTube vai sempre). Com `legenda_posicao` (baixo, meio), `legenda_cor`, `legenda_fundo` (cor da faixa, ou nada) e `legenda_maiuscula`.

**Letreiros** (`texto` das cenas): `texto_posicao` (cima, centro, baixo), `texto_alinhar` (esquerda, centro), `texto_fundo` (cor da faixa atrás), `texto_caixa` (normal, alta), `texto_entrada` (surge, sobe, desce, esquerda, direita, cresce, cortina, fixo). Tudo isso fica em `estilo` e vale para o vídeo inteiro.

**musica.clima:** calmo, curioso, misterio, tensao, energia, epico, nenhuma. A música é criada na hora, sem direito autoral de ninguém, e abaixa quando há voz.

**Cada cena:** `fala` (até 75 palavras) ou `dur` em segundos; `pausa` depois da fala (0.3); `texto` por cima da imagem (`"Quase ninguém viu"` ou `{ "texto": "...", "destaque": "ninguém", "quando": "palavra" }`); `transicao` corte, fusao, empurra, clarao, escuro, zoom, sopro (use corte na maioria); `sons` impacto, sopro, toque, sobe, digital; `nota` descreve a cena para o dono.

**Pronúncia.** Siglas e nomes estrangeiros: `[SETI|séti]` mostra SETI na legenda e fala "séti". Números podem ficar em algarismos.

**quando** diz a hora de entrar: uma palavra que está na `fala` daquela cena, ou os segundos. Sem ele, a fábrica distribui.

**Ritmo.** Conta como corte cada cena, cada item de `midias` e cada um dos `pulos`. Para um corte a cada 2 s em uma fala de 8 s: quatro `midias`, ou uma com `pulos: 4`.

| visual.tipo | campos |
|---|---|
| `midia` | `midias: ["v123", "f456"]` ou `midia`, `movimento` (aproxima, afasta, esquerda, direita, parado), `filtro`, `inicio` em segundos, `pulos` (até 12: troca de enquadramento dentro da cena, para edição rápida) |
| `titulo` | `texto`, `destaque`, `apoio`, `alinhar` (esquerda, centro) |
| `numero` | `valor` (só o número), `prefixo`, `sufixo`, `casas`, `rotulo`, `ano: true` para anos |
| `lista` | `titulo`, `itens: [{ "texto", "quando", "destaque" }]` até 6, `numerada` |
| `barras` | `titulo`, `itens: [{ "nome", "valor", "destaque": true }]` 2 a 7, `prefixo`, `sufixo`, `fonte` |
| `linha` | `titulo`, `pontos: [["2010", 42], ...]`, `prefixo`, `sufixo`, `fonte` |
| `comparacao` | `titulo`, `esquerda: { "titulo", "itens" }`, `direita` |
| `citacao` | `texto`, `autor`, `destaque` (só frase real, com autor conferido) |
| `tempo` | `titulo`, `eventos: [{ "data", "texto", "quando" }]` 2 a 5 |
| `cena3d` | `arquivo: "cena1.py"`, `quadros`, `qualidade`. Animação 3D: veja abaixo |
| `cena2d` | `arquivo: "cena1.py"`, `quadros`, `pixel`. Animação 2D: veja abaixo |
| `desenho` | `camadas: [{ "svg", "entrada", "quando", "movimento", "profundidade", "giro" }]` até 8, de trás para a frente |

Todo visual que não é `midia` aceita `fundo`: um fundo_tipo, ou `{ "midia": "f456" }` para uma imagem escurecida atrás.

**desenho.** Cada camada é um SVG do quadro inteiro: `viewBox="0 0 1920 1080"` no longo, `0 0 1080 1920` no Short. A primeira costuma ser o cenário; as da frente andam mais. `entrada`: surge, sobe, desce, esquerda, direita, cresce, cortina, fixo. `movimento`: aproxima, afasta, esquerda, direita, sobe, desce. Formas cheias, poucas cores da paleta, volume com 2 ou 3 tons e degradês, detalhes que contam a história. `{{midia:f456}}` dentro de um `<image href="...">` usa uma foto baixada.

**Área livre.** No Short, os 38% de baixo e a faixa direita são da legenda e dos botões do YouTube: ponha o importante acima. No longo, `texto` fica embaixo à esquerda.

# Cenas animadas

O código fica em arquivos ao lado da receita: um por cena, mais um de elenco para todas. Na receita: `"mundo3d": "mundo3d.py"` ou `"mundo2d": "mundo2d.py"`, e na cena `"visual": { "tipo": "cena3d", "arquivo": "cena1.py" }`. Legenda, `texto`, `sons`, `transicao` e vozes funcionam por cima, como em qualquer cena. `"animacao": { "quadros": 24, "qualidade": "normal" }` vale para o vídeo todo: `quadros` por segundo: 8, 10, 12, 15, 24, 30 ou 35; `qualidade` rapida, normal, alta (só 3D). **Não escreva `quadros` em animação 3D comum:** com o PC do dono ligado ela sai em 1920x1080 e 30 por segundo, e na nuvem no que couber no tempo. Escreva só quando o estilo pede movimento aos trancos (`12`, na massinha).

Em todo código de cena existem `dur` (segundos da cena), `palavras`, `cores` (fundo, texto, destaque, apoio) e `quando('palavra')`, o segundo em que ela é dita. Amarre a ação à fala com `quando`. Diálogo: uma cena por fala, com `"voz"` própria, e só quem fala recebe `.falar()`.

**Direção.** Comece a cena com algo já acontecendo. Todo personagem tem uma ação e uma expressão que muda com a fala. Exagere: surpresa grande, queda, pulo, objeto que voa. Um close na reação vale mais que um plano aberto parado. No Short, o rosto fica no terço de cima ou no meio, porque a legenda ocupa a altura de 70%.

## cena3d

Medidas em metros: x para a direita, y para o fundo, z para cima. A câmera fica em y negativo. Um adulto tem 2,3 de altura. O código monta tudo uma vez; os movimentos são listas `[(segundo, valor), ...]`.

```python
# mundo3d.py
visual('boneco')            # boneco, massinha, cartoon, anime, lowpoly, realista
def ana(pos=(0, 0, 0), **k):
    return Personagem(pos, pele='#E8A87C', cabelo='#5A2D1A', penteado='longo', roupa='#F2B632', calca='#3B5BA5', altura=2.1, cabeca=1.15, **k)
# cena1.py
luz('tarde'); chao('#8CC56A'); arvore((-3, 3, 0)); casa((2, 6, 0))
a = ana().ir([(0, (-3, 0)), (1.4, (0, 0))]).falar(1.4).expressao([(0, 'feliz'), (quando('sumiu'), 'surpreso')]).gesto([(1.4, 'explica')])
camera((0, -6, 1.7), (0, 0, 1.3), 45)
corte(quando('sumiu') - .1, (0.3, -2.4, 1.9), (0, 0, 1.8), 45, ate_pos=(0, -1.9, 1.9))
```

- **`Personagem(pos, pele, cabelo, penteado, roupa, calca, sapato, corpo, altura, cabeca, virado, manga, saia, detalhe, acessorios, rosto)`** penteado: curto, topete, espetado, franja, longo, coque, rabo, chanel, cacheado, careca. corpo: normal, gordo, magro, forte, crianca, palito. `cabeca` 0.7 (quase real) a 1.6 (cabeçudo). acessorios: oculos, bone, chapeu, coroa, barba, gravata, capa. `rosto` é um dicionário com as opções de `Rosto`. Roupa e chapéu: `pai=a.tronco`, `pai=a.cabeca`. Objeto na mão: `segurar`, explicado em **Mãos e peso**.
  - `.ir([(t, (x, y))])` anda ou corre pela velocidade; `.falar(de, ate)`; `.expressao(...)`: neutro, feliz, triste, bravo, surpreso, medo, desconfiado, cansado, animado, nojo, dormindo; `.gesto(...)`: parado, acena, aponta, aponta_lado, aponta_cima, abertos, cintura, pensa, comemora, segura, explica, cabeca, cruza, desanima; `.olhar([(t, (1, 0))])`; `.virar([(t, graus)])`; `.pular(t1, t2)`; `.sentar(altura)`.
  - `.agachar([(t, 0 a 1)])` dobra os joelhos para pegar algo no chão; `.encarar([(t, alvo)])` faz a cabeça e os olhos seguirem um objeto, um ponto ou outra pessoa (None solta). Use em toda cena: quem conversa olha para o outro, e todos olham para o que importa.
- **Mãos e peso. Regra sem exceção: nada flutua.** Todo objeto está em uma mão (`segurar`), apoiado em algo (`pousar`) ou caindo (`soltar`). Nunca mova com `mover` algo que alguém deveria estar carregando.
  - `segurar(objeto, pessoa, 'd' ou 'e', de=segundo, jeito, no=(x, y, z), giro=, raio=)` prende e fecha os dedos. `'d'` é a direita da tela com a pessoa de frente. jeito: `segura` (cabo, garrafa, espada), `copo` (coisa redonda), `pinca` (lápis, chave, flor). `no` é o ponto do objeto que fica na mão; modele objetos compridos em pé, no eixo z, com a ponta para baixo. Outro `segurar` passa de uma mão para outra, e a primeira se abre sozinha.
  - `a.alcancar('d', [(0, None), (1.2, ponto), (2.4, None)])` leva a mão até um lugar, e o braço dobra certo. O braço tem uns 30% da altura da pessoa: se o ponto estiver longe, aproxime a pessoa ou agache. `em(objeto, (x, y, z))` é um alvo que acompanha o objeto. Leve a mão até ele 0,3 s antes do `segurar` e troque o alvo logo depois: a mão que já segura não pode perseguir o próprio objeto.
  - `a.mao('d', 'punho')` ou com lista: relaxada, aberta, punho, segura, copo, pinca, aponta. `a.pulso('d', (dobra, inclina, torce))` gira a mão.
  - `soltar(objeto, t, impulso=(x, y, z), gira=(x, y, z), altura=, meio=, eixo=)`: cai com peso, quica, escorrega e deita. `altura` é do chão ao meio do objeto deitado; `meio` é metade do comprimento e `eixo` o lado comprido; `meio=0` mantém em pé (baú, caixa, chapéu). Serve também para chapéu preso na cabeça que o vento leva. `pousar(objeto, t, pos, giro)` coloca com calma em um lugar.
  - `capa(a, cor, comprimento, vento=)` veste uma capa de tecido simulado. `Pano(pai, beira, comprimento, cor, corpo=[(no, centro, raios)], vento=)` faz ponta de cachecol, bandeira, saia, cortina: preso por uma beirada, balança e não atravessa o corpo. `vento` é um vetor ou uma função de `t`.
  - `rastro(em(lapis, ponta), de, ate, cor, raio)` desenha no ar o risco que uma ponta deixa. `tremor(t, forca)` sacode a câmera quando algo pesado cai.
  - Exemplo conferido, a avó entrega o lápis, o guarda derruba e o menino pega do chão (pessoas a 1,4 m uma da outra):
    - `segurar(lapis, avo, 'd', 0, 'pinca', no=(0, 0, -.13), giro=(180, 0, 0))      # oferece com a ponta virada para ela`
    - `avo.alcancar('d', [(0, (.34, -.6, 1.05)), (3.3, (.2, -.52, 1.0)), (4.4, None)])`
    - `nilo.alcancar('e', [(0, None), (3.1, em(lapis, (0, 0, .09))), (4.15, (-.1, -.7, .9))])`
    - `segurar(lapis, nilo, 'e', 3.9, no=(0, 0, .07), raio=.022, tempo=.4)`
    - `soltar(lapis, .1, impulso=(-.15, -.35, 4.3), gira=(5, -16, 3), altura=.024, meio=.24, eixo=(0, 0, 1))`
    - `nilo.agachar([(.1, 0), (.55, 1), (1.3, 1), (1.85, 0)]).alcancar('d', [(0, None), (.25, em(lapis)), (1.14, (-.3, -1.1, .55))]); segurar(lapis, nilo, 'd', 1.02)`
  - Se a mão estiver a mais de 17 cm do objeto na hora do `segurar`, a cena é recusada, com o segundo e a distância. Não contorne: aproxime a pessoa, agache ou adiante o `alcancar`.
  - Com cabeça grande, braço erguido na frente do corpo tampa o rosto: leve a mão para o lado da cabeça, não para a frente dela. Na prévia, confira toda mão com objeto em um close.
- **`Rosto(objeto, raio=(rx, ry, rz), olho, distancia, altura, pupila, iris, sobrancelha, boca, estilo='grande' ou 'ponto', nariz, cilios)`** põe um rosto vivo em qualquer forma arredondada: fruta, bicho, planeta, eletrodoméstico. Tem `.falar`, `.expressao` e `.olhar`. É a base dos vídeos de objetos falantes.
- **Formas:** `esfera(pos, tam ou (rx, ry, rz), cor)`, `caixa(pos, (x, y, z), cor, canto=)`, `cilindro(pos, raio, altura, cor, topo=)`, `capsula(a, b, raio, cor)`, `torno([(raio, z), ...], pos, cor)` para tudo que é redondo em volta de um eixo, `massa([(x, y, z, raio), ...], cor)` funde bolas em corpos orgânicos, `tubo(pontos, raio, cor)`, `recorte([(x, z), ...], espessura, pos, cor)`, `texto3d('...', pos, tam, cor)`, `malha(pontos, faces, cor)`. Todas aceitam `tipo` (fosco, plastico, massinha, tecido, pele, metal, vidro, madeira, luz) e `pai`. `ponto(pos)` cria um eixo invisível para agrupar. `repetir(objeto, lugares)` faz cópias leves.
- **Movimento:** `mover(o, lista, jeito)`, `girar(o, lista em graus, jeito)`, `escalar(o, lista, jeito)`, `flutuar(o)`; jeito: suave, linear, elastico, degrau. Qualquer outra coisa: `@a_cada_quadro` em uma função que recebe `t`.
- **Mundo:** `luz(clima)`: dia, tarde, noite, nublado, estudio, drama, neon; `ceu(cima, baixo)`, `sol(altura, lado, forca, cor)`, `lampada(pos, forca, cor, tam, alvo)`, `neblina()`, `chao(cor)`, `fundo_infinito(cor)`, `sala(parede, piso, altura=)`, `arvore`, `nuvem`, `montanhas`, `casa`, `predio`, `mesa`, `cadeira`.
- **Câmera:** `camera(pos, alvo, lente, foco=, abertura=)` abre a cena; `corte(t, pos, alvo, lente, ate_pos=, ate_alvo=, ate_lente=)` troca de plano (`alvo` pode ser um objeto ou `em(...)`, que a câmera acompanha). Enquadre pela conta: a altura que aparece é distância x 20 / lente; para um rosto de 1,1 m com a lente 50, fique a 2,9 m, e cada um conta como corte no ritmo; `abertura` 2.8 a 5 desfoca o fundo; `balanco(.02)` é câmera na mão. A lente vale para o lado maior do quadro.
- `bpy` e `math` estão disponíveis: modele, crie materiais e mude o que quiser. Só não renderize nem leia arquivos.
- **Peso:** cada quadro leva de 1 a 4 segundos. Prefira cenários enxutos, bem iluminados, a muitos objetos. Confira na prévia se nada atravessa nada, se o rosto está livre e se a parede cobre o quadro até em cima (no Short, `sala(altura=9)`).

### visual('anime')

Para referência em 3D com cara de desenho japonês: sombra dura em dois tons, contorno fino, olhos grandes pintados, cabelo em mechas grossas, céu e paredes com jeito de pintura. Um exemplo completo, com cenário, elenco e três cenas, está em `exemplos/anime/`. Leia para aprender a técnica e crie outro mundo e outro elenco: nunca reaproveite os de lá.

- `luz_anime(altura, lado, sombra, cor, forca)` ou `luz(clima)`: chame antes de criar os objetos. `sombra` é a cor que tinge tudo que está no escuro.
- `ceu_pintado(cima, baixo, claro, meio, escuro, nuvens, semente)`: nuvens gordas de anime. Para tempestade ou poente, mude as cinco cores.
- `tipo` das formas: `pedra`, `tijolo`, `tabuas`, `reboco`, `palha`, `liso`, `luz`; sem tipo, sai pintado. `telhado(larg, fundo, alto, cor, pai, pos)` cobre de telhas. `malha_cores(pontos, faces, tons)` tem uma cor por ponto.
- `Personagem`: penteado curto, bagunçado, preso, liso, tigela ou careca; `cabeca` 1.2 a 1.5; `rosto=dict(iris=, corado=, olho=, alto=, cilios=, olhos_com_cor=True)`. `a.rosto.acender([(1, 0), (1.3, 1)], cor)` acende os olhos. Vista cada um com peças próprias presas em `a.tronco` e `a.cabeca`.
- **Cor seletiva:** crie com `with grupo('mae'):` e use `sem_cor('mundo', [(1, 0), (1.1, 1)])`. O que não tem grupo é `'mundo'`. Serve para o mundo ficar em preto e branco e só um personagem manter a cor.
- `brilho(.4)` dá halo ao que é muito claro; `clarao(t, dura, cor)` estoura a tela.
- Na nuvem, cada 10 s de Short levam de 20 a 40 minutos, e o longo sai em 960x540 ampliado. Com o PC do dono ligado, tudo sai em tamanho cheio. Um plano a cada 1 s, close nos olhos, câmera baixa e silêncio antes do golpe são a gramática do gênero.

## cena2d

O arquivo define `quadro(t)`, que devolve SVG (sem a etiqueta `<svg>`), em pixels do quadro: 1920x1080 ou 1080x1920, y para baixo. Personagens e listas são criados fora da função.

```python
# mundo2d.py
def leo(x, y, **k): return Boneco(x, y, altura=700, estilo='contorno', cabelo='#5A2D1A', penteado='topete', roupa='#7C4DFF', **k)
# cena1.py
a = leo(200, 940).ir([(0, 200), (1.6, 900)]).falar(1.6).expressao([(0, 'feliz'), (quando('caiu'), 'medo')])
def quadro(t):
    return ceu() + colinas() + casa(1400, 800) + a.desenho(t) + (balao(1000, 160, 'Socorro!') if t > quando('caiu') else '')
def camera(t): return entre([(0, (1, 960, 540)), (dur, (1.15, 900, 600))], t)   # opcional: zoom e centro
```

- **`Boneco(x, y, altura, estilo, pele, cabelo, penteado, roupa, calca, sapato, traco, corpo, cabeca, saia, acessorios, olhos, virado)`** com os pés em (x, y). estilo: plano, contorno, palito, papel. Mesmas ações do 3D (`ir`, `falar`, `expressao`, `gesto`, `olhar`, `pular`, `sentar`), e `a.desenho(t)` dentro de `quadro`. acessorios: oculos, bone, chapeu, coroa, barba, gravata.
- **Formas:** `circulo(x, y, r, cor, traco, grossura, ry=)`, `retangulo(x, y, w, h, cor, raio)`, `forma(d, cor)`, `poligono(pontos, cor)`, `linha(pontos, cor, grossura)`, `mancha(x, y, r, cor)`, `texto(s, x, y, tam, cor, fonte)`, `balao(x, y, frase)`, `foto('f123', x, y, w, h)`, `degrade(nome, de, ate)`. `grupo(conteudo, x, y, giro, escala, eixo, opacidade)` move tudo junto. SVG escrito à mão também vale.
- **Tempo:** `passou(t, de, leva, jeito)` vai de 0 a 1; `entre([(t, valor), ...], t, jeito)`; `voz(t)` é a força da voz agora. jeito: suave, linear, elastico, rapido, degrau.
- **Desenho à mão:** `desenhar(d, p, cor, grossura, preencher=, tremer=)` traça o caminho até `p` (0 a 1), e `mao(*ponta(d, p))` põe a mão com a caneta na ponta. **Colagem:** `sombra_de_papel(conteudo)` e `papel(cor, linhas)`.
- **Cenários:** `ceu`, `colinas`, `nuvem`, `arvore`, `casa`, `predios`, `papel`.
- Para trocar de plano dentro da cena, desenhe outra coisa a partir de um segundo e diga na receita `"pulos": 3`, o total de planos, para o ritmo contar certo.
