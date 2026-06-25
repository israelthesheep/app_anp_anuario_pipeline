from __future__ import annotations

import csv
import json
import os
import re
import statistics
import unicodedata
from collections import Counter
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

LOG_DIR = APP_DIR / "logs"

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_REVISAO = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_revisao_humana_secao_02_v2.csv"
)

ARQ_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_dossie_fronteiras_revisao_secao_02.csv"
)

ARQ_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_colunas_fronteiras_secao_02.csv"
)

ARQ_PARES = (
    CATALOGO_DIR
    / "anp_anuario_dossie_pares_colunas_fronteiras_secao_02.csv"
)

ARQ_AMOSTRAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_amostras_fronteiras_secao_02.csv"
)

ARQ_CANDIDATOS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_candidatos_migracao_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_dossie_fronteiras_secao_02.md"
)

ARQ_RELATORIO_TXT = (
    OUTPUT_DIR
    / "02h_d_f_dossie_fronteiras_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_f_dossie_fronteiras_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

STOPWORDS = {
    "a",
    "ao",
    "aos",
    "as",
    "com",
    "da",
    "das",
    "de",
    "do",
    "dos",
    "e",
    "em",
    "na",
    "nas",
    "no",
    "nos",
    "o",
    "os",
    "para",
    "por",
    "sobre",
    "ano",
    "anos",
    "valor",
    "valores",
    "quantidade",
    "numero",
    "total",
    "tipo",
    "tipos",
    "unidade",
    "unidades",
}

COLUNAS_INFORMATIVAS = {
    "produto",
    "produtos",
    "variavel",
    "variaveis",
    "especificacao",
    "operacao",
    "derivado",
    "derivados",
    "pais",
    "regiao",
    "uf",
    "estado",
    "campo",
    "bloco",
    "refinaria",
    "polo",
    "origem",
    "destino",
}

ALIASES = {
    "anos": "ano",
    "produtos": "produto",
    "variaveis": "variavel",
    "derivados": "derivado",
    "regioes": "regiao",
    "paises": "pais",
    "estados": "estado",
    "campos": "campo",
    "blocos": "bloco",
    "refinarias": "refinaria",
    "polos": "polo",
    "importado": "importacao",
    "importada": "importacao",
    "importados": "importacao",
    "importadas": "importacao",
    "exportado": "exportacao",
    "exportada": "exportacao",
    "exportados": "exportacao",
    "exportadas": "exportacao",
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

    texto = str(valor).replace(
        "\xa0",
        " ",
    )

    texto = re.sub(
        r"\s+",
        " ",
        texto,
    )

    return texto.strip()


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


def separar_camel_case(
    valor: str,
) -> str:
    return re.sub(
        r"(?<=[a-záéíóúç])(?=[A-ZÁÉÍÓÚÇ])",
        " ",
        valor,
    )


def normalizar(
    valor: str | None,
) -> str:
    texto = separar_camel_case(
        limpar(valor)
    )

    texto = sem_acentos(
        texto
    ).casefold()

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


def tokenizar(
    valor: str | None,
) -> list[str]:
    return [
        ALIASES.get(
            token,
            token,
        )
        for token in normalizar(
            valor
        ).split()
    ]


def tokens_sem_stopwords(
    valor: str | None,
) -> set[str]:
    return {
        token
        for token in tokenizar(
            valor
        )
        if (
            token not in STOPWORDS
            and len(token) > 1
        )
    }


def inteiro(
    valor: str | None,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    texto = texto.replace(
        "%",
        "",
    ).replace(
        "R$",
        "",
    ).replace(
        "US$",
        "",
    ).replace(
        "USD",
        "",
    ).replace(
        " ",
        "",
    )

    if "," in texto and "." in texto:
        texto = texto.replace(
            ".",
            "",
        ).replace(
            ",",
            ".",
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


def fmt(
    valor: float,
) -> str:
    return f"{valor:.6f}"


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

        header = []
        registros = []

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


def eh_ano(
    nome: str,
    valores: list[str],
) -> bool:
    tokens = set(
        tokenizar(nome)
    )

    if "ano" in tokens:
        return True

    preenchidos = [
        limpar(valor)
        for valor in valores
        if limpar(valor)
    ]

    if not preenchidos:
        return False

    return all(
        re.fullmatch(
            r"(?:19|20)\d{2}",
            valor,
        )
        is not None
        for valor in preenchidos
    )


def inferir_tipo(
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

    if eh_ano(
        nome,
        valores,
    ):
        return "ano"

    numericos = [
        decimal_ou_none(
            valor
        )
        for valor in preenchidos
    ]

    qtd_numericos = sum(
        1
        for valor in numericos
        if valor is not None
    )

    taxa_numerica = (
        qtd_numericos
        / len(preenchidos)
    )

    if taxa_numerica >= 0.95:
        return "numerico"

    if taxa_numerica >= 0.70:
        return "misto_numerico"

    return "texto"


def extrair_unidades(
    header: list[str],
) -> set[str]:
    texto = normalizar(
        " ".join(header)
    )

    unidades = set()

    regras = {
        "r_por_kg": [
            "r kg",
        ],
        "r_por_litro": [
            "r l",
            "r litro",
        ],
        "r_por_barril": [
            "r barril",
        ],
        "usd_por_barril": [
            "us barril",
            "usd barril",
        ],
        "r_por_mil_m3": [
            "r mil m3",
        ],
        "usd_por_mil_m3": [
            "us mil m3",
            "usd mil m3",
        ],
        "usd_por_milhao_btu": [
            "us milhao btu",
            "usd milhao btu",
        ],
        "mil_m3": [
            "mil m3",
        ],
        "milhoes_m3": [
            "milhao m3",
            "milhoes m3",
        ],
        "mil_barris": [
            "mil barril",
            "mil barris",
        ],
        "usd_fob": [
            "usd fob",
            "us fob",
        ],
        "percentual": [
            "percentual",
            "participacao",
        ],
    }

    for unidade, expressoes in (
        regras.items()
    ):
        if any(
            expressao in texto
            for expressao
            in expressoes
        ):
            unidades.add(
                unidade
            )

    return unidades


def perfil_arquivo(
    row_inventario: dict[str, str],
) -> dict[str, Any]:
    header, registros = ler_fonte(
        row_inventario
    )

    colunas = []
    indices_nao_temporais = []

    for indice, nome in enumerate(
        header
    ):
        valores_originais = [
            valor_posicao(
                registro,
                indice,
            )
            for registro in registros
        ]

        tipo = inferir_tipo(
            nome,
            valores_originais,
        )

        valores_normalizados = {
            normalizar(valor)
            for valor
            in valores_originais
            if normalizar(valor)
        }

        contador = Counter(
            limpar(valor)
            for valor
            in valores_originais
            if limpar(valor)
        )

        numericos = [
            float(valor)
            for valor in (
                decimal_ou_none(
                    item
                )
                for item
                in valores_originais
            )
            if valor is not None
        ]

        if tipo != "ano":
            indices_nao_temporais.append(
                indice
            )

        nome_tokens = set(
            tokenizar(nome)
        )

        informativa = bool(
            nome_tokens
            & COLUNAS_INFORMATIVAS
        )

        if (
            tipo == "texto"
            and 1
            < len(valores_normalizados)
            <= 200
        ):
            informativa = True

        colunas.append({
            "indice": indice,
            "nome": nome,
            "tipo": tipo,
            "tokens": (
                tokens_sem_stopwords(
                    nome
                )
            ),
            "valores": (
                valores_normalizados
            ),
            "qtd_preenchidos": sum(
                1
                for valor
                in valores_originais
                if limpar(valor)
            ),
            "qtd_distintos": len(
                valores_normalizados
            ),
            "top_valores": (
                contador.most_common(
                    25
                )
            ),
            "minimo": (
                min(numericos)
                if numericos
                else None
            ),
            "maximo": (
                max(numericos)
                if numericos
                else None
            ),
            "mediana": (
                statistics.median(
                    numericos
                )
                if numericos
                else None
            ),
            "informativa": informativa,
        })

    fingerprints = set()

    for registro in registros:
        valores = [
            normalizar(
                valor_posicao(
                    registro,
                    indice,
                )
            )
            for indice
            in indices_nao_temporais
        ]

        fingerprints.add(
            "||".join(valores)
        )

    anchors = set()

    for coluna in colunas:
        if not coluna[
            "informativa"
        ]:
            continue

        anchors.update(
            coluna[
                "valores"
            ]
        )

    return {
        "codigo": limpar(
            row_inventario.get(
                "codigo_recurso_refinado"
            )
        ),
        "ano": limpar(
            row_inventario.get(
                "ano_anuario"
            )
        ),
        "arquivo_relativo": limpar(
            row_inventario.get(
                "arquivo_relativo"
            )
        ),
        "header": header,
        "registros": registros,
        "colunas": colunas,
        "fingerprints": fingerprints,
        "anchors": anchors,
        "tokens_header": (
            tokens_sem_stopwords(
                " ".join(header)
            )
        ),
        "unidades": (
            extrair_unidades(
                header
            )
        ),
        "qtd_linhas": len(
            registros
        ),
        "qtd_colunas": len(
            header
        ),
    }


def compatibilidade_tipo(
    tipo_a: str,
    tipo_b: str,
) -> float:
    if tipo_a == tipo_b:
        return 1.0

    numericos = {
        "numerico",
        "misto_numerico",
    }

    if (
        tipo_a in numericos
        and tipo_b in numericos
    ):
        return 0.75

    return 0.0


def comparar_colunas(
    coluna_a: dict[str, Any],
    coluna_b: dict[str, Any],
) -> dict[str, float]:
    header = jaccard(
        coluna_a["tokens"],
        coluna_b["tokens"],
    )

    valores = jaccard(
        coluna_a["valores"],
        coluna_b["valores"],
    )

    tipo = compatibilidade_tipo(
        coluna_a["tipo"],
        coluna_b["tipo"],
    )

    score = (
        0.35 * header
        + 0.45 * valores
        + 0.20 * tipo
    )

    return {
        "score": score,
        "header": header,
        "valores": valores,
        "tipo": tipo,
    }


def mapear_colunas(
    perfil_a: dict[str, Any],
    perfil_b: dict[str, Any],
) -> list[dict[str, Any]]:
    candidatos = []

    for coluna_a in perfil_a[
        "colunas"
    ]:
        if coluna_a["tipo"] == "ano":
            continue

        for coluna_b in perfil_b[
            "colunas"
        ]:
            if coluna_b["tipo"] == "ano":
                continue

            metricas = comparar_colunas(
                coluna_a,
                coluna_b,
            )

            candidatos.append({
                "coluna_a": coluna_a,
                "coluna_b": coluna_b,
                **metricas,
            })

    candidatos.sort(
        key=lambda row: (
            row["score"],
            row["valores"],
            row["header"],
        ),
        reverse=True,
    )

    usados_a = set()
    usados_b = set()
    resultado = []

    for candidato in candidatos:
        indice_a = candidato[
            "coluna_a"
        ]["indice"]

        indice_b = candidato[
            "coluna_b"
        ]["indice"]

        if indice_a in usados_a:
            continue

        if indice_b in usados_b:
            continue

        usados_a.add(
            indice_a
        )

        usados_b.add(
            indice_b
        )

        resultado.append(
            candidato
        )

    return resultado


def comparar_perfis(
    perfil_a: dict[str, Any],
    perfil_b: dict[str, Any],
) -> dict[str, Any]:
    pares = mapear_colunas(
        perfil_a,
        perfil_b,
    )

    if pares:
        media_pares = sum(
            row["score"]
            for row in pares
        ) / len(pares)

        media_valores = sum(
            row["valores"]
            for row in pares
        ) / len(pares)

    else:
        media_pares = 0.0
        media_valores = 0.0

    sobreposicao_linhas = jaccard(
        perfil_a[
            "fingerprints"
        ],
        perfil_b[
            "fingerprints"
        ],
    )

    sobreposicao_ancoras = jaccard(
        perfil_a["anchors"],
        perfil_b["anchors"],
    )

    similaridade_header = jaccard(
        perfil_a[
            "tokens_header"
        ],
        perfil_b[
            "tokens_header"
        ],
    )

    similaridade_unidades = jaccard(
        perfil_a["unidades"],
        perfil_b["unidades"],
    )

    score = (
        0.25 * media_pares
        + 0.25 * media_valores
        + 0.20 * sobreposicao_ancoras
        + 0.15 * sobreposicao_linhas
        + 0.10 * similaridade_header
        + 0.05 * similaridade_unidades
    )

    return {
        "pares": pares,
        "media_pares": media_pares,
        "media_valores": media_valores,
        "sobreposicao_linhas": (
            sobreposicao_linhas
        ),
        "sobreposicao_ancoras": (
            sobreposicao_ancoras
        ),
        "similaridade_header": (
            similaridade_header
        ),
        "similaridade_unidades": (
            similaridade_unidades
        ),
        "score": score,
    }


def numero_codigo(
    codigo: str,
) -> tuple[int, int]:
    tipo = (
        0
        if codigo.startswith(
            "Quadro"
        )
        else 1
    )

    match = re.search(
        r"2\.(\d+)",
        codigo,
    )

    return (
        tipo,
        int(
            match.group(1)
        )
        if match
        else 9999,
    )


def json_top_valores(
    coluna: dict[str, Any],
    limite: int = 20,
) -> str:
    return json.dumps(
        [
            {
                "valor": valor,
                "quantidade": quantidade,
            }
            for valor, quantidade
            in coluna[
                "top_valores"
            ][:limite]
        ],
        ensure_ascii=False,
    )


def resumo_ancoras(
    perfil: dict[str, Any],
) -> list[str]:
    saida = []

    for coluna in perfil[
        "colunas"
    ]:
        if not coluna[
            "informativa"
        ]:
            continue

        valores = [
            valor
            for valor, _
            in coluna[
                "top_valores"
            ][:15]
        ]

        saida.append(
            f"{coluna['nome']}: "
            + " | ".join(valores)
        )

    return saida


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_INVENTARIO,
        ARQ_REVISAO,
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

    revisoes = ler_csv_catalogo(
        ARQ_REVISAO
    )

    inventario_csv = [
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

    indice_inventario = {
        (
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get("ano_anuario")
            ),
        ): row
        for row in inventario_csv
    }

    anos_necessarios = {
        limpar(
            row.get("ano_anterior")
        )
        for row in revisoes
    } | {
        limpar(
            row.get("ano_atual")
        )
        for row in revisoes
    }

    cache_perfis: dict[
        tuple[str, str],
        dict[str, Any],
    ] = {}

    erros = []

    def obter_perfil(
        codigo: str,
        ano: str,
    ) -> dict[str, Any] | None:
        chave = (
            codigo,
            ano,
        )

        if chave in cache_perfis:
            return cache_perfis[
                chave
            ]

        row_inventario = (
            indice_inventario.get(
                chave
            )
        )

        if row_inventario is None:
            erros.append(
                "arquivo_inventario_ausente:"
                f"{codigo}:{ano}"
            )
            return None

        try:
            perfil = perfil_arquivo(
                row_inventario
            )

        except Exception as exc:
            erros.append(
                "erro_leitura:"
                f"{codigo}:{ano}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )
            return None

        cache_perfis[
            chave
        ] = perfil

        return perfil

    # Pré-carrega todos os CSVs dos anos necessários,
    # permitindo a busca por migrações entre códigos.
    candidatos_por_ano: dict[
        str,
        list[dict[str, Any]],
    ] = {}

    for ano in sorted(
        anos_necessarios,
        key=inteiro,
    ):
        candidatos_por_ano[
            ano
        ] = []

        linhas_ano = [
            row
            for row in inventario_csv
            if limpar(
                row.get("ano_anuario")
            )
            == ano
        ]

        for row in linhas_ano:
            codigo = limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            )

            perfil = obter_perfil(
                codigo,
                ano,
            )

            if perfil is not None:
                candidatos_por_ano[
                    ano
                ].append(
                    perfil
                )

        print(
            f"[PROGRESSO] Perfis do ano "
            f"{ano}: "
            f"{len(candidatos_por_ano[ano])}"
        )

    dossie = []
    colunas_saida = []
    pares_saida = []
    amostras_saida = []
    candidatos_saida = []
    relatorio = []

    relatorio.append(
        "BLOCO 02H-D-F — DOSSIÊ DAS FRONTEIRAS"
    )
    relatorio.append(
        "=" * 78
    )
    relatorio.append(
        f"Data UTC: {agora_utc()}"
    )
    relatorio.append("")

    for numero_caso, fronteira in enumerate(
        revisoes,
        start=1,
    ):
        codigo = limpar(
            fronteira.get(
                "codigo_recurso_refinado"
            )
        )

        ano_anterior = limpar(
            fronteira.get(
                "ano_anterior"
            )
        )

        ano_atual = limpar(
            fronteira.get(
                "ano_atual"
            )
        )

        id_caso = (
            f"caso_{numero_caso:02d}"
        )

        perfil_anterior = obter_perfil(
            codigo,
            ano_anterior,
        )

        perfil_atual = obter_perfil(
            codigo,
            ano_atual,
        )

        if (
            perfil_anterior is None
            or perfil_atual is None
        ):
            continue

        comparacao = comparar_perfis(
            perfil_anterior,
            perfil_atual,
        )

        dossie.append({
            "id_caso": id_caso,
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_anterior": (
                ano_anterior
            ),
            "ano_atual": ano_atual,
            "tema_anterior_v2": limpar(
                fronteira.get(
                    "tema_anterior"
                )
            ),
            "tema_atual_v2": limpar(
                fronteira.get(
                    "tema_atual"
                )
            ),
            "header_anterior_json": (
                json.dumps(
                    perfil_anterior[
                        "header"
                    ],
                    ensure_ascii=False,
                )
            ),
            "header_atual_json": (
                json.dumps(
                    perfil_atual[
                        "header"
                    ],
                    ensure_ascii=False,
                )
            ),
            "qtd_linhas_anterior": str(
                perfil_anterior[
                    "qtd_linhas"
                ]
            ),
            "qtd_linhas_atual": str(
                perfil_atual[
                    "qtd_linhas"
                ]
            ),
            "unidades_anterior": "|".join(
                sorted(
                    perfil_anterior[
                        "unidades"
                    ]
                )
            ),
            "unidades_atual": "|".join(
                sorted(
                    perfil_atual[
                        "unidades"
                    ]
                )
            ),
            "media_mapeamento_colunas": (
                fmt(
                    comparacao[
                        "media_pares"
                    ]
                )
            ),
            "media_sobreposicao_valores": (
                fmt(
                    comparacao[
                        "media_valores"
                    ]
                )
            ),
            "sobreposicao_ancoras": (
                fmt(
                    comparacao[
                        "sobreposicao_ancoras"
                    ]
                )
            ),
            "sobreposicao_linhas_sem_ano": (
                fmt(
                    comparacao[
                        "sobreposicao_linhas"
                    ]
                )
            ),
            "similaridade_unidades": (
                fmt(
                    comparacao[
                        "similaridade_unidades"
                    ]
                )
            ),
            "score_dossie": (
                fmt(
                    comparacao["score"]
                )
            ),
            "status_decisao": (
                "aguarda_analise_humana"
            ),
        })

        for lado, perfil in (
            (
                "anterior",
                perfil_anterior,
            ),
            (
                "atual",
                perfil_atual,
            ),
        ):
            for coluna in perfil[
                "colunas"
            ]:
                colunas_saida.append({
                    "id_caso": id_caso,
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "lado": lado,
                    "ano_anuario": (
                        perfil["ano"]
                    ),
                    "posicao_coluna": str(
                        coluna["indice"] + 1
                    ),
                    "nome_coluna": (
                        coluna["nome"]
                    ),
                    "tipo_inferido": (
                        coluna["tipo"]
                    ),
                    "qtd_preenchidos": str(
                        coluna[
                            "qtd_preenchidos"
                        ]
                    ),
                    "qtd_distintos": str(
                        coluna[
                            "qtd_distintos"
                        ]
                    ),
                    "fl_coluna_informativa": (
                        "1"
                        if coluna[
                            "informativa"
                        ]
                        else "0"
                    ),
                    "minimo_numerico": (
                        ""
                        if coluna["minimo"]
                        is None
                        else str(
                            coluna[
                                "minimo"
                            ]
                        )
                    ),
                    "maximo_numerico": (
                        ""
                        if coluna["maximo"]
                        is None
                        else str(
                            coluna[
                                "maximo"
                            ]
                        )
                    ),
                    "mediana_numerica": (
                        ""
                        if coluna["mediana"]
                        is None
                        else str(
                            coluna[
                                "mediana"
                            ]
                        )
                    ),
                    "top_valores_json": (
                        json_top_valores(
                            coluna
                        )
                    ),
                })

            for numero_linha, registro in enumerate(
                perfil[
                    "registros"
                ][:15],
                start=1,
            ):
                amostras_saida.append({
                    "id_caso": id_caso,
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "lado": lado,
                    "ano_anuario": (
                        perfil["ano"]
                    ),
                    "numero_amostra": str(
                        numero_linha
                    ),
                    "registro_json": (
                        json.dumps(
                            {
                                perfil[
                                    "header"
                                ][indice]: (
                                    valor_posicao(
                                        registro,
                                        indice,
                                    )
                                )
                                for indice
                                in range(
                                    len(
                                        perfil[
                                            "header"
                                        ]
                                    )
                                )
                            },
                            ensure_ascii=False,
                        )
                    ),
                })

        for par in comparacao[
            "pares"
        ]:
            pares_saida.append({
                "id_caso": id_caso,
                "codigo_recurso_refinado": (
                    codigo
                ),
                "ano_anterior": (
                    ano_anterior
                ),
                "ano_atual": ano_atual,
                "coluna_anterior": (
                    par[
                        "coluna_a"
                    ]["nome"]
                ),
                "tipo_anterior": (
                    par[
                        "coluna_a"
                    ]["tipo"]
                ),
                "coluna_atual": (
                    par[
                        "coluna_b"
                    ]["nome"]
                ),
                "tipo_atual": (
                    par[
                        "coluna_b"
                    ]["tipo"]
                ),
                "score_pareamento": (
                    fmt(par["score"])
                ),
                "similaridade_header": (
                    fmt(par["header"])
                ),
                "sobreposicao_valores": (
                    fmt(par["valores"])
                ),
                "compatibilidade_tipo": (
                    fmt(par["tipo"])
                ),
            })

        # Procura onde o conteúdo da edição anterior
        # pode ter reaparecido na edição atual.
        candidatos = []

        for perfil_candidato in (
            candidatos_por_ano.get(
                ano_atual,
                []
            )
        ):
            if (
                perfil_candidato[
                    "codigo"
                ]
                == codigo
            ):
                continue

            metricas = comparar_perfis(
                perfil_anterior,
                perfil_candidato,
            )

            candidatos.append({
                "perfil": (
                    perfil_candidato
                ),
                "metricas": metricas,
            })

        candidatos.sort(
            key=lambda row: row[
                "metricas"
            ]["score"],
            reverse=True,
        )

        for ordem, candidato in enumerate(
            candidatos[:8],
            start=1,
        ):
            perfil_candidato = (
                candidato["perfil"]
            )

            metricas = (
                candidato["metricas"]
            )

            candidatos_saida.append({
                "id_caso": id_caso,
                "codigo_origem": codigo,
                "ano_origem": (
                    ano_anterior
                ),
                "codigo_candidato": (
                    perfil_candidato[
                        "codigo"
                    ]
                ),
                "ano_candidato": (
                    ano_atual
                ),
                "ordem_candidato": str(
                    ordem
                ),
                "score_candidato": (
                    fmt(
                        metricas["score"]
                    )
                ),
                "media_mapeamento_colunas": (
                    fmt(
                        metricas[
                            "media_pares"
                        ]
                    )
                ),
                "media_sobreposicao_valores": (
                    fmt(
                        metricas[
                            "media_valores"
                        ]
                    )
                ),
                "sobreposicao_ancoras": (
                    fmt(
                        metricas[
                            "sobreposicao_ancoras"
                        ]
                    )
                ),
                "sobreposicao_linhas_sem_ano": (
                    fmt(
                        metricas[
                            "sobreposicao_linhas"
                        ]
                    )
                ),
                "similaridade_header": (
                    fmt(
                        metricas[
                            "similaridade_header"
                        ]
                    )
                ),
                "similaridade_unidades": (
                    fmt(
                        metricas[
                            "similaridade_unidades"
                        ]
                    )
                ),
                "header_candidato_json": (
                    json.dumps(
                        perfil_candidato[
                            "header"
                        ],
                        ensure_ascii=False,
                    )
                ),
                "ancoras_candidato_json": (
                    json.dumps(
                        resumo_ancoras(
                            perfil_candidato
                        ),
                        ensure_ascii=False,
                    )
                ),
                "status_decisao": (
                    "candidato_nao_aprovado"
                ),
            })

        relatorio.append(
            f"CASO {numero_caso:02d} — "
            f"{codigo} | "
            f"{ano_anterior} -> {ano_atual}"
        )
        relatorio.append(
            "-" * 78
        )
        relatorio.append(
            "Tema anterior V2: "
            + limpar(
                fronteira.get(
                    "tema_anterior"
                )
            )
        )
        relatorio.append(
            "Tema atual V2:    "
            + limpar(
                fronteira.get(
                    "tema_atual"
                )
            )
        )
        relatorio.append("")
        relatorio.append(
            "Cabeçalho anterior:"
        )
        relatorio.append(
            "  "
            + " | ".join(
                perfil_anterior[
                    "header"
                ]
            )
        )
        relatorio.append(
            "Cabeçalho atual:"
        )
        relatorio.append(
            "  "
            + " | ".join(
                perfil_atual[
                    "header"
                ]
            )
        )
        relatorio.append("")
        relatorio.append(
            "Unidades anteriores: "
            + (
                " | ".join(
                    sorted(
                        perfil_anterior[
                            "unidades"
                        ]
                    )
                )
                or "não identificadas"
            )
        )
        relatorio.append(
            "Unidades atuais:    "
            + (
                " | ".join(
                    sorted(
                        perfil_atual[
                            "unidades"
                        ]
                    )
                )
                or "não identificadas"
            )
        )
        relatorio.append("")
        relatorio.append(
            "Métricas sem a dimensão temporal:"
        )
        relatorio.append(
            "  mapeamento de colunas: "
            + fmt(
                comparacao[
                    "media_pares"
                ]
            )
        )
        relatorio.append(
            "  sobreposição de valores: "
            + fmt(
                comparacao[
                    "media_valores"
                ]
            )
        )
        relatorio.append(
            "  sobreposição de âncoras: "
            + fmt(
                comparacao[
                    "sobreposicao_ancoras"
                ]
            )
        )
        relatorio.append(
            "  sobreposição de linhas: "
            + fmt(
                comparacao[
                    "sobreposicao_linhas"
                ]
            )
        )
        relatorio.append(
            "  score do dossiê: "
            + fmt(
                comparacao["score"]
            )
        )
        relatorio.append("")
        relatorio.append(
            "Valores informativos — edição anterior:"
        )

        ancoras_anteriores = (
            resumo_ancoras(
                perfil_anterior
            )
        )

        if ancoras_anteriores:
            for item in (
                ancoras_anteriores
            ):
                relatorio.append(
                    "  - " + item
                )

        else:
            relatorio.append(
                "  - nenhuma coluna categórica informativa"
            )

        relatorio.append("")
        relatorio.append(
            "Valores informativos — edição atual:"
        )

        ancoras_atuais = resumo_ancoras(
            perfil_atual
        )

        if ancoras_atuais:
            for item in ancoras_atuais:
                relatorio.append(
                    "  - " + item
                )

        else:
            relatorio.append(
                "  - nenhuma coluna categórica informativa"
            )

        relatorio.append("")
        relatorio.append(
            "Melhores candidatos de migração "
            f"para {ano_atual}:"
        )

        for ordem, candidato in enumerate(
            candidatos[:5],
            start=1,
        ):
            perfil_candidato = (
                candidato["perfil"]
            )

            metricas = (
                candidato["metricas"]
            )

            relatorio.append(
                f"  {ordem}. "
                f"{perfil_candidato['codigo']} | "
                f"score={fmt(metricas['score'])} | "
                f"linhas="
                f"{fmt(metricas['sobreposicao_linhas'])} | "
                f"valores="
                f"{fmt(metricas['media_valores'])}"
            )

            relatorio.append(
                "     cabeçalho: "
                + " | ".join(
                    perfil_candidato[
                        "header"
                    ]
                )
            )

        relatorio.append("")
        relatorio.append(
            "Decisão: AGUARDA ANÁLISE HUMANA"
        )
        relatorio.append("")
        relatorio.append(
            "=" * 78
        )
        relatorio.append("")

        print(
            f"[PROGRESSO] "
            f"{numero_caso}/"
            f"{len(revisoes)} | "
            f"{codigo} | "
            f"{ano_anterior}->{ano_atual}"
        )

    campos_dossie = [
        "id_caso",
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "tema_anterior_v2",
        "tema_atual_v2",
        "header_anterior_json",
        "header_atual_json",
        "qtd_linhas_anterior",
        "qtd_linhas_atual",
        "unidades_anterior",
        "unidades_atual",
        "media_mapeamento_colunas",
        "media_sobreposicao_valores",
        "sobreposicao_ancoras",
        "sobreposicao_linhas_sem_ano",
        "similaridade_unidades",
        "score_dossie",
        "status_decisao",
    ]

    campos_colunas = [
        "id_caso",
        "codigo_recurso_refinado",
        "lado",
        "ano_anuario",
        "posicao_coluna",
        "nome_coluna",
        "tipo_inferido",
        "qtd_preenchidos",
        "qtd_distintos",
        "fl_coluna_informativa",
        "minimo_numerico",
        "maximo_numerico",
        "mediana_numerica",
        "top_valores_json",
    ]

    campos_pares = [
        "id_caso",
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "coluna_anterior",
        "tipo_anterior",
        "coluna_atual",
        "tipo_atual",
        "score_pareamento",
        "similaridade_header",
        "sobreposicao_valores",
        "compatibilidade_tipo",
    ]

    campos_amostras = [
        "id_caso",
        "codigo_recurso_refinado",
        "lado",
        "ano_anuario",
        "numero_amostra",
        "registro_json",
    ]

    campos_candidatos = [
        "id_caso",
        "codigo_origem",
        "ano_origem",
        "codigo_candidato",
        "ano_candidato",
        "ordem_candidato",
        "score_candidato",
        "media_mapeamento_colunas",
        "media_sobreposicao_valores",
        "sobreposicao_ancoras",
        "sobreposicao_linhas_sem_ano",
        "similaridade_header",
        "similaridade_unidades",
        "header_candidato_json",
        "ancoras_candidato_json",
        "status_decisao",
    ]

    escrever_csv_atomico(
        ARQ_DOSSIE,
        dossie,
        campos_dossie,
    )

    escrever_csv_atomico(
        ARQ_COLUNAS,
        colunas_saida,
        campos_colunas,
    )

    escrever_csv_atomico(
        ARQ_PARES,
        pares_saida,
        campos_pares,
    )

    escrever_csv_atomico(
        ARQ_AMOSTRAS,
        amostras_saida,
        campos_amostras,
    )

    escrever_csv_atomico(
        ARQ_CANDIDATOS,
        candidatos_saida,
        campos_candidatos,
    )

    escrever_texto_lf(
        ARQ_RELATORIO_TXT,
        "\n".join(
            relatorio
        ),
    )

    arquivos_alvo = {
        (
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get("ano_anterior")
            ),
        )
        for row in revisoes
    } | {
        (
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get("ano_atual")
            ),
        )
        for row in revisoes
    }

    perfis_alvo_carregados = sum(
        1
        for chave
        in arquivos_alvo
        if chave in cache_perfis
    )

    criterios = {
        "10_fronteiras_processadas": (
            len(dossie) == 10
        ),
        "20_arquivos_alvo_perfilados": (
            perfis_alvo_carregados
            == 20
        ),
        "todos_aguardam_analise_humana": (
            all(
                row[
                    "status_decisao"
                ]
                == "aguarda_analise_humana"
                for row in dossie
            )
        ),
        "relatorio_txt_gerado": (
            ARQ_RELATORIO_TXT.exists()
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DOSSIE_PARA_DECISAO_HUMANA_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_DOSSIE_DAS_FRONTEIRAS_SECAO_02"
    )

    linhas_qa = []
    linhas_qa.append(
        "# Dossiê das Fronteiras Semânticas — Seção 2"
    )
    linhas_qa.append("")
    linhas_qa.append(
        f"Data UTC: {agora_utc()}"
    )
    linhas_qa.append("")
    linhas_qa.append(
        f"Status: **{status}**"
    )
    linhas_qa.append("")
    linhas_qa.append("## Resultado")
    linhas_qa.append("")
    linhas_qa.append(
        f"- Fronteiras processadas: "
        f"{len(dossie)}"
    )
    linhas_qa.append(
        f"- Arquivos diretamente perfilados: "
        f"{perfis_alvo_carregados}"
    )
    linhas_qa.append(
        f"- Colunas documentadas: "
        f"{len(colunas_saida)}"
    )
    linhas_qa.append(
        f"- Pareamentos de colunas: "
        f"{len(pares_saida)}"
    )
    linhas_qa.append(
        f"- Amostras de registros: "
        f"{len(amostras_saida)}"
    )
    linhas_qa.append(
        f"- Candidatos de migração: "
        f"{len(candidatos_saida)}"
    )
    linhas_qa.append(
        f"- Erros: {len(erros)}"
    )
    linhas_qa.append("")
    linhas_qa.append(
        "## Interpretação"
    )
    linhas_qa.append("")
    linhas_qa.append(
        "O dossiê usa valores internos dos CSVs, "
        "não apenas os nomes dos cabeçalhos."
    )
    linhas_qa.append(
        "A dimensão temporal foi removida das métricas "
        "principais."
    )
    linhas_qa.append(
        "Os candidatos de migração são apenas sugestões "
        "para análise humana."
    )
    linhas_qa.append(
        "Nenhuma fronteira, segmento ou migração foi "
        "aprovada automaticamente."
    )
    linhas_qa.append(
        "Nenhum arquivo bruto ou tratado foi alterado."
    )
    linhas_qa.append("")
    linhas_qa.append("## Critérios")
    linhas_qa.append("")

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.append("")
        linhas_qa.append("## Erros")
        linhas_qa.append("")

        for erro in erros[:100]:
            linhas_qa.append(
                f"- {erro}"
            )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(
            linhas_qa
        ),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"fronteiras={len(dossie)} | "
            f"perfis_alvo="
            f"{perfis_alvo_carregados} | "
            f"colunas={len(colunas_saida)} | "
            f"pares={len(pares_saida)} | "
            f"amostras={len(amostras_saida)} | "
            f"candidatos="
            f"{len(candidatos_saida)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Dossie dirigido concluido."
    )
    print(
        f"[OK] Fronteiras processadas: "
        f"{len(dossie)}"
    )
    print(
        f"[OK] Arquivos alvo perfilados: "
        f"{perfis_alvo_carregados}"
    )
    print(
        f"[OK] Colunas documentadas: "
        f"{len(colunas_saida)}"
    )
    print(
        f"[OK] Pareamentos: "
        f"{len(pares_saida)}"
    )
    print(
        f"[OK] Amostras: "
        f"{len(amostras_saida)}"
    )
    print(
        f"[OK] Candidatos de migracao: "
        f"{len(candidatos_saida)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Dossie: {ARQ_DOSSIE}"
    )
    print(
        f"[OK] Colunas: {ARQ_COLUNAS}"
    )
    print(
        f"[OK] Pares: {ARQ_PARES}"
    )
    print(
        f"[OK] Amostras: {ARQ_AMOSTRAS}"
    )
    print(
        f"[OK] Candidatos: "
        f"{ARQ_CANDIDATOS}"
    )
    print(
        f"[OK] Relatorio TXT: "
        f"{ARQ_RELATORIO_TXT}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
