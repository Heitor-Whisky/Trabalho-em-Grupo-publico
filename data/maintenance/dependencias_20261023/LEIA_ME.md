# Atualização das dependências do Python (23/10/2026)

**Pedido do pesquisador:** "atualize as dependências do python para as versões mais recentes dos módulos".

**Escopo:** as dependências do projeto (runtime, testes, Yahoo e coletores) e as transitivas delas, no ambiente da pesquisa, o Anaconda P314 (Python 3.14.7).
- Os outros pacotes do P314 que o projeto não usa (62 desatualizados) não foram mexidos.
- O resumo por pacote está em [docs/operacao/DEPENDENCIAS_P314.md](../../../docs/operacao/DEPENDENCIAS_P314.md).

## Procedimento

1. **Ambiente de teste:**
   - o clone do P314 pelo Conda falhou, porque o P314 contém o próprio conda e o mamba (ClobberError);
   - foi usado um venv fora do OneDrive (`C:/Users/hcarr/venvs/p314_up`), com o Python do P314 e as últimas versões pelo pip.
2. **Testes no venv:** 75 falhas, quase todas do DuckDB 2.0.
   - A conexão devolvida por `execute` perdeu `pl()` e `arrow()`.
   - As relações perderam `fetchone()`.
3. **Código ajustado**, compatível com o DuckDB 1.x e 2.x:
   - [marketdata/utils/duckdb_results.py](../../../marketdata/utils/duckdb_results.py) com `to_polars` e `to_arrow`;
   - as consultas passaram a `con.sql(sql, params=...)` (relação, sem cópia extra das linhas);
   - os `fetchone()` de relação passaram a `con.execute(...).fetchone()`.

   No venv restaram 4 falhas, todas artefatos dele, não das versões:
   - nos três testes do `job_runner`, o projeto não estava instalado no venv e o lançador do venv no Windows intercepta o cancelamento;
   - no P314 os quatro passam.
4. **Conferência dos resultados**, com as bibliotecas atuais (P314 antes) contra as novas (venv):
   - **motor contábil**, piloto PIT de 28 companhias ([run_pit_piloto_atual.json](run_pit_piloto_atual.json) e [run_pit_piloto_novo.json](run_pit_piloto_novo.json)): 118 tabelas idênticas ([motor_atual_contra_novo.json](motor_atual_contra_novo.json));
   - **formação v14.1** (bibliotecas novas contra a oficial):
     - papéis, seleção e retornos idênticos;
     - `beta_*` e `ret_capm_3m` / `ret_ff3_3m` com diferença absoluta de até 2×10⁻¹⁴, com os mesmos nulos;
     - `entry_snapshot` muda só pelo caminho do insumo;
   - **base v14.1** ([base_atual_contra_novo.json](base_atual_contra_novo.json)):
     - `base_principal` e `base_gretl` idênticas;
     - em três tabelas auxiliares, diferenças de até 4×10⁻¹⁵ relativos;
   - **estimação v14.1** ([estimacao_atual_contra_novo.json](estimacao_atual_contra_novo.json)):
     - coeficientes, erros-padrão, t (até 2×10⁻¹⁰ absolutos) e R² dentro e fora da amostra (até 10⁻¹⁵) equivalentes;
     - os mesmos nulos e o mesmo número de especificações.

   As diferenças são de arredondamento de ponto flutuante (ordem de soma e mínimos quadrados) e ficam dentro da tolerância de 10⁻¹² das travas.
5. **Aplicação no P314:**
   - **Conda** (conda-forge): polars 2.0.0, polars-runtime-32 2.0.0, pandas 3.1.0, numpy 2.5.4, pillow 13.0.0, python-dateutil 3.0.0, certifi, tzdata, openssl, charset-normalizer, markupsafe, platformdirs, pluggy, pycparser e rpds-py.
   - **DuckDB:** o conda-forge só tem até 1.5.6. Os pacotes `duckdb` e `python-duckdb` do Conda foram removidos, e o `duckdb` 2.0.0 foi instalado pelo pip.
   - **pip:** pyarrow 26.0.0, pydantic 2.14.1, streamlit 1.66.1, narwhals, starlette, websockets 17.3, soupsieve 3.0.4, pytz, iniconfig, peewee e tzdata.
   - Foram removidas duas pastas `dist-info` órfãs, com só o arquivo de licença (`python_dateutil-2.9.0.post0`, `webencodings-0.5.1`), deixadas por trocas antigas de pacote; elas quebravam a leitura dos metadados.
   - `python -m pip check`: sem conflitos.
6. **Metadados do projeto:**
   - [pyproject.toml](../../../pyproject.toml) com os mínimos novos e os tetos das séries novas;
   - [requirements.lock](../../../requirements.lock) regenerado por [gerar_lock.py](gerar_lock.py), com 65 pacotes;
   - metadados da instalação editável atualizados (`pip install -e . --no-deps`).
7. **Validação final no P314:** suíte completa com 1.032 aprovados, 4 pulados e 14 avisos (eram 54) ([testes_P314.log](testes_P314.log)).

## Como reverter

O estado anterior do P314 está em:
- [P314_antes_conda_explicit.txt](P314_antes_conda_explicit.txt);
- [P314_antes_conda_list.txt](P314_antes_conda_list.txt);
- [P314_antes_pip_freeze.txt](P314_antes_pip_freeze.txt).

O lock anterior está no histórico do git (commit af755db). Para voltar só o projeto:

```powershell
git checkout af755db -- requirements.lock pyproject.toml
& "$env:USERPROFILE\anaconda3\envs\P314\python.exe" -m pip install -r requirements.lock
```

O código novo funciona com o DuckDB 1.5 e com o 2.0.

## Arquivos temporários

Removidos depois da conferência:
- o venv `C:/Users/hcarr/venvs/p314_up`;
- as saídas `C:/motor_execucoes/dependencias_20261023` (pilotos, formação, base e estimação refeitos);
- as duas configurações temporárias `examples/_dependencias_base_*.json`.
