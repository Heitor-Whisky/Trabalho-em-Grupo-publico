B=C:/motor_execucoes; E=$B/fase_e_20261214/e5m; S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5m/scripts
R=$B/ff3_pacote_v2_25_r3; I=$B/ff3_pacote_v2_25_e5i_r3; J=$B/ff3_pacote_v2_25_e5l; N=$B/ff3_pacote_v2_25_e5m; D5=$B/fase_e_20261214/e5d/data; PK=$B/fase_e_20261214/e5e/data/cache_leitores_08459a7d02ec.pkl
L="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_25/fontes/recuperacoes_v225/rad_versoes/lista.csv"
r(){ ROT=e5m bash $S/rodar.sh "$@"; echo "$1 rc=$?"; }
r e5m_leitura $R $J $N $E
r e5i_comparar $R/dados $N/dados "$L" $E/comparacao
r e5g_medir $E/e5g_e5m $PK $N/dados/capitalizacao_documental.parquet $N/dados/eventos_composicao.parquet
r e5g_medir_dezembro $E/e5g_dez $PK $N/dados/capitalizacao_documental.parquet $N/dados/eventos_composicao.parquet
r e5h_diagnostico $E/e5h_e5m $E/e5g_e5m/data/classes_e5g.csv $N/dados "$L"
r e5i_causas $R $N $E
r e5i_casos $E/e5g_r3/data/classes_e5g.csv $E/e5g_e5m/data/classes_e5g.csv $E/e5h_r3/causas_classes.csv $R/dados/capitalizacao_documental.parquet $N/dados/capitalizacao_documental.parquet $D5/posicoes_mes_a_mes.csv $D5/erro_provado_proposto_e5d.csv $E/casos
r e5j_blocos $R $I $N $N/camada_dados/dados/fre_tesouraria.parquet $B/fre_versoes_rad_20261207/trechos $B/fase_e_20261214/e5i/r3/causas/rad_blocos_repetidos.csv $E
r e5m_contra_e5l $R $J $N $E
(cd $R && sha256sum -c $B/fase_e_20261214/e5i/r3/sha_r3_antes.txt 2>&1 | awk -F': ' '{print $NF}' | sort | uniq -c)
echo MEDIR_FIM
