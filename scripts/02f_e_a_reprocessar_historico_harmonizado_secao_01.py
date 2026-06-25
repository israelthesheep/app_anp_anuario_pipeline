from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from itertools import combinations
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

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_harmonizacao_dimensional_aprovado_secao_01.csv"
)

ARQ_SEGMENTOS = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_segmentos_fonte_duplicidades_secao_01.csv"
)

ARQ_DICIONARIO = (
    CATALOGO_DIR
    / "anp_anuario_dicionario_semantico_secao_01.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_tratado_piloto_secao_01.csv"
)

ARQ_RESUMO_ANTERIOR = (
    CATALOGO_DIR
    / "anp_anuario_resumo_sobreposicao_series_piloto_secao_01.csv"
)

ARQ_HISTORICO = (
    CATALOGO_DIR
    / "anp_anuario_historico_harmonizado_segmentado_piloto_secao_01.csv"
)

ARQ_CHAVES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_chaves_harmonizadas_piloto_secao_01.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_series_harmonizadas_piloto_secao_01.csv"
)

ARQ_COMPARATIVO = (
    CATALOGO_DIR
    / "anp_anuario_comparativo_antes_depois_harmonizacao_secao_01.csv"
)

ARQ_PARES = (
    CATALOGO_DIR
    / "anp_anuario_pares_edicoes_harmonizados_piloto_secao_01.csv"
)

ARQ_2024_2025 = (
    CATALOGO_DIR
    / "anp_anuario_sobreposicao_2024_2025_harmonizada_secao_01.csv"
)

ARQ_DUPLICIDADES_BASE = (
    CATALOGO_DIR
    / "anp_anuario_duplicidades_chave_base_harmonizada_secao_01.csv"
)

