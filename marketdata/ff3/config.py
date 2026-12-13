"""A configuração de uma rodada da FF3 pelo pacote (``config/ff3/<rótulo>.json``) e a resolução dos caminhos que as etapas leem.

Chaves (caminho relativo vale a partir de ``raiz``, salvo ``insumos_declarados`` e ``referencia_manifesto``, relativos ao checkout do projeto):

- ``raiz``: a pasta que contém o FF3 e o projeto (no PC, ``.../Mestrado/CIÊNCIAS E DADOS APLICADA``);
- ``ff3``: a pasta do FF3 (``Trabalho Fama 3 Fatores``); ``versao``: a pasta da versão cujas ``fontes/`` e insumos são lidos (só lida);
- ``insumos`` e ``restaurados``: os insumos cortados da versão e os restaurados do git; ``projeto``: o projeto de origem (``Trabalho em Grupo``);
- ``saida``: a pasta onde a rodada grava (``camada_dados/``, ``dados/``, ``logs/``, ``aberturas/``, ``manifest.json``); nunca dentro da versão;
- ``criterio``: o critério de evidência das quantidades (``contemporanea`` é o que a base consome);
- ``versao_rotulos``: ``rotulo``, ``rotulo_anterior`` e ``pacote``, que o ``versao.py`` do FF3 trazia fixos;
- ``python``: o interpretador das etapas (o do FF3; vazio = o que roda o pacote);
- ``insumos_declarados``: o CSV com a coluna ``caminho`` (relativo a ``raiz``) de tudo que a cadeia pode ler, além da própria saída;
- ``constantes`` e ``constantes_camada``: troca de caminho por nome de constante de ``etapas/comum.py`` e ``camada/comum.py`` (opcional);
- ``referencia``: as pastas da rodada que a do pacote deve reproduzir (``camada`` e ``dados``), para ``conferir``.
"""
import csv
import json
from dataclasses import dataclass
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parents[2]
PASTA = Path(__file__).resolve().parent
OBRIGATORIAS = ("raiz", "ff3", "versao", "insumos", "restaurados", "projeto", "saida", "criterio", "versao_rotulos", "insumos_declarados")
CRITERIOS = ("reconstruida_retrospectiva", "contemporanea", "retrospectiva_sem_coleta_enet", "retrospectiva_so_documentadas")


@dataclass
class Config:
    arquivo: Path
    dados: dict

    def caminho(self, valor) -> Path:
        p = Path(valor)
        return p if p.is_absolute() else Path(self.dados["raiz"]) / p

    def do_projeto(self, valor) -> Path:
        p = Path(valor)
        return p if p.is_absolute() else CODE_ROOT / p

    @property
    def saida(self) -> Path:
        return self.caminho(self.dados["saida"])

    @property
    def python(self) -> str:
        return self.dados.get("python") or ""

    def caminhos(self) -> dict:
        """A configuração resolvida que as etapas leem (MARKETDATA_FF3_CAMINHOS)."""
        d = self.dados
        out = {"ff3": self.caminho(d["ff3"]), "versao": self.caminho(d["versao"]), "insumos": self.caminho(d["insumos"]),
               "restaurados": self.caminho(d["restaurados"]), "projeto": self.caminho(d["projeto"]), "saida": self.saida,
               "camada": self.saida / "camada_dados", "camada_dados": self.saida / "camada_dados" / "dados"}
        out = {k: str(v) for k, v in out.items()}
        out["criterio"] = d["criterio"]
        out["versao_rotulos"] = d["versao_rotulos"]
        for chave in ("constantes", "constantes_camada"):
            out[chave] = {k: ([str(self.caminho(x)) for x in v] if isinstance(v, list) else str(self.caminho(v))) for k, v in d.get(chave, {}).items()}
        return out

    def declarados(self) -> list:
        """Os caminhos que a cadeia pode ler: os do CSV declarado e a configuração. A saída e o código entram pela vigia (executar.py)."""
        with open(self.do_projeto(self.dados["insumos_declarados"]), encoding="utf8", newline="") as f:
            linhas = [r["caminho"] for r in csv.DictReader(f) if r.get("caminho")]
        return [str(self.caminho(p)) for p in linhas]


def load(arquivo) -> Config:
    arquivo = Path(arquivo)
    dados = json.loads(arquivo.read_text(encoding="utf8"))
    faltam = [k for k in OBRIGATORIAS if k not in dados]
    if faltam:
        raise SystemExit(f"configuração da FF3 sem {faltam}: {arquivo}")
    if dados["criterio"] not in CRITERIOS:
        raise SystemExit(f"critério desconhecido: {dados['criterio']} (conhecidos: {CRITERIOS})")
    for k in ("rotulo", "rotulo_anterior", "pacote"):
        if k not in dados["versao_rotulos"]:
            raise SystemExit(f"versao_rotulos sem {k}: {arquivo}")
    c = Config(arquivo.resolve(), dados)
    versao, saida = c.caminho(dados["versao"]).resolve(), c.saida.resolve()
    if saida == versao or versao in saida.parents or saida in versao.parents:
        raise SystemExit(f"a saída ({saida}) não pode estar dentro da pasta da versão nem contê-la ({versao}): a versão é só lida")
    return c
