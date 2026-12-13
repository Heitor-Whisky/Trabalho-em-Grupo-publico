# Versionamento do projeto

O Git registra o código, os testes, as dependências declaradas, os exemplos, a documentação e, sob `data/`, o que reproduz e documenta as entregas. O remoto é `origin`, no GitHub. Commit e push acontecem ao fim de cada fase de uma versão, depois da suíte e do CI.

## O que entra sob `data/`

O `.gitignore` exclui `/data/` para que nada entre por acidente. Tudo o que está sob essa pasta no Git entrou de propósito, com `git add -f`. Isso vale para cerca de 2 mil arquivos, e um arquivo novo só entra se for forçado.

| Entra, com `git add -f` | Fica só em disco |
|---|---|
| Scripts e configurações de cada versão, cadeias, logs e `LEIA_ME` (`versionado/audits`, `versionado/research`) | Fontes brutas e gerações locais (`data/raw`, `data/generations`, `data/current.json`) |
| Manifestos, travas, selos e tabelas pequenas de conferência | Camada analítica longa e partições das rodadas |
| Painel de cada entrega (`painel_fundamentos.parquet`) e base didática (`base_principal.parquet`, dicionários, cenários) | Painel reapresentado completo e CSV grandes do painel |
| Insumos da preparação da base, desde a v15.5 | Insumos das camadas de formação e painel: preços, séries da B3 e versões do RAD |
| Documentos de evidência citados pelas curadorias | Pastas `PAINEL_*_export/` e Excel do painel (`PAINEL_FUNDAMENTOS_MESTRADO*.xlsx`), refeitos pelo exportador |

As planilhas `BASE_ESTUDO_MESTRADO_*.xlsx`, na raiz, entram no Git. [scripts/verificar_clone.py](../scripts/verificar_clone.py) diz o que uma cópia consegue refazer: estimação e base a partir do que está no Git; formação e painel só com os arquivos locais da pesquisa.

## Regra de retenção

- **Previsões da estimação.** Desde a v15.5, os `previsoes*.parquet` não são versionados, e o sha256 de cada um fica no manifesto da estimação.
- **Previsões antigas.** Os arquivos de v14.1 a v15.3 saem do índice com `git rm --cached`, depois de conferir o sha256 nos manifestos. Os arquivos ficam em disco e no histórico, mas um clone novo não os recebe mais nessas entregas preservadas.
- **Histórico.** Não se reescreve o histórico. O `.git` continua no OneDrive até depois da defesa, com a mudança registrada como pendência.
- **Limpeza.** Não remova objetos soltos nem rode limpeza destrutiva só para ganhar espaço: eles podem guardar material de recuperação ainda não inventariado.
- **Arquivos fora do Git.** Quando apagar, siga [RETENCAO.md](operacao/RETENCAO.md). Os manifestos e o catálogo `ENTREGA_FINAL` identificam as entregas, e os hashes permitem conferir as entradas locais.
- **Entregas preservadas.** Não são editadas. Uma correção vira errata no histórico da versão seguinte.

## Clonar e reproduzir

Um clone permite instalar e usar o extrator genérico, a interface e a suíte de testes. Alguns testes leem arquivos de `data/` que estão no Git; os que dependem de arquivo local pulam quando ele falta. Para refazer a formação e o painel, são necessários também os arquivos locais da pesquisa. Alguns caminhos das receitas são próprios da máquina original e precisam ser relocalizados, mantendo os hashes das entradas.

## Verificação

```powershell
git status --short --branch
git log -5 --oneline
git fsck --full --no-dangling
python scripts/verificar_clone.py
```

O passo a passo de uma entrega está em [COMO_FAZER_UMA_VERSAO.md](operacao/COMO_FAZER_UMA_VERSAO.md).
