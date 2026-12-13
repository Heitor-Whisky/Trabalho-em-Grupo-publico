#!/bin/sh
# Cadeia da v16 depois da rodada contábil (rodar_v16.sh), na ordem, parando no primeiro erro. Lance da raiz:
#   sh data/audits/v16_20261028/cadeia_v16.sh > data/audits/v16_20261028/cadeia_v16.log 2>&1
# 1. cópia conferida da rodada (sha256) e comparador v16 x v15.1 (PIT, ICPC 09 e reapresentado; nenhuma célula sem causa);
# 2. release-panel v16: uma tentativa (grava o painel e a lista de escala suspeita mesmo quando o portão para), a explicação de escala,
#    a configuração de novo (com as causas dos metadados lidas no painel da tentativa) e o release definitivo; as saídas da tentativa vão
#    para C:/motor_execucoes/v16_entrega_anterior (o release não reescreve uma entrega existente);
# 3. formação v16 (RUMO3 e a correção 5), as variantes de limiar e a trava contra a formação v15.5;
# 4. base v16: metadados, revisões conhecidas, marcas, regra B3, alertas, correções de valor, configuração, preparação, trava contra a
#    v15.5 e o Gretl; 5. a estimação pelo módulo e a comparação dos resultados com a v15.5. A planilha, os textos e o selo vêm depois.
# Não edite marketdata/ nem estes scripts durante a cadeia (o sh lê o arquivo enquanto roda).
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
V=data/audits/v16_20261028; X=data/exports/v16_20261028; F=data/audits/formacao_v16_20261028; D=data/audits/didatico_v16_20261028
E=data/audits/estimacao_v16_20261028; B=data/exports/mestrado_didatico_v16_20261028
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0
unset PYTHONPATH
# Retomada: DESDE=<log do passo> pula os passos anteriores (e o release), que já passaram; ex.: DESDE=$D/metadados_v16.log
passo() {
  log=$1; shift
  if [ -n "$DESDE" ]; then [ "$log" = "$DESDE" ] && DESDE= || { echo "== pulado: $log"; return 0; }; fi
  echo "== $log $(date +%H:%M:%S)"; "$@" > "$log" 2>&1 || { echo "== falhou: $log"; tail -25 "$log"; exit 1; }; tail -2 "$log" | cut -c1-600
}
afastar() {  # as saídas de uma tentativa do release, fora a aba Empresas que a configuração grava
  d="C:/motor_execucoes/v16_entrega_anterior/$(date +%H%M%S)"; mkdir -p "$d"
  for f in "$X"/*; do [ "$(basename "$f")" = "empresas_v16.parquet" ] || mv "$f" "$d/"; done
}
grep -q "== rodada completa fim" "$V/rodar_v16.log" || { echo "== a rodada contábil (rodar_v16.log) não terminou"; exit 1; }
[ -z "$DESDE" ] && [ -e "$B" ] && { echo "== a base $B já existe (a preparação não reescreve): afaste-a antes"; exit 1; }

passo "$V/atualizar_universo.log" "$PY" $V/atualizar_universo_v16.py
passo "$V/copiar.log" "$PY" $V/copiar_para_o_projeto.py
passo "$V/comparar.log" "$PY" $V/comparar_v16_v15_1.py pit icpc09 restated
passo "$V/config_release_1.log" "$PY" $V/painel/gerar_config_release_v16.py
if [ -n "$DESDE" ]; then
  echo "== pulado: release (retomada)"
else
echo "== release_tentativa $(date +%H:%M:%S)"
if "$PY" -m marketdata release-panel $V/painel/release_panel_v16.json > $V/release_tentativa.log 2>&1; then
  echo "   release passou na primeira tentativa"
else
  tail -1 $V/release_tentativa.log | cut -c1-300
  passo "$V/escala.log" "$PY" $V/escala/explicar_escala_v16.py
  passo "$V/config_release_2.log" "$PY" $V/painel/gerar_config_release_v16.py
  afastar
  passo "$V/release.log" "$PY" -m marketdata release-panel $V/painel/release_panel_v16.json
fi
fi
passo "$F/preparar_formacao_v16.log" "$PY" $F/preparar_formacao_v16.py
passo "$F/formacao_v16.log" "$PY" -m marketdata formation $F/formacao_v16.json
passo "$F/variantes_v16.log" "$PY" $F/gerar_variantes_v16.py
passo "$F/trava_formacao_v16.log" "$PY" $F/trava_formacao_v16.py
passo "$D/metadados_v16.log" "$PY" $D/preparar_metadados_v16.py
passo "$D/revisoes_conhecidas_v16.log" "$PY" $D/revisoes_conhecidas_v16.py
passo "$D/marcas_v16.log" "$PY" $D/montar_marcas_v16.py
passo "$D/equivalencia_escopo_b3_v16.log" "$PY" $D/equivalencia_escopo_b3_v16.py
passo "$D/alertas_comparabilidade_v16.log" "$PY" $D/alertas_comparabilidade_v16.py
passo "$D/correcoes_valor_v16.log" "$PY" $D/correcoes_valor_v16.py
passo "$D/config_v16.log" "$PY" $D/gerar_config_v16.py
passo "$D/prepare_estimation_v16.log" "$PY" -m marketdata prepare-estimation examples/prepare_didactic_panel_v16.json
passo "$D/trava_v16.log" "$PY" $D/trava_v16.py
passo "$D/gretl_v16.log.txt" "$PY" $D/gerar_abrir_no_gretl_v16.py
passo "$E/config_estimacao_v16.log" "$PY" $E/gerar_config_estimacao_v16.py
passo "$E/estimacao_v16.log" "$PY" -m marketdata estimate examples/estimate_v16.json
passo "$D/comparar_resultados_v16_v15_5.log" "$PY" $D/comparar_resultados_v16_v15_5.py
echo "== cadeia completa $(date +%H:%M:%S)"
