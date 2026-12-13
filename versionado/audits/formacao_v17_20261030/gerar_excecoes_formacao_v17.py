"""Exceções nominais de magnitude da trava da formação v17: excecoes_formacao_v17.csv, uma linha por célula, com o motivo.

Executar da raiz, uma vez, depois de uma trava com células acima do limite: python data/audits/formacao_v17_20261030/gerar_excecoes_formacao_v17.py
A lista sai da leitura de trava/<tabela>/trava_mestra_celulas.csv em 30/10/2026. Cada caso (causa, companhia) tem um motivo escrito depois de ler as células;
caso não lido faz o script falhar. Sem células acima do limite, o arquivo existente fica como está. A trava lê o arquivo: uma célula nova acima do limite volta a reprovar.
"""
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
TABLES = ["painel_formacao", "demonstracoes_anteriores", "retornos_formacao", "selecao_instrumentos", "correcoes_retorno", "limiar_3pp", "limiar_10pp"]
SIGNAL = ("Janela corrigida ou suspensa na v17 dentro dos 61 meses do sinal: o beta exclui esses meses (beta_months_excluded sai de 0) e o momento passa a usar o preço "
          "corrigido; a variação relativa é alta porque os valores são próximos de zero")
SUCCESSION = ("Sucessão documentada da v17: o beta passa a usar os meses da antecessora (beta_months sobe para perto de 60) e a liquidez soma a classe antecessora; "
              "os betas de amostra curta da v16.2 eram instáveis, e daí a variação")
REASONS = {
    ("contabil", "BR_CVM_006815"): ("IGB: escala corrigida nos ITR 9734 e 10485 (×1000). LIMITAÇÃO: a DFP 2010 (documento 6725) continua em unidades, e o TTM das referências 2011-03, "
                                    "2011-06 e 2011-09 mistura as escalas. Formações de 2011, sem linha na base; a trava da base confere"),
    ("contabil", "BR_CVM_010960"): "Springer: escala do ITR 94368 corrigida (×1000); as colunas reapresentadas de 2019 ficam na mesma escala da série",
    ("retorno_janela", "BR_CVM_004081"): "CTSA3 2020-06-30: janela refeita com a correção documentada da curadoria de retornos (curadoria/retornos); o nível do preço ajustado muda de base",
    ("retorno_janela", "BR_CVM_011312"): "OIBR3 2011-12-31: janela com o grupamento documentado (curadoria/retornos); o preço ajustado da v16.2 estava na escala anterior ao evento",
    **{("retorno_sinais", c): SIGNAL for c in ("BR_CVM_011312", "BR_CVM_022187", "BR_CVM_006173", "BR_CVM_004081", "BR_CVM_012653", "BR_CVM_021008", "BR_CVM_021237")},
}
PAIRS = O.parent / "v17_20261030/curadoria/sucessoes/linhas_previstas_fase4.json"


def main():
    frames = []
    for name in TABLES:
        path = O / "trava" / name / "trava_mestra_celulas.csv"
        if path.exists():
            frames.append(pl.read_csv(path, infer_schema_length=0).filter(pl.col("situacao") == "acima_do_limite").select("causa", "company_id", "formation_date", "coluna", "valor_a", "valor_b"))
    cells = pl.concat(frames).unique(["causa", "company_id", "formation_date", "coluna"])
    if not cells.height:
        print("nenhuma célula acima do limite; arquivo mantido")
        return
    names = dict(pl.read_parquet(O.parents[2] / "data/research/round19/universo_v16.parquet", columns=["company_id", "name"]).iter_rows())
    successors = {p["company_id"] for p in json.loads(PAIRS.read_text("utf8"))["signal_previous_selection_predecessors"]}
    def reason(cause, company):
        if cause == "sucessao" and company in successors:
            return SUCCESSION
        return REASONS.get((cause, company))
    out = cells.with_columns(pl.struct("causa", "company_id").map_elements(lambda r: reason(r["causa"], r["company_id"]), return_dtype=pl.String).alias("motivo"))
    unread = out.filter(pl.col("motivo").is_null()).select("causa", "company_id").unique()
    if unread.height:
        raise SystemExit(f"caso acima do limite sem leitura: {unread.rows()}")
    out = out.with_columns(pl.col("company_id").replace_strict(names, default=None).alias("companhia")).sort("causa", "company_id", "formation_date", "coluna")
    out.write_csv(O / "excecoes_formacao_v17.csv")
    print(out.group_by("causa", "companhia").len().sort("causa", "companhia").rows())
    print(out.height)


if __name__ == "__main__":
    main()
