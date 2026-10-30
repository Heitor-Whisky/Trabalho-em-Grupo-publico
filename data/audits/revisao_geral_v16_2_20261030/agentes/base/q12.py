import sys
import pandas as pd
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',220,'display.max_columns',30,'display.max_colwidth',40)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
b=pd.read_parquet(R+r"\data\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet")
c=['name','formation_date','assets','equity_total','market_value','ln_me','bm','bm_winsor','complete_mercado','entry_adjusted_close']
print(b.nsmallest(6,'market_value')[c].to_string())
print(b.nlargest(6,'bm')[c].to_string())
print('complete_mercado rows with market_value<10M',int(((b.market_value<1e7)&b.complete_mercado).sum()),'assets/ME>100 in mercado',int(((b.assets/b.market_value>100)&b.complete_mercado).sum()))
