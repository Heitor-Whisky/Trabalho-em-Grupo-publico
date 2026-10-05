import json
from pathlib import Path


def patch(path, pairs):
    p = Path(path)
    s = p.read_text("utf8")
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    p.write_text(s, "utf8")


patch("docs/pesquisa/VERSOES.md", [
    ("""| v11 | [v11](../../data/exports/v11_20261004/LEIA_ME_V11.md) (368 companhias) |""",
     """| v11.1 | v11 (o mesmo) | [v11.1](../../data/audits/formacao_v11_1_20261004/preparar_formacao_v11_1.py) | [v11.1](../../data/exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md) | 04/10/2026 |
| v11 | [v11](../../data/exports/v11_20261004/LEIA_ME_V11.md) (368 companhias) |"""),
    ("""Correções posteriores pequenas recebem v11.1, v11.2 e assim por diante. O plano da v11 está em [PLANO_V11.md](PLANO_V11.md).""",
     """Correções posteriores pequenas recebem v11.1, v11.2 e assim por diante. O plano da v11 está em [PLANO_V11.md](PLANO_V11.md).

**v11.1** (04/10/2026): ajustes finais pela auditoria independente da v11 ([revisão v11.1](../../data/audits/revisao_v11_1_20261004/LEIA_ME.md)). O painel contábil é o da v11. A formação v11.1 mudou em três pontos: liga seis sucessões de código na liquidez, retira os papéis de outro emissor da AES Tietê Energia e acrescenta 18 correções de retorno verificadas. A base v11.1 tem 9.199 observações de 306 companhias, com a trava contra a v11 sem diferença sem causa."""),
])

patch("COMECE_AQUI.md", [
    ("""**Base atual: [base didática v11 para Gretl](data/exports/mestrado_didatico_v11_20261004/base_gretl.csv).**""",
     """**Base atual: [base didática v11.1 para Gretl](data/exports/mestrado_didatico_v11_1_20261004/base_gretl.csv).** É a v11 com os ajustes finais da auditoria independente de 04/10/2026 ([LEIA_ME da v11.1](data/exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md), [revisão v11.1](data/audits/revisao_v11_1_20261004/LEIA_ME.md)). São 9.199 observações de 306 companhias, com amostra comum de 9.011 e construção/teste de 4.046/5.153. As mudanças:
- quatro janelas materiais corrigidas ou suspensas (CVCB3, IFCM3, ONCO3, VVEO3);
- triagem de 114 janelas com quebra da série B3;
- seis sucessões de código ligadas na liquidez (Celesc, Suzano, Santos Brasil, Cambuci, Metal Leve, GPA);
- retirada dos papéis de outro emissor da AES Tietê Energia;
- alertas refeitos por instrumento e pela decisão final;
- marcas e cenários das hipóteses contábeis;
- NA no Gretl para os originais não admissíveis.

A v11, descrita a seguir, continua disponível. **Base v11: [base didática v11 para Gretl](data/exports/mestrado_didatico_v11_20261004/base_gretl.csv).**"""),
])

patch("data/audits/README.md", [
    ("""A entrega vigente é a **v11**: painel contábil v11 ([catálogo](../../ENTREGA_FINAL/catalogo.json), [LEIA_ME](../exports/v11_20261004/LEIA_ME_V11.md)), formação v11 e base didática v11 ([LEIA_ME](../exports/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md)).""",
     """A entrega vigente é a **v11.1**: painel contábil v11 ([catálogo](../../ENTREGA_FINAL/catalogo.json), [LEIA_ME](../exports/v11_20261004/LEIA_ME_V11.md)), formação v11.1 e base didática v11.1 ([LEIA_ME](../exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md)), com os ajustes da auditoria independente da v11 ([revisão v11.1](revisao_v11_1_20261004/LEIA_ME.md)). A base v11 continua disponível ([LEIA_ME](../exports/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md))."""),
    ("""| `revisao_v11_20261004` |""",
     """| `revisao_v11_1_20261004` | Resposta à auditoria independente da v11: triagem e temas E16b, E17a, E17b, E17c e E19, com fontes, sha256 e verificação adversarial; correções de retorno v11.1; alertas por instrumento e pela decisão final; marcas das hipóteses contábeis; conciliação do universo de 486; travas v4–v11. [LEIA_ME](revisao_v11_1_20261004/LEIA_ME.md) | Insumos da formação e da base didática v11.1 |
| `formacao_v11_1_20261004` | Formação v11.1: sucessões de código na liquidez (E19), candidatos sem os papéis de outro emissor da AES Tietê, formações com e sem correções. [preparar_formacao_v11_1.py](formacao_v11_1_20261004/preparar_formacao_v11_1.py) | Insumo da base didática v11.1 |
| `didatico_v11_1_20261004` | Gerador da configuração v11.1, trava v11 → v11.1, impacto do mínimo de 20 e script do Gretl. [gerar_config_v11_1.py](didatico_v11_1_20261004/gerar_config_v11_1.py) | Insumo e verificação da base didática v11.1 |
| `revisao_v11_20261004` |"""),
])

p = Path("docs/pesquisa/LEIA_ME.md")
s = p.read_text("utf8")
a = """5. [Correspondência das versões](VERSOES.md): a partir da v11, painel contábil, formação e base didática têm o mesmo número ([plano v11](PLANO_V11.md), [revisão v11](../../data/audits/revisao_v11_20261004/LEIA_ME.md))."""
assert s.count(a) == 1
s = s.replace(a, a[:-1] + """; a v11.1 traz os ajustes da auditoria independente ([revisão v11.1](../../data/audits/revisao_v11_1_20261004/LEIA_ME.md)).""")
p.write_text(s, "utf8")

p = Path("ENTREGA_FINAL/ATUAL/LEIA_ME.md")
s = p.read_text("utf8")
a = """A base didática correspondente é a [v11](../../data/exports/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md)."""
assert s.count(a) == 1
s = s.replace(a, """A base didática vigente é a [v11.1](../../data/exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md), sobre este mesmo painel; a [v11](../../data/exports/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md) continua disponível.""")
p.write_text(s, "utf8")

p = Path("ENTREGA_FINAL/catalogo.json")
c = json.loads(p.read_text("utf8"))
c["didactic_base"] = "data/exports/mestrado_didatico_v11_1_20261004"
c["previous_didactic_base"] = "data/exports/mestrado_didatico_v11_20261004"
c["didactic_base_review"] = "data/audits/revisao_v11_1_20261004/LEIA_ME.md"
p.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", "utf8")
print("ok")
