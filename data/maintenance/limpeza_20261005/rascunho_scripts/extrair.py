import pyarrow.parquet as pq, pyarrow.compute as pc, pyarrow as pa, pandas as pd
roots=['VIVR','CVCB','JALL','VVEO','IFCM','ONCO']
out=[]
for y in range(2012,2027):
    t=pq.read_table(f'data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{y}.parquet')
    tk=t.column('ticker')
    mask=None
    for r in roots:
        m=pc.starts_with(tk,r)
        mask=m if mask is None else pc.or_(mask,m)
    out.append(t.filter(mask).to_pandas())
df=pd.concat(out)
df.to_parquet(r'C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad\cot.parquet')
print(df.shape); print(df.groupby('ticker').size())
