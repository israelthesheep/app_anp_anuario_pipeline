from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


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

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

LOG_DIR = APP_DIR / "logs"

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_internos_curados_secao_02.csv"
)

ARQ_MATRIZ_PRECOS = (
    CATALOGO_DIR
    / "anp_anuario_matriz_produtos_precos_tabelas_2_38_2_47_secao_02.csv"
)

ARQ_FRONTEIRAS_LATENTES = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_latentes_precos_secao_02.csv"
)

ARQ_EPISODIOS_AFETADOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_afetados_precos_secao_02.csv"
)

ARQ_RESIDUOS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_residual_equivalencias_secao_02.csv"
)

ARQ_RESIDUOS_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_residual_colunas_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_revisao_fronteiras_latentes_secao_02.md"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_revisao_fronteiras_latentes_secao_02.csv"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_e_e_revisao_fronteiras_latentes_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_e_revisao_fronteiras_latentes_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

CODIGOS_PRECOS = {
    f"Tabela 2.{numero}"
    for numero in range(38, 48)
}

PARES_RESIDUAIS = [
    {
        "id_residuo": "residuo_01",
        "codigo_a": "Quadro 2.3",
        "codigo_b": "Quadro 2.2",
        "anos": [
            str(ano)
            for ano in range(2018, 2026)
        ],
    },
    {
        "id_residuo": "residuo_02",
        "codigo_a": "Tabela 2.58",
        "codigo_b": "Tabela 2.60",
        "anos": [
            "2018",
            "2019",
            "2020",
        ],
    },
]

OVERRIDES_PRODUTO = {
    ("Tabela 2.43", "2018"): "oleo_combustivel_a2",
    ("Tabela 2.43", "2019"): "oleo_combustivel_a2",
    ("Tabela 2.43", "2020"): "oleo_combustivel_a2",
    ("Tabela 2.44", "2018"): "oleo_combustivel_b1",
    ("Tabela 2.44", "2019"): "oleo_combustivel_b1",
    ("Tabela 2.44", "2020"): "oleo_combustivel_b1",
    ("Tabela 2.45", "2021"): "oleo_combustivel_a2",
    ("Tabela 2.46", "2021"): "oleo_combustivel_b1",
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

    return re.sub(
        r"\s+",
        " ",
        str(valor).replace(
            "\xa0",
            " ",
        ),
    ).strip()


def inteiro(
    valor: str | None,
) -> int:
    try:
        return int(
            limpar(valor)
        )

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


def normalizar(
    valor: str | None,
) -> str:
    texto = sem_acentos(
        limpar(valor)
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9+]+",
        " ",
        texto,
    )

    texto = re.sub(
        r"\s+",
        " ",
        texto,
    )

    return texto.strip()


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    if re.search(
        r"[A-Za-zÀ-ÿ]",
        texto,
    ):
        return None

    texto = (
        texto.replace("%", "")
        .replace("R$", "")
        .replace("US$", "")
        .replace("USD", "")
        .replace(" ", "")
    )

    if "," in texto and "." in texto:
        texto = (
            texto.replace(".", "")
            .replace(",", ".")
        )

    elif "," in texto:
        texto = texto.replace(
            ",",
            ".",
        )

    try:
        return Decimal(
            texto
        )

    except InvalidOperation:
        return None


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
        writer.writerows(
            registros
        )

    temporario.replace(
        caminho
    )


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
        conteudo.encode(
            "utf-8"
        )
    )

    temporario.replace(
        caminho
    )


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


def ler_fonte(
    row_inventario: dict[str, str],
) -> tuple[
    list[str],
    list[list[str]],
]:
    caminho = (
        DATASET_DIR
        / limpar(
            row_inventario.get(
                "arquivo_relativo"
            )
        )
    )

    encoding = (
        limpar(
            row_inventario.get(
                "encoding"
            )
        )
        or "utf-8-sig"
    )

    delimitador = delimitador_real(
        row_inventario.get(
            "delimitador"
        )
    )

    with caminho.open(
        "r",
        encoding=encoding,
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=delimitador,
        )

        header: list[str] = []
        registros: list[list[str]] = []

        for row in reader:
            if not any(
                limpar(valor)
                for valor in row
            ):
                continue

            if not header:
                header = [
                    limpar(valor)
                    for valor in row
                ]

                continue

            registros.append([
                limpar(valor)
                for valor in row
            ])

    return header, registros


