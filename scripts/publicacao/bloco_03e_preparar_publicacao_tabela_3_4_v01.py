from __future__ import annotations
import os

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import csv
import shutil
import sys
import zipfile


ROOT = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

APP = (
    ROOT
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

DATASET = (
    ROOT
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

ORIGEM = (
    DATASET
    / "02_exports_postgresql"
    / "secao_03"
    / "tabela_3_4"
    / "v01"
)

DESTINO = (
    DATASET
    / "03_publicacao"
    / "secao_03"
    / "tabela_3_4"
    / "v01"
)

TABLEAU_DIR = DESTINO / "tableau"
KAGGLE_DIR = DESTINO / "kaggle"
DOC_DIR = DESTINO / "documentacao"

OUTPUT_DIR = APP / "outputs" / "diagnosticos"

RELATORIO = (
    OUTPUT_DIR
    / "03e_preparacao_publicacao_tabela_3_4_v01.txt"
)

ARQUIVO_HISTORICO = (
    ORIGEM
    / "anp_secao_03_tabela_3_4_historico_v01.csv"
)

ARQUIVO_ATUAL = (
    ORIGEM
    / "anp_secao_03_tabela_3_4_atual_v01.csv"
)

ARQUIVO_MANIFESTO_ORIGEM = (
    ORIGEM
    / "anp_secao_03_tabela_3_4_manifesto_v01.csv"
)

COLUNAS_ESPERADAS = [
    "ano_edicao",
    "posicao_no_ano",
    "distribuidora",
    "distribuidora_normalizada",
    "participacao_fracao",
    "participacao_percentual",
    "arquivo_origem",
    "linha_origem",
    "sha256_arquivo",
]


def hash_arquivo(caminho: Path) -> str:
    calculo = sha256()

    with caminho.open("rb") as arquivo:
        for bloco in iter(
            lambda: arquivo.read(1024 * 1024),
            b"",
        ):
            calculo.update(bloco)

    return calculo.hexdigest()


def ler_csv(
    caminho: Path,
) -> tuple[list[str], int]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        leitor = csv.reader(arquivo)

        try:
            cabecalho = next(leitor)
        except StopIteration:
            raise RuntimeError(
                f"CSV vazio: {caminho}"
            )

        quantidade = sum(
            1
            for linha in leitor
            if any(
                valor.strip()
                for valor in linha
            )
        )

    return cabecalho, quantidade


def gravar_csv(
    caminho: Path,
    cabecalho: list[str],
    linhas: list[list[object]],
) -> None:
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with caminho.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        escritor = csv.writer(
            arquivo,
            delimiter=",",
            lineterminator="\n",
        )

        escritor.writerow(cabecalho)
        escritor.writerows(linhas)


def adicionar_arquivo_zip(
    zip_file: zipfile.ZipFile,
    caminho: Path,
    nome_interno: str,
) -> None:
    zip_file.write(
        caminho,
        arcname=nome_interno,
    )


for caminho in [
    ARQUIVO_HISTORICO,
    ARQUIVO_ATUAL,
    ARQUIVO_MANIFESTO_ORIGEM,
]:
    if not caminho.is_file():
        raise FileNotFoundError(
            f"Arquivo obrigatório não encontrado: {caminho}"
        )

    if caminho.stat().st_size == 0:
        raise RuntimeError(
            f"Arquivo obrigatório vazio: {caminho}"
        )


cabecalho_historico, qtd_historico = ler_csv(
    ARQUIVO_HISTORICO
)

cabecalho_atual, qtd_atual = ler_csv(
    ARQUIVO_ATUAL
)

if cabecalho_historico != COLUNAS_ESPERADAS:
    raise RuntimeError(
        "Cabeçalho inesperado no arquivo histórico: "
        + repr(cabecalho_historico)
    )

if cabecalho_atual != COLUNAS_ESPERADAS:
    raise RuntimeError(
        "Cabeçalho inesperado no arquivo atual: "
        + repr(cabecalho_atual)
    )

if qtd_historico != 1137:
    raise RuntimeError(
        "Quantidade histórica inesperada: "
        f"{qtd_historico}"
    )

if qtd_atual != 155:
    raise RuntimeError(
        "Quantidade da edição atual inesperada: "
        f"{qtd_atual}"
    )


if DESTINO.exists():
    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    backup = DESTINO.with_name(
        f"{DESTINO.name}_backup_{timestamp}"
    )

    DESTINO.rename(backup)


TABLEAU_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

KAGGLE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

DOC_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


tableau_historico = (
    TABLEAU_DIR
    / "anp_tabela_3_4_historico_2018_2025.csv"
)

tableau_atual = (
    TABLEAU_DIR
    / "anp_tabela_3_4_edicao_2025.csv"
)

kaggle_historico = (
    KAGGLE_DIR
    / "anp_tabela_3_4_historico_2018_2025.csv"
)

kaggle_atual = (
    KAGGLE_DIR
    / "anp_tabela_3_4_edicao_2025.csv"
)

for origem, destino in [
    (
        ARQUIVO_HISTORICO,
        tableau_historico,
    ),
    (
        ARQUIVO_ATUAL,
        tableau_atual,
    ),
    (
        ARQUIVO_HISTORICO,
        kaggle_historico,
    ),
    (
        ARQUIVO_ATUAL,
        kaggle_atual,
    ),
]:
    shutil.copy2(
        origem,
        destino,
    )


dicionario = DOC_DIR / "dicionario_dados.csv"

linhas_dicionario = [
    [
        "ano_edicao",
        "integer",
        "Ano da edição do Anuário Estatístico da ANP.",
        "Não",
    ],
    [
        "posicao_no_ano",
        "integer",
        "Posição da distribuidora no respectivo ano, ordenada pela participação decrescente.",
        "Não",
    ],
    [
        "distribuidora",
        "text",
        "Nome da distribuidora conforme registrado na fonte.",
        "Não",
    ],
    [
        "distribuidora_normalizada",
        "text",
        "Nome normalizado para apoio a agrupamentos e comparações.",
        "Não",
    ],
    [
        "participacao_fracao",
        "numeric",
        "Participação expressa como fração entre 0 e 1.",
        "Não",
    ],
    [
        "participacao_percentual",
        "numeric",
        "Participação expressa em percentual entre 0 e 100.",
        "Não",
    ],
    [
        "arquivo_origem",
        "text",
        "Nome do arquivo CSV original da ANP.",
        "Não",
    ],
    [
        "linha_origem",
        "integer",
        "Número da linha no arquivo de origem.",
        "Não",
    ],
    [
        "sha256_arquivo",
        "text",
        "Hash SHA-256 do arquivo original utilizado na carga.",
        "Não",
    ],
]

gravar_csv(
    dicionario,
    [
        "campo",
        "tipo",
        "descricao",
        "permite_nulo",
    ],
    linhas_dicionario,
)


readme = DOC_DIR / "README.md"

conteudo_readme = f"""# Participação das distribuidoras nas vendas nacionais de óleo diesel

## Identificação

- Projeto: ANP — Anuário Estatístico Brasileiro do Petróleo, Gás Natural e Biocombustíveis
- Seção: 03 — Comercialização
- Tabela de origem: 3.4
- Período: 2018 a 2025
- Versão do pacote: v01
- Data de geração: {datetime.now(timezone.utc).isoformat()}

## Conteúdo

O conjunto apresenta a participação das distribuidoras nas vendas nacionais de óleo diesel.

Foram produzidos dois arquivos:

- `anp_tabela_3_4_historico_2018_2025.csv`: série histórica completa;
- `anp_tabela_3_4_edicao_2025.csv`: recorte da edição mais recente.

## Quantidade de registros

- Histórico: {qtd_historico}
- Edição 2025: {qtd_atual}
- Anos disponíveis: 8

## Tratamento realizado

Os arquivos originais foram carregados na camada `anp_raw`.

A preparação técnica foi realizada na camada `anp_stage`, incluindo:

- identificação das colunas de distribuidora e participação;
- conversão de números com vírgula decimal;
- identificação da escala utilizada em cada edição;
- padronização das participações em fração e percentual;
- preservação do arquivo, linha e hash de origem.

As edições de 2018 e de 2021 a 2025 utilizaram valores em escala fracionária entre 0 e 1.

As edições de 2019 e 2020 utilizaram valores em escala percentual entre 0 e 100.

Uma linha sem valor analítico foi excluída da materialização e preservada na camada bruta.

## Fonte analítica

- `anp_stage.participacao_distribuidoras_diesel_v01`
- `anp_mart.vw_participacao_distribuidoras_diesel_historico_v01`
- `anp_mart.vw_participacao_distribuidoras_diesel_atual_v01`
- `anp_mart.vw_resumo_participacao_distribuidoras_diesel_v01`

## Uso sugerido

O arquivo histórico é indicado para:

- séries temporais;
- evolução da concentração de mercado;
- comparação entre distribuidoras;
- dashboards no Tableau;
- análises em notebooks do Kaggle.

O arquivo da edição de 2025 é indicado para análises do cenário mais recente.

## Integridade

Os arquivos originais não foram alterados.

O pacote inclui um manifesto com tamanho e hash SHA-256 dos arquivos publicados.
"""

readme.write_text(
    conteudo_readme,
    encoding="utf-8",
)


manifesto_publicacao = (
    DOC_DIR
    / "manifesto_publicacao.csv"
)

arquivos_manifesto = [
    tableau_historico,
    tableau_atual,
    kaggle_historico,
    kaggle_atual,
    dicionario,
    readme,
]

linhas_manifesto = []

for arquivo in arquivos_manifesto:
    linhas_manifesto.append([
        str(
            arquivo.relative_to(
                DESTINO
            )
        ).replace("\\", "/"),
        arquivo.stat().st_size,
        hash_arquivo(arquivo),
    ])

gravar_csv(
    manifesto_publicacao,
    [
        "arquivo",
        "tamanho_bytes",
        "sha256",
    ],
    linhas_manifesto,
)


zip_tableau = (
    DESTINO
    / "anp_tabela_3_4_tableau_v01.zip"
)

with zipfile.ZipFile(
    zip_tableau,
    "w",
    compression=zipfile.ZIP_DEFLATED,
) as pacote:
    adicionar_arquivo_zip(
        pacote,
        tableau_historico,
        tableau_historico.name,
    )

    adicionar_arquivo_zip(
        pacote,
        tableau_atual,
        tableau_atual.name,
    )

    adicionar_arquivo_zip(
        pacote,
        dicionario,
        dicionario.name,
    )

    adicionar_arquivo_zip(
        pacote,
        readme,
        readme.name,
    )


zip_kaggle = (
    DESTINO
    / "anp_tabela_3_4_kaggle_v01.zip"
)

with zipfile.ZipFile(
    zip_kaggle,
    "w",
    compression=zipfile.ZIP_DEFLATED,
) as pacote:
    adicionar_arquivo_zip(
        pacote,
        kaggle_historico,
        kaggle_historico.name,
    )

    adicionar_arquivo_zip(
        pacote,
        kaggle_atual,
        kaggle_atual.name,
    )

    adicionar_arquivo_zip(
        pacote,
        dicionario,
        dicionario.name,
    )

    adicionar_arquivo_zip(
        pacote,
        readme,
        readme.name,
    )

    adicionar_arquivo_zip(
        pacote,
        manifesto_publicacao,
        manifesto_publicacao.name,
    )


linhas_relatorio = [
    "BLOCO 03E - PREPARACAO DO PACOTE DE PUBLICACAO",
    "",
    "STATUS=APROVADO_PREPARACAO_PUBLICACAO_TABELA_3_4_V01",
    f"ORIGEM={ORIGEM}",
    f"DESTINO={DESTINO}",
    f"REGISTROS_HISTORICO={qtd_historico}",
    f"REGISTROS_ATUAL={qtd_atual}",
    f"QTD_ANOS=8",
    f"PACOTE_TABLEAU={zip_tableau}",
    f"PACOTE_KAGGLE={zip_kaggle}",
    f"DICIONARIO={dicionario}",
    f"README={readme}",
    f"MANIFESTO={manifesto_publicacao}",
    "ARQUIVOS_ORIGINAIS_ALTERADOS=false",
    "ERRO_FINAL=",
]

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

RELATORIO.write_text(
    "\n".join(linhas_relatorio) + "\n",
    encoding="utf-8",
)

print(
    "\n".join(linhas_relatorio)
)
