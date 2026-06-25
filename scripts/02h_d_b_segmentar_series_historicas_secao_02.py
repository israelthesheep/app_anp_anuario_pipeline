from __future__ import annotations

import csv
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

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_PERFIL_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_perfil_series_secao_02.csv"
)

ARQ_ASSINATURAS = (
    CATALOGO_DIR
    / "anp_anuario_assinaturas_semanticas_arquivos_secao_02.csv"
)

ARQ_TRANSICOES = (
    CATALOGO_DIR
    / "anp_anuario_transicoes_semanticas_internas_secao_02.csv"
)

ARQ_SEGMENTOS = (
    CATALOGO_DIR
    / "anp_anuario_segmentos_semanticos_candidatos_secao_02.csv"
)

ARQ_CONTINUIDADES = (
    CATALOGO_DIR
    / "anp_anuario_continuidades_semanticas_entre_codigos_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_segmentacao_semantica_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_segmentacao_semantica_historica_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_b_segmentacao_semantica_historica_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

TERMOS_DIMENSAO = {
    "ano",
    "uf",
    "municipio",
    "regiao",
    "pais",
    "localizacao",
    "bacia",
    "contrato",
    "bloco",
    "rodada",
    "concessionario",
    "campo",
    "origem",
    "destino",
    "produto",
    "tipo",
    "categoria",
    "operacao",
    "especificacao",
    "beneficiario",
    "etapa",
    "refinaria",
    "polo",
    "produtor",
    "unidade",
    "variavel",
    "derivado",
}

TERMOS_UNIDADE = {
    "r",
    "us",
    "usd",
    "mil",
    "milhao",
    "milhoes",
    "m3",
    "km",
    "kg",
    "litro",
    "barril",
    "dia",
    "btu",
    "tonelada",
    "percentual",
}

TERMOS_GENERICOS_MEDIDA = {
    "total",
    "quantidade",
    "numero",
    "valor",
    "volume",
    "medio",
    "media",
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

    try:
        return int(texto)

    except Exception:
        return 0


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


def texto_base(
    valor: str | None,
) -> str:
    texto = limpar(valor)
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


def canonicalizar_frases(
    valor: str | None,
) -> str:
    texto = texto_base(valor)

    substituicoes = [
        (
            r"\bunidades? da federacao\b",
            "uf",
        ),
        (
            r"\bestados?\b",
            "uf",
        ),
        (
            r"\bterra mar\b",
            "localizacao",
        ),
        (
            r"\bbacias? sedimentares?\b",
            "bacia",
        ),
        (
            r"\bconvessionarios?\b",
            "concessionario",
        ),
        (
            r"\bconcessionarios?\b",
            "concessionario",
        ),
        (
            r"\bcontratados?\b",
            "concessionario",
        ),
        (
            r"\bpolos? produtores?\b",
            "polo produtor",
        ),
        (
            r"\bgrandes regioes?\b",
            "regiao",
        ),
        (
            r"\bregioes? geograficas?\b",
            "regiao",
        ),
        (
            r"\bquantia(?:de)?\b",
            "quantidade",
        ),
        (
            r"\bqtde\b",
            "quantidade",
        ),
        (
            r"\bn(?:umero|o)\b",
            "numero",
        ),
    ]

    for padrao, substituto in substituicoes:
        texto = re.sub(
            padrao,
            substituto,
            texto,
        )

    return texto


def canonicalizar_token(
    token: str,
) -> str:
    aliases = {
        "anos": "ano",
        "paises": "pais",
        "municipios": "municipio",
        "regioes": "regiao",
        "produtos": "produto",
        "tipos": "tipo",
        "categorias": "categoria",
        "campos": "campo",
        "blocos": "bloco",
        "contratos": "contrato",
        "rodadas": "rodada",
        "refinarias": "refinaria",
        "reservas": "reserva",
        "recursos": "recurso",
        "precos": "preco",
        "valores": "valor",
        "volumes": "volume",
        "importacoes": "importacao",
        "exportacoes": "exportacao",
        "levantamentos": "levantamento",
        "pocos": "poco",
        "perfurados": "perfurado",
        "derivados": "derivado",
        "beneficiarios": "beneficiario",
        "operacoes": "operacao",
        "especificacoes": "especificacao",
        "milhoes": "milhao",
        "barris": "barril",
    }

    return aliases.get(
        token,
        token,
    )


def tokens_canonicos(
    valor: str | None,
) -> list[str]:
    texto = canonicalizar_frases(
        valor
    )

    return [
        canonicalizar_token(token)
        for token in texto.split()
        if token
    ]


def coluna_canonica(
    valor: str | None,
) -> str:
    return "_".join(
        tokens_canonicos(valor)
    )


def ler_json_lista(
    valor: str | None,
) -> list[str]:
    texto = limpar(valor)

    if not texto:
        return []

    try:
        objeto = json.loads(texto)

    except Exception:
        return []

    if not isinstance(objeto, list):
        return []

    return [
        limpar(item)
        for item in objeto
    ]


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


def escrever_texto_lf(
    caminho: Path,
    conteudo: str,
) -> None:
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporario = caminho.with_suffix(
        caminho.suffix + ".tmp"
    )

    temporario.write_bytes(
        conteudo.encode("utf-8")
    )

    temporario.replace(caminho)


def jaccard(
    conjunto_a: set[str],
    conjunto_b: set[str],
) -> float:
    uniao = conjunto_a | conjunto_b

    if not uniao:
        return 1.0

    return len(
        conjunto_a & conjunto_b
    ) / len(uniao)


def perfil_header(
    header: list[str],
) -> dict[str, object]:
    colunas_canonicas = [
        coluna_canonica(coluna)
        for coluna in header
    ]

    tokens_por_coluna = [
        set(
            tokens_canonicos(coluna)
        )
        for coluna in header
    ]

    tokens_completos = set().union(
        *tokens_por_coluna
    ) if tokens_por_coluna else set()

    tokens_medida = {
        token
        for token in tokens_completos
        if token not in TERMOS_DIMENSAO
        and token not in TERMOS_UNIDADE
    }

    tokens_distintivos = {
        token
        for token in tokens_medida
        if token
        not in TERMOS_GENERICOS_MEDIDA
    }

    return {
        "colunas_canonicas": (
            colunas_canonicas
        ),
        "tokens_por_coluna": (
            tokens_por_coluna
        ),
        "tokens_completos": (
            tokens_completos
        ),
        "tokens_medida": (
            tokens_medida
        ),
        "tokens_distintivos": (
            tokens_distintivos
        ),
    }


def similaridade_posicional(
    perfil_a: dict[str, object],
    perfil_b: dict[str, object],
) -> float:
    colunas_a = perfil_a[
        "tokens_por_coluna"
    ]

    colunas_b = perfil_b[
        "tokens_por_coluna"
    ]

    if not colunas_a and not colunas_b:
        return 1.0

    maior = max(
        len(colunas_a),
        len(colunas_b),
    )

    if maior == 0:
        return 1.0

    total = 0.0

    for indice in range(maior):
        tokens_a = (
            colunas_a[indice]
            if indice < len(colunas_a)
            else set()
        )

        tokens_b = (
            colunas_b[indice]
            if indice < len(colunas_b)
            else set()
        )

        total += jaccard(
            tokens_a,
            tokens_b,
        )

    return total / maior


def comparar_perfis(
    perfil_a: dict[str, object],
    perfil_b: dict[str, object],
) -> dict[str, object]:
    full = jaccard(
        perfil_a["tokens_completos"],
        perfil_b["tokens_completos"],
    )

    medida_a = perfil_a[
        "tokens_medida"
    ]

    medida_b = perfil_b[
        "tokens_medida"
    ]

    medida = jaccard(
        medida_a,
        medida_b,
    )

    distintivo_a = perfil_a[
        "tokens_distintivos"
    ]

    distintivo_b = perfil_b[
        "tokens_distintivos"
    ]

    distintivo = jaccard(
        distintivo_a,
        distintivo_b,
    )

    posicional = (
        similaridade_posicional(
            perfil_a,
            perfil_b,
        )
    )

    colunas_a = perfil_a[
        "colunas_canonicas"
    ]

    colunas_b = perfil_b[
        "colunas_canonicas"
    ]

    mesma_largura = (
        len(colunas_a)
        == len(colunas_b)
    )

    equivalencia_exata = (
        colunas_a == colunas_b
    )

    if (
        not medida_a
        and not medida_b
    ):
        medida = full

    if (
        not distintivo_a
        and not distintivo_b
    ):
        distintivo = medida

    pontuacao = (
        0.40 * full
        + 0.30 * medida
        + 0.20 * posicional
        + 0.10 * distintivo
    )

    if equivalencia_exata:
        classificacao = (
            "equivalencia_semantica_exata"
        )

    elif (
        mesma_largura
        and full >= 0.75
        and medida >= 0.60
        and posicional >= 0.65
    ):
        classificacao = (
            "deriva_nominal"
        )

    elif (
        pontuacao >= 0.62
        and full >= 0.55
        and medida >= 0.45
    ):
        classificacao = (
            "continuidade_semantica_provavel"
        )

    elif (
        pontuacao < 0.42
        or (
            full < 0.50
            and medida < 0.30
        )
        or (
            distintivo < 0.20
            and full < 0.55
        )
    ):
        classificacao = (
            "quebra_semantica_candidata"
        )

    else:
        classificacao = (
            "transicao_para_revisao"
        )

    return {
        "similaridade_completa": full,
        "similaridade_medida": medida,
        "similaridade_distintiva": (
            distintivo
        ),
        "similaridade_posicional": (
            posicional
        ),
        "pontuacao": pontuacao,
        "mesma_largura": (
            mesma_largura
        ),
        "equivalencia_exata": (
            equivalencia_exata
        ),
        "classificacao": classificacao,
    }


def numero_codigo(
    codigo: str,
) -> tuple[int, int]:
    tipo = (
        0
        if codigo.startswith("Quadro")
        else 1
    )

    match = re.search(
        r"2\.(\d+)",
        codigo,
    )

    numero = (
        int(match.group(1))
        if match
        else 9999
    )

    return tipo, numero


def serializar_tokens(
    valores: set[str],
) -> str:
    return "|".join(
        sorted(valores)
    )


def fmt(
    valor: float,
) -> str:
    return f"{valor:.6f}"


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
        ARQ_INVENTARIO,
        ARQ_PERFIL_SERIES,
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

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    perfil_series = ler_csv(
        ARQ_PERFIL_SERIES
    )

    grupo_preliminar = {
        limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        ): limpar(
            row.get(
                "grupo_semantico_preliminar"
            )
        )
        for row in perfil_series
    }

    csvs = [
        row
        for row in inventario
        if (
            limpar(
                row.get("extensao")
            )
            == "csv"
            and limpar(
                row.get("tipo_objeto")
            )
            in {
                "tabela",
                "quadro",
            }
        )
    ]

    erros: list[str] = []
    assinaturas = []
    registros_perfilados = []

    for row in csvs:
        header = ler_json_lista(
            row.get("header_json")
        )

        if not header:
            erros.append(
                "header_vazio:"
                + limpar(
                    row.get(
                        "arquivo_relativo"
                    )
                )
            )
            continue

        perfil = perfil_header(
            header
        )

        registro = {
            "codigo_recurso_refinado": (
                limpar(
                    row.get(
                        "codigo_recurso_refinado"
                    )
                )
            ),
            "tipo_objeto": limpar(
                row.get("tipo_objeto")
            ),
            "ano_anuario": limpar(
                row.get("ano_anuario")
            ),
            "arquivo_relativo": limpar(
                row.get(
                    "arquivo_relativo"
                )
            ),
            "qtd_colunas": str(
                len(header)
            ),
            "header_json": json.dumps(
                header,
                ensure_ascii=False,
            ),
            "colunas_canonicas_json": (
                json.dumps(
                    perfil[
                        "colunas_canonicas"
                    ],
                    ensure_ascii=False,
                )
            ),
            "tokens_completos": (
                serializar_tokens(
                    perfil[
                        "tokens_completos"
                    ]
                )
            ),
            "tokens_medida": (
                serializar_tokens(
                    perfil[
                        "tokens_medida"
                    ]
                )
            ),
            "tokens_distintivos": (
                serializar_tokens(
                    perfil[
                        "tokens_distintivos"
                    ]
                )
            ),
            "grupo_preliminar_ultima_edicao": (
                grupo_preliminar.get(
                    limpar(
                        row.get(
                            "codigo_recurso_refinado"
                        )
                    ),
                    "",
                )
            ),
            "_perfil": perfil,
        }

        registros_perfilados.append(
            registro
        )

        assinaturas.append({
            chave: valor
            for chave, valor
            in registro.items()
            if not chave.startswith("_")
        })

    por_codigo: dict[
        str,
        list[dict[str, object]],
    ] = defaultdict(list)

    for row in registros_perfilados:
        por_codigo[
            row[
                "codigo_recurso_refinado"
            ]
        ].append(row)

    for codigo in por_codigo:
        por_codigo[codigo].sort(
            key=lambda row: inteiro(
                row["ano_anuario"]
            )
        )

    transicoes = []
    quebra_antes = set()
    quebra_depois = set()

    for codigo, registros in sorted(
        por_codigo.items(),
        key=lambda item: numero_codigo(
            item[0]
        ),
    ):
        for indice in range(
            1,
            len(registros),
        ):
            anterior = registros[
                indice - 1
            ]

            atual = registros[indice]

            comparacao = comparar_perfis(
                anterior["_perfil"],
                atual["_perfil"],
            )

            ano_anterior = anterior[
                "ano_anuario"
            ]

            ano_atual = atual[
                "ano_anuario"
            ]

            classificacao = comparacao[
                "classificacao"
            ]

            if (
                classificacao
                == "quebra_semantica_candidata"
            ):
                quebra_antes.add(
                    (
                        codigo,
                        ano_atual,
                    )
                )

                quebra_depois.add(
                    (
                        codigo,
                        ano_anterior,
                    )
                )

            transicoes.append({
                "codigo_recurso_refinado": (
                    codigo
                ),
                "tipo_objeto": anterior[
                    "tipo_objeto"
                ],
                "ano_anterior": (
                    ano_anterior
                ),
                "ano_atual": ano_atual,
                "intervalo_anos": str(
                    inteiro(ano_atual)
                    - inteiro(ano_anterior)
                ),
                "qtd_colunas_anterior": (
                    anterior[
                        "qtd_colunas"
                    ]
                ),
                "qtd_colunas_atual": (
                    atual[
                        "qtd_colunas"
                    ]
                ),
                "header_anterior_json": (
                    anterior[
                        "header_json"
                    ]
                ),
                "header_atual_json": (
                    atual[
                        "header_json"
                    ]
                ),
                "similaridade_completa": (
                    fmt(
                        comparacao[
                            "similaridade_completa"
                        ]
                    )
                ),
                "similaridade_medida": (
                    fmt(
                        comparacao[
                            "similaridade_medida"
                        ]
                    )
                ),
                "similaridade_distintiva": (
                    fmt(
                        comparacao[
                            "similaridade_distintiva"
                        ]
                    )
                ),
                "similaridade_posicional": (
                    fmt(
                        comparacao[
                            "similaridade_posicional"
                        ]
                    )
                ),
                "pontuacao_semantica": (
                    fmt(
                        comparacao[
                            "pontuacao"
                        ]
                    )
                ),
                "fl_mesma_largura": (
                    "1"
                    if comparacao[
                        "mesma_largura"
                    ]
                    else "0"
                ),
                "classificacao_transicao": (
                    classificacao
                ),
                "decisao": (
                    "iniciar_novo_segmento"
                    if classificacao
                    == "quebra_semantica_candidata"
                    else (
                        "revisar_antes_de_unificar"
                        if classificacao
                        == "transicao_para_revisao"
                        else "manter_mesmo_segmento"
                    )
                ),
            })

    segmentos_detalhe: dict[
        tuple[str, int],
        list[dict[str, object]],
    ] = defaultdict(list)

    segmento_por_arquivo = {}

    for codigo, registros in sorted(
        por_codigo.items(),
        key=lambda item: numero_codigo(
            item[0]
        ),
    ):
        numero_segmento = 1

        for indice, row in enumerate(
            registros
        ):
            if (
                indice > 0
                and (
                    codigo,
                    row["ano_anuario"],
                )
                in quebra_antes
            ):
                numero_segmento += 1

            segmentos_detalhe[
                (
                    codigo,
                    numero_segmento,
                )
            ].append(row)

            segmento_por_arquivo[
                (
                    codigo,
                    row["ano_anuario"],
                )
            ] = numero_segmento

    segmentos = []

    for (
        codigo,
        numero_segmento,
    ), registros in sorted(
        segmentos_detalhe.items(),
        key=lambda item: (
            numero_codigo(
                item[0][0]
            ),
            item[0][1],
        ),
    ):
        registros = sorted(
            registros,
            key=lambda row: inteiro(
                row["ano_anuario"]
            ),
        )

        anos = [
            row["ano_anuario"]
            for row in registros
        ]

        transicoes_segmento = [
            row
            for row in transicoes
            if (
                row[
                    "codigo_recurso_refinado"
                ]
                == codigo
                and row["ano_anterior"]
                in anos
                and row["ano_atual"]
                in anos
            )
        ]

        qtd_revisao = sum(
            1
            for row in transicoes_segmento
            if row[
                "classificacao_transicao"
            ]
            == "transicao_para_revisao"
        )

        primeiro = registros[0]
        ultimo = registros[-1]

        segmentos.append({
            "id_segmento_semantico": (
                f"{codigo.replace(' ', '_').replace('.', '_')}"
                f"__s{numero_segmento:02d}"
            ),
            "codigo_recurso_refinado": (
                codigo
            ),
            "numero_segmento": str(
                numero_segmento
            ),
            "tipo_objeto": primeiro[
                "tipo_objeto"
            ],
            "primeiro_ano": anos[0],
            "ultimo_ano": anos[-1],
            "qtd_edicoes_csv": str(
                len(registros)
            ),
            "anos_csv": "|".join(
                anos
            ),
            "header_primeiro_json": (
                primeiro[
                    "header_json"
                ]
            ),
            "header_ultimo_json": (
                ultimo[
                    "header_json"
                ]
            ),
            "colunas_canonicas_ultimo_json": (
                ultimo[
                    "colunas_canonicas_json"
                ]
            ),
            "tokens_medida_ultimo": (
                ultimo[
                    "tokens_medida"
                ]
            ),
            "grupo_preliminar_ultima_edicao": (
                ultimo[
                    "grupo_preliminar_ultima_edicao"
                ]
            ),
            "qtd_transicoes_para_revisao": str(
                qtd_revisao
            ),
            "status_segmento": (
                "revisar_internamente"
                if qtd_revisao > 0
                else "segmento_candidato_coerente"
            ),
        })

    por_ano: dict[
        str,
        list[dict[str, object]],
    ] = defaultdict(list)

    for row in registros_perfilados:
        por_ano[
            row["ano_anuario"]
        ].append(row)

    continuidades = []

    for ano_atual_num in range(
        2019,
        2026,
    ):
        ano_anterior = str(
            ano_atual_num - 1
        )

        ano_atual = str(
            ano_atual_num
        )

        anteriores = por_ano.get(
            ano_anterior,
            [],
        )

        atuais = por_ano.get(
            ano_atual,
            [],
        )

        candidatos_por_destino: dict[
            tuple[str, str],
            list[dict[str, object]],
        ] = defaultdict(list)

        for destino in atuais:
            destino_codigo = destino[
                "codigo_recurso_refinado"
            ]

            destino_em_quebra = (
                (
                    destino_codigo,
                    ano_atual,
                )
                in quebra_antes
            )

            for origem in anteriores:
                origem_codigo = origem[
                    "codigo_recurso_refinado"
                ]

                if (
                    origem_codigo
                    == destino_codigo
                ):
                    continue

                origem_em_quebra = (
                    (
                        origem_codigo,
                        ano_anterior,
                    )
                    in quebra_depois
                )

                if not (
                    destino_em_quebra
                    or origem_em_quebra
                ):
                    continue

                comparacao = (
                    comparar_perfis(
                        origem["_perfil"],
                        destino["_perfil"],
                    )
                )

                pontuacao = comparacao[
                    "pontuacao"
                ]

                if (
                    pontuacao < 0.72
                    or comparacao[
                        "similaridade_completa"
                    ]
                    < 0.60
                    or comparacao[
                        "similaridade_posicional"
                    ]
                    < 0.55
                ):
                    continue

                if (
                    comparacao[
                        "similaridade_medida"
                    ]
                    < 0.50
                    and not comparacao[
                        "equivalencia_exata"
                    ]
                ):
                    continue

                candidatos_por_destino[
                    (
                        destino_codigo,
                        ano_atual,
                    )
                ].append({
                    "codigo_origem": (
                        origem_codigo
                    ),
                    "ano_origem": (
                        ano_anterior
                    ),
                    "segmento_origem": str(
                        segmento_por_arquivo.get(
                            (
                                origem_codigo,
                                ano_anterior,
                            ),
                            "",
                        )
                    ),
                    "codigo_destino": (
                        destino_codigo
                    ),
                    "ano_destino": (
                        ano_atual
                    ),
                    "segmento_destino": str(
                        segmento_por_arquivo.get(
                            (
                                destino_codigo,
                                ano_atual,
                            ),
                            "",
                        )
                    ),
                    "header_origem_json": (
                        origem[
                            "header_json"
                        ]
                    ),
                    "header_destino_json": (
                        destino[
                            "header_json"
                        ]
                    ),
                    "similaridade_completa": (
                        comparacao[
                            "similaridade_completa"
                        ]
                    ),
                    "similaridade_medida": (
                        comparacao[
                            "similaridade_medida"
                        ]
                    ),
                    "similaridade_distintiva": (
                        comparacao[
                            "similaridade_distintiva"
                        ]
                    ),
                    "similaridade_posicional": (
                        comparacao[
                            "similaridade_posicional"
                        ]
                    ),
                    "pontuacao_semantica": (
                        pontuacao
                    ),
                    "fl_origem_muda_apos_ano": (
                        "1"
                        if origem_em_quebra
                        else "0"
                    ),
                    "fl_destino_muda_no_ano": (
                        "1"
                        if destino_em_quebra
                        else "0"
                    ),
                })

        for chave, candidatos in (
            candidatos_por_destino.items()
        ):
            candidatos.sort(
                key=lambda row: (
                    row[
                        "pontuacao_semantica"
                    ],
                    row[
                        "similaridade_distintiva"
                    ],
                ),
                reverse=True,
            )

            for posicao, candidato in enumerate(
                candidatos[:5],
                start=1,
            ):
                pontuacao = candidato[
                    "pontuacao_semantica"
                ]

                if pontuacao >= 0.90:
                    confianca = "alta"

                elif pontuacao >= 0.80:
                    confianca = "media"

                else:
                    confianca = "baixa"

                continuidades.append({
                    **{
                        chave_campo: (
                            fmt(valor)
                            if isinstance(
                                valor,
                                float,
                            )
                            else valor
                        )
                        for chave_campo, valor
                        in candidato.items()
                    },
                    "ordem_candidato_destino": (
                        str(posicao)
                    ),
                    "confianca_candidatura": (
                        confianca
                    ),
                    "status_decisao": (
                        "candidato_nao_aprovado"
                    ),
                })

    contagem_transicoes = Counter(
        row[
            "classificacao_transicao"
        ]
        for row in transicoes
    )

    codigos_com_quebra = {
        row[
            "codigo_recurso_refinado"
        ]
        for row in transicoes
        if row[
            "classificacao_transicao"
        ]
        == "quebra_semantica_candidata"
    }

    segmentos_por_codigo = Counter(
        row[
            "codigo_recurso_refinado"
        ]
        for row in segmentos
    )

    codigos_multissegmento = {
        codigo
        for codigo, quantidade
        in segmentos_por_codigo.items()
        if quantidade > 1
    }

    resumo = [{
        "qtd_csv_analisados": str(
            len(csvs)
        ),
        "qtd_codigos_series": str(
            len(por_codigo)
        ),
        "qtd_transicoes_internas": str(
            len(transicoes)
        ),
        "qtd_equivalencias_exatas": str(
            contagem_transicoes[
                "equivalencia_semantica_exata"
            ]
        ),
        "qtd_derivas_nominais": str(
            contagem_transicoes[
                "deriva_nominal"
            ]
        ),
        "qtd_continuidades_provaveis": str(
            contagem_transicoes[
                "continuidade_semantica_provavel"
            ]
        ),
        "qtd_transicoes_revisao": str(
            contagem_transicoes[
                "transicao_para_revisao"
            ]
        ),
        "qtd_quebras_semanticas_candidatas": str(
            contagem_transicoes[
                "quebra_semantica_candidata"
            ]
        ),
        "qtd_codigos_com_quebra": str(
            len(codigos_com_quebra)
        ),
        "qtd_segmentos_candidatos": str(
            len(segmentos)
        ),
        "qtd_codigos_multissegmento": str(
            len(codigos_multissegmento)
        ),
        "qtd_continuidades_entre_codigos": str(
            len(continuidades)
        ),
        "qtd_erros": str(
            len(erros)
        ),
    }]

    campos_assinaturas = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_anuario",
        "arquivo_relativo",
        "qtd_colunas",
        "header_json",
        "colunas_canonicas_json",
        "tokens_completos",
        "tokens_medida",
        "tokens_distintivos",
        "grupo_preliminar_ultima_edicao",
    ]

    campos_transicoes = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_anterior",
        "ano_atual",
        "intervalo_anos",
        "qtd_colunas_anterior",
        "qtd_colunas_atual",
        "header_anterior_json",
        "header_atual_json",
        "similaridade_completa",
        "similaridade_medida",
        "similaridade_distintiva",
        "similaridade_posicional",
        "pontuacao_semantica",
        "fl_mesma_largura",
        "classificacao_transicao",
        "decisao",
    ]

    campos_segmentos = [
        "id_segmento_semantico",
        "codigo_recurso_refinado",
        "numero_segmento",
        "tipo_objeto",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_edicoes_csv",
        "anos_csv",
        "header_primeiro_json",
        "header_ultimo_json",
        "colunas_canonicas_ultimo_json",
        "tokens_medida_ultimo",
        "grupo_preliminar_ultima_edicao",
        "qtd_transicoes_para_revisao",
        "status_segmento",
    ]

    campos_continuidades = [
        "codigo_origem",
        "ano_origem",
        "segmento_origem",
        "codigo_destino",
        "ano_destino",
        "segmento_destino",
        "header_origem_json",
        "header_destino_json",
        "similaridade_completa",
        "similaridade_medida",
        "similaridade_distintiva",
        "similaridade_posicional",
        "pontuacao_semantica",
        "fl_origem_muda_apos_ano",
        "fl_destino_muda_no_ano",
        "ordem_candidato_destino",
        "confianca_candidatura",
        "status_decisao",
    ]

    campos_resumo = list(
        resumo[0].keys()
    )

    escrever_csv_atomico(
        ARQ_ASSINATURAS,
        assinaturas,
        campos_assinaturas,
    )

    escrever_csv_atomico(
        ARQ_TRANSICOES,
        transicoes,
        campos_transicoes,
    )

    escrever_csv_atomico(
        ARQ_SEGMENTOS,
        segmentos,
        campos_segmentos,
    )

    escrever_csv_atomico(
        ARQ_CONTINUIDADES,
        continuidades,
        campos_continuidades,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        campos_resumo,
    )

    criterios = {
        "512_csv_analisados": (
            len(csvs) == 512
        ),
        "66_codigos_series": (
            len(por_codigo) == 66
        ),
        "446_transicoes_internas": (
            len(transicoes) == 446
        ),
        "segmentos_maior_ou_igual_66": (
            len(segmentos) >= 66
        ),
        "ao_menos_uma_quebra_detectada": (
            contagem_transicoes[
                "quebra_semantica_candidata"
            ]
            > 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_CURADORIA_DE_EPISODIOS_SEMANTICOS_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_SEGMENTACAO_SEMANTICA_SECAO_02"
    )

    principais_quebras = [
        row
        for row in transicoes
        if row[
            "classificacao_transicao"
        ]
        == "quebra_semantica_candidata"
    ]

    principais_quebras.sort(
        key=lambda row: float(
            row[
                "pontuacao_semantica"
            ]
        )
    )

    linhas = []
    linhas.append(
        "# Segmentação Semântica Histórica — Seção 2"
    )
    linhas.append("")
    linhas.append(
        f"Data UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- CSVs analisados: {len(csvs)}"
    )
    linhas.append(
        f"- Códigos de séries: "
        f"{len(por_codigo)}"
    )
    linhas.append(
        f"- Transições internas: "
        f"{len(transicoes)}"
    )
    linhas.append(
        f"- Equivalências exatas: "
        f"{contagem_transicoes['equivalencia_semantica_exata']}"
    )
    linhas.append(
        f"- Derivas nominais: "
        f"{contagem_transicoes['deriva_nominal']}"
    )
    linhas.append(
        f"- Continuidades prováveis: "
        f"{contagem_transicoes['continuidade_semantica_provavel']}"
    )
    linhas.append(
        f"- Transições para revisão: "
        f"{contagem_transicoes['transicao_para_revisao']}"
    )
    linhas.append(
        f"- Quebras semânticas candidatas: "
        f"{contagem_transicoes['quebra_semantica_candidata']}"
    )
    linhas.append(
        f"- Códigos com quebra: "
        f"{len(codigos_com_quebra)}"
    )
    linhas.append(
        f"- Segmentos candidatos: "
        f"{len(segmentos)}"
    )
    linhas.append(
        f"- Códigos com mais de um segmento: "
        f"{len(codigos_multissegmento)}"
    )
    linhas.append(
        f"- Continuidades candidatas entre códigos: "
        f"{len(continuidades)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Quebras com menor pontuação"
    )
    linhas.append("")

    for row in principais_quebras[:30]:
        linhas.append(
            f"- {row['codigo_recurso_refinado']} | "
            f"{row['ano_anterior']} → {row['ano_atual']} | "
            f"pontuação: {row['pontuacao_semantica']} | "
            f"{row['header_anterior_json']} → "
            f"{row['header_atual_json']}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "O número da tabela foi tratado apenas como "
        "identificador editorial, não como garantia de "
        "continuidade semântica."
    )
    linhas.append(
        "Uma quebra inicia um novo segmento candidato "
        "dentro do mesmo código."
    )
    linhas.append(
        "As continuidades entre códigos são apenas sugestões "
        "e ainda exigem aprovação humana."
    )
    linhas.append(
        "Os grupos preliminares do bloco anterior continuam "
        "válidos somente para a versão mais recente."
    )
    linhas.append(
        "Nenhum arquivo bruto, tratado ou publicado foi alterado."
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

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"csv={len(csvs)} | "
            f"codigos={len(por_codigo)} | "
            f"transicoes={len(transicoes)} | "
            f"quebras="
            f"{contagem_transicoes['quebra_semantica_candidata']} | "
            f"segmentos={len(segmentos)} | "
            f"continuidades={len(continuidades)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Segmentacao semantica concluida."
    )
    print(
        f"[OK] CSVs analisados: "
        f"{len(csvs)}"
    )
    print(
        f"[OK] Codigos: "
        f"{len(por_codigo)}"
    )
    print(
        f"[OK] Transicoes: "
        f"{len(transicoes)}"
    )
    print(
        f"[OK] Quebras candidatas: "
        f"{contagem_transicoes['quebra_semantica_candidata']}"
    )
    print(
        f"[OK] Codigos com quebra: "
        f"{len(codigos_com_quebra)}"
    )
    print(
        f"[OK] Segmentos candidatos: "
        f"{len(segmentos)}"
    )
    print(
        f"[OK] Continuidades entre codigos: "
        f"{len(continuidades)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Assinaturas: "
        f"{ARQ_ASSINATURAS}"
    )
    print(
        f"[OK] Transicoes: "
        f"{ARQ_TRANSICOES}"
    )
    print(
        f"[OK] Segmentos: "
        f"{ARQ_SEGMENTOS}"
    )
    print(
        f"[OK] Continuidades: "
        f"{ARQ_CONTINUIDADES}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