ARQ_DUPLICIDADES_FINAIS = (
    CATALOGO_DIR
    / "anp_anuario_duplicidades_finais_harmonizadas_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_reprocessamento_historico_harmonizado_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_e_a_reprocessamento_historico_harmonizado_secao_01.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

AUSENTE = "__AUSENTE__"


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


def ler_csv_catalogo(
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


def ler_csv_tratado(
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
                delimiter=",",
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
    normalizado = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in normalizado
        if not unicodedata.combining(
            caractere
        )
    )


def remover_nota(
    valor: str,
) -> str:
    valor = re.sub(
        r"\s*\(\s*\d+\s*\)\s*$",
        "",
        valor,
    )

    valor = re.sub(
        r"\s*\[\s*\d+\s*\]\s*$",
        "",
        valor,
    )

    return valor.strip()


def normalizar(
    valor: str | None,
) -> str:
    texto = limpar(valor)
    texto = remover_nota(texto)
    texto = sem_acentos(texto)
    texto = texto.casefold()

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


def valor_comparacao(
    valor: str,
) -> str:
    texto = limpar(valor)

    if texto == "":
        return AUSENTE

    try:
        numero = Decimal(texto)

    except InvalidOperation:
        return texto

    return format(
        numero.normalize(),
        "f",
    )


def chave_json(
    valores: dict[str, str],
) -> str:
    return json.dumps(
        valores,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def hash_chave(
    codigo_recurso: str,
    chave: str,
) -> str:
    conteudo = (
        f"{codigo_recurso}|{chave}"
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
        ARQ_MAPA,
        ARQ_SEGMENTOS,
        ARQ_DICIONARIO,
        ARQ_INVENTARIO,
        ARQ_RESUMO_ANTERIOR,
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

    mapa = ler_csv_catalogo(
        ARQ_MAPA
    )

    segmentos = ler_csv_catalogo(
        ARQ_SEGMENTOS
    )

    dicionario = ler_csv_catalogo(
        ARQ_DICIONARIO
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    resumo_anterior = ler_csv_catalogo(
        ARQ_RESUMO_ANTERIOR
    )

    mapa_harmonizacao = {}

    for row in mapa:
        if limpar(
            row.get("status_aprovacao")
        ) != (
            "aprovado_para_"
            "harmonizacao_controlada"
        ):
            continue

        chave = (
            limpar(
                row.get("nome_dimensao")
            ),
            limpar(
                row.get(
                    "valor_normalizado_tecnico"
                )
            ),
        )

        mapa_harmonizacao[
            chave
        ] = limpar(
            row.get(
                "valor_canonico_exibicao_proposto"
            )
        )

    segmentos_por_id = {
        limpar(row.get("id_registro")): row
        for row in segmentos
        if limpar(row.get("id_registro"))
    }

    grupos_segmentos = {
        (
            limpar(
                row.get("codigo_recurso")
            ),
            limpar(
                row.get(
                    "id_chave_observacao_original"
                )
            ),
            limpar(
                row.get("ano_anuario")
            ),
        )
        for row in segmentos
    }

    dicionario_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dicionario:
        dicionario_por_serie[
            limpar(
                row.get("codigo_recurso")
            )
        ].append(row)

    for grupo in dicionario_por_serie.values():
        grupo.sort(
            key=lambda row: inteiro(
                row.get("ordem_canonica")
            )
        )

    resumo_anterior_por_serie = {
        limpar(row.get("codigo_recurso")): row
        for row in resumo_anterior
    }

    temporarios = []
    erros = []
    total_linhas = 0
    ids_enriquecidos_encontrados = set()

    for indice, item in enumerate(
        inventario,
        start=1,
    ):
        codigo = limpar(
            item.get("codigo_recurso")
        )

        caminho_relativo = limpar(
            item.get("arquivo_saida")
        )

        caminho = (
            DATASET_DIR
            / Path(caminho_relativo)
        )

        esquema = (
            dicionario_por_serie.get(
                codigo,
                [],
            )
        )

        dimensoes = [
            limpar(
                row.get("nome_canonico")
            )
            for row in esquema
            if limpar(
                row.get("papel_canonico")
            )
            == "dimensao"
        ]

        medidas = [
            limpar(
                row.get("nome_canonico")
            )
            for row in esquema
            if limpar(
                row.get("papel_canonico")
            )
            == "medida"
        ]

        if not caminho.exists():
            erros.append(
                f"arquivo_ausente:"
                f"{caminho_relativo}"
            )
            continue

        if len(medidas) != 1:
            erros.append(
                f"medida_invalida:{codigo}"
            )
            continue

        medida = medidas[0]

        try:
            registros = ler_csv_tratado(
                caminho
            )

        except Exception as exc:
            erros.append(
                f"erro_leitura:{codigo}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )
            continue

        for row in registros:
            id_registro = limpar(
                row.get("id_registro")
            )

            segmento = segmentos_por_id.get(
                id_registro,
                {},
            )

            originais = {
                dimensao: limpar(
                    row.get(dimensao)
                )
                for dimensao in dimensoes
            }

            harmonizadas = {}

            for dimensao, valor_original in (
                originais.items()
            ):
                valor_norm = normalizar(
                    valor_original
                )

                harmonizadas[
                    dimensao
                ] = mapa_harmonizacao.get(
                    (
                        dimensao,
                        valor_norm,
                    ),
                    valor_original,
                )

            regiao_original = originais.get(
                "regiao_geografica",
                "",
            )

            regiao_harmonizada = (
                harmonizadas.get(
                    "regiao_geografica",
                    "",
                )
            )

            regiao_inferida = limpar(
                segmento.get(
                    "regiao_referencia_2025"
                )
            )

            regiao_comparacao = (
                regiao_inferida
                if regiao_inferida
                else regiao_harmonizada
            )

            dimensoes_comparacao = {}

            for dimensao in dimensoes:
                if (
                    dimensao
                    == "regiao_geografica"
                ):
                    valor = (
                        regiao_comparacao
                    )
                else:
                    valor = harmonizadas.get(
                        dimensao,
                        "",
                    )

                dimensoes_comparacao[
                    dimensao
                ] = normalizar(
                    valor
                )

            dimensoes_comparacao[
                "ano"
            ] = limpar(
                row.get("ano")
            )

            chave_base = chave_json(
                dimensoes_comparacao
            )

            if segmento:
                ids_enriquecidos_encontrados.add(
                    id_registro
                )

            temporarios.append({
                "codigo_recurso": codigo,
                "nome_medida": medida,
                "valor_medida": limpar(
                    row.get(medida)
                ),
                "valor_medida_comparacao": (
                    valor_comparacao(
                        limpar(
                            row.get(medida)
                        )
                    )
                ),
                "ano_observacao": limpar(
                    row.get("ano")
                ),
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "id_registro": id_registro,
                "arquivo_origem": limpar(
                    row.get(
                        "arquivo_origem"
                    )
                ),
                "registro_logico_origem": (
                    limpar(
                        row.get(
                            "registro_logico_origem"
                        )
                    )
                ),
                "dimensoes_originais_json": (
                    chave_json(originais)
                ),
                "dimensoes_harmonizadas_json": (
                    chave_json(
                        harmonizadas
                    )
                ),
                "dimensoes_comparacao_json": (
                    chave_json(
                        dimensoes_comparacao
                    )
                ),
                "regiao_geografica_original": (
                    regiao_original
                ),
                "regiao_geografica_harmonizada": (
                    regiao_harmonizada
                ),
                "regiao_geografica_comparacao": (
                    regiao_comparacao
                ),
                "fl_regiao_inferida": (
                    "1"
                    if regiao_inferida
                    else "0"
                ),
                "segmento_fonte_ancora": (
                    limpar(
                        segmento.get(
                            "segmento_fonte_candidato"
                        )
                    )
                ),
                "ordem_ocorrencia_fonte": (
                    limpar(
                        segmento.get(
                            "ordem_ocorrencia_fonte"
                        )
                    )
                ),
                "confianca_enriquecimento": (
                    limpar(
                        segmento.get(
                            "confianca_ancora"
                        )
                    )
                ),
                "metodo_enriquecimento": (
                    "ancora_vizinha_com_"
                    "referencia_2025"
                    if segmento
                    else ""
                ),
                "fl_enriquecido_duplicidade": (
                    "1"
                    if segmento
                    else "0"
                ),
                "chave_base_json": chave_base,
            })

        total_linhas += len(
            registros
        )

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(inventario)} | "
            f"{codigo} | "
            f"linhas={len(registros)}"
        )

    contagem_base = Counter(
        (
            row["codigo_recurso"],
            row["ano_anuario"],
            row["chave_base_json"],
        )
        for row in temporarios
    )

    duplicidades_base = []

    for (
        codigo,
        edicao,
        chave_base,
    ), quantidade in sorted(
        contagem_base.items()
    ):
        if quantidade <= 1:
            continue

        ids = [
            row["id_registro"]
            for row in temporarios
            if (
                row["codigo_recurso"]
                == codigo
                and row["ano_anuario"]
                == edicao
                and row[
                    "chave_base_json"
                ]
                == chave_base
            )
        ]

        duplicidades_base.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "chave_base_json": chave_base,
            "qtd_registros": str(
                quantidade
            ),
            "ids_registro_json": (
                json.dumps(
                    ids,
                    ensure_ascii=False,
                )
            ),
            "status": (
                "requer_segmento_tecnico"
            ),
        })

    historico = []
    fallbacks = 0
    segmentos_usados_na_chave = 0

    for row in temporarios:
        chave_final_obj = json.loads(
            row["chave_base_json"]
        )

        quantidade_base = contagem_base[
            (
                row["codigo_recurso"],
                row["ano_anuario"],
                row["chave_base_json"],
            )
        ]

        metodo_chave = (
            "dimensoes_harmonizadas"
        )

        fl_segmento_na_chave = "0"

        if quantidade_base > 1:
            segmento = limpar(
                row.get(
                    "segmento_fonte_ancora"
                )
            )

            ordem = limpar(
                row.get(
                    "ordem_ocorrencia_fonte"
                )
            )

            if segmento:
                chave_final_obj[
                    "segmento_fonte_ancora"
                ] = segmento

                metodo_chave = (
                    "dimensoes_harmonizadas_"
                    "mais_segmento_ancora"
                )

                fl_segmento_na_chave = "1"
                segmentos_usados_na_chave += 1

            elif ordem:
                chave_final_obj[
                    "ordem_ocorrencia_fonte"
                ] = ordem

                metodo_chave = (
                    "dimensoes_harmonizadas_"
                    "mais_ordem_fonte"
                )

                fl_segmento_na_chave = "1"
                segmentos_usados_na_chave += 1

            else:
                chave_final_obj[
                    "id_registro_fallback"
                ] = row["id_registro"]

                metodo_chave = (
                    "fallback_id_registro"
                )

                fallbacks += 1

        chave_final = chave_json(
            chave_final_obj
        )

        historico.append({
            **row,
            "chave_final_json": (
                chave_final
            ),
            "id_chave_observacao_harmonizada": (
                hash_chave(
                    row[
                        "codigo_recurso"
                    ],
                    chave_final,
                )
            ),
            "metodo_construcao_chave": (
                metodo_chave
            ),
            "fl_segmento_usado_na_chave": (
                fl_segmento_na_chave
            ),
        })

    contagem_final = Counter(
        (
            row["codigo_recurso"],
            row["ano_anuario"],
            row[
                "id_chave_observacao_harmonizada"
            ],
        )
        for row in historico
    )

    duplicidades_finais = []

    for (
        codigo,
        edicao,
        id_chave,
    ), quantidade in sorted(
        contagem_final.items()
    ):
        if quantidade <= 1:
            continue

        registros = [
            row
            for row in historico
            if (
                row["codigo_recurso"]
                == codigo
                and row["ano_anuario"]
                == edicao
                and row[
                    "id_chave_observacao_harmonizada"
                ]
                == id_chave
            )
        ]

        duplicidades_finais.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "id_chave_observacao_harmonizada": (
                id_chave
            ),
            "qtd_registros": str(
                quantidade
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
            "chaves_json": (
                json.dumps(
                    [
                        row["chave_final_json"]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "status": (
                "duplicidade_final_aberta"
            ),
        })

    grupos_historicos: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in historico:
        grupos_historicos[
            (
                row["codigo_recurso"],
                row[
                    "id_chave_observacao_harmonizada"
                ],
            )
        ].append(row)

    resumo_chaves = []
    contagem_series: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    mapas_edicao: dict[
        str,
        dict[
            str,
            dict[str, set[str]],
        ],
    ] = defaultdict(
        lambda: defaultdict(
            lambda: defaultdict(set)
        )
    )

    for (
        codigo,
        id_chave,
    ), registros in grupos_historicos.items():
        registros.sort(
            key=lambda row: (
                inteiro(
                    row["ano_anuario"]
                ),
                row["id_registro"],
            )
        )

        edicoes = sorted({
            row["ano_anuario"]
            for row in registros
        }, key=inteiro)

        valores = {
            row[
                "valor_medida_comparacao"
            ]
            for row in registros
        }

        contagem_edicao = Counter(
            row["ano_anuario"]
            for row in registros
        )

        edicoes_duplicadas = sorted(
            edicao
            for edicao, quantidade
            in contagem_edicao.items()
            if quantidade > 1
        )

        for row in registros:
            mapas_edicao[
                codigo
            ][
                row["ano_anuario"]
            ][id_chave].add(
                row[
                    "valor_medida_comparacao"
                ]
            )

        if edicoes_duplicadas:
            classificacao = (
                "duplicidade_interna_aberta"
            )

        elif len(edicoes) == 1:
            classificacao = (
                "observacao_unica"
            )

        elif len(valores) == 1:
            classificacao = (
                "repetida_sem_revisao"
            )

        else:
            classificacao = (
                "revisada_entre_edicoes"
            )

        resumo_chaves.append({
            "codigo_recurso": codigo,
            "id_chave_observacao_harmonizada": (
                id_chave
            ),
            "chave_final_json": (
                registros[0][
                    "chave_final_json"
                ]
            ),
            "nome_medida": (
                registros[0][
                    "nome_medida"
                ]
            ),
            "qtd_registros": str(
                len(registros)
            ),
            "qtd_edicoes": str(
                len(edicoes)
            ),
            "edicoes_anuario": "|".join(
                edicoes
            ),
            "qtd_valores_distintos": str(
                len(valores)
            ),
            "valores_distintos_json": (
                json.dumps(
                    sorted(valores),
                    ensure_ascii=False,
                )
            ),
            "primeira_edicao": (
                edicoes[0]
            ),
            "ultima_edicao": (
                edicoes[-1]
            ),
            "fl_duplicidade_mesma_edicao": (
                "1"
                if edicoes_duplicadas
                else "0"
            ),
            "edicoes_com_duplicidade": (
                "|".join(
                    edicoes_duplicadas
                )
            ),
            "classificacao_historica": (
                classificacao
            ),
        })

        contagem_series[
            codigo
        ]["chaves"] += 1

        contagem_series[
            codigo
        ]["registros"] += len(
            registros
        )

        contagem_series[
            codigo
        ][classificacao] += 1

        if len(edicoes) > 1:
            contagem_series[
                codigo
            ]["sobrepostas"] += 1

    resumo_series = []

    for codigo in sorted(
        contagem_series
    ):
        contagem = contagem_series[
            codigo
        ]

        resumo_series.append({
            "codigo_recurso": codigo,
            "qtd_registros": str(
                contagem["registros"]
            ),
            "qtd_chaves_naturais": str(
                contagem["chaves"]
            ),
            "qtd_observacoes_unicas": str(
                contagem[
                    "observacao_unica"
                ]
            ),
            "qtd_repetidas_sem_revisao": str(
                contagem[
                    "repetida_sem_revisao"
                ]
            ),
            "qtd_revisadas_entre_edicoes": str(
                contagem[
                    "revisada_entre_edicoes"
                ]
            ),
            "qtd_duplicidades_internas": str(
                contagem[
                    "duplicidade_interna_aberta"
                ]
            ),
            "qtd_chaves_sobrepostas": str(
                contagem[
                    "sobrepostas"
                ]
            ),
            "percentual_chaves_sobrepostas": (
                percentual(
                    contagem[
                        "sobrepostas"
                    ],
                    contagem["chaves"],
                )
            ),
        })

    pares = []

    for codigo, por_edicao in sorted(
        mapas_edicao.items()
    ):
        edicoes = sorted(
            por_edicao,
            key=inteiro,
        )

        for edicao_a, edicao_b in combinations(
            edicoes,
            2,
        ):
            mapa_a = por_edicao[
                edicao_a
            ]

            mapa_b = por_edicao[
                edicao_b
            ]

            chaves_a = set(
                mapa_a
            )

            chaves_b = set(
                mapa_b
            )

            intersecao = (
                chaves_a & chaves_b
            )

            iguais = 0
            diferentes = 0
            ambiguos = 0

            for id_chave in intersecao:
                valores_a = mapa_a[
                    id_chave
                ]

                valores_b = mapa_b[
                    id_chave
                ]

                if (
                    len(valores_a) > 1
                    or len(valores_b) > 1
                ):
                    ambiguos += 1

                elif valores_a == valores_b:
                    iguais += 1

                else:
                    diferentes += 1

            pares.append({
                "codigo_recurso": codigo,
                "edicao_a": edicao_a,
                "edicao_b": edicao_b,
                "qtd_chaves_edicao_a": str(
                    len(chaves_a)
                ),
                "qtd_chaves_edicao_b": str(
                    len(chaves_b)
                ),
                "qtd_chaves_sobrepostas": str(
                    len(intersecao)
                ),
                "qtd_apenas_edicao_a": str(
                    len(
                        chaves_a - chaves_b
                    )
                ),
                "qtd_apenas_edicao_b": str(
                    len(
                        chaves_b - chaves_a
                    )
                ),
                "qtd_sobrepostas_mesmo_valor": str(
                    iguais
                ),
                "qtd_sobrepostas_valor_diferente": str(
                    diferentes
                ),
                "qtd_sobrepostas_ambiguas": str(
                    ambiguos
                ),
                "taxa_sobreposicao_sobre_a": (
                    percentual(
                        len(intersecao),
                        len(chaves_a),
                    )
                ),
                "taxa_sobreposicao_sobre_b": (
                    percentual(
                        len(intersecao),
                        len(chaves_b),
                    )
                ),
            })

    pares_2024_2025 = [
        row
        for row in pares
        if (
            row["edicao_a"] == "2024"
            and row["edicao_b"] == "2025"
        )
    ]

    resumo_series_por_codigo = {
        row["codigo_recurso"]: row
        for row in resumo_series
    }

    comparativo = []

    for codigo in sorted(
        resumo_series_por_codigo
    ):
        anterior = (
            resumo_anterior_por_serie.get(
                codigo,
                {},
            )
        )

        atual = (
            resumo_series_por_codigo[
                codigo
            ]
        )

        comparativo.append({
            "codigo_recurso": codigo,
            "chaves_antes": limpar(
                anterior.get(
                    "qtd_chaves_naturais"
                )
            ),
            "chaves_depois": (
                atual[
                    "qtd_chaves_naturais"
                ]
            ),
            "diferenca_chaves": str(
                inteiro(
                    atual[
                        "qtd_chaves_naturais"
                    ]
                )
                - inteiro(
                    anterior.get(
                        "qtd_chaves_naturais"
                    )
                )
            ),
            "sobrepostas_antes": limpar(
                anterior.get(
                    "qtd_chaves_sobrepostas"
                )
            ),
            "sobrepostas_depois": (
                atual[
                    "qtd_chaves_sobrepostas"
                ]
            ),
            "diferenca_sobrepostas": str(
                inteiro(
                    atual[
                        "qtd_chaves_sobrepostas"
                    ]
                )
                - inteiro(
                    anterior.get(
                        "qtd_chaves_sobrepostas"
                    )
                )
            ),
            "revisadas_antes": limpar(
                anterior.get(
                    "qtd_revisadas_entre_edicoes"
                )
            ),
            "revisadas_depois": (
                atual[
                    "qtd_revisadas_entre_edicoes"
                ]
            ),
            "diferenca_revisadas": str(
                inteiro(
                    atual[
                        "qtd_revisadas_entre_edicoes"
                    ]
                )
                - inteiro(
                    anterior.get(
                        "qtd_revisadas_entre_edicoes"
                    )
                )
            ),
            "duplicidades_antes": limpar(
                anterior.get(
                    "qtd_duplicidades_internas"
                )
            ),
            "duplicidades_depois": (
                atual[
                    "qtd_duplicidades_internas"
                ]
            ),
            "diferenca_duplicidades": str(
                inteiro(
                    atual[
                        "qtd_duplicidades_internas"
                    ]
                )
                - inteiro(
                    anterior.get(
                        "qtd_duplicidades_internas"
                    )
                )
            ),
        })

    historico.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row[
                "id_chave_observacao_harmonizada"
            ],
            inteiro(
                row["ano_anuario"]
            ),
            row["id_registro"],
        )
    )

    resumo_chaves.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row[
                "id_chave_observacao_harmonizada"
            ],
        )
    )

    campos_historico = [
        "codigo_recurso",
        "id_chave_observacao_harmonizada",
        "chave_base_json",
        "chave_final_json",
        "metodo_construcao_chave",
        "fl_segmento_usado_na_chave",
        "nome_medida",
        "valor_medida",
        "valor_medida_comparacao",
        "ano_observacao",
        "ano_anuario",
        "id_recurso",
        "id_registro",
        "arquivo_origem",
        "registro_logico_origem",
        "dimensoes_originais_json",
        "dimensoes_harmonizadas_json",
        "dimensoes_comparacao_json",
        "regiao_geografica_original",
        "regiao_geografica_harmonizada",
        "regiao_geografica_comparacao",
        "fl_regiao_inferida",
        "segmento_fonte_ancora",
        "ordem_ocorrencia_fonte",
        "confianca_enriquecimento",
        "metodo_enriquecimento",
        "fl_enriquecido_duplicidade",
    ]

    campos_chaves = [
        "codigo_recurso",
        "id_chave_observacao_harmonizada",
        "chave_final_json",
        "nome_medida",
        "qtd_registros",
        "qtd_edicoes",
        "edicoes_anuario",
        "qtd_valores_distintos",
        "valores_distintos_json",
        "primeira_edicao",
        "ultima_edicao",
        "fl_duplicidade_mesma_edicao",
        "edicoes_com_duplicidade",
        "classificacao_historica",
    ]

    campos_series = [
        "codigo_recurso",
        "qtd_registros",
        "qtd_chaves_naturais",
        "qtd_observacoes_unicas",
        "qtd_repetidas_sem_revisao",
        "qtd_revisadas_entre_edicoes",
        "qtd_duplicidades_internas",
        "qtd_chaves_sobrepostas",
        "percentual_chaves_sobrepostas",
    ]

    campos_comparativo = [
        "codigo_recurso",
        "chaves_antes",
        "chaves_depois",
        "diferenca_chaves",
        "sobrepostas_antes",
        "sobrepostas_depois",
        "diferenca_sobrepostas",
        "revisadas_antes",
        "revisadas_depois",
        "diferenca_revisadas",
        "duplicidades_antes",
        "duplicidades_depois",
        "diferenca_duplicidades",
    ]

    campos_pares = [
        "codigo_recurso",
        "edicao_a",
        "edicao_b",
        "qtd_chaves_edicao_a",
        "qtd_chaves_edicao_b",
        "qtd_chaves_sobrepostas",
        "qtd_apenas_edicao_a",
        "qtd_apenas_edicao_b",
        "qtd_sobrepostas_mesmo_valor",
        "qtd_sobrepostas_valor_diferente",
        "qtd_sobrepostas_ambiguas",
        "taxa_sobreposicao_sobre_a",
        "taxa_sobreposicao_sobre_b",
    ]

    campos_dup_base = [
        "codigo_recurso",
        "ano_anuario",
        "chave_base_json",
        "qtd_registros",
        "ids_registro_json",
        "status",
    ]

    campos_dup_final = [
        "codigo_recurso",
        "ano_anuario",
        "id_chave_observacao_harmonizada",
        "qtd_registros",
        "ids_registro_json",
        "chaves_json",
        "status",
    ]

    escrever_csv_atomico(
        ARQ_HISTORICO,
        historico,
        campos_historico,
    )

    escrever_csv_atomico(
        ARQ_CHAVES,
        resumo_chaves,
        campos_chaves,
    )

    escrever_csv_atomico(
        ARQ_SERIES,
        resumo_series,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_COMPARATIVO,
        comparativo,
        campos_comparativo,
    )

    escrever_csv_atomico(
        ARQ_PARES,
        pares,
        campos_pares,
    )

    escrever_csv_atomico(
        ARQ_2024_2025,
        pares_2024_2025,
        campos_pares,
    )

    escrever_csv_atomico(
        ARQ_DUPLICIDADES_BASE,
        duplicidades_base,
        campos_dup_base,
    )

    escrever_csv_atomico(
        ARQ_DUPLICIDADES_FINAIS,
        duplicidades_finais,
        campos_dup_final,
    )

    total_chaves = len(
        resumo_chaves
    )

    classificacoes = Counter(
        row["classificacao_historica"]
        for row in resumo_chaves
    )

    regioes_inferidas = sum(
        1
        for row in historico
        if row["fl_regiao_inferida"]
        == "1"
    )

    criterios = {
        "38299_linhas_processadas": (
            total_linhas == 38299
            and len(historico) == 38299
        ),
        "seis_harmonizacoes_aplicadas": (
            len(mapa_harmonizacao) == 6
        ),
        "sessenta_registros_enriquecidos": (
            len(
                ids_enriquecidos_encontrados
            )
            == 60
        ),
        "trinta_grupos_de_origem": (
            len(grupos_segmentos) == 30
        ),
        "oito_series_recalculadas": (
            len(resumo_series) == 8
        ),
        "zero_duplicidades_finais": (
            len(duplicidades_finais) == 0
        ),
        "zero_fallback_id_registro": (
            fallbacks == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_CURADORIA_HISTORICA"
        if all(criterios.values())
        else "REVISAR_REPROCESSAMENTO"
    )

    linhas = []
    linhas.append(
        "# Reprocessamento Histórico Harmonizado — Seção 1"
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
        f"- Linhas processadas: "
        f"{len(historico)}"
    )
    linhas.append(
        f"- Harmonizações aprovadas aplicadas: "
        f"{len(mapa_harmonizacao)}"
    )
    linhas.append(
        f"- Registros enriquecidos por âncora: "
        f"{len(ids_enriquecidos_encontrados)}"
    )
    linhas.append(
        f"- Regiões de comparação inferidas: "
        f"{regioes_inferidas}"
    )
    linhas.append(
        f"- Grupos duplicados na chave base: "
        f"{len(duplicidades_base)}"
    )
    linhas.append(
        f"- Registros que precisaram de segmento "
        f"na chave: {segmentos_usados_na_chave}"
    )
    linhas.append(
        f"- Duplicidades após a chave final: "
        f"{len(duplicidades_finais)}"
    )
    linhas.append(
        f"- Fallbacks por ID de registro: "
        f"{fallbacks}"
    )
    linhas.append(
        f"- Chaves históricas distintas: "
        f"{total_chaves}"
    )
    linhas.append("")
    linhas.append(
        "## Classificação histórica recalculada"
    )
    linhas.append("")

    for classificacao, quantidade in sorted(
        classificacoes.items()
    ):
        linhas.append(
            f"- {classificacao}: "
            f"{quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Comparativo por série"
    )
    linhas.append("")

    for row in comparativo:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"chaves: {row['chaves_antes']} → "
            f"{row['chaves_depois']} | "
            f"sobrepostas: "
            f"{row['sobrepostas_antes']} → "
            f"{row['sobrepostas_depois']} | "
            f"revisadas: "
            f"{row['revisadas_antes']} → "
            f"{row['revisadas_depois']} | "
            f"duplicidades: "
            f"{row['duplicidades_antes']} → "
            f"{row['duplicidades_depois']}"
        )

    linhas.append("")
    linhas.append(
        "## Sobreposição 2024–2025"
    )
    linhas.append("")

    for row in pares_2024_2025:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"sobrepostas: "
            f"{row['qtd_chaves_sobrepostas']} | "
            f"mesmo valor: "
            f"{row['qtd_sobrepostas_mesmo_valor']} | "
            f"valor diferente: "
            f"{row['qtd_sobrepostas_valor_diferente']} | "
            f"taxa sobre 2025: "
            f"{row['taxa_sobreposicao_sobre_b']}"
        )

    linhas.append("")
    linhas.append("## Regras de modelagem")
    linhas.append("")
    linhas.append(
        "Os valores dimensionais originais foram "
        "preservados integralmente."
    )
    linhas.append(
        "As seis harmonizações foram aplicadas apenas "
        "à representação controlada e à chave de comparação."
    )
    linhas.append(
        "A região inferida foi armazenada separadamente "
        "em `regiao_geografica_comparacao`."
    )
    linhas.append(
        "`segmento_fonte_ancora` representa o bloco "
        "físico da fonte e não o país representado pela "
        "observação."
    )
    linhas.append(
        "A ordem da fonte permaneceu disponível como "
        "atributo técnico, mas não foi necessária como "
        "fallback por ID."
    )
    linhas.append(
        "Nenhum CSV bruto ou tratado foi alterado."
    )
    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in criterios.items():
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
            f"linhas={len(historico)} | "
            f"mapas={len(mapa_harmonizacao)} | "
            f"enriquecidos={len(ids_enriquecidos_encontrados)} | "
            f"grupos_base={len(duplicidades_base)} | "
            f"segmentos_chave={segmentos_usados_na_chave} | "
            f"duplicidades_finais={len(duplicidades_finais)} | "
            f"fallbacks={fallbacks} | "
            f"chaves={total_chaves} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Reprocessamento historico concluido."
    )
    print(
        f"[OK] Linhas processadas: "
        f"{len(historico)}"
    )
    print(
        f"[OK] Harmonizacoes aplicadas: "
        f"{len(mapa_harmonizacao)}"
    )
    print(
        f"[OK] Registros enriquecidos: "
        f"{len(ids_enriquecidos_encontrados)}"
    )
    print(
        f"[OK] Grupos duplicados na chave base: "
        f"{len(duplicidades_base)}"
    )
    print(
        f"[OK] Segmentos usados na chave: "
        f"{segmentos_usados_na_chave}"
    )
    print(
        f"[OK] Duplicidades finais: "
        f"{len(duplicidades_finais)}"
    )
    print(
        f"[OK] Fallbacks: {fallbacks}"
    )
    print(
        f"[OK] Chaves historicas: "
        f"{total_chaves}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] Historico: {ARQ_HISTORICO}")
    print(f"[OK] Chaves: {ARQ_CHAVES}")
    print(f"[OK] Series: {ARQ_SERIES}")
    print(
        f"[OK] Comparativo: "
        f"{ARQ_COMPARATIVO}"
    )
    print(f"[OK] Pares: {ARQ_PARES}")
    print(
        f"[OK] Sobreposicao 2024-2025: "
        f"{ARQ_2024_2025}"
    )
    print(
        f"[OK] Duplicidades base: "
        f"{ARQ_DUPLICIDADES_BASE}"
    )
    print(
        f"[OK] Duplicidades finais: "
        f"{ARQ_DUPLICIDADES_FINAIS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
