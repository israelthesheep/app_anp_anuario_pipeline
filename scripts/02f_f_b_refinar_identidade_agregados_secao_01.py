from __future__ import annotations

import csv
import hashlib
import json
import os
import re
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

CATALOGO_DIR = DATASET_DIR / "catalogo"

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_HISTORICO = (
    CATALOGO_DIR
    / "anp_anuario_historico_harmonizado_segmentado_piloto_secao_01.csv"
)

ARQ_EXCLUSIVAS_ANTERIORES = (
    CATALOGO_DIR
    / "anp_anuario_identidades_exclusivas_reais_2024_2025_secao_01.csv"
)

ARQ_PAREAMENTOS = (
    CATALOGO_DIR
    / "anp_anuario_pareamentos_agregados_regionais_2024_2025_secao_01.csv"
)

ARQ_EXCLUSIVAS_REFINADAS = (
    CATALOGO_DIR
    / "anp_anuario_exclusivas_anos_comuns_identidade_refinada_2024_2025_secao_01.csv"
)

ARQ_COLISOES = (
    CATALOGO_DIR
    / "anp_anuario_colisoes_chave_identidade_refinada_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_identidade_refinada_series_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_identidade_refinada_agregados_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_f_b_identidade_agregados_secao_01.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

VALORES_GENERICOS = {
    "",
    "outro",
    "outros",
    "total",
    "totais",
    "mundo",
    "total mundial",
    "uniao europeia",
    "ocde",
    "opep",
    "nao opep",
    "comunidade dos estados independentes",
}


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


def ler_csv(
    caminho: Path,
) -> list[dict[str, str]]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        return list(
            csv.DictReader(
                arquivo,
                delimiter=";",
            )
        )


def escrever_csv_atomico(
    caminho: Path,
    registros: list[dict[str, str]],
    campos: list[str],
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
            delimiter=";",
            extrasaction="ignore",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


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


def json_estavel(
    valores: dict[str, str],
) -> str:
    return json.dumps(
        valores,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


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


def percentual(
    numerador: int,
    denominador: int,
) -> str:
    if denominador == 0:
        return "0.0000"

    return f"{numerador / denominador:.4f}"


def normalizar_dimensoes(
    dimensoes: dict[str, str],
) -> dict[str, str]:
    resultado = {}

    for nome, valor in dimensoes.items():
        if nome == "ano":
            resultado[nome] = limpar(valor)
        else:
            resultado[nome] = normalizar(valor)

    return resultado


def construir_identidade_anterior(
    codigo: str,
    dimensoes: dict[str, str],
    ano: str,
    regioes: set[str],
) -> tuple[str, str]:
    pais = dimensoes.get(
        "pais",
        "",
    )

    tipo_petroleo = dimensoes.get(
        "tipo_petroleo",
        "",
    )

    if tipo_petroleo:
        tipo = "tipo_petroleo_ano"

        identidade = {
            "tipo_petroleo": tipo_petroleo,
            "ano": ano,
        }

    elif (
        pais
        and pais not in VALORES_GENERICOS
        and pais not in regioes
    ):
        tipo = "pais_ano"

        identidade = {
            "pais": pais,
            "ano": ano,
        }

    else:
        tipo = "agregado_contextual"

        identidade = dict(
            dimensoes
        )

        identidade["ano"] = ano

    identidade_json = json_estavel(
        identidade
    )

    return (
        tipo,
        hash_identidade(
            codigo,
            identidade_json,
        ),
    )


def construir_identidade_refinada(
    codigo: str,
    dimensoes: dict[str, str],
    ano: str,
    regioes: set[str],
) -> tuple[str, str, str]:
    pais = dimensoes.get(
        "pais",
        "",
    )

    tipo_petroleo = dimensoes.get(
        "tipo_petroleo",
        "",
    )

    if tipo_petroleo:
        tipo = "tipo_petroleo_ano"

        identidade = {
            "tipo_petroleo": tipo_petroleo,
            "ano": ano,
        }

    elif pais and pais in regioes:
        tipo = "agregado_regional_ano"

        identidade = {
            "regiao_agregada": pais,
            "ano": ano,
        }

    elif (
        pais
        and pais not in VALORES_GENERICOS
        and pais not in regioes
    ):
        tipo = "pais_ano"

        identidade = {
            "pais": pais,
            "ano": ano,
        }

    else:
        tipo = "agregado_contextual"

        identidade = dict(
            dimensoes
        )

        identidade["ano"] = ano

    identidade_json = json_estavel(
        identidade
    )

    return (
        tipo,
        identidade_json,
        hash_identidade(
            codigo,
            identidade_json,
        ),
    )


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(f"[INFO] BASE: {BASE}")

    entradas = [
        ARQ_HISTORICO,
        ARQ_EXCLUSIVAS_ANTERIORES,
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

    historico = ler_csv(
        ARQ_HISTORICO
    )

    exclusivas_anteriores = ler_csv(
        ARQ_EXCLUSIVAS_ANTERIORES
    )

    erros = []

    regioes_por_serie: dict[
        str,
        set[str],
    ] = defaultdict(set)

    for row in historico:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        regiao = normalizar(
            row.get(
                "regiao_geografica_comparacao"
            )
        )

        if regiao:
            regioes_por_serie[
                codigo
            ].add(regiao)

    preparados = []

    anos_por_serie_edicao: dict[
        str,
        dict[str, set[str]],
    ] = defaultdict(
        lambda: defaultdict(set)
    )

    for row in historico:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        edicao = limpar(
            row.get("ano_anuario")
        )

        ano = limpar(
            row.get("ano_observacao")
        )

        dimensoes = ler_json(
            row.get(
                "dimensoes_comparacao_json"
            )
        )

        if not dimensoes:
            erros.append(
                "dimensoes_invalidas:"
                + limpar(
                    row.get("id_registro")
                )
            )
            continue

        dimensoes_norm = (
            normalizar_dimensoes(
                dimensoes
            )
        )

        (
            tipo_anterior,
            id_anterior,
        ) = construir_identidade_anterior(
            codigo,
            dimensoes_norm,
            ano,
            regioes_por_serie[
                codigo
            ],
        )

        (
            tipo_refinado,
            identidade_refinada_json,
            id_refinado,
        ) = construir_identidade_refinada(
            codigo,
            dimensoes_norm,
            ano,
            regioes_por_serie[
                codigo
            ],
        )

        preparados.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "ano_observacao": ano,
            "id_registro": limpar(
                row.get("id_registro")
            ),
            "id_chave_original": limpar(
                row.get(
                    "id_chave_observacao_harmonizada"
                )
            ),
            "tipo_identidade_anterior": (
                tipo_anterior
            ),
            "id_identidade_anterior": (
                id_anterior
            ),
            "tipo_identidade_refinada": (
                tipo_refinado
            ),
            "id_identidade_refinada": (
                id_refinado
            ),
            "identidade_refinada_json": (
                identidade_refinada_json
            ),
            "dimensoes_comparacao_json": (
                json_estavel(
                    dimensoes_norm
                )
            ),
            "valor_medida_comparacao": (
                limpar(
                    row.get(
                        "valor_medida_comparacao"
                    )
                )
            ),
            "nome_medida": limpar(
                row.get("nome_medida")
            ),
            "arquivo_origem": limpar(
                row.get("arquivo_origem")
            ),
            "registro_logico_origem": (
                limpar(
                    row.get(
                        "registro_logico_origem"
                    )
                )
            ),
        })

        anos_por_serie_edicao[
            codigo
        ][edicao].add(ano)

    grupos_refinados: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in preparados:
        grupos_refinados[
            (
                row["codigo_recurso"],
                row["ano_anuario"],
                row[
                    "id_identidade_refinada"
                ],
            )
        ].append(row)

    colisoes = []

    for (
        codigo,
        edicao,
        id_identidade,
    ), registros in sorted(
        grupos_refinados.items()
    ):
        if len(registros) <= 1:
            continue

        colisoes.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "id_identidade_refinada": (
                id_identidade
            ),
            "tipo_identidade_refinada": (
                registros[0][
                    "tipo_identidade_refinada"
                ]
            ),
            "identidade_refinada_json": (
                registros[0][
                    "identidade_refinada_json"
                ]
            ),
            "qtd_registros": str(
                len(registros)
            ),
            "ids_registro_json": (
                json.dumps(
                    [
                        row["id_registro"]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "dimensoes_json": (
                json.dumps(
                    [
                        row[
                            "dimensoes_comparacao_json"
                        ]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "valores_json": (
                json.dumps(
                    [
                        row[
                            "valor_medida_comparacao"
                        ]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "status": (
                "identidade_refinada_"
                "nao_univoca"
            ),
        })

    por_serie_edicao_refinada: dict[
        str,
        dict[
            str,
            dict[
                str,
                list[dict[str, str]],
            ],
        ],
    ] = defaultdict(
        lambda: defaultdict(
            lambda: defaultdict(list)
        )
    )

    por_serie_edicao_anterior: dict[
        str,
        dict[str, set[str]],
    ] = defaultdict(
        lambda: defaultdict(set)
    )

    for row in preparados:
        codigo = row["codigo_recurso"]
        edicao = row["ano_anuario"]

        por_serie_edicao_refinada[
            codigo
        ][edicao][
            row["id_identidade_refinada"]
        ].append(row)

        por_serie_edicao_anterior[
            codigo
        ][edicao].add(
            row["id_identidade_anterior"]
        )

    exclusivas_anteriores_por_serie = Counter(
        limpar(
            row.get("codigo_recurso")
        )
        for row in exclusivas_anteriores
    )

    pareamentos = []
    exclusivas_refinadas = []
    resumo = []

    codigos = sorted({
        row["codigo_recurso"]
        for row in preparados
    })

    for codigo in codigos:
        mapa_2024 = (
            por_serie_edicao_refinada[
                codigo
            ].get("2024", {})
        )

        mapa_2025 = (
            por_serie_edicao_refinada[
                codigo
            ].get("2025", {})
        )

        ids_2024 = set(
            mapa_2024
        )

        ids_2025 = set(
            mapa_2025
        )

        intersecao_refinada = (
            ids_2024 & ids_2025
        )

        intersecao_anterior = (
            por_serie_edicao_anterior[
                codigo
            ].get("2024", set())
            & por_serie_edicao_anterior[
                codigo
            ].get("2025", set())
        )

        anos_2024 = (
            anos_por_serie_edicao[
                codigo
            ].get("2024", set())
        )

        anos_2025 = (
            anos_por_serie_edicao[
                codigo
            ].get("2025", set())
        )

        anos_comuns = (
            anos_2024 & anos_2025
        )

        novos_pareamentos = 0

        for id_identidade in sorted(
            intersecao_refinada
        ):
            registros_2024 = (
                mapa_2024[
                    id_identidade
                ]
            )

            registros_2025 = (
                mapa_2025[
                    id_identidade
                ]
            )

            if (
                len(registros_2024) != 1
                or len(registros_2025) != 1
            ):
                continue

            row_2024 = registros_2024[0]
            row_2025 = registros_2025[0]

            if (
                row_2024[
                    "id_identidade_anterior"
                ]
                == row_2025[
                    "id_identidade_anterior"
                ]
            ):
                continue

            novos_pareamentos += 1

            pareamentos.append({
                "codigo_recurso": codigo,
                "id_identidade_refinada": (
                    id_identidade
                ),
                "tipo_identidade_refinada": (
                    row_2024[
                        "tipo_identidade_refinada"
                    ]
                ),
                "identidade_refinada_json": (
                    row_2024[
                        "identidade_refinada_json"
                    ]
                ),
                "ano_observacao": (
                    row_2024[
                        "ano_observacao"
                    ]
                ),
                "id_identidade_anterior_2024": (
                    row_2024[
                        "id_identidade_anterior"
                    ]
                ),
                "id_identidade_anterior_2025": (
                    row_2025[
                        "id_identidade_anterior"
                    ]
                ),
                "dimensoes_2024_json": (
                    row_2024[
                        "dimensoes_comparacao_json"
                    ]
                ),
                "dimensoes_2025_json": (
                    row_2025[
                        "dimensoes_comparacao_json"
                    ]
                ),
                "valor_2024": (
                    row_2024[
                        "valor_medida_comparacao"
                    ]
                ),
                "valor_2025": (
                    row_2025[
                        "valor_medida_comparacao"
                    ]
                ),
                "fl_mesmo_valor": (
                    "1"
                    if row_2024[
                        "valor_medida_comparacao"
                    ]
                    == row_2025[
                        "valor_medida_comparacao"
                    ]
                    else "0"
                ),
                "id_registro_2024": (
                    row_2024[
                        "id_registro"
                    ]
                ),
                "id_registro_2025": (
                    row_2025[
                        "id_registro"
                    ]
                ),
                "motivo_pareamento": (
                    "agregado_regional_"
                    "representado_em_colunas_"
                    "diferentes"
                ),
            })

        for lado, ids, mapa in [
            (
                "somente_2024",
                ids_2024 - ids_2025,
                mapa_2024,
            ),
            (
                "somente_2025",
                ids_2025 - ids_2024,
                mapa_2025,
            ),
        ]:
            for id_identidade in sorted(ids):
                registros = mapa[
                    id_identidade
                ]

                if len(registros) != 1:
                    continue

                row = registros[0]

                if (
                    row["ano_observacao"]
                    not in anos_comuns
                ):
                    continue

                exclusivas_refinadas.append({
                    "codigo_recurso": codigo,
                    "lado_exclusividade": lado,
                    "ano_anuario": (
                        row["ano_anuario"]
                    ),
                    "ano_observacao": (
                        row["ano_observacao"]
                    ),
                    "id_registro": (
                        row["id_registro"]
                    ),
                    "id_chave_original": (
                        row["id_chave_original"]
                    ),
                    "id_identidade_refinada": (
                        row[
                            "id_identidade_refinada"
                        ]
                    ),
                    "tipo_identidade_refinada": (
                        row[
                            "tipo_identidade_refinada"
                        ]
                    ),
                    "identidade_refinada_json": (
                        row[
                            "identidade_refinada_json"
                        ]
                    ),
                    "dimensoes_comparacao_json": (
                        row[
                            "dimensoes_comparacao_json"
                        ]
                    ),
                    "valor_medida_comparacao": (
                        row[
                            "valor_medida_comparacao"
                        ]
                    ),
                    "nome_medida": (
                        row["nome_medida"]
                    ),
                    "arquivo_origem": (
                        row["arquivo_origem"]
                    ),
                    "registro_logico_origem": (
                        row[
                            "registro_logico_origem"
                        ]
                    ),
                    "motivo_diagnostico": (
                        "identidade_refinada_"
                        "realmente_exclusiva_"
                        "em_ano_comum"
                    ),
                })

        exclusivas_refinadas_serie = sum(
            1
            for row in exclusivas_refinadas
            if row[
                "codigo_recurso"
            ]
            == codigo
        )

        colisoes_serie = sum(
            1
            for row in colisoes
            if row[
                "codigo_recurso"
            ]
            == codigo
        )

        resumo.append({
            "codigo_recurso": codigo,
            "qtd_sobrepostas_identidade_anterior": str(
                len(
                    intersecao_anterior
                )
            ),
            "qtd_sobrepostas_identidade_refinada": str(
                len(
                    intersecao_refinada
                )
            ),
            "ganho_sobreposicao_refinamento": str(
                len(
                    intersecao_refinada
                )
                - len(
                    intersecao_anterior
                )
            ),
            "qtd_novos_pareamentos_agregados": str(
                novos_pareamentos
            ),
            "qtd_exclusivas_anos_comuns_antes": str(
                exclusivas_anteriores_por_serie[
                    codigo
                ]
            ),
            "qtd_exclusivas_anos_comuns_depois": str(
                exclusivas_refinadas_serie
            ),
            "reducao_exclusivas_anos_comuns": str(
                exclusivas_anteriores_por_serie[
                    codigo
                ]
                - exclusivas_refinadas_serie
            ),
            "qtd_colisoes_identidade_refinada": str(
                colisoes_serie
            ),
            "taxa_sobreposicao_refinada_sobre_2024": (
                percentual(
                    len(
                        intersecao_refinada
                    ),
                    len(ids_2024),
                )
            ),
            "taxa_sobreposicao_refinada_sobre_2025": (
                percentual(
                    len(
                        intersecao_refinada
                    ),
                    len(ids_2025),
                )
            ),
        })

    pareamentos.sort(
        key=lambda row: (
            row["codigo_recurso"],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_identidade_refinada"
            ],
        )
    )

    exclusivas_refinadas.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["lado_exclusividade"],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_identidade_refinada"
            ],
        )
    )

    campos_pareamentos = [
        "codigo_recurso",
        "id_identidade_refinada",
        "tipo_identidade_refinada",
        "identidade_refinada_json",
        "ano_observacao",
        "id_identidade_anterior_2024",
        "id_identidade_anterior_2025",
        "dimensoes_2024_json",
        "dimensoes_2025_json",
        "valor_2024",
        "valor_2025",
        "fl_mesmo_valor",
        "id_registro_2024",
        "id_registro_2025",
        "motivo_pareamento",
    ]

    campos_exclusivas = [
        "codigo_recurso",
        "lado_exclusividade",
        "ano_anuario",
        "ano_observacao",
        "id_registro",
        "id_chave_original",
        "id_identidade_refinada",
        "tipo_identidade_refinada",
        "identidade_refinada_json",
        "dimensoes_comparacao_json",
        "valor_medida_comparacao",
        "nome_medida",
        "arquivo_origem",
        "registro_logico_origem",
        "motivo_diagnostico",
    ]

    campos_colisoes = [
        "codigo_recurso",
        "ano_anuario",
        "id_identidade_refinada",
        "tipo_identidade_refinada",
        "identidade_refinada_json",
        "qtd_registros",
        "ids_registro_json",
        "dimensoes_json",
        "valores_json",
        "status",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_sobrepostas_identidade_anterior",
        "qtd_sobrepostas_identidade_refinada",
        "ganho_sobreposicao_refinamento",
        "qtd_novos_pareamentos_agregados",
        "qtd_exclusivas_anos_comuns_antes",
        "qtd_exclusivas_anos_comuns_depois",
        "reducao_exclusivas_anos_comuns",
        "qtd_colisoes_identidade_refinada",
        "taxa_sobreposicao_refinada_sobre_2024",
        "taxa_sobreposicao_refinada_sobre_2025",
    ]

    escrever_csv_atomico(
        ARQ_PAREAMENTOS,
        pareamentos,
        campos_pareamentos,
    )

    escrever_csv_atomico(
        ARQ_EXCLUSIVAS_REFINADAS,
        exclusivas_refinadas,
        campos_exclusivas,
    )

    escrever_csv_atomico(
        ARQ_COLISOES,
        colisoes,
        campos_colisoes,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        campos_resumo,
    )

    total_exclusivas_antes = len(
        exclusivas_anteriores
    )

    total_exclusivas_depois = len(
        exclusivas_refinadas
    )

    total_pareamentos = len(
        pareamentos
    )

    total_ganho = sum(
        inteiro(
            row[
                "ganho_sobreposicao_refinamento"
            ]
        )
        for row in resumo
    )

    criterios = {
        "38299_linhas_recebidas": (
            len(historico) == 38299
        ),
        "38299_linhas_preparadas": (
            len(preparados) == 38299
        ),
        "oito_series_resumidas": (
            len(resumo) == 8
        ),
        "zero_colisoes": (
            len(colisoes) == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_CURADORIA_FINAL_DA_SECAO_01"
        if all(
            criterios.values()
        )
        else "REVISAR_IDENTIDADE_REFINADA"
    )

    linhas = []
    linhas.append(
        "# Identidade Refinada dos Agregados Regionais — Seção 1"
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
        f"- Linhas históricas recebidas: "
        f"{len(historico)}"
    )
    linhas.append(
        f"- Linhas preparadas: "
        f"{len(preparados)}"
    )
    linhas.append(
        f"- Novos pareamentos de agregados regionais: "
        f"{total_pareamentos}"
    )
    linhas.append(
        f"- Ganho adicional de sobreposição: "
        f"{total_ganho}"
    )
    linhas.append(
        f"- Exclusivas em anos comuns antes: "
        f"{total_exclusivas_antes}"
    )
    linhas.append(
        f"- Exclusivas em anos comuns depois: "
        f"{total_exclusivas_depois}"
    )
    linhas.append(
        f"- Colisões da identidade refinada: "
        f"{len(colisoes)}"
    )
    linhas.append("")
    linhas.append("## Resumo por série")
    linhas.append("")

    for row in resumo:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"sobreposição: "
            f"{row['qtd_sobrepostas_identidade_anterior']} "
            f"→ "
            f"{row['qtd_sobrepostas_identidade_refinada']} | "
            f"novos agregados pareados: "
            f"{row['qtd_novos_pareamentos_agregados']} | "
            f"exclusivas comuns: "
            f"{row['qtd_exclusivas_anos_comuns_antes']} "
            f"→ "
            f"{row['qtd_exclusivas_anos_comuns_depois']} | "
            f"colisões: "
            f"{row['qtd_colisoes_identidade_refinada']}"
        )

    linhas.append("")
    linhas.append("## Regra refinada")
    linhas.append("")
    linhas.append(
        "Países específicos utilizam país e ano "
        "como identidade estatística."
    )
    linhas.append(
        "Nomes de região encontrados no campo `pais` "
        "utilizam região agregada e ano."
    )
    linhas.append(
        "Bloco e posição física permanecem como atributos "
        "de classificação e linhagem."
    )
    linhas.append(
        "`Outros`, totais e agregados genéricos mantêm "
        "as dimensões contextuais completas."
    )
    linhas.append(
        "Nenhum CSV bruto ou tratado foi alterado."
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
            f"historico={len(historico)} | "
            f"preparados={len(preparados)} | "
            f"pareamentos={total_pareamentos} | "
            f"ganho={total_ganho} | "
            f"exclusivas_antes={total_exclusivas_antes} | "
            f"exclusivas_depois={total_exclusivas_depois} | "
            f"colisoes={len(colisoes)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Identidade refinada concluida."
    )
    print(
        f"[OK] Linhas historicas: "
        f"{len(historico)}"
    )
    print(
        f"[OK] Linhas preparadas: "
        f"{len(preparados)}"
    )
    print(
        f"[OK] Novos pareamentos regionais: "
        f"{total_pareamentos}"
    )
    print(
        f"[OK] Ganho adicional de sobreposicao: "
        f"{total_ganho}"
    )
    print(
        f"[OK] Exclusivas antes: "
        f"{total_exclusivas_antes}"
    )
    print(
        f"[OK] Exclusivas depois: "
        f"{total_exclusivas_depois}"
    )
    print(
        f"[OK] Colisoes: {len(colisoes)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Pareamentos: "
        f"{ARQ_PAREAMENTOS}"
    )
    print(
        f"[OK] Exclusivas refinadas: "
        f"{ARQ_EXCLUSIVAS_REFINADAS}"
    )
    print(
        f"[OK] Colisoes: {ARQ_COLISOES}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