def valor_posicao(
    row: list[str],
    indice: int,
) -> str:
    if indice >= len(row):
        return ""

    return limpar(
        row[indice]
    )


def detectar_produto(
    codigo: str,
    ano: str,
    header: list[str],
) -> tuple[str, str]:
    override = OVERRIDES_PRODUTO.get(
        (
            codigo,
            ano,
        )
    )

    if override:
        return (
            override,
            "override_curadoria_aprovada",
        )

    texto = normalizar(
        " ".join(header)
    )

    regras = [
        (
            "oleo_combustivel_a1",
            [
                r"\boleo combustivel a1\b",
            ],
        ),
        (
            "oleo_combustivel_a2",
            [
                r"\boleo combustivel a2\b",
            ],
        ),
        (
            "oleo_combustivel_b1",
            [
                r"\boleo combustivel b1\b",
            ],
        ),
        (
            "gasolina_a",
            [
                r"\bgasolina a\b",
            ],
        ),
        (
            "oleo_diesel",
            [
                r"\boleo diesel\b",
                r"\bdiesel\b",
            ],
        ),
        (
            "querosene_aviacao",
            [
                r"\bquerosene de aviacao\b",
                r"\bqav\b",
            ],
        ),
        (
            "glp",
            [
                r"\bglp\b",
                r"\bgas liquefeito de petroleo\b",
            ],
        ),
    ]

    for produto, padroes in regras:
        if any(
            re.search(
                padrao,
                texto,
            )
            for padrao in padroes
        ):
            return (
                produto,
                "cabecalho_explicito",
            )

    return (
        "produto_nao_identificado",
        "cabecalho_insuficiente",
    )


def detectar_unidade(
    header: list[str],
) -> str:
    texto = normalizar(
        " ".join(header)
    )

    if (
        "r kg" in texto
        or "r por kg" in texto
    ):
        return "r_por_kg"

    if (
        "r litro" in texto
        or "r l" in texto
        or "r por litro" in texto
    ):
        return "r_por_litro"

    return "unidade_nao_identificada"


def episodio_por_codigo_ano(
    episodios: list[dict[str, str]],
) -> dict[tuple[str, str], str]:
    resultado = {}

    for episodio in episodios:
        codigo = limpar(
            episodio.get(
                "codigo_recurso_refinado"
            )
        )

        episodio_id = limpar(
            episodio.get(
                "id_episodio_interno"
            )
        )

        anos = [
            limpar(ano)
            for ano in limpar(
                episodio.get(
                    "anos_csv"
                )
            ).split("|")
            if limpar(ano)
        ]

        for ano in anos:
            resultado[
                (
                    codigo,
                    ano,
                )
            ] = episodio_id

    return resultado


def tipo_coluna(
    nome: str,
    valores: list[str],
) -> str:
    preenchidos = [
        limpar(valor)
        for valor in valores
        if limpar(valor)
    ]

    if not preenchidos:
        return "vazio"

    if (
        "ano" in normalizar(nome).split()
        or all(
            re.fullmatch(
                r"(?:19|20)\d{2}",
                valor,
            )
            is not None
            for valor in preenchidos
        )
    ):
        return "ano"

    numericos = sum(
        1
        for valor in preenchidos
        if decimal_ou_none(
            valor
        )
        is not None
    )

    if (
        numericos
        / len(preenchidos)
        >= 0.90
    ):
        return "numerico"

    return "texto"


def normalizar_valor(
    valor: str,
) -> str:
    numero = decimal_ou_none(
        valor
    )

    if numero is not None:
        return format(
            numero.normalize(),
            "f",
        )

    return normalizar(valor)


