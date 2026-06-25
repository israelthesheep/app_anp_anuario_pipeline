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

ARQ_DIAGNOSTICO = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_chave_identidade_observacao_secao_01.csv"
)

ARQ_MUDANCAS = (
    CATALOGO_DIR
    / "anp_anuario_mudancas_classificacao_2024_2025_secao_01.csv"
)

ARQ_EXCLUSIVAS = (
    CATALOGO_DIR
    / "anp_anuario_identidades_exclusivas_reais_2024_2025_secao_01.csv"
)

ARQ_COLISOES = (
    CATALOGO_DIR
    / "anp_anuario_colisoes_chave_identidade_candidata_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_chave_identidade_series_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_chave_identidade_observacao_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_f_a_identidade_observacao_secao_01.log"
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
    conteudo = (
        f"{codigo_recurso}|"
        f"{identidade_json}"
    )

    return hashlib.sha256(
        conteudo.encode("utf-8")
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


def classificar_mudanca(
    dimensoes_2024: dict[str, str],
    dimensoes_2025: dict[str, str],
) -> str:
    chaves = (
        set(dimensoes_2024)
        | set(dimensoes_2025)
    )

    ignorar = {
        "ano",
        "pais",
        "tipo_petroleo",
    }

    alteradas = {
        chave
        for chave in chaves
        if chave not in ignorar
        and limpar(
            dimensoes_2024.get(chave)
        )
        != limpar(
            dimensoes_2025.get(chave)
        )
    }

    if not alteradas:
        return "sem_mudanca_classificacao"

    if alteradas == {"bloco"}:
        return "mudanca_de_bloco"

    if alteradas == {
        "regiao_geografica"
    }:
        return "mudanca_de_regiao"

    if alteradas == {
        "bloco",
        "regiao_geografica",
    }:
        return (
            "mudanca_de_bloco_e_regiao"
        )

    return (
        "mudanca_de_outras_dimensoes:"
        + "|".join(sorted(alteradas))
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

    if not ARQ_HISTORICO.exists():
        print(
            f"[ERRO] Entrada ausente: "
            f"{ARQ_HISTORICO}"
        )
        return

    historico = ler_csv(
        ARQ_HISTORICO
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

        pais = dimensoes_norm.get(
            "pais",
            "",
        )

        tipo_petroleo = (
            dimensoes_norm.get(
                "tipo_petroleo",
                "",
            )
        )

        pais_especifico = (
            pais != ""
            and pais
            not in VALORES_GENERICOS
            and pais
            not in regioes_por_serie[
                codigo
            ]
        )

        if pais_especifico:
            tipo_identidade = (
                "pais_ano"
            )

            identidade_obj = {
                "pais": pais,
                "ano": ano,
            }

        elif tipo_petroleo:
            tipo_identidade = (
                "tipo_petroleo_ano"
            )

            identidade_obj = {
                "tipo_petroleo": (
                    tipo_petroleo
                ),
                "ano": ano,
            }

        else:
            tipo_identidade = (
                "agregado_contextual"
            )

            identidade_obj = dict(
                dimensoes_norm
            )

            identidade_obj["ano"] = ano

        identidade_json = json_estavel(
            identidade_obj
        )

        id_identidade = hash_identidade(
            codigo,
            identidade_json,
        )

        classificacao_obj = {
            nome: valor
            for nome, valor
            in dimensoes_norm.items()
            if nome not in {
                "ano",
                "pais",
                "tipo_petroleo",
            }
        }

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
            "id_identidade_candidata": (
                id_identidade
            ),
            "tipo_identidade_candidata": (
                tipo_identidade
            ),
            "identidade_candidata_json": (
                identidade_json
            ),
            "dimensoes_comparacao_json": (
                json_estavel(
                    dimensoes_norm
                )
            ),
            "classificacao_json": (
                json_estavel(
                    classificacao_obj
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

    grupos_edicao: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in preparados:
        grupos_edicao[
            (
                row["codigo_recurso"],
                row["ano_anuario"],
                row[
                    "id_identidade_candidata"
                ],
            )
        ].append(row)

    colisoes = []

    for (
        codigo,
        edicao,
        id_identidade,
    ), registros in sorted(
        grupos_edicao.items()
    ):
        if len(registros) <= 1:
            continue

        colisoes.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "id_identidade_candidata": (
                id_identidade
            ),
            "tipo_identidade_candidata": (
                registros[0][
                    "tipo_identidade_candidata"
                ]
            ),
            "identidade_candidata_json": (
                registros[0][
                    "identidade_candidata_json"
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
            "chaves_originais_json": (
                json.dumps(
                    [
                        row["id_chave_original"]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "classificacoes_json": (
                json.dumps(
                    [
                        row["classificacao_json"]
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
                "chave_identidade_"
                "candidata_nao_univoca"
            ),
        })

    por_serie_edicao: dict[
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

    originais_por_serie_edicao: dict[
        str,
        dict[str, dict[str, dict[str, str]]],
    ] = defaultdict(
        lambda: defaultdict(dict)
    )

    for row in preparados:
        codigo = row["codigo_recurso"]
        edicao = row["ano_anuario"]
        identidade = row[
            "id_identidade_candidata"
        ]

        por_serie_edicao[
            codigo
        ][edicao][identidade].append(
            row
        )

        originais_por_serie_edicao[
            codigo
        ][edicao][
            row["id_chave_original"]
        ] = row

    diagnostico = []
    mudancas = []
    exclusivas_reais = []
    resumo = []

    codigos = sorted({
        row["codigo_recurso"]
        for row in preparados
    })

    for codigo in codigos:
        mapa_2024 = (
            por_serie_edicao[
                codigo
            ].get("2024", {})
        )

        mapa_2025 = (
            por_serie_edicao[
                codigo
            ].get("2025", {})
        )

        ids_2024 = set(
            mapa_2024
        )

        ids_2025 = set(
            mapa_2025
        )

        intersecao = (
            ids_2024 & ids_2025
        )

        somente_2024 = (
            ids_2024 - ids_2025
        )

        somente_2025 = (
            ids_2025 - ids_2024
        )

        originais_2024 = set(
            originais_por_serie_edicao[
                codigo
            ].get("2024", {})
        )

        originais_2025 = set(
            originais_por_serie_edicao[
                codigo
            ].get("2025", {})
        )

        intersecao_original = (
            originais_2024
            & originais_2025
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

        anos_apenas_2024 = (
            anos_2024 - anos_2025
        )

        anos_apenas_2025 = (
            anos_2025 - anos_2024
        )

        mudancas_serie = 0
        mudancas_mesmo_valor = 0
        mudancas_valor_diferente = 0
        ambiguas_2024_2025 = 0

        for identidade in sorted(
            ids_2024 | ids_2025
        ):
            registros_2024 = (
                mapa_2024.get(
                    identidade,
                    [],
                )
            )

            registros_2025 = (
                mapa_2025.get(
                    identidade,
                    [],
                )
            )

            row_2024 = (
                registros_2024[0]
                if len(registros_2024) == 1
                else None
            )

            row_2025 = (
                registros_2025[0]
                if len(registros_2025) == 1
                else None
            )

            if (
                len(registros_2024) > 1
                or len(registros_2025) > 1
            ):
                situacao = (
                    "identidade_ambigua"
                )

                ambiguas_2024_2025 += 1

            elif (
                row_2024 is not None
                and row_2025 is not None
            ):
                dimensoes_2024 = ler_json(
                    row_2024[
                        "dimensoes_comparacao_json"
                    ]
                )

                dimensoes_2025 = ler_json(
                    row_2025[
                        "dimensoes_comparacao_json"
                    ]
                )

                situacao = classificar_mudanca(
                    dimensoes_2024,
                    dimensoes_2025,
                )

                if (
                    situacao
                    != "sem_mudanca_classificacao"
                ):
                    mudancas_serie += 1

                    mesmo_valor = (
                        row_2024[
                            "valor_medida_comparacao"
                        ]
                        == row_2025[
                            "valor_medida_comparacao"
                        ]
                    )

                    if mesmo_valor:
                        mudancas_mesmo_valor += 1
                    else:
                        mudancas_valor_diferente += 1

                    mudancas.append({
                        "codigo_recurso": codigo,
                        "id_identidade_candidata": (
                            identidade
                        ),
                        "tipo_identidade_candidata": (
                            row_2024[
                                "tipo_identidade_candidata"
                            ]
                        ),
                        "identidade_candidata_json": (
                            row_2024[
                                "identidade_candidata_json"
                            ]
                        ),
                        "ano_observacao": (
                            row_2024[
                                "ano_observacao"
                            ]
                        ),
                        "classificacao_mudanca": (
                            situacao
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
                            if mesmo_valor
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
                        "decisao_candidata": (
                            "tratar_bloco_e_regiao_"
                            "como_atributos_da_edicao"
                        ),
                    })

            elif row_2024 is not None:
                ano = row_2024[
                    "ano_observacao"
                ]

                if ano in anos_apenas_2024:
                    situacao = (
                        "movimento_janela_"
                        "somente_2024"
                    )
                else:
                    situacao = (
                        "identidade_exclusiva_"
                        "em_ano_comum_somente_2024"
                    )

                    exclusivas_reais.append({
                        **row_2024,
                        "lado_exclusividade": (
                            "somente_2024"
                        ),
                        "motivo_diagnostico": (
                            "identidade_realmente_"
                            "ausente_em_2025"
                        ),
                    })

            elif row_2025 is not None:
                ano = row_2025[
                    "ano_observacao"
                ]

                if ano in anos_apenas_2025:
                    situacao = (
                        "movimento_janela_"
                        "somente_2025"
                    )
                else:
                    situacao = (
                        "identidade_exclusiva_"
                        "em_ano_comum_somente_2025"
                    )

                    exclusivas_reais.append({
                        **row_2025,
                        "lado_exclusividade": (
                            "somente_2025"
                        ),
                        "motivo_diagnostico": (
                            "identidade_realmente_"
                            "ausente_em_2024"
                        ),
                    })

            else:
                situacao = (
                    "situacao_indeterminada"
                )

            base = (
                row_2024
                or row_2025
                or (
                    registros_2024
                    + registros_2025
                )[0]
            )

            diagnostico.append({
                "codigo_recurso": codigo,
                "id_identidade_candidata": (
                    identidade
                ),
                "tipo_identidade_candidata": (
                    base[
                        "tipo_identidade_candidata"
                    ]
                ),
                "identidade_candidata_json": (
                    base[
                        "identidade_candidata_json"
                    ]
                ),
                "ano_observacao": (
                    base["ano_observacao"]
                ),
                "qtd_registros_2024": str(
                    len(registros_2024)
                ),
                "qtd_registros_2025": str(
                    len(registros_2025)
                ),
                "fl_presente_2024": (
                    "1"
                    if registros_2024
                    else "0"
                ),
                "fl_presente_2025": (
                    "1"
                    if registros_2025
                    else "0"
                ),
                "situacao_2024_2025": (
                    situacao
                ),
                "id_chave_original_2024": (
                    row_2024[
                        "id_chave_original"
                    ]
                    if row_2024
                    else ""
                ),
                "id_chave_original_2025": (
                    row_2025[
                        "id_chave_original"
                    ]
                    if row_2025
                    else ""
                ),
                "valor_2024": (
                    row_2024[
                        "valor_medida_comparacao"
                    ]
                    if row_2024
                    else ""
                ),
                "valor_2025": (
                    row_2025[
                        "valor_medida_comparacao"
                    ]
                    if row_2025
                    else ""
                ),
            })

        exclusivas_originais_comuns = 0

        for id_chave in (
            originais_2024
            - originais_2025
        ):
            ano = (
                originais_por_serie_edicao[
                    codigo
                ]["2024"][id_chave][
                    "ano_observacao"
                ]
            )

            if ano in anos_comuns:
                exclusivas_originais_comuns += 1

        for id_chave in (
            originais_2025
            - originais_2024
        ):
            ano = (
                originais_por_serie_edicao[
                    codigo
                ]["2025"][id_chave][
                    "ano_observacao"
                ]
            )

            if ano in anos_comuns:
                exclusivas_originais_comuns += 1

        exclusivas_identidade_comuns = sum(
            1
            for identidade in (
                somente_2024
                | somente_2025
            )
            for row in (
                mapa_2024.get(
                    identidade,
                    [],
                )
                or mapa_2025.get(
                    identidade,
                    [],
                )
            )[:1]
            if row[
                "ano_observacao"
            ] in anos_comuns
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
            "qtd_chaves_originais_2024": str(
                len(originais_2024)
            ),
            "qtd_chaves_originais_2025": str(
                len(originais_2025)
            ),
            "qtd_sobrepostas_chave_original": str(
                len(intersecao_original)
            ),
            "qtd_identidades_2024": str(
                len(ids_2024)
            ),
            "qtd_identidades_2025": str(
                len(ids_2025)
            ),
            "qtd_sobrepostas_identidade": str(
                len(intersecao)
            ),
            "ganho_sobreposicao_identidade": str(
                len(intersecao)
                - len(intersecao_original)
            ),
            "taxa_sobreposicao_identidade_sobre_2024": (
                percentual(
                    len(intersecao),
                    len(ids_2024),
                )
            ),
            "taxa_sobreposicao_identidade_sobre_2025": (
                percentual(
                    len(intersecao),
                    len(ids_2025),
                )
            ),
            "qtd_mudancas_classificacao_pareadas": str(
                mudancas_serie
            ),
            "qtd_mudancas_classificacao_mesmo_valor": str(
                mudancas_mesmo_valor
            ),
            "qtd_mudancas_classificacao_valor_diferente": str(
                mudancas_valor_diferente
            ),
            "qtd_exclusivas_anos_comuns_chave_original": str(
                exclusivas_originais_comuns
            ),
            "qtd_exclusivas_anos_comuns_identidade": str(
                exclusivas_identidade_comuns
            ),
            "reducao_exclusivas_anos_comuns": str(
                exclusivas_originais_comuns
                - exclusivas_identidade_comuns
            ),
            "qtd_colisoes_identidade_todas_edicoes": str(
                colisoes_serie
            ),
            "qtd_identidades_ambiguas_2024_2025": str(
                ambiguas_2024_2025
            ),
        })

    diagnostico.sort(
        key=lambda row: (
            row["codigo_recurso"],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_identidade_candidata"
            ],
        )
    )

    mudancas.sort(
        key=lambda row: (
            row["codigo_recurso"],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_identidade_candidata"
            ],
        )
    )

    exclusivas_reais.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row[
                "lado_exclusividade"
            ],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_identidade_candidata"
            ],
        )
    )

    campos_diagnostico = [
        "codigo_recurso",
        "id_identidade_candidata",
        "tipo_identidade_candidata",
        "identidade_candidata_json",
        "ano_observacao",
        "qtd_registros_2024",
        "qtd_registros_2025",
        "fl_presente_2024",
        "fl_presente_2025",
        "situacao_2024_2025",
        "id_chave_original_2024",
        "id_chave_original_2025",
        "valor_2024",
        "valor_2025",
    ]

    campos_mudancas = [
        "codigo_recurso",
        "id_identidade_candidata",
        "tipo_identidade_candidata",
        "identidade_candidata_json",
        "ano_observacao",
        "classificacao_mudanca",
        "dimensoes_2024_json",
        "dimensoes_2025_json",
        "valor_2024",
        "valor_2025",
        "fl_mesmo_valor",
        "id_registro_2024",
        "id_registro_2025",
        "decisao_candidata",
    ]

    campos_exclusivas = [
        "codigo_recurso",
        "ano_anuario",
        "ano_observacao",
        "id_registro",
        "id_chave_original",
        "id_identidade_candidata",
        "tipo_identidade_candidata",
        "identidade_candidata_json",
        "dimensoes_comparacao_json",
        "classificacao_json",
        "valor_medida_comparacao",
        "nome_medida",
        "arquivo_origem",
        "registro_logico_origem",
        "lado_exclusividade",
        "motivo_diagnostico",
    ]

    campos_colisoes = [
        "codigo_recurso",
        "ano_anuario",
        "id_identidade_candidata",
        "tipo_identidade_candidata",
        "identidade_candidata_json",
        "qtd_registros",
        "ids_registro_json",
        "chaves_originais_json",
        "classificacoes_json",
        "valores_json",
        "status",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_chaves_originais_2024",
        "qtd_chaves_originais_2025",
        "qtd_sobrepostas_chave_original",
        "qtd_identidades_2024",
        "qtd_identidades_2025",
        "qtd_sobrepostas_identidade",
        "ganho_sobreposicao_identidade",
        "taxa_sobreposicao_identidade_sobre_2024",
        "taxa_sobreposicao_identidade_sobre_2025",
        "qtd_mudancas_classificacao_pareadas",
        "qtd_mudancas_classificacao_mesmo_valor",
        "qtd_mudancas_classificacao_valor_diferente",
        "qtd_exclusivas_anos_comuns_chave_original",
        "qtd_exclusivas_anos_comuns_identidade",
        "reducao_exclusivas_anos_comuns",
        "qtd_colisoes_identidade_todas_edicoes",
        "qtd_identidades_ambiguas_2024_2025",
    ]

    escrever_csv_atomico(
        ARQ_DIAGNOSTICO,
        diagnostico,
        campos_diagnostico,
    )

    escrever_csv_atomico(
        ARQ_MUDANCAS,
        mudancas,
        campos_mudancas,
    )

    escrever_csv_atomico(
        ARQ_EXCLUSIVAS,
        exclusivas_reais,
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

    total_ganho = sum(
        inteiro(
            row[
                "ganho_sobreposicao_identidade"
            ]
        )
        for row in resumo
    )

    total_mudancas = len(
        mudancas
    )

    total_exclusivas_reais = len(
        exclusivas_reais
    )

    total_colisoes = len(
        colisoes
    )

    criterios_basicos = {
        "38299_linhas_recebidas": (
            len(historico) == 38299
        ),
        "38299_linhas_preparadas": (
            len(preparados) == 38299
        ),
        "oito_series_resumidas": (
            len(resumo) == 8
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    if all(
        criterios_basicos.values()
    ):
        if total_colisoes == 0:
            status = (
                "APROVADO_PARA_MODELAGEM_"
                "DA_CHAVE_DE_IDENTIDADE"
            )
        else:
            status = (
                "APROVADO_COM_COLISOES_"
                "PARA_REVISAO"
            )
    else:
        status = (
            "REVISAR_DIAGNOSTICO"
        )

    linhas = []
    linhas.append(
        "# Diagnóstico da Identidade da Observação — Seção 1"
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
        f"- Séries avaliadas: "
        f"{len(resumo)}"
    )
    linhas.append(
        f"- Ganho de sobreposição 2024–2025: "
        f"{total_ganho}"
    )
    linhas.append(
        f"- Mudanças de classificação pareadas: "
        f"{total_mudancas}"
    )
    linhas.append(
        f"- Identidades ainda exclusivas em anos comuns: "
        f"{total_exclusivas_reais}"
    )
    linhas.append(
        f"- Colisões da chave candidata em todas as edições: "
        f"{total_colisoes}"
    )
    linhas.append("")
    linhas.append("## Resumo por série")
    linhas.append("")

    for row in resumo:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"sobreposição original: "
            f"{row['qtd_sobrepostas_chave_original']} | "
            f"sobreposição por identidade: "
            f"{row['qtd_sobrepostas_identidade']} | "
            f"ganho: "
            f"{row['ganho_sobreposicao_identidade']} | "
            f"mudanças classificatórias: "
            f"{row['qtd_mudancas_classificacao_pareadas']} | "
            f"exclusivas comuns: "
            f"{row['qtd_exclusivas_anos_comuns_chave_original']} "
            f"→ "
            f"{row['qtd_exclusivas_anos_comuns_identidade']} | "
            f"colisões: "
            f"{row['qtd_colisoes_identidade_todas_edicoes']}"
        )

    linhas.append("")
    linhas.append("## Regra candidata")
    linhas.append("")
    linhas.append(
        "Para países específicos, a identidade candidata "
        "é formada por país e ano da observação."
    )
    linhas.append(
        "Bloco e região geográfica permanecem como atributos "
        "classificatórios da edição."
    )
    linhas.append(
        "Para `Outros`, totais, agregados e nomes de região, "
        "a identidade mantém todas as dimensões contextuais."
    )
    linhas.append(
        "Para a Tabela 1.5, a identidade utiliza tipo de "
        "petróleo e ano."
    )
    linhas.append(
        "Nenhum CSV bruto ou tratado foi alterado."
    )
    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in (
        criterios_basicos.items()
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
            f"series={len(resumo)} | "
            f"ganho_sobreposicao={total_ganho} | "
            f"mudancas={total_mudancas} | "
            f"exclusivas_reais={total_exclusivas_reais} | "
            f"colisoes={total_colisoes} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico de identidade concluido."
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
        f"[OK] Series avaliadas: "
        f"{len(resumo)}"
    )
    print(
        f"[OK] Ganho de sobreposicao: "
        f"{total_ganho}"
    )
    print(
        f"[OK] Mudancas classificatorias: "
        f"{total_mudancas}"
    )
    print(
        f"[OK] Exclusivas reais em anos comuns: "
        f"{total_exclusivas_reais}"
    )
    print(
        f"[OK] Colisoes da chave candidata: "
        f"{total_colisoes}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Diagnostico: "
        f"{ARQ_DIAGNOSTICO}"
    )
    print(
        f"[OK] Mudancas: "
        f"{ARQ_MUDANCAS}"
    )
    print(
        f"[OK] Exclusivas: "
        f"{ARQ_EXCLUSIVAS}"
    )
    print(
        f"[OK] Colisoes: "
        f"{ARQ_COLISOES}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
