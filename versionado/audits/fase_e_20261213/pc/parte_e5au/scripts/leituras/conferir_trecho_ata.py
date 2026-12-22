"""Confere o trecho do art. 5º nas 3 versões da ata (texto extraído por pypdf; o 1087964 e o 1091281 saem com mapa de fonte trocado, então compara também sem acentos e espaços)."""
import sys, re, unicodedata
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
T = Path(sys.argv[1])
TRECHO = ("Artigo 5º Com o aporte de capital realizado o capital social da Companhia passa a ser de R$ 4.665.090.000,00 (quatro bilhões, seiscentos e sessenta e cinco milhões e noventa mil reais), "
          "dividido em 116.574.000 (cento e dezesseis milhões quinhentas e setenta e quatro mil) ações ordinárias e 116.574.000 (cento e dezesseis milhões, quinhentos e setenta e quatro mil) ações "
          "preferenciais, todas sob a forma nominativa e totalmente integralizadas.")
def so_ascii(s): return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode())
def esqueleto(s): return re.sub(r'[^a-z0-9]', '', s.lower())   # tira tudo que não é letra/dígito ASCII, inclusive os caracteres trocados
for p in ('1087964', '1091281', '1154367'):
    t = (T / f'{p}.txt').read_text(encoding='utf-8')
    lit = re.sub(r'\s+', ' ', TRECHO) in re.sub(r'\s+', ' ', t)
    sk = esqueleto(TRECHO); tk = esqueleto(t)
    # no texto trocado, as letras acentuadas viram outros símbolos: compara removendo também as letras acentuadas do trecho
    sk2 = re.sub(r'[^a-z0-9]', '', re.sub(r'[à-ÿ]', '', TRECHO.lower()))
    print(p, '| literal:', lit, '| sem acentos e espaços:', sk2 in tk, '| ocorrências de 116.574.000:', t.count('116.574.000'))