def chaves_dimensionais(
    header: list[str],
    registros: list[list[str]],
) -> Counter[str]:
    indices = []

    for indice, nome in enumerate(
        header
    ):
        valores = [
            valor_posicao(
                registro,
                indice,
            )
            for registro in registros
        ]

        tipo = tipo_coluna(
            nome,
            valores,
        )

        if tipo in {
            "texto",
            "ano",
        }:
            indices.append(
                indice
            )

    contador: Counter[str] = Counter()

    for registro in registros:
        chave = "||".join(
            normalizar_valor(
                valor_posicao(
                    registro,
                    indice,
                )
            )
            for indice in indices
        )

        if chave.replace(
            "|",
            "",
        ):
            contador[chave] += 1

    return contador


def metricas_multiset(
    contador_a: Counter[str],
    contador_b: Counter[str],
) -> tuple[float, float]:
    intersecao = sum(
        (
            contador_a
            & contador_b
        ).values()
    )

    uniao = sum(
        (
            contador_a
            | contador_b
        ).values()
    )

    menor = min(
        sum(
            contador_a.values()
        ),
        sum(
            contador_b.values()
        ),
    )

    jaccard = (
        intersecao / uniao
        if uniao
        else 1.0
    )

    contencao = (
        intersecao / menor
        if menor
        else 1.0
    )

    return (
        jaccard,
        contencao,
    )


