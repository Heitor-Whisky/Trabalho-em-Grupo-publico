import pandas as pd, zipfile, io, os, re
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',320); pd.set_option('display.max_rows',800); pd.set_option('display.max_colwidth',110)
base='data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/'
frames=[]
for y in range(2010,2027):
    z=zipfile.ZipFile(base+f'ipe_cia_aberta_{y}.zip')
    for n in z.namelist():
        df=pd.read_csv(z.open(n),sep=';',encoding='latin-1',dtype=str)
        frames.append(df)
ipe=pd.concat(frames,ignore_index=True)
print(ipe.columns.tolist())
ipe.to_pickle(r'C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad\ipe.pkl')
print(len(ipe))
