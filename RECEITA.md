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
| `desenho` | `camadas: [{ "svg", "entrada", "quando", "movimento", "profundidade", "giro" }]` até 8, de trás para a frente |

Todo visual que não é `midia` aceita `fundo`: um fundo_tipo, ou `{ "midia": "f456" }` para uma imagem escurecida atrás.

**desenho.** Cada camada é um SVG do quadro inteiro: `viewBox="0 0 1920 1080"` no longo, `0 0 1080 1920` no Short. A primeira costuma ser o cenário; as da frente andam mais. `entrada`: surge, sobe, desce, esquerda, direita, cresce, cortina, fixo. `movimento`: aproxima, afasta, esquerda, direita, sobe, desce. Formas cheias, poucas cores da paleta, volume com 2 ou 3 tons e degradês, detalhes que contam a história. `{{midia:f456}}` dentro de um `<image href="...">` usa uma foto baixada.

**Área livre.** No Short, os 38% de baixo e a faixa direita são da legenda e dos botões do YouTube: ponha o importante acima. No longo, `texto` fica embaixo à esquerda.
