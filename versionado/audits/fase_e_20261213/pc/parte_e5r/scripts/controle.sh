B=C:/motor_execucoes; E=$B/fase_e_20261214/e5r; N=$B/ff3_pacote_v2_25_e5r_controle; R=$B/ff3_pacote_v2_25_r3; C=$B/ff3_fonte_20261213/repo_e5r_3563/config/ff3; SHA=$B/fase_e_20261214/e5i/r3/sha_r3_antes.txt
[ -e $N ] && { echo "ja existe $N"; exit 1; }
C:/Users/hcarr/anaconda3/python.exe -I -X utf8 -c "
import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); del d['conversoes_curadas']; d['saida']=sys.argv[3]; d['descricao']='E5r, controle: mesmo código e configuração, sem conversoes_curadas'; json.dump(d,open(sys.argv[2],'w',encoding='utf-8'),ensure_ascii=False,indent=2)" $C/v2_25_pacote_pc_e5r.json $C/v2_25_pacote_pc_e5r_controle.json $N
sed 's/v2_25_pacote_pc_e5r.json/v2_25_pacote_pc_e5r_controle.json/;s/cópia ff3_pacote_v2_25_e5r/cópia ff3_pacote_v2_25_e5r_controle/;s/conversoes_curadas versionadas, cadeia/controle sem conversoes_curadas, cadeia/;s/tempo_memoria.json/tempo_memoria_controle.json/' $E/sob_trava_e5r.py > $E/sob_trava_e5r_controle.py
cp -r $R $N || exit 1
echo "copia: $(cd $N && sha256sum -c $SHA 2>&1 | grep -c ': OK$') de 188 OK"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $E/sob_trava_e5r_controle.py > $E/controle.log 2> $E/controle.err; echo "cadeia rc=$?"
for x in capitalizacao_documental reconciliacao_quantidades; do cmp $R/dados/$x.parquet $N/dados/$x.parquet && echo "$x: bytes iguais a r3"; done
echo "r3 depois: $(cd $R && sha256sum -c $SHA 2>&1 | grep -c ': OK$') de 188 OK"