def top_colunas(
    header: list[str],
    registros: list[list[str]],
    limite: int = 30,
) -> list[dict[str, Any]]:
    resultado = []

    for indice, nome in enumerate(
        header
    ):
        valores = [
            valor_posicao(
                registro,
                indice,
            )
            for registro in registros
        ]

        contador = Counter(
            limpar(valor)
            for valor in valores
            if limpar(valor)
        )

        resultado.append({
            "posicao": indice + 1,
            "nome": nome,
            "tipo": tipo_coluna(
                nome,
                valores,
            ),
            "qtd_distintos": len(
                contador
            ),
            "top_valores": [
                {
                    "valor": valor,
                    "quantidade": quantidade,
                }
                for valor, quantidade
                in contador.most_common(
                    limite
                )
            ],
        })

    return resultado


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_INVENTARIO,
        ARQ_EPISODIOS,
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

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    episodios = ler_csv_catalogo(
        ARQ_EPISODIOS
    )

    inventario_csv = [
        row
        for row in inventario
        if limpar(
            row.get("extensao")
        )
        == "csv"
    ]

    inventario_por_codigo_ano = {
        (
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get(
                    "ano_anuario"
                )
            ),
        ): row
        for row in inventario_csv
    }

    indice_episodio = (
        episodio_por_codigo_ano(
            episodios
        )
    )

    erros: list[str] = []
    matriz_precos = []

    linhas_precos = [
        row
        for row in inventario_csv
        if limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )
        in CODIGOS_PRECOS
    ]

    linhas_precos.sort(
        key=lambda row: (
            inteiro(
                limpar(
                    row.get(
                        "codigo_recurso_refinado"
                    )
                ).split(".")[-1]
            ),
            inteiro(
                row.get(
                    "ano_anuario"
                )
            ),
        )
    )

    for row in linhas_precos:
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        ano = limpar(
            row.get(
                "ano_anuario"
            )
        )

        try:
            header, registros = ler_fonte(
                row
            )

        except Exception as exc:
            erros.append(
                "erro_leitura_preco:"
                f"{codigo}:{ano}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )

            continue

        produto, fonte_produto = (
            detectar_produto(
                codigo,
                ano,
                header,
            )
        )

        matriz_precos.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_anuario": ano,
            "id_episodio_atual": (
                indice_episodio.get(
                    (
                        codigo,
                        ano,
                    ),
                    "",
                )
            ),
            "produto_identificado": (
                produto
            ),
            "fonte_identificacao_produto": (
                fonte_produto
            ),
            "unidade_identificada": (
                detectar_unidade(
                    header
                )
            ),
            "qtd_linhas": str(
                len(registros)
            ),
            "qtd_colunas": str(
                len(header)
            ),
            "header_json": json.dumps(
                header,
                ensure_ascii=False,
            ),
            "arquivo_relativo": limpar(
                row.get(
                    "arquivo_relativo"
                )
            ),
        })

    fronteiras_latentes = []

    por_codigo: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in matriz_precos:
        por_codigo[
            row[
                "codigo_recurso_refinado"
            ]
        ].append(row)

    for codigo, linhas in (
        por_codigo.items()
    ):
        linhas.sort(
            key=lambda row: inteiro(
                row["ano_anuario"]
            )
        )

        for anterior, atual in zip(
            linhas,
            linhas[1:],
        ):
            mesmo_episodio = (
                anterior[
                    "id_episodio_atual"
                ]
                and anterior[
                    "id_episodio_atual"
                ]
                == atual[
                    "id_episodio_atual"
                ]
            )

            produtos_conhecidos = (
                anterior[
                    "produto_identificado"
                ]
                != "produto_nao_identificado"
                and atual[
                    "produto_identificado"
                ]
                != "produto_nao_identificado"
            )

            produto_mudou = (
                anterior[
                    "produto_identificado"
                ]
                != atual[
                    "produto_identificado"
                ]
            )

            if (
                mesmo_episodio
                and produtos_conhecidos
                and produto_mudou
            ):
                fronteiras_latentes.append({
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "ano_anterior": (
                        anterior[
                            "ano_anuario"
                        ]
                    ),
                    "ano_atual": (
                        atual[
                            "ano_anuario"
                        ]
                    ),
                    "id_episodio_atual": (
                        anterior[
                            "id_episodio_atual"
                        ]
                    ),
                    "produto_anterior": (
                        anterior[
                            "produto_identificado"
                        ]
                    ),
                    "produto_atual": (
                        atual[
                            "produto_identificado"
                        ]
                    ),
                    "unidade_anterior": (
                        anterior[
                            "unidade_identificada"
                        ]
                    ),
                    "unidade_atual": (
                        atual[
                            "unidade_identificada"
                        ]
                    ),
                    "decisao_sugerida": (
                        "inserir_quebra_semantica"
                    ),
                    "status_decisao": (
                        "aguarda_curadoria_humana"
                    ),
                })

    linhas_por_episodio: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in matriz_precos:
        episodio_id = row[
            "id_episodio_atual"
        ]

        if episodio_id:
            linhas_por_episodio[
                episodio_id
            ].append(row)

    episodios_afetados = []

    for episodio_id, linhas in (
        linhas_por_episodio.items()
    ):
        produtos = sorted({
            row[
                "produto_identificado"
            ]
            for row in linhas
            if row[
                "produto_identificado"
            ]
            != "produto_nao_identificado"
        })

        if len(produtos) <= 1:
            continue

        linhas.sort(
            key=lambda row: inteiro(
                row["ano_anuario"]
            )
        )

        episodios_afetados.append({
            "id_episodio_atual": (
                episodio_id
            ),
            "codigo_recurso_refinado": (
                linhas[0][
                    "codigo_recurso_refinado"
                ]
            ),
            "primeiro_ano": (
                linhas[0][
                    "ano_anuario"
                ]
            ),
            "ultimo_ano": (
                linhas[-1][
                    "ano_anuario"
                ]
            ),
            "qtd_produtos_distintos": str(
                len(produtos)
            ),
            "produtos_identificados": (
                "|".join(produtos)
            ),
            "sequencia_ano_produto": "|".join(
                row["ano_anuario"]
                + ":"
                + row[
                    "produto_identificado"
                ]
                for row in linhas
            ),
            "status_episodio": (
                "episodio_requer_resegmentacao"
            ),
        })

    residuos = []
    residuos_colunas = []

    for par in PARES_RESIDUAIS:
        for ano in par["anos"]:
            row_a = (
                inventario_por_codigo_ano.get(
                    (
                        par["codigo_a"],
                        ano,
                    )
                )
            )

            row_b = (
                inventario_por_codigo_ano.get(
                    (
                        par["codigo_b"],
                        ano,
                    )
                )
            )

            if row_a is None or row_b is None:
                erros.append(
                    "arquivo_residual_ausente:"
                    f"{par['id_residuo']}:"
                    f"{ano}"
                )

                continue

            try:
                header_a, registros_a = (
                    ler_fonte(row_a)
                )

                header_b, registros_b = (
                    ler_fonte(row_b)
                )

            except Exception as exc:
                erros.append(
                    "erro_leitura_residuo:"
                    f"{par['id_residuo']}:"
                    f"{ano}:"
                    f"{type(exc).__name__}:"
                    f"{exc}"
                )

                continue

            chaves_a = chaves_dimensionais(
                header_a,
                registros_a,
            )

            chaves_b = chaves_dimensionais(
                header_b,
                registros_b,
            )

            (
                jaccard_dimensoes,
                contencao_dimensoes,
            ) = metricas_multiset(
                chaves_a,
                chaves_b,
            )

            residuos.append({
                "id_residuo": (
                    par["id_residuo"]
                ),
                "codigo_a": (
                    par["codigo_a"]
                ),
                "codigo_b": (
                    par["codigo_b"]
                ),
                "ano_anuario": ano,
                "qtd_linhas_a": str(
                    len(registros_a)
                ),
                "qtd_linhas_b": str(
                    len(registros_b)
                ),
                "qtd_colunas_a": str(
                    len(header_a)
                ),
                "qtd_colunas_b": str(
                    len(header_b)
                ),
                "jaccard_chaves_dimensionais": (
                    f"{jaccard_dimensoes:.6f}"
                ),
                "contencao_chaves_dimensionais": (
                    f"{contencao_dimensoes:.6f}"
                ),
                "header_a_json": json.dumps(
                    header_a,
                    ensure_ascii=False,
                ),
                "header_b_json": json.dumps(
                    header_b,
                    ensure_ascii=False,
                ),
                "metadados_a_json": json.dumps(
                    {
                        chave: limpar(valor)
                        for chave, valor
                        in row_a.items()
                        if limpar(valor)
                    },
                    ensure_ascii=False,
                ),
                "metadados_b_json": json.dumps(
                    {
                        chave: limpar(valor)
                        for chave, valor
                        in row_b.items()
                        if limpar(valor)
                    },
                    ensure_ascii=False,
                ),
                "amostra_a_json": json.dumps(
                    registros_a[:20],
                    ensure_ascii=False,
                ),
                "amostra_b_json": json.dumps(
                    registros_b[:20],
                    ensure_ascii=False,
                ),
                "status_decisao": (
                    "aguarda_curadoria_humana"
                ),
            })

            for lado, header, registros in [
                (
                    "a",
                    header_a,
                    registros_a,
                ),
                (
                    "b",
                    header_b,
                    registros_b,
                ),
            ]:
                for coluna in top_colunas(
                    header,
                    registros,
                ):
                    residuos_colunas.append({
                        "id_residuo": (
                            par["id_residuo"]
                        ),
                        "ano_anuario": ano,
                        "lado": lado,
                        "codigo_recurso": (
                            par[
                                "codigo_a"
                            ]
                            if lado == "a"
                            else par[
                                "codigo_b"
                            ]
                        ),
                        "posicao_coluna": str(
                            coluna[
                                "posicao"
                            ]
                        ),
                        "nome_coluna": (
                            coluna["nome"]
                        ),
                        "tipo_coluna": (
                            coluna["tipo"]
                        ),
                        "qtd_distintos": str(
                            coluna[
                                "qtd_distintos"
                            ]
                        ),
                        "top_valores_json": (
                            json.dumps(
                                coluna[
                                    "top_valores"
                                ],
                                ensure_ascii=False,
                            )
                        ),
                    })

    campos_matriz = [
        "codigo_recurso_refinado",
        "ano_anuario",
        "id_episodio_atual",
        "produto_identificado",
        "fonte_identificacao_produto",
        "unidade_identificada",
        "qtd_linhas",
        "qtd_colunas",
        "header_json",
        "arquivo_relativo",
    ]

    campos_fronteiras = [
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "id_episodio_atual",
        "produto_anterior",
        "produto_atual",
        "unidade_anterior",
        "unidade_atual",
        "decisao_sugerida",
        "status_decisao",
    ]

    campos_episodios = [
        "id_episodio_atual",
        "codigo_recurso_refinado",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_produtos_distintos",
        "produtos_identificados",
        "sequencia_ano_produto",
        "status_episodio",
    ]

    campos_residuos = [
        "id_residuo",
        "codigo_a",
        "codigo_b",
        "ano_anuario",
        "qtd_linhas_a",
        "qtd_linhas_b",
        "qtd_colunas_a",
        "qtd_colunas_b",
        "jaccard_chaves_dimensionais",
        "contencao_chaves_dimensionais",
        "header_a_json",
        "header_b_json",
        "metadados_a_json",
        "metadados_b_json",
        "amostra_a_json",
        "amostra_b_json",
        "status_decisao",
    ]

    campos_residuos_colunas = [
        "id_residuo",
        "ano_anuario",
        "lado",
        "codigo_recurso",
        "posicao_coluna",
        "nome_coluna",
        "tipo_coluna",
        "qtd_distintos",
        "top_valores_json",
    ]

    escrever_csv_atomico(
        ARQ_MATRIZ_PRECOS,
        matriz_precos,
        campos_matriz,
    )

    escrever_csv_atomico(
        ARQ_FRONTEIRAS_LATENTES,
        fronteiras_latentes,
        campos_fronteiras,
    )

    escrever_csv_atomico(
        ARQ_EPISODIOS_AFETADOS,
        episodios_afetados,
        campos_episodios,
    )

    escrever_csv_atomico(
        ARQ_RESIDUOS,
        residuos,
        campos_residuos,
    )

    escrever_csv_atomico(
        ARQ_RESIDUOS_COLUNAS,
        residuos_colunas,
        campos_residuos_colunas,
    )

    criterios = {
        "80_arquivos_de_precos_analisados": (
            len(matriz_precos) == 80
        ),
        "11_comparacoes_residuais": (
            len(residuos) == 11
        ),
        "nenhuma_decisao_aplicada": (
            all(
                row[
                    "status_decisao"
                ]
                == "aguarda_curadoria_humana"
                for row in (
                    fronteiras_latentes
                    + residuos
                )
            )
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DOSSIE_LOCALIZADO_PARA_CORRECAO_DOS_EPISODIOS_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_DOSSIE_LOCALIZADO_DOS_EPISODIOS_SECAO_02"
    )

    resumo = [{
        "qtd_arquivos_precos": str(
            len(matriz_precos)
        ),
        "qtd_fronteiras_latentes": str(
            len(fronteiras_latentes)
        ),
        "qtd_episodios_afetados": str(
            len(episodios_afetados)
        ),
        "qtd_comparacoes_residuais": str(
            len(residuos)
        ),
        "qtd_erros": str(
            len(erros)
        ),
        "status": status,
    }]

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        list(
            resumo[0].keys()
        ),
    )

    linhas_qa = [
        "# Revisão Localizada das Fronteiras Latentes — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Arquivos de preços analisados: "
            f"{len(matriz_precos)}"
        ),
        (
            f"- Fronteiras latentes encontradas: "
            f"{len(fronteiras_latentes)}"
        ),
        (
            f"- Episódios atuais afetados: "
            f"{len(episodios_afetados)}"
        ),
        (
            f"- Comparações residuais: "
            f"{len(residuos)}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "A igualdade de região e ano não é suficiente "
            "para definir identidade estatística."
        ),
        (
            "Mudanças de produto dentro do mesmo episódio "
            "foram marcadas como fronteiras latentes."
        ),
        (
            "Quadro 2.2 × Quadro 2.3 e Tabela 2.58 × "
            "Tabela 2.60 permanecem em investigação dirigida."
        ),
        (
            "Nenhum episódio, série ou arquivo foi alterado."
        ),
        "",
        "## Critérios",
        "",
    ]

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:100]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(
            linhas_qa
        ),
    )

    relatorio = [
        "BLOCO 02H-E-E — REVISÃO LOCALIZADA DAS FRONTEIRAS LATENTES",
        "=" * 100,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Arquivos de preços: {len(matriz_precos)}",
        f"Fronteiras latentes: {len(fronteiras_latentes)}",
        f"Episódios afetados: {len(episodios_afetados)}",
        f"Comparações residuais: {len(residuos)}",
        f"Erros: {len(erros)}",
        "",
        "MATRIZ DE PRODUTOS — TABELAS 2.38 A 2.47",
        "=" * 100,
    ]

    for row in matriz_precos:
        relatorio.append(
            " | ".join([
                row[
                    "codigo_recurso_refinado"
                ],
                row["ano_anuario"],
                row[
                    "produto_identificado"
                ],
                row[
                    "unidade_identificada"
                ],
                row[
                    "id_episodio_atual"
                ],
            ])
        )

    relatorio.extend([
        "",
        "FRONTEIRAS LATENTES",
        "=" * 100,
    ])

    if fronteiras_latentes:
        for row in fronteiras_latentes:
            relatorio.append(
                " | ".join([
                    row[
                        "codigo_recurso_refinado"
                    ],
                    (
                        row["ano_anterior"]
                        + "->"
                        + row["ano_atual"]
                    ),
                    (
                        row["produto_anterior"]
                        + "=>"
                        + row["produto_atual"]
                    ),
                    row[
                        "id_episodio_atual"
                    ],
                ])
            )

    else:
        relatorio.append(
            "Nenhuma fronteira latente."
        )

    relatorio.extend([
        "",
        "EPISÓDIOS AFETADOS",
        "=" * 100,
    ])

    for row in episodios_afetados:
        relatorio.append(
            " | ".join([
                row[
                    "id_episodio_atual"
                ],
                row[
                    "codigo_recurso_refinado"
                ],
                row[
                    "sequencia_ano_produto"
                ],
            ])
        )

    relatorio.extend([
        "",
        "DOIS RESÍDUOS SEMÂNTICOS",
        "=" * 100,
    ])

    for row in residuos:
        relatorio.extend([
            "",
            (
                f"{row['id_residuo']} | "
                f"{row['codigo_a']} x "
                f"{row['codigo_b']} | "
                f"{row['ano_anuario']}"
            ),
            (
                f"Linhas: "
                f"{row['qtd_linhas_a']} x "
                f"{row['qtd_linhas_b']}"
            ),
            (
                f"Jaccard dimensional: "
                f"{row['jaccard_chaves_dimensionais']} | "
                f"Contenção dimensional: "
                f"{row['contencao_chaves_dimensionais']}"
            ),
            (
                f"Header A: "
                f"{row['header_a_json']}"
            ),
            (
                f"Header B: "
                f"{row['header_b_json']}"
            ),
            (
                f"Metadados A: "
                f"{row['metadados_a_json']}"
            ),
            (
                f"Metadados B: "
                f"{row['metadados_b_json']}"
            ),
            (
                f"Amostra A: "
                f"{row['amostra_a_json']}"
            ),
            (
                f"Amostra B: "
                f"{row['amostra_b_json']}"
            ),
        ])

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(relatorio) + "\n",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"precos={len(matriz_precos)} | "
            f"fronteiras_latentes="
            f"{len(fronteiras_latentes)} | "
            f"episodios_afetados="
            f"{len(episodios_afetados)} | "
            f"residuos={len(residuos)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Revisao localizada concluida."
    )
    print(
        f"[OK] Arquivos de precos: "
        f"{len(matriz_precos)}"
    )
    print(
        f"[OK] Fronteiras latentes: "
        f"{len(fronteiras_latentes)}"
    )
    print(
        f"[OK] Episodios afetados: "
        f"{len(episodios_afetados)}"
    )
    print(
        f"[OK] Comparacoes residuais: "
        f"{len(residuos)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Matriz: "
        f"{ARQ_MATRIZ_PRECOS}"
    )
    print(
        f"[OK] Fronteiras: "
        f"{ARQ_FRONTEIRAS_LATENTES}"
    )
    print(
        f"[OK] Episodios afetados: "
        f"{ARQ_EPISODIOS_AFETADOS}"
    )
    print(
        f"[OK] Residuos: "
        f"{ARQ_RESIDUOS}"
    )
    print(
        f"[OK] Relatorio: "
        f"{ARQ_RELATORIO}"
    )
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
