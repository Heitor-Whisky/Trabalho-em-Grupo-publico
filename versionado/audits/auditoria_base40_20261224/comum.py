"""O que as conferências da auditoria da Base 4.0 têm em comum. Nada aqui importa o pacote marketdata, de propósito."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

CHAVE = ["company_id", "signal_date"]
VER = [*CHAVE, "ticker", "reference_date"]


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


class Relatorio:
    """Uma linha por conferência e um CSV com os casos. ``referencia`` é a lista dos casos já lidos numa base anterior (``leituras_rodada5.csv``): cada
    caso ganha a leitura feita e ``novo``. É novo o que ninguém leu e também o que devia ter sumido (``na_4_0`` igual a "some") e continua aqui."""

    def __init__(self, saida, referencia=None):
        self.saida = Path(saida)
        self.referencia = pd.read_csv(referencia, dtype=str, keep_default_na=False) if referencia else None
        self.saida.mkdir(parents=True, exist_ok=True)
        self.linhas = []

    def grava(self, nome, pergunta, conferidos, casos, grave=True, nota=""):
        casos = pd.DataFrame(casos)
        situacao = "passa" if casos.empty else ("reprova" if grave else "ler")
        if not conferidos:
            situacao = "nao_rodou"
        novos = len(casos)
        if self.referencia is not None and set(CHAVE) <= set(casos):
            lidos = self.referencia[self.referencia["conferencia"] == nome]
            lidos = lidos.set_index(lidos["company_id"] + "|" + lidos["signal_date"])
            chave = casos["company_id"].astype(str) + "|" + casos["signal_date"].astype(str).str[:10]
            casos["novo"] = ~chave.isin(lidos.index[lidos["na_4_0"] != "some"])
            casos["na_4_0"], casos["leitura"] = chave.map(lidos["na_4_0"]), chave.map(lidos["leitura"])
            novos = int(casos["novo"].sum())
        casos.to_csv(self.saida / f"{nome}.csv", index=False)
        self.linhas.append({"conferencia": nome, "pergunta": pergunta, "situacao": situacao, "conferidos": int(conferidos), "casos": len(casos), "novos": novos, "nota": nota})
        print(f"{situacao:9} {nome:38} {int(conferidos):>7} {len(casos):>6} {novos:>6}  {nota}", flush=True)

    def falta(self, nome, pergunta, insumo):
        self.grava(nome, pergunta, 0, pd.DataFrame(), nota=f"faltou {insumo}")

    def fecha(self, nome):
        t = pd.DataFrame(self.linhas)
        t.to_csv(self.saida / nome, index=False)
        return t


def data(s):
    return pd.to_datetime(s).astype("datetime64[ns]")


def perto(a, b, rel=1e-6, abs_=1e-6):
    """Iguais dentro da folga; vazio dos dois lados é igual, de um lado só é diferente."""
    a, b = pd.to_numeric(a, errors="coerce").astype(float), pd.to_numeric(b, errors="coerce").astype(float)
    return (a.isna() & b.isna()) | ((a - b).abs() <= np.maximum(abs_, rel * b.abs()))


def casos_de(b, mascara, colunas=VER, **novas):
    """As linhas da máscara com colunas extras (Series no índice da base). Sem linha, a tabela sai vazia."""
    sel = b.loc[mascara.fillna(False).astype(bool)]
    return sel[list(colunas)].assign(**{k: (v.reindex(sel.index) if isinstance(v, pd.Series) else v) for k, v in novas.items()})
