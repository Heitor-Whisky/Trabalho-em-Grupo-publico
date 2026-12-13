"""Atualiza a aba Como usar do painel v16.2 (orientacoes.json): 5 orientações herdadas sem data que não valem mais para o painel atual.

Executar da raiz, depois do release e antes do Excel: python data/audits/v16_2_20261030/painel/corrigir_orientacoes_v16_2.py
O release copia as orientações da entrega anterior; estas vinham da v4 ou da v7. orientacoes.json não entra em manifest.json (files),
então a correção não muda nenhum arquivo selado do release. Cada texto antigo é conferido antes da troca, e rodar de novo não muda nada.
Os valores novos são lidos do painel e do universo, e o script para se a contagem não bater.
Saída: orientacoes.json e, nesta pasta, corrigir_orientacoes_v16_2.json (antes e depois de cada assunto).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[4]
X = ROOT / "data/exports/v16_2_20261030"
UNIVERSE = ROOT / "data/research/round19/universo_v16.parquet"
GUIDE = X / "orientacoes.json"
RECORD = Path(__file__).with_name("corrigir_orientacoes_v16_2.json")


def br(n):
    return f"{n:,}".replace(",", ".")


def main():
    panel = pl.read_parquet(X / "painel_fundamentos.parquet", columns=["company_id", "presence"])
    universe = pl.read_parquet(UNIVERSE, columns=["company_id", "name", "included"])
    high = panel.filter(pl.col("presence") >= 0.95)
    out = universe.filter(~pl.col("included"))
    assert (panel.height, panel["company_id"].n_unique()) == (19229, 429)
    assert (universe.height, universe["included"].sum(), out.height) == (430, 429, 1)
    assert (high.height, high["company_id"].n_unique()) == (8559, 235)
    new = {
        "Uma única base": (
            "São 277 companhias e 14.106 observações",
            f"Use a aba Painel. Cada linha é uma companhia em uma data de referência. São {panel['company_id'].n_unique()} companhias e "
            f"{br(panel.height)} observações. As outras abas apenas explicam o conteúdo."),
        "TTM e recuperações incorporados": (
            "Todos os 200,662 casos de quatro trimestres aceitos",
            "Todos os casos de quatro trimestres aceitos possuem TTM na base principal. A soma é usada quando falta uma rota disponível; "
            "totais anuais válidos continuam prioritários. Taxas e múltiplos são recalculados a partir dos componentes, não somados."),
        "Presença de 95%": (
            "A coluna de presença95% é um filtro opcional",
            "A coluna presence (fração dos pregões com negócio nos 12 meses anteriores) permite um filtro opcional por observação: presence "
            f"de pelo menos 0,95 dá {br(high.height)} observações de {high['company_id'].n_unique()} companhias. Ela vem da v4, sem recálculo, e "
            f"está preenchida em {br(panel['presence'].count())} das {br(panel.height)} linhas. A base completa permanece na mesma aba."),
        "Fontes e reprodução": (
            "LEIA_ME_TTM.md, reintegrar.json e dependency_contract.json",
            "manifest.json (arquivos, hashes, configuração e código), orientacoes.json e exportacao_documentada.json acompanham esta entrega; "
            "a política de escopo, a rodada e o comparador estão em data/audits/v16_2_20261030. CLI e interface usam o mesmo serviço."),
        "Seleção e exclusões": (
            "Referência de 337 selecionadas",
            f"Universo de {universe.height} companhias: {universe['included'].sum()} no painel e {out.height} mantida fora pela revisão "
            f"({out['name'][0]}). A relação completa e os motivos estão em data/research/round19/universo_v16.parquet. Não houve nova seleção "
            "nesta versão."),
    }
    guide = json.loads(GUIDE.read_text("utf8"))
    subjects = {g["assunto"]: g for g in guide}
    assert set(new) <= set(subjects), set(new) - set(subjects)
    record = []
    for subject, (old, text) in new.items():
        g = subjects[subject]
        if g["orientacao"] == text:
            continue
        assert old in g["orientacao"], subject
        record.append({"assunto": subject, "antes": g["orientacao"], "depois": text})
        g["orientacao"] = text
    if record:
        GUIDE.write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
        RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({"assuntos": len(guide), "corrigidos": len(record)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
