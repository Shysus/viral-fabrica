"""Rode com: /opt/fabrica/bin/python -m unittest discover -s testes"""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['FABRICA_TRABALHO'] = tempfile.mkdtemp()
import numpy as np  # noqa: E402

from fabrica import legendas, receita, trilha, voz  # noqa: E402
from fabrica.base import Erro  # noqa: E402
from fabrica.cenas import Cena  # noqa: E402

BASE = {'formato': 'short', 'cenas': [{'fala': 'Um polvo muda de cor.', 'visual': {'tipo': 'titulo', 'texto': 'Polvo'}}, {'fala': 'Em menos de um segundo.', 'visual': {'tipo': 'numero', 'valor': 1}}]}
nova = lambda **x: {**json.loads(json.dumps(BASE)), **x}  # noqa: E731


class Testes(unittest.TestCase):
    def recusa(self, trecho, r):
        with self.assertRaises(Erro) as e:
            receita.conferir(r)
        self.assertIn(trecho, str(e.exception))

    def test_receita_completa_o_que_falta(self):
        r = receita.conferir(nova())
        self.assertEqual((r['voz'], r['estilo']['legenda'], r['musica']['clima']), ('pm_alex', 'palavra', 'calmo'))

    def test_receita_explica_os_erros(self):
        self.recusa('formato', {})
        self.recusa('nao fala', nova(voz='af_heart'))
        self.recusa('some no fundo', nova(estilo={'texto': '#222222', 'fundo': '#111111'}))
        self.recusa('cena 1: falta "texto"', nova(cenas=[{'fala': 'a', 'visual': {'tipo': 'titulo'}}, BASE['cenas'][1]]))
        self.recusa('divida', nova(cenas=[{'fala': 'a ' * 90, 'visual': {'tipo': 'titulo', 'texto': 'x'}}, BASE['cenas'][1]]))

    def test_pronuncia_nao_aparece_na_legenda(self):
        dito, troca = voz.separar('O [SETI|séti] ouviu [Jerry Ehman|djéri êman].')
        self.assertEqual(voz.escrito('O [SETI|séti] ouviu.'), 'O SETI ouviu.')
        self.assertEqual(len(dito.split()), 4)
        self.assertIn('Jerry Ehman', troca.values())

    def test_legenda_separa_frases_e_nao_volta_no_tempo(self):
        ps = 'Este é um teste de legenda com uma frase bem comprida que precisa ser dividida em duas partes parecidas. Outra frase.'.split()
        linha = [{'inicio': 0, 'dur': 12, 'palavras': [{'p': p, 'de': i * .5, 'ate': i * .5 + .4} for i, p in enumerate(ps)]}]
        blocos = legendas.srt(linha).strip().split('\n\n')
        self.assertTrue(blocos[-1].endswith('Outra frase.'))
        self.assertTrue(all(len(x) <= 46 for b in blocos for x in b.split('\n')[2:]))
        tempos = [b.split('\n')[1].split(' --> ') for b in blocos]
        self.assertTrue(all(a < b for a, b in tempos) and all(x[1] <= y[0] for x, y in zip(tempos, tempos[1:])))

    def test_musica_tem_o_tamanho_pedido_e_nao_estoura(self):
        a, b = trilha.musica('misterio', 5, 'a'), trilha.musica('misterio', 5, 'b')
        self.assertEqual(a.shape, (240000, 2))
        self.assertLessEqual(np.abs(a).max(), 1)
        self.assertGreater(np.abs(a - b).mean(), .01)

    def test_todos_os_tipos_de_cena_desenham_nos_dois_formatos(self):
        visuais = [{'tipo': 'titulo', 'texto': 'Um título bem comprido para caber'}, {'tipo': 'numero', 'valor': 1234567.8, 'casas': 1, 'rotulo': 'x'}, {'tipo': 'lista', 'itens': ['a', 'b' * 200]},
                   {'tipo': 'barras', 'itens': [{'nome': 'a', 'valor': 0}, {'nome': 'b', 'valor': 3}]}, {'tipo': 'linha', 'pontos': [['2000', 1], ['2001', -4], ['2002', 3]]},
                   {'tipo': 'comparacao', 'esquerda': {'titulo': 'a'}, 'direita': {'titulo': 'b', 'itens': ['x']}}, {'tipo': 'citacao', 'texto': 'x'}, {'tipo': 'tempo', 'eventos': [{'data': '1', 'texto': 'a'}, {'data': '2', 'texto': 'b'}]},
                   {'tipo': 'desenho', 'camadas': [{'svg': '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="red"/></svg>'}]}]
        for formato, tam in (('longo', (1080, 1920, 3)), ('short', (1920, 1080, 3))):
            e = receita.conferir(nova(formato=formato))['estilo']
            for v in visuais:
                c = Cena({'visual': v}, e, formato, [{'p': 'oi', 'de': .1, 'ate': .5}], 3., 0)
                q0, q1 = c.quadro(0), c.quadro(2.9)
                self.assertEqual(q1.shape, tam, v['tipo'])
                self.assertGreater(np.abs(q1.astype(int) - q0).mean(), 0, v['tipo'])

    def test_copia_da_edicao_conta_cortes_e_desenha_os_estilos(self):
        import cv2
        from fabrica.base import TRABALHO
        (TRABALHO / 'midia').mkdir(exist_ok=True)
        cv2.imwrite(str(TRABALHO / 'midia' / 'f1.jpg'), cv2.resize(np.random.default_rng(1).integers(0, 255, (3, 5, 3), np.uint8), (500, 300), interpolation=cv2.INTER_NEAREST))
        r = receita.conferir(nova(estilo={'legenda': 'frase', 'legenda_fundo': '#000000', 'texto_fundo': '#C8102E', 'texto_posicao': 'centro', 'texto_caixa': 'alta'}, cenas=[
            {'fala': 'Um polvo.', 'texto': 'Quatro', 'visual': {'tipo': 'midia', 'midia': 'f1', 'pulos': 4}}, {'fala': 'Dois.', 'visual': {'tipo': 'midia', 'midias': ['f1', 'f1']}}, BASE['cenas'][0]]))
        self.assertEqual(receita.cortes(r), 7)
        c = Cena(r['cenas'][0], r['estilo'], 'short', [{'p': 'Um', 'de': .1, 'ate': .4}, {'p': 'polvo.', 'de': .5, 'ate': 1}], 4., 0)
        q = [c.quadro(t) for t in (.99, 1.01, 1.99, 2.01)]
        parado, corte = np.abs(q[1].astype(int) - q[2]).mean(), np.abs(q[0].astype(int) - q[1]).mean()
        self.assertGreater(corte, parado * 1.3)
        self.recusa('legenda some', nova(estilo={'legenda_fundo': '#FFFFFF'}))
        self.recusa('texto_posicao', nova(estilo={'texto_posicao': 'lado'}))

    def test_thumbnail_precisa_seguir_o_modelo(self):
        from fabrica.__main__ import segue_modelo
        from fabrica.base import TRABALHO
        a = TRABALHO / 'modelo-thumb.svg'
        a.write_text('<svg><rect fill="#0A1026"/><text font-family="Anton, sans-serif" fill="#FF5A48">A</text></svg>')
        segue_modelo('<svg><rect fill="#0a1026"/><text style="font-family: Anton" fill="#ff5a48">B</text></svg>')
        with self.assertRaises(Erro) as e:
            segue_modelo('<svg><rect fill="#123456"/><text font-family="Sora">B</text></svg>')
        self.assertIn('anton', str(e.exception))
        self.assertIn('2 cores', str(e.exception))
        a.unlink()

    def test_quando_precisa_estar_na_fala(self):
        e = receita.conferir(nova())['estilo']
        with self.assertRaises(Erro):
            Cena({'visual': {'tipo': 'lista', 'itens': [{'texto': 'a', 'quando': 'baleia'}]}}, e, 'short', [{'p': 'polvo', 'de': 0, 'ate': 1}], 3., 0)


if __name__ == '__main__':
    unittest.main()
