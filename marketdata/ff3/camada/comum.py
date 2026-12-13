"""Caminhos e utilidades comuns da versão 2 (FF3 histórico). O projeto principal (B) e a versão 1 (cotacoes_v11_1)
são só lidos; tudo o que esta versão grava fica em ff3_v2/."""
import hashlib
import json
import re
from pathlib import Path

import polars as pl

# marketdata (13/12/2026, fase D4): a camada roda pelo pacote (marketdata/ff3/lancar.py); os caminhos vêm da configuração resolvida em
# MARKETDATA_FF3_CAMINHOS (JSON). Mudaram só os caminhos desta seção: a camada grava em <saída>/camada_dados e lê os insumos da pasta da versão.
import os as _os  # noqa: E402

_CAM = json.loads(_os.environ["MARKETDATA_FF3_CAMINHOS"])
BASE = Path(_CAM["camada"])                                 # <saída>/camada_dados (no FF3, ff3_v2_24/camada_dados)
A = Path(_CAM["ff3"])                                       # Trabalho Fama 3 Fatores
INSUMOS_V224 = Path(_CAM["insumos"])
RESTAURADOS_V224 = Path(_CAM["restaurados"])
V1 = A / "cotacoes_v11_1"
PROJ = Path(_CAM["projeto"])                                # projeto principal (somente leitura)
DADOS, FONTES, SAIDA = BASE / "dados", BASE / "fontes", BASE / "saida"
for _p in (DADOS, FONTES, SAIDA):
    _p.mkdir(parents=True, exist_ok=True)                   # marketdata: parents (a pasta de saída pode ainda não existir)

COTAHIST = INSUMOS_V224 / "cotahist_vista_anos"                     # v2.24: 2010-2025 iguais a cotahist_vista_v11_20261004/anos; 2026 até 30/11/2026
CENSO = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/universo_486_conciliacao"
CADASTRO = PROJ / "data/raw/safras/20261124/cad/cad_cia_aberta.csv"      # v2.24: o cadastro de 04/10/2026 foi apagado e não está no git; vale o último retrato anterior ao corte
EVENTOS_B = [RESTAURADOS_V224 / "data/research" / d for d in
             ("eventos_b3_20261002", "eventos_b3_recuperadas_20261003", "eventos_b3_v11_20261004", "eventos_b3_fictor_v11_20261004")] \
    + [INSUMOS_V224 / "eventos_b3_20261207_cortado"]                 # v2.24: coleta da B3 de 07/12/2026 (eventos até 30/11/2026)
CVM_ZIPS = [INSUMOS_V224 / "cvm/dfp", INSUMOS_V224 / "cvm/itr", PROJ / "data/raw/cvm/dfp", PROJ / "data/raw/cvm/itr", PROJ / "data/research/round3/raw"]   # v2.24: 2020-2026 da safra 20261207 cortada em 30/11/2026
FRE_DIRS = [INSUMOS_V224 / "fre"]       # v2.24: FRE 2010-2026 baixados em 07/12/2026 (fre_capital_20261207), versões com DT_RECEB até 30/11/2026
E08 = RESTAURADOS_V224 / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
E19 = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos"
DECISOES_RETORNO = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/retornos/decisoes_retorno_v11_1.csv"
NEFIN = A / "nefin_factors.csv"

# Eventos já coletados (B) e coleta nova (esta versão)
EVENTOS_NOVOS = A / "ff3_v2" / "fontes" / "eventos_b3_v2"      # v2.24: coleta da v2 (out/2026), só lida; v2_02 não roda na camada da 2.24

# marketdata: troca de caminho pelo nome da constante, como em etapas/comum.py (a derivada não é recalculada)
for _nome, _valor in _CAM.get("constantes_camada", {}).items():
    if _nome not in globals():
        raise SystemExit(f"constante desconhecida na configuração da camada da FF3: {_nome}")
    globals()[_nome] = [Path(x) for x in _valor] if isinstance(_valor, list) else Path(_valor)

CLASSES_ACAO = ["ON", "PN", "PNA", "PNB", "PNC", "PND", "PNE", "PNF", "PNG", "PNH", "UNT"]
BDI_ACEITOS = ["02", "05", "06", "07", "08", "58"]
ANO_INI, ANO_FIM = 2010, 2026
ANOS_FORMACAO = list(range(2011, 2026))   # formação em jun/t, com Dec t-1 em 2010; 2026 só na base (sem NEFIN completo)

# Setores CVM de empresas financeiras (mesma regra do projeto principal, documentada em docs/pesquisa/UNIVERSO_277.md)
SETORES_FINANCEIROS = {
    "Bancos", "Seguradoras e Corretoras", "Intermediação Financeira", "Crédito Imobiliário",
    "Emp. Adm. Part. - Bancos", "Emp. Adm. Part. - Seguradoras e Corretoras", "Emp. Adm. Part. - Intermediação Financeira",
    "Emp. Adm. Part. - Crédito Imobiliário", "Bolsas de Valores/Mercadorias e Futuros",
}


def digitos(s):
    return re.sub(r"\D", "", s or "")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def registrar(etapa, insumos, saidas, extra=None):
    """Acrescenta ao manifesto os sha256 dos insumos, das saídas e do código de uma etapa."""
    arq = BASE / "manifest.json"
    m = json.loads(arq.read_text("utf8")) if arq.exists() else {}
    m[etapa] = {"insumos": {str(p): sha256(p) for p in insumos if Path(p).exists()},
                "saidas": {str(Path(p).relative_to(BASE)): sha256(p) for p in saidas},
                "codigo": sha256(Path(__file__).parent / f"{etapa}.py"), **(extra or {})}
    arq.write_text(json.dumps(m, ensure_ascii=False, indent=2), "utf8")


def br_num(col):
    """'1.234,56' -> 1234.56"""
    return pl.col(col).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)


def ex_marks(spec):
    """Letras da marca ex da COTAHIST na especificação ('ON EDJ NM' -> 'DJ')."""
    return (spec.str.split(" ").list.eval(pl.element().filter(pl.element().str.contains(r"^\*?E[DJRBGSCX]+$"))
                                          .str.replace(r"^\*", "").str.slice(1)).list.join(""))


def ler_csv_cvm(dados, **kw):
    """CSV da CVM em latin1 com ';'; tolera aspas soltas em descrições."""
    import io
    try:
        return pl.read_csv(io.BytesIO(dados), separator=";", encoding="latin1", infer_schema=False, **kw)
    except pl.exceptions.ComputeError:
        return pl.read_csv(io.BytesIO(dados), separator=";", encoding="latin1", infer_schema=False, quote_char=None, **kw)
