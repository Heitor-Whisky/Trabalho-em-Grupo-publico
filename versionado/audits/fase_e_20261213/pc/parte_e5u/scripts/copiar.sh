F="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_25/fontes"
D=C:/motor_execucoes/fontes_e5u_20261220; E=C:/motor_execucoes/fase_e_20261214/e5u
[ -e $D ] && { echo "ja existe $D"; exit 1; }
mkdir -p $D; date -Is
(cd "$F" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_fontes_origem.txt; echo "origem: $(wc -l < $E/sha_fontes_origem.txt) arquivos"; date -Is
cp -r "$F" $D/fontes || exit 1
echo "copia: $(cd $D/fontes && sha256sum -c $E/sha_fontes_origem.txt 2>/dev/null | grep -c ': OK$') OK de $(wc -l < $E/sha_fontes_origem.txt)"
echo "na copia: $(find $D/fontes -type f | wc -l) arquivos"; date -Is
