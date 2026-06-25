from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CURADO_V1_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_curado_secao_01"
)

CURADO_V2_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_curado_secao_01_v2"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_HISTORICO_V1 = (
    CATALOGO_DIR
    / "anp_anuario_historico_identidade_final_secao_01.csv"
)

ARQ_MASTER_V1 = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_edicao_mais_recente_secao_01.csv"
)

ARQ_CANDIDATOS = (
    CATALOGO_DIR
    / "anp_anuario_candidatos_nivel_observacao_secao_01.csv"
)

ARQ_HISTORICO_V2 = (
    CATALOGO_DIR
    / "anp_anuario_historico_identidade_final_secao_01_v2.csv"
)

ARQ_MASTER_V2 = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_edicao_mais_recente_secao_01_v2.csv"
)

ARQ_MAPA_REIDENTIFICACAO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_reidentificacao_subregional_secao_01.csv"
)

ARQ_MANIFEST_V2 = (
    CATALOGO_DIR
    / "anp_anuario_manifest_curado_secao_01_v2.csv"
)

ARQ_RESUMO_V2 = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_semantica_secao_01_v2.csv"
)

ARQ_COLISOES_V2 = (
    CATALOGO_DIR
    / "anp_anuario_colisoes_identidade_semantica_secao_01_v2.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_materializacao_semantica_secao_01_v2.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02g_c_a_materializacao_semantica_v2_secao_01.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(
    valor: str | None,
) -> str:
    if valor is None:
        return ""

    valor = str(valor).replace(
        "\xa0",
        " ",
    )

    valor = re.sub(
        r"\s+",
        " ",
        valor,
    )

    return valor.strip()


def inteiro(
    valor: str | None,
) -> int:
    texto = limpar(valor)

    return int(texto) if texto.isdigit() else 0


def sem_acentos(
    valor: str,
) -> str:
    texto = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(
            caractere
        )
    )


def normalizar(
    valor: str | None,
) -> str:
    texto = limpar(valor)
    texto = sem_acentos(texto)
    texto = texto.casefold()

    texto = re.sub(
        r"\s*\(\s*\d+\s*\)\s*$",
        "",
        texto,
    )

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    texto = re.sub(
        r"\s+",
        " ",
        texto,
    )

    return texto.strip()


