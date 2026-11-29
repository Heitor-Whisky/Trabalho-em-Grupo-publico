"""Caminhos e chaves comuns da base viva com a capitalização da auditoria de 28/11/2026 (os scripts desta pasta o importam; executar sempre da raiz).

A mudança é uma só: a capitalização do Bloco 8 (ff3_capitalizacao_bloco8_20261126) dá lugar à da auditoria (ff3_capitalizacao_auditoria_20261128), que difere só em
me_documental de 22 linhas mensais. Todo o resto da cadeia do Bloco 8 fica como está e é conferido pelo sha256 registrado nas rodadas do Bloco 8.
"""
import calendar
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R = ROOT / "data/research"
CAPITALIZATION = R / "ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet"
CAPITALIZATION_MANIFEST = R / "ff3_capitalizacao_auditoria_20261128/manifest.json"
OLD_CAPITALIZATION = R / "ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet"
LOG = R / "ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv"
# Rodadas do Bloco 8 (lidas, nunca escritas) e as novas, em C:/motor_execucoes, fora do OneDrive.
OLD_FORMATION = Path("C:/motor_execucoes/bloco8_formacao_2")
FORMATION = Path("C:/motor_execucoes/auditoria_20261128_formacao")
OLD_RUN = Path("C:/motor_execucoes/bloco8_base_2/3")
RUN = Path("C:/motor_execucoes/auditoria_20261128_base")
OLD_LAYERS = R / "base_viva_bloco8_20261126"
LAYERS = R / "base_viva_auditoria_20261128"
OLD_BASE = ROOT / "data/live/bases/viva_20261125"
NEW_BASE = ROOT / "data/live/bases/viva_20261125_auditoria"
KEY = ["company_id", "formation_date"]
MARK = "capitalizacao_viva_corrigida"


def month_end(ano_mes: str) -> str:
    year, month = int(ano_mes[:4]), int(ano_mes[5:7])
    return f"{ano_mes}-{calendar.monthrange(year, month)[1]:02d}"


def corrections() -> pl.DataFrame:
    """O log da auditoria com a data de formação de cada linha: a formação casa a capitalização pelo mês da própria data (market_signals), e as 22 linhas são
    de fim de trimestre. Confere o sha256 da capitalização contra o manifesto da curadoria."""
    import json
    manifest = json.loads(CAPITALIZATION_MANIFEST.read_text("utf8"))
    if compute_file_sha256(CAPITALIZATION) != manifest["saida_sha256"]:
        raise SystemExit("a capitalização da auditoria difere do manifesto da curadoria")
    if compute_file_sha256(OLD_CAPITALIZATION) != manifest["origem_sha256"]:
        raise SystemExit("a capitalização do Bloco 8 difere da origem registrada na curadoria")
    log = pl.read_csv(LOG, infer_schema_length=0)
    if log.height != manifest["corrigidas"] or log.select("company_id", "ano_mes").n_unique() != log.height:
        raise SystemExit("o log da auditoria não tem uma linha por correção")
    if not log["ano_mes"].str.slice(5, 2).is_in(["03", "06", "09", "12"]).all():
        raise SystemExit("correção fora de fim de trimestre: não haveria linha de formação")
    return log.with_columns(pl.col("ano_mes").map_elements(month_end, return_dtype=pl.String).alias("formation_date"),
                            pl.col("me_documental").cast(pl.Float64), pl.col("me_documental_antes_auditoria").cast(pl.Float64))


def approved_formation() -> dict:
    """O comparacao.json de comparar_formacao.py, só se aprovou esta formação B e este celulas_B.csv: os passos seguintes não andam sobre uma formação não travada."""
    import json
    path = O / "formacao/comparacao.json"
    result = json.loads(path.read_text("utf8")) if path.exists() else {}
    sha = result.get("sha256", {})
    if not result.get("tudo_ok") or sha.get("celulas_B.csv") != compute_file_sha256(O / "formacao/celulas_B.csv") or \
            sha.get("painel_B") != compute_file_sha256(FORMATION / "B/resultado/painel_formacao.parquet"):
        raise SystemExit("comparar_formacao.py não aprovou esta formação B: rode-o de novo")
    return result


def plain(path) -> str:
    """Caminho absoluto sem seguir junction (como market.derive_configuration grava)."""
    import os
    return os.path.normpath(os.path.abspath(str(path)))


def norm(path) -> str:
    """Um caminho comparável, qualquer que seja a barra ou a caixa com que foi gravado."""
    return str(Path(path)).replace("\\", "/").casefold()
