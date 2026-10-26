#!/bin/sh
# Cadeia da v15.1 depois da rodada contábil (rodar_v15_1.sh), na ordem, parando no primeiro erro. Lance da raiz:
#   sh data/audits/v15_1_20261026/cadeia_v15_1.sh > data/audits/v15_1_20261026/cadeia_v15_1.log 2>&1
# 1. cópia conferida da rodada e comparador v15.1 x v15 (nenhuma célula sem causa);
# 2. release-panel v15.1: uma tentativa (grava o painel e a lista de escala suspeita mesmo quando o portão para), a explicação de escala,
#    a configuração de novo (com as causas dos metadados lidas no painel da tentativa) e o release definitivo; as saídas da tentativa vão
#    para C:/motor_execucoes/v15_1_entrega_anterior (o release não reescreve uma entrega existente);
# 3. formação v15.1 (corte estrito dos sinais) e as variantes de limiar;
# 4. base v15.1 (rodar_base_v15_1.sh: metadados, marcas, B3, configuração, preparação, rastreabilidade, trava, cobertura, recontagem,
#    estimação, Gretl executado, planilha e o selo da entrega, por último).
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
V=data/audits/v15_1_20261026; X=data/exports/v15_1_20261026; F=data/audits/formacao_v15_1_20261026
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0
unset PYTHONPATH
passo() { log=$1; shift; echo "== $log $(date +%H:%M:%S)"; "$@" > "$V/$log.log" 2>&1 || { echo "== falhou: $log"; tail -25 "$V/$log.log"; exit 1; }; tail -2 "$V/$log.log" | cut -c1-600; }
afastar() {  # as saídas de uma tentativa do release, fora a aba Empresas que a configuração copia
  d="C:/motor_execucoes/v15_1_entrega_anterior/$(date +%H%M%S)"; mkdir -p "$d"
  for f in "$X"/*; do [ "$(basename "$f")" = "empresas_v15_1.parquet" ] || mv "$f" "$d/"; done
}
passo copiar "$PY" $V/copiar_para_o_projeto.py
passo comparar "$PY" $V/comparar_v15_1_v15.py pit icpc09
passo config_release_1 "$PY" $V/painel/gerar_config_release_v15_1.py
echo "== release_tentativa $(date +%H:%M:%S)"
if "$PY" -m marketdata release-panel $V/painel/release_panel_v15_1.json > $V/release_tentativa.log 2>&1; then
  echo "   release passou na primeira tentativa"
else
  tail -1 $V/release_tentativa.log | cut -c1-300
  passo escala "$PY" $V/escala/explicar_escala_v15_1.py
  passo config_release_2 "$PY" $V/painel/gerar_config_release_v15_1.py
  afastar
  passo release "$PY" -m marketdata release-panel $V/painel/release_panel_v15_1.json
fi
passo preparar_formacao "$PY" $F/preparar_formacao_v15_1.py
passo formacao "$PY" -m marketdata formation $F/formacao_v15_1.json
passo variantes "$PY" $F/gerar_variantes_v15_1.py
echo "== base $(date +%H:%M:%S)"
sh data/audits/didatico_v15_1_20261026/rodar_base_v15_1.sh > $V/base.log 2>&1 || { echo "== base falhou"; tail -25 $V/base.log; exit 1; }
tail -3 $V/base.log
echo "== cadeia completa $(date +%H:%M:%S)"