def json_estavel(
    valores: dict[str, str],
) -> str:
    return json.dumps(
        valores,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def ler_json(
    valor: str | None,
) -> dict[str, str]:
    texto = limpar(valor)

    if texto == "":
        return {}

    try:
        objeto = json.loads(texto)

    except Exception:
        return {}

    if not isinstance(objeto, dict):
        return {}

    return {
        limpar(chave): limpar(valor)
        for chave, valor in objeto.items()
    }


def hash_identidade(
    codigo_recurso: str,
    identidade_json: str,
) -> str:
    texto = (
        f"{codigo_recurso}|"
        f"{identidade_json}"
    )

    return hashlib.sha256(
        texto.encode("utf-8")
    ).hexdigest()[:24]


def hash_arquivo(
    caminho: Path,
) -> str:
    sha = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        while True:
            bloco = arquivo.read(
                1024 * 1024
            )

            if not bloco:
                break

            sha.update(bloco)

    return sha.hexdigest()


def codigo_por_arquivo(
    caminho: Path,
) -> str:
    match = re.search(
        r"tabela_(\d+)_(\d+)\.csv$",
        caminho.name,
        flags=re.IGNORECASE,
    )

    if not match:
        return caminho.stem

    return (
        f"Tabela {match.group(1)}."
        f"{match.group(2)}"
    )


def ler_csv(
    caminho: Path,
    delimiter: str,
) -> tuple[list[dict[str, str]], list[str]]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        reader = csv.DictReader(
            arquivo,
            delimiter=delimiter,
        )

        registros = list(reader)
        campos = list(
            reader.fieldnames or []
        )

    return registros, campos


def escrever_csv_atomico(
    caminho: Path,
    registros: list[dict[str, str]],
    campos: list[str],
    delimiter: str,
) -> None:
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporario = caminho.with_suffix(
        caminho.suffix + ".tmp"
    )

    with temporario.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        writer = csv.DictWriter(
            arquivo,
            fieldnames=campos,
            delimiter=delimiter,
            extrasaction="ignore",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


def inserir_campo(
    campos: list[str],
    novo_campo: str,
    depois_de: str | None = None,
) -> list[str]:
    if novo_campo in campos:
        return list(campos)

    resultado = list(campos)

    if (
        depois_de
        and depois_de in resultado
    ):
        indice = (
            resultado.index(depois_de)
            + 1
        )

        resultado.insert(
            indice,
            novo_campo,
        )

    else:
        resultado.append(
            novo_campo
        )

    return resultado


def criar_identidade_subregional(
    codigo: str,
    subregiao: str,
    ano: str,
) -> tuple[str, str]:
    identidade = {
        "ano": limpar(ano),
        "subregiao_geografica": (
            normalizar(subregiao)
        ),
    }

    identidade_json = json_estavel(
        identidade
    )

    return (
        identidade_json,
        hash_identidade(
            codigo,
            identidade_json,
        ),
    )


def corrigir_dimensoes_curadas(
    dimensoes: dict[str, str],
    subregiao: str,
) -> dict[str, str]:
    resultado = dict(
        dimensoes
    )

    resultado["pais"] = ""
    resultado[
        "subregiao_geografica"
    ] = subregiao

    return resultado


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        CURADO_V1_DIR,
        ARQ_HISTORICO_V1,
        ARQ_MASTER_V1,
        ARQ_CANDIDATOS,
    ]

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    if ausentes:
        for caminho in ausentes:
            print(
                f"[ERRO] Entrada ausente: "
                f"{caminho}"
            )
        return

    candidatos, _ = ler_csv(
        ARQ_CANDIDATOS,
        ";",
    )

    candidatos_aprovados = {}

    for row in candidatos:
        if (
            limpar(
                row.get(
                    "confianca_candidatura"
                )
            )
            != "alta"
        ):
            continue

        if (
            limpar(
                row.get(
                    "nivel_candidato"
                )
            )
            != "agregado_subregional"
        ):
            continue

        candidatos_aprovados[
            limpar(
                row.get(
                    "entidade_normalizada"
                )
            )
        ] = limpar(
            row.get(
                "entidade_principal"
            )
        )

    erros = []

    if len(
        candidatos_aprovados
    ) != 4:
        erros.append(
            "quantidade_candidatos_aprovados_"
            f"esperada_4_observada_"
            f"{len(candidatos_aprovados)}"
        )

    if CURADO_V2_DIR.exists():
        shutil.rmtree(
            CURADO_V2_DIR
        )

    CURADO_V2_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    arquivos_v1 = sorted(
        CURADO_V1_DIR.glob(
            "anp_anuario_curado_secao_01_*.csv"
        )
    )

    mapa_reidentificacao = []
    manifest_v2 = []
    resumo_por_serie: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    ids_curados_v2 = set()
    colisoes = []

    total_linhas_curadas = 0
    total_reclassificadas = 0

    mapa_por_codigo_id_antigo: dict[
        tuple[str, str],
        dict[str, str],
    ] = {}

    for indice, caminho_v1 in enumerate(
        arquivos_v1,
        start=1,
    ):
        codigo = codigo_por_arquivo(
            caminho_v1
        )

        registros, campos_v1 = ler_csv(
            caminho_v1,
            ",",
        )

        possui_geografia = (
            "pais" in campos_v1
            or "regiao_geografica"
            in campos_v1
        )

        campos_v2 = list(
            campos_v1
        )

        if possui_geografia:
            campos_v2 = inserir_campo(
                campos_v2,
                "subregiao_geografica",
                "regiao_geografica",
            )

        saida = []

        for row in registros:
            row_v2 = dict(row)

            if possui_geografia:
                row_v2.setdefault(
                    "subregiao_geografica",
                    "",
                )

            rotulo = (
                limpar(
                    row.get(
                        "entidade_observacao"
                    )
                )
                or limpar(
                    row.get("pais")
                )
            )

            rotulo_norm = normalizar(
                rotulo
            )

            reclassificar = (
                rotulo_norm
                in candidatos_aprovados
                and limpar(
                    row.get(
                        "tipo_identidade"
                    )
                )
                == "pais_ano"
            )

            id_antigo = limpar(
                row.get(
                    "id_identidade_observacao"
                )
            )

            id_novo = id_antigo
            identidade_nova_json = limpar(
                row.get(
                    "identidade_final_json"
                )
            )

            if reclassificar:
                subregiao = (
                    candidatos_aprovados[
                        rotulo_norm
                    ]
                )

                (
                    identidade_nova_json,
                    id_novo,
                ) = criar_identidade_subregional(
                    codigo,
                    subregiao,
                    limpar(
                        row.get("ano")
                    ),
                )

                dimensoes_curadas = ler_json(
                    row.get(
                        "dimensoes_curadas_json"
                    )
                )

                dimensoes_curadas_v2 = (
                    corrigir_dimensoes_curadas(
                        dimensoes_curadas,
                        subregiao,
                    )
                )

                row_v2.update({
                    "id_identidade_observacao": (
                        id_novo
                    ),
                    "tipo_identidade": (
                        "agregado_subregional_ano"
                    ),
                    "nivel_observacao": (
                        "agregado_subregional"
                    ),
                    "entidade_observacao": (
                        subregiao
                    ),
                    "subregiao_geografica": (
                        subregiao
                    ),
                    "pais": "",
                    "dimensoes_curadas_json": (
                        json_estavel(
                            dimensoes_curadas_v2
                        )
                    ),
                    "identidade_final_json": (
                        identidade_nova_json
                    ),
                })

                mapa_row = {
                    "codigo_recurso": codigo,
                    "arquivo_curado_v1": (
                        caminho_v1.name
                    ),
                    "ano": limpar(
                        row.get("ano")
                    ),
                    "entidade_observacao": (
                        subregiao
                    ),
                    "regiao_geografica_pai": (
                        limpar(
                            row.get(
                                "regiao_geografica"
                            )
                        )
                    ),
                    "id_identidade_v1": (
                        id_antigo
                    ),
                    "id_identidade_v2": (
                        id_novo
                    ),
                    "tipo_identidade_v1": (
                        limpar(
                            row.get(
                                "tipo_identidade"
                            )
                        )
                    ),
                    "tipo_identidade_v2": (
                        "agregado_subregional_ano"
                    ),
                    "identidade_v1_json": (
                        limpar(
                            row.get(
                                "identidade_final_json"
                            )
                        )
                    ),
                    "identidade_v2_json": (
                        identidade_nova_json
                    ),
                    "motivo_reidentificacao": (
                        "rotulo_subregional_"
                        "aprovado_em_auditoria_02g_b"
                    ),
                    "status": (
                        "reidentificado_v2"
                    ),
                }

                mapa_reidentificacao.append(
                    mapa_row
                )

                mapa_por_codigo_id_antigo[
                    (
                        codigo,
                        id_antigo,
                    )
                ] = mapa_row

                total_reclassificadas += 1

                resumo_por_serie[
                    codigo
                ]["reclassificadas"] += 1

            chave_id = (
                codigo,
                id_novo,
            )

            if chave_id in ids_curados_v2:
                colisoes.append({
                    "escopo": (
                        "curado_v2"
                    ),
                    "codigo_recurso": codigo,
                    "ano_anuario": limpar(
                        row.get(
                            "ano_anuario_selecionado"
                        )
                    ),
                    "id_identidade_v2": (
                        id_novo
                    ),
                    "id_registro": limpar(
                        row.get(
                            "id_registro_selecionado"
                        )
                    ),
                    "motivo": (
                        "id_duplicado_no_curado_v2"
                    ),
                })

            ids_curados_v2.add(
                chave_id
            )

            tipo_final = limpar(
                row_v2.get(
                    "tipo_identidade"
                )
            )

            resumo_por_serie[
                codigo
            ]["identidades"] += 1

            resumo_por_serie[
                codigo
            ][tipo_final] += 1

            classificacao = limpar(
                row_v2.get(
                    "classificacao_revisao_historica"
                )
            )

            if classificacao:
                resumo_por_serie[
                    codigo
                ][
                    f"revisao::{classificacao}"
                ] += 1

            cobertura = limpar(
                row_v2.get(
                    "status_cobertura_edicao_2025"
                )
            )

            if cobertura:
                resumo_por_serie[
                    codigo
                ][
                    f"cobertura::{cobertura}"
                ] += 1

            saida.append(
                row_v2
            )

        caminho_v2 = (
            CURADO_V2_DIR
            / caminho_v1.name
        )

        escrever_csv_atomico(
            caminho_v2,
            saida,
            campos_v2,
            ",",
        )

        total_linhas_curadas += len(
            saida
        )

        manifest_v2.append({
            "codigo_recurso": codigo,
            "arquivo_saida": str(
                caminho_v2.relative_to(
                    DATASET_DIR
                )
            ).replace("\\", "/"),
            "qtd_linhas": str(
                len(saida)
            ),
            "qtd_colunas": str(
                len(campos_v2)
            ),
            "colunas_json": json.dumps(
                campos_v2,
                ensure_ascii=False,
            ),
            "sha256": hash_arquivo(
                caminho_v2
            ),
            "status": (
                "curado_semantico_v2_"
                "nao_promovido"
            ),
        })

        print(
            f"[PROGRESSO CURADO] "
            f"{indice}/{len(arquivos_v1)} | "
            f"{codigo} | "
            f"linhas={len(saida)} | "
            f"reclassificadas="
            f"{resumo_por_serie[codigo]['reclassificadas']}"
        )

    historico_v1, campos_historico_v1 = ler_csv(
        ARQ_HISTORICO_V1,
        ";",
    )

    campos_historico_v2 = list(
        campos_historico_v1
    )

    for campo in [
        "id_identidade_observacao_v1",
        "tipo_identidade_v1",
        "dimensoes_semanticas_v2_json",
        "fl_reclassificado_subregional",
    ]:
        campos_historico_v2 = inserir_campo(
            campos_historico_v2,
            campo,
        )

    historico_v2 = []
    chaves_edicao = set()
    historico_reidentificado = 0
    selecionados_historico = 0

    for row in historico_v1:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        id_antigo = limpar(
            row.get(
                "id_identidade_observacao"
            )
        )

        tipo_antigo = limpar(
            row.get(
                "tipo_identidade"
            )
        )

        dimensoes_harmonizadas = ler_json(
            row.get(
                "dimensoes_harmonizadas_json"
            )
        )

        pais = limpar(
            dimensoes_harmonizadas.get(
                "pais"
            )
        )

        pais_norm = normalizar(
            pais
        )

        ano = limpar(
            row.get(
                "ano_observacao"
            )
        )

        row_v2 = dict(row)

        row_v2[
            "id_identidade_observacao_v1"
        ] = id_antigo

        row_v2[
            "tipo_identidade_v1"
        ] = tipo_antigo

        row_v2[
            "fl_reclassificado_subregional"
        ] = "0"

        dimensoes_semanticas = (
            ler_json(
                row.get(
                    "dimensoes_comparacao_json"
                )
            )
        )

        if (
            pais_norm
            in candidatos_aprovados
            and tipo_antigo == "pais_ano"
        ):
            subregiao = (
                candidatos_aprovados[
                    pais_norm
                ]
            )

            (
                identidade_json_v2,
                id_v2,
            ) = criar_identidade_subregional(
                codigo,
                subregiao,
                ano,
            )

            dimensoes_semanticas = (
                corrigir_dimensoes_curadas(
                    dimensoes_semanticas,
                    subregiao,
                )
            )

            row_v2[
                "id_identidade_observacao"
            ] = id_v2

            row_v2[
                "tipo_identidade"
            ] = (
                "agregado_subregional_ano"
            )

            row_v2[
                "identidade_final_json"
            ] = identidade_json_v2

            row_v2[
                "fl_reclassificado_subregional"
            ] = "1"

            historico_reidentificado += 1

        row_v2[
            "dimensoes_semanticas_v2_json"
        ] = json_estavel(
            dimensoes_semanticas
        )

        chave_edicao = (
            codigo,
            limpar(
                row_v2.get(
                    "ano_anuario"
                )
            ),
            limpar(
                row_v2.get(
                    "id_identidade_observacao"
                )
            ),
        )

        if chave_edicao in chaves_edicao:
            colisoes.append({
                "escopo": (
                    "historico_v2_mesma_edicao"
                ),
                "codigo_recurso": codigo,
                "ano_anuario": (
                    chave_edicao[1]
                ),
                "id_identidade_v2": (
                    chave_edicao[2]
                ),
                "id_registro": limpar(
                    row_v2.get(
                        "id_registro"
                    )
                ),
                "motivo": (
                    "identidade_repetida_"
                    "na_mesma_edicao"
                ),
            })

        chaves_edicao.add(
            chave_edicao
        )

        if (
            limpar(
                row_v2.get(
                    "fl_selecionado_curadoria"
                )
            )
            == "1"
        ):
            selecionados_historico += 1

        historico_v2.append(
            row_v2
        )

    escrever_csv_atomico(
        ARQ_HISTORICO_V2,
        historico_v2,
        campos_historico_v2,
        ";",
    )

    master_v1, campos_master_v1 = ler_csv(
        ARQ_MASTER_V1,
        ";",
    )

    campos_master_v2 = list(
        campos_master_v1
    )

    for campo in [
        "id_identidade_observacao_v1",
        "tipo_identidade_v1",
        "subregiao_geografica",
        "fl_reclassificado_subregional",
    ]:
        campos_master_v2 = inserir_campo(
            campos_master_v2,
            campo,
        )

    master_v2 = []
    master_reclassificado = 0

    for row in master_v1:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        id_antigo = limpar(
            row.get(
                "id_identidade_observacao"
            )
        )

        mapa = (
            mapa_por_codigo_id_antigo.get(
                (
                    codigo,
                    id_antigo,
                )
            )
        )

        row_v2 = dict(row)

        row_v2[
            "id_identidade_observacao_v1"
        ] = id_antigo

        row_v2[
            "tipo_identidade_v1"
        ] = limpar(
            row.get(
                "tipo_identidade"
            )
        )

        row_v2[
            "subregiao_geografica"
        ] = ""

        row_v2[
            "fl_reclassificado_subregional"
        ] = "0"

        if mapa:
            subregiao = mapa[
                "entidade_observacao"
            ]

            dimensoes_curadas = ler_json(
                row.get(
                    "dimensoes_curadas_json"
                )
            )

            dimensoes_curadas_v2 = (
                corrigir_dimensoes_curadas(
                    dimensoes_curadas,
                    subregiao,
                )
            )

            row_v2.update({
                "id_identidade_observacao": (
                    mapa[
                        "id_identidade_v2"
                    ]
                ),
                "tipo_identidade": (
                    "agregado_subregional_ano"
                ),
                "nivel_observacao": (
                    "agregado_subregional"
                ),
                "entidade_observacao": (
                    subregiao
                ),
                "subregiao_geografica": (
                    subregiao
                ),
                "dimensoes_curadas_json": (
                    json_estavel(
                        dimensoes_curadas_v2
                    )
                ),
                "identidade_final_json": (
                    mapa[
                        "identidade_v2_json"
                    ]
                ),
                "fl_reclassificado_subregional": (
                    "1"
                ),
            })

            master_reclassificado += 1

        master_v2.append(
            row_v2
        )

    escrever_csv_atomico(
        ARQ_MASTER_V2,
        master_v2,
        campos_master_v2,
        ";",
    )

    campos_mapa = [
        "codigo_recurso",
        "arquivo_curado_v1",
        "ano",
        "entidade_observacao",
        "regiao_geografica_pai",
        "id_identidade_v1",
        "id_identidade_v2",
        "tipo_identidade_v1",
        "tipo_identidade_v2",
        "identidade_v1_json",
        "identidade_v2_json",
        "motivo_reidentificacao",
        "status",
    ]

    mapa_reidentificacao.sort(
        key=lambda row: (
            row["codigo_recurso"],
            inteiro(
                row["ano"]
            ),
            normalizar(
                row[
                    "entidade_observacao"
                ]
            ),
        )
    )

    escrever_csv_atomico(
        ARQ_MAPA_REIDENTIFICACAO,
        mapa_reidentificacao,
        campos_mapa,
        ";",
    )

    campos_manifest = [
        "codigo_recurso",
        "arquivo_saida",
        "qtd_linhas",
        "qtd_colunas",
        "colunas_json",
        "sha256",
        "status",
    ]

    escrever_csv_atomico(
        ARQ_MANIFEST_V2,
        manifest_v2,
        campos_manifest,
        ";",
    )

    campos_colisoes = [
        "escopo",
        "codigo_recurso",
        "ano_anuario",
        "id_identidade_v2",
        "id_registro",
        "motivo",
    ]

    escrever_csv_atomico(
        ARQ_COLISOES_V2,
        colisoes,
        campos_colisoes,
        ";",
    )

    resumo_v2 = []

    for codigo in sorted(
        resumo_por_serie
    ):
        contagem = resumo_por_serie[
            codigo
        ]

        revisoes = {
            chave.split(
                "::",
                1,
            )[1]: valor
            for chave, valor
            in contagem.items()
            if chave.startswith(
                "revisao::"
            )
        }

        coberturas = {
            chave.split(
                "::",
                1,
            )[1]: valor
            for chave, valor
            in contagem.items()
            if chave.startswith(
                "cobertura::"
            )
        }

        resumo_v2.append({
            "codigo_recurso": codigo,
            "qtd_identidades": str(
                contagem["identidades"]
            ),
            "qtd_pais_ano": str(
                contagem["pais_ano"]
            ),
            "qtd_agregado_regional_ano": str(
                contagem[
                    "agregado_regional_ano"
                ]
            ),
            "qtd_agregado_subregional_ano": str(
                contagem[
                    "agregado_subregional_ano"
                ]
            ),
            "qtd_tipo_petroleo_ano": str(
                contagem[
                    "tipo_petroleo_ano"
                ]
            ),
            "qtd_agregado_contextual": str(
                contagem[
                    "agregado_contextual"
                ]
            ),
            "qtd_reclassificadas_v2": str(
                contagem[
                    "reclassificadas"
                ]
            ),
            "classificacoes_revisao_json": (
                json.dumps(
                    dict(
                        sorted(
                            revisoes.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "status_cobertura_json": (
                json.dumps(
                    dict(
                        sorted(
                            coberturas.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
        })

    campos_resumo = [
        "codigo_recurso",
        "qtd_identidades",
        "qtd_pais_ano",
        "qtd_agregado_regional_ano",
        "qtd_agregado_subregional_ano",
        "qtd_tipo_petroleo_ano",
        "qtd_agregado_contextual",
        "qtd_reclassificadas_v2",
        "classificacoes_revisao_json",
        "status_cobertura_json",
    ]

    escrever_csv_atomico(
        ARQ_RESUMO_V2,
        resumo_v2,
        campos_resumo,
        ";",
    )

    reclassificadas_por_serie = Counter(
        row["codigo_recurso"]
        for row in mapa_reidentificacao
    )

    rotulos_reclassificados = {
        normalizar(
            row["entidade_observacao"]
        )
        for row in mapa_reidentificacao
    }

    total_manifest = sum(
        inteiro(
            row.get("qtd_linhas")
        )
        for row in manifest_v2
    )

    criterios = {
        "oito_arquivos_v1": (
            len(arquivos_v1) == 8
        ),
        "oito_arquivos_v2": (
            len(manifest_v2) == 8
        ),
        "8520_linhas_curadas_v2": (
            total_linhas_curadas
            == 8520
        ),
        "manifest_reconciliado": (
            total_manifest
            == 8520
        ),
        "124_identidades_reclassificadas": (
            total_reclassificadas
            == 124
        ),
        "quatro_rotulos_reclassificados": (
            len(
                rotulos_reclassificados
            )
            == 4
        ),
        "tabela_1_3_com_62": (
            reclassificadas_por_serie[
                "Tabela 1.3"
            ]
            == 62
        ),
        "tabela_1_8_com_62": (
            reclassificadas_por_serie[
                "Tabela 1.8"
            ]
            == 62
        ),
        "38299_linhas_historicas_v2": (
            len(historico_v2)
            == 38299
        ),
        "8520_selecionadas_historico": (
            selecionados_historico
            == 8520
        ),
        "8520_linhas_master_v2": (
            len(master_v2)
            == 8520
        ),
        "124_linhas_master_reclassificadas": (
            master_reclassificado
            == 124
        ),
        "zero_colisoes": (
            len(colisoes) == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_V2_PARA_PROMOCAO_CONTROLADA"
        if all(
            criterios.values()
        )
        else "REVISAR_MATERIALIZACAO_SEMANTICA_V2"
    )

    linhas = []
    linhas.append(
        "# Materialização Semântica V2 — Seção 1"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Arquivos V2 materializados: "
        f"{len(manifest_v2)}"
    )
    linhas.append(
        f"- Linhas curadas V2: "
        f"{total_linhas_curadas}"
    )
    linhas.append(
        f"- Identidades reclassificadas: "
        f"{total_reclassificadas}"
    )
    linhas.append(
        f"- Rótulos reclassificados: "
        f"{len(rotulos_reclassificados)}"
    )
    linhas.append(
        f"- Linhas históricas V2: "
        f"{len(historico_v2)}"
    )
    linhas.append(
        f"- Linhas históricas reidentificadas: "
        f"{historico_reidentificado}"
    )
    linhas.append(
        f"- Linhas master V2: "
        f"{len(master_v2)}"
    )
    linhas.append(
        f"- Colisões: {len(colisoes)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Reclassificações por série"
    )
    linhas.append("")

    for codigo, quantidade in sorted(
        reclassificadas_por_serie.items()
    ):
        linhas.append(
            f"- {codigo}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Rótulos aprovados"
    )
    linhas.append("")

    for rotulo in sorted(
        candidatos_aprovados.values()
    ):
        linhas.append(
            f"- {rotulo}"
        )

    linhas.append("")
    linhas.append("## Decisão semântica")
    linhas.append("")
    linhas.append(
        "Os quatro rótulos deixaram de ser representados "
        "como países na camada V2."
    )
    linhas.append(
        "`regiao_geografica` preserva a região-pai."
    )
    linhas.append(
        "`subregiao_geografica` identifica o agregado "
        "sub-regional."
    )
    linhas.append(
        "O campo `pais` permanece vazio para essas "
        "observações."
    )
    linhas.append(
        "Os IDs anteriores foram preservados no mapa de "
        "reidentificação."
    )
    linhas.append(
        "A pasta V1 não foi alterada nem promovida."
    )
    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas.append("")
        linhas.append("## Erros")
        linhas.append("")

        for erro in erros:
            linhas.append(
                f"- {erro}"
            )

    linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"arquivos_v2={len(manifest_v2)} | "
            f"linhas_v2={total_linhas_curadas} | "
            f"reclassificadas={total_reclassificadas} | "
            f"rotulos={len(rotulos_reclassificados)} | "
            f"historico_v2={len(historico_v2)} | "
            f"historico_reidentificado={historico_reidentificado} | "
            f"master_v2={len(master_v2)} | "
            f"colisoes={len(colisoes)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Materializacao semantica V2 concluida."
    )
    print(
        f"[OK] Arquivos V2: "
        f"{len(manifest_v2)}"
    )
    print(
        f"[OK] Linhas curadas V2: "
        f"{total_linhas_curadas}"
    )
    print(
        f"[OK] Identidades reclassificadas: "
        f"{total_reclassificadas}"
    )
    print(
        f"[OK] Rotulos reclassificados: "
        f"{len(rotulos_reclassificados)}"
    )
    print(
        f"[OK] Linhas historicas V2: "
        f"{len(historico_v2)}"
    )
    print(
        f"[OK] Linhas historicas reidentificadas: "
        f"{historico_reidentificado}"
    )
    print(
        f"[OK] Linhas master V2: "
        f"{len(master_v2)}"
    )
    print(
        f"[OK] Colisoes: {len(colisoes)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Diretorio V2: "
        f"{CURADO_V2_DIR}"
    )
    print(
        f"[OK] Mapa: "
        f"{ARQ_MAPA_REIDENTIFICACAO}"
    )
    print(
        f"[OK] Historico V2: "
        f"{ARQ_HISTORICO_V2}"
    )
    print(
        f"[OK] Master V2: "
        f"{ARQ_MASTER_V2}"
    )
    print(
        f"[OK] Manifest V2: "
        f"{ARQ_MANIFEST_V2}"
    )
    print(
        f"[OK] Resumo V2: "
        f"{ARQ_RESUMO_V2}"
    )
    print(
        f"[OK] Colisoes: "
        f"{ARQ_COLISOES_V2}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
