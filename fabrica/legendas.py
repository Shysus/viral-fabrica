"""Legenda em SRT, com o tempo real de cada palavra."""


def _hora(t):
    ms = max(0, round(t * 1000))
    return f'{ms // 3_600_000:02}:{ms // 60_000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}'


def srt(linha, largura=42):
    ps = [{'p': p['p'], 'de': p['de'] + l['inicio'], 'ate': p['ate'] + l['inicio']} for l in linha for p in l['palavras']]
    # Uma frase nunca divide a legenda com o comeco da outra, a nao ser que seja bem curta. Frase longa vira partes parecidas.
    frases, atual = [], []
    for i, p in enumerate(ps):
        atual.append(p)
        if p['p'][-1] in '.!?…' or i + 1 == len(ps) or ps[i + 1]['de'] - p['ate'] > .8:
            frases.append(atual)
            atual = []
    letras = lambda b: sum(len(x['p']) + 1 for x in b)  # noqa: E731
    blocos = []
    for f in frases:
        partes = max(1, -(-letras(f) // (largura * 2 - 8)), -(-int((f[-1]['ate'] - f[0]['de']) * 10) // 65))
        alvo, bloco = letras(f) / partes, []
        for i, p in enumerate(f):
            bloco.append(p)
            resto = letras(f[i + 1:])
            if resto and (letras(bloco) >= alvo or (p['p'][-1] in ',;:' and letras(bloco) >= alvo * .7)) and resto > 8:
                blocos.append(bloco)
                bloco = []
        blocos.append(bloco)
    saida = []
    for i, b in enumerate(blocos):
        fim = min(b[-1]['ate'] + .25, blocos[i + 1][0]['de'] - .02 if i + 1 < len(blocos) else 1e9)
        linhas, tam = [''], 0
        for p in b:  # Duas linhas parecidas leem melhor do que uma cheia e um resto.
            total = sum(len(x['p']) + 1 for x in b)
            if len(linhas) == 1 and total > largura and tam and tam + len(p['p']) / 2 > total / 2:
                linhas.append('')
            linhas[-1] += (' ' if linhas[-1] else '') + p['p']
            tam += len(p['p']) + 1
        saida.append(f'{i + 1}\n{_hora(b[0]["de"])} --> {_hora(max(fim, b[0]["de"] + .4))}\n' + '\n'.join(linhas) + '\n')
    return '\n'.join(saida)
