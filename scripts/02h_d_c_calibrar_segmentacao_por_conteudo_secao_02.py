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

LOG_DIR = APP_DIR / "logs"

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_TRANSICOES_ORIGINAIS = (
    CATALOGO_DIR
    / "anp_anuario_transicoes_semanticas_internas_secao_02.csv"
)

ARQ_CONTINUIDADES_ORIGINAIS = (
    CATALOGO_DIR
    / "anp_anuario_continuidades_semanticas_entre_codigos_secao_02.csv"
)

ARQ_PERFIS_CONTEUDO = (
    CATALOGO_DIR
    / "anp_anuario_perfis_conteudo_arquivos_secao_02.csv"
)

ARQ_TRANSICOES_CALIBRADAS = (
    CATALOGO_DIR
    / "anp_anuario_transicoes_semanticas_calibradas_secao_02.csv"
)

ARQ_CONTINUIDADES_CALIBRADAS = (
    CATALOGO_DIR
    / "anp_anuario_continuidades_entre_codigos_calibradas_secao_02.csv"
)

ARQ_SEGMENTOS_CALIBRADOS = (
    CATALOGO_DIR
    / "anp_anuario_segmentos_semanticos_calibrados_secao_02.csv"
)

ARQ_FRONTEIRAS_REVISAO = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_semanticas_revisao_manual_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_calibracao_segmentacao_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_calibracao_segmentacao_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_c_calibracao_segmentacao_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

STOPWORDS_HEADER = {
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
}

TERMOS_NUMERICOS = {
    "ano",
    "quantidade",
    "numero",
    "total",
    "valor",
    "volume",
    "capacidade",
    "preco",
    "producao",
    "importacao",
    "exportacao",
    "percentual",
    "pagamento",
    "distribuicao",
    "investimento",
}

TIPOS_DIMENSIONAIS = {
    "texto",
    "ano",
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


def inteiro(
    valor: str | None,
) -> int:
    texto = limpar(valor)

    try:
        return int(texto)

    except Exception:
        return 0


def float_seguro(
    valor: str | None,
) -> float:
    texto = limpar(valor)

    try:
        return float(texto)

    except Exception:
        return 0.0


def separar_camel_case(
    texto: str,
) -> str:
    return re.sub(
        r"(?<=[a-záéíóúç])(?=[A-ZÁÉÍÓÚÇ])",
        " ",
        texto,
    )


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


def normalizar_texto(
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


def tokens_header(
    valor: str | None,
) -> set[str]:
    texto = normalizar_texto(
        valor
    )

    aliases = {
        "anos": "ano",
        "estados": "estado",
        "municipios": "municipio",
        "regioes": "regiao",
        "paises": "pais",
        "campos": "campo",
        "blocos": "bloco",
        "contratos": "contrato",
        "rodadas": "rodada",
        "beneficiarios": "beneficiario",
        "concessionarios": "concessionario",
        "refinarias": "refinaria",
        "produtos": "produto",
        "derivados": "derivado",
        "valores": "valor",
        "volumes": "volume",
        "precos": "preco",
        "investimentos": "investimento",
        "royalties": "royalties",
    }

    tokens = []

    for token in texto.split():
        if token in STOPWORDS_HEADER:
            continue

        tokens.append(
            aliases.get(
                token,
                token,
            )
        )

    return set(tokens)


def coluna_canonica(
    valor: str | None,
) -> str:
    texto = normalizar_texto(
        valor
    )

    substituicoes = [
        (
            r"\bbacia sedimentar\b",
            "bacia",
        ),
        (
            r"\bbaciasedimentar\b",
            "bacia",
        ),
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
            r"\bbeneficiarios?\b",
            "beneficiario",
        ),
        (
            r"\bconcessionarios?\b",
            "concessionario",
        ),
        (
            r"\bconvessionarios?\b",
            "concessionario",
        ),
        (
            r"\bqtde\b",
            "quantidade",
        ),
        (
            r"\bquantia(?:de)?\b",
            "quantidade",
        ),
        (
            r"\bnumero de\b",
            "numero",
        ),
        (
            r"\bn de\b",
            "numero",
        ),
        (
            r"\bgrandes regioes\b",
            "regiao",
        ),
    ]

    for padrao, substituto in substituicoes:
        texto = re.sub(
            padrao,
            substituto,
            texto,
        )

    texto = re.sub(
        r"\s+",
        "_",
        texto,
    )

    return texto.strip("_")


def normalizar_valor(
    valor: str | None,
) -> str:
    texto = normalizar_texto(
        valor
    )

    return texto


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if texto == "":
        return None

    texto = texto.replace(
        "%",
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
        return Decimal(texto)

    except InvalidOperation:
        return None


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
        "ano" in tokens_header(nome)
        or all(
            re.fullmatch(
                r"(?:19|20)\d{2}",
                valor,
            )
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

    taxa_numerica = (
        numericos
        / len(preenchidos)
    )

    if taxa_numerica >= 0.95:
        return "numerico"

    if taxa_numerica >= 0.70:
        return "misto_numerico"

    return "texto"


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
        writer.writerows(registros)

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
        conteudo.encode("utf-8")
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


def ler_csv_fonte(
    caminho: Path,
    encoding: str,
    delimitador: str,
) -> tuple[
    list[str],
    list[list[str]],
]:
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


def jaccard(
    conjunto_a: set[str],
    conjunto_b: set[str],
) -> float:
    uniao = (
        conjunto_a
        | conjunto_b
    )

    if not uniao:
        return 1.0

    return len(
        conjunto_a
        & conjunto_b
    ) / len(uniao)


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
        return 0.80

    if (
        tipo_a == "ano"
        and tipo_b in numericos
    ):
        return 0.30

    if (
        tipo_b == "ano"
        and tipo_a in numericos
    ):
        return 0.30

    if (
        tipo_a == "texto"
        and tipo_b == "vazio"
    ):
        return 0.10

    if (
        tipo_b == "texto"
        and tipo_a == "vazio"
    ):
        return 0.10

    return 0.0


def perfil_arquivo(
    row_inventario: dict[str, str],
) -> dict[str, Any]:
    caminho = (
        DATASET_DIR
        / limpar(
            row_inventario.get(
                "arquivo_relativo"
            )
        )
    )

    header, registros = ler_csv_fonte(
        caminho,
        limpar(
            row_inventario.get(
                "encoding"
            )
        )
        or "utf-8-sig",
        delimitador_real(
            row_inventario.get(
                "delimitador"
            )
        ),
    )

    colunas = []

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

        valores = {
            normalizar_valor(valor)
            for valor
            in valores_originais
            if normalizar_valor(valor)
        }

        tipo = tipo_coluna(
            nome,
            valores_originais,
        )

        colunas.append({
            "indice": indice,
            "nome": nome,
            "nome_canonico": (
                coluna_canonica(nome)
            ),
            "tokens": (
                tokens_header(nome)
            ),
            "tipo": tipo,
            "valores": valores,
            "qtd_preenchidos": sum(
                1
                for valor
                in valores_originais
                if limpar(valor)
            ),
        })

    fingerprints = set()

    for registro in registros:
        fingerprint = "||".join(
            normalizar_valor(
                valor_posicao(
                    registro,
                    indice,
                )
            )
            for indice in range(
                len(header)
            )
        )

        fingerprints.add(
            fingerprint
        )

    anos = set()

    for coluna in colunas:
        if coluna["tipo"] != "ano":
            continue

        anos.update(
            valor
            for valor
            in coluna["valores"]
            if re.fullmatch(
                r"(?:19|20)\d{2}",
                valor,
            )
        )

    tokens_globais = set()

    for coluna in colunas:
        tokens_globais.update(
            coluna["tokens"]
        )

    return {
        "codigo": limpar(
            row_inventario.get(
                "codigo_recurso_refinado"
            )
        ),
        "ano_edicao": limpar(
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
        "header_canonico": [
            coluna["nome_canonico"]
            for coluna in colunas
        ],
        "tokens_globais": (
            tokens_globais
        ),
        "colunas": colunas,
        "fingerprints": (
            fingerprints
        ),
        "anos_dados": anos,
        "qtd_linhas": len(
            registros
        ),
        "qtd_colunas": len(
            header
        ),
    }


def pontuacao_colunas(
    coluna_a: dict[str, Any],
    coluna_b: dict[str, Any],
) -> dict[str, float]:
    valor_score = jaccard(
        coluna_a["valores"],
        coluna_b["valores"],
    )

    header_score = jaccard(
        coluna_a["tokens"],
        coluna_b["tokens"],
    )

    tipo_score = (
        compatibilidade_tipo(
            coluna_a["tipo"],
            coluna_b["tipo"],
        )
    )

    canonico_exato = (
        1.0
        if (
            coluna_a[
                "nome_canonico"
            ]
            == coluna_b[
                "nome_canonico"
            ]
        )
        else 0.0
    )

    score = (
        0.50 * valor_score
        + 0.25 * header_score
        + 0.15 * tipo_score
        + 0.10 * canonico_exato
    )

    return {
        "score": score,
        "valor": valor_score,
        "header": header_score,
        "tipo": tipo_score,
        "canonico": canonico_exato,
    }


def mapear_colunas(
    perfil_a: dict[str, Any],
    perfil_b: dict[str, Any],
) -> list[dict[str, Any]]:
    candidatos = []

    for coluna_a in perfil_a[
        "colunas"
    ]:
        for coluna_b in perfil_b[
            "colunas"
        ]:
            scores = pontuacao_colunas(
                coluna_a,
                coluna_b,
            )

            candidatos.append({
                "indice_a": (
                    coluna_a["indice"]
                ),
                "indice_b": (
                    coluna_b["indice"]
                ),
                "coluna_a": coluna_a,
                "coluna_b": coluna_b,
                **scores,
            })

    candidatos.sort(
        key=lambda row: (
            row["score"],
            row["valor"],
            row["header"],
        ),
        reverse=True,
    )

    usados_a = set()
    usados_b = set()
    mapeamento = []

    for candidato in candidatos:
        indice_a = candidato[
            "indice_a"
        ]

        indice_b = candidato[
            "indice_b"
        ]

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

        mapeamento.append(
            candidato
        )

    return mapeamento


def comparar_perfis(
    perfil_a: dict[str, Any],
    perfil_b: dict[str, Any],
) -> dict[str, Any]:
    mapeamento = mapear_colunas(
        perfil_a,
        perfil_b,
    )

    if mapeamento:
        media_mapeamento = sum(
            row["score"]
            for row in mapeamento
        ) / len(mapeamento)

    else:
        media_mapeamento = 0.0

    fortes = [
        row
        for row in mapeamento
        if row["score"] >= 0.65
    ]

    dimensionais = [
        row
        for row in mapeamento
        if (
            row["coluna_a"]["tipo"]
            in TIPOS_DIMENSIONAIS
            or row["coluna_b"]["tipo"]
            in TIPOS_DIMENSIONAIS
        )
    ]

    if dimensionais:
        similaridade_dimensional = (
            sum(
                row["score"]
                for row in dimensionais
            )
            / len(dimensionais)
        )

    else:
        similaridade_dimensional = (
            media_mapeamento
        )

    sobreposicao_linhas = jaccard(
        perfil_a["fingerprints"],
        perfil_b["fingerprints"],
    )

    sobreposicao_anos = jaccard(
        perfil_a["anos_dados"],
        perfil_b["anos_dados"],
    )

    similaridade_header = jaccard(
        perfil_a["tokens_globais"],
        perfil_b["tokens_globais"],
    )

    mesmo_header_canonico = (
        perfil_a["header_canonico"]
        == perfil_b["header_canonico"]
    )

    score_conteudo = (
        0.35 * media_mapeamento
        + 0.30 * sobreposicao_linhas
        + 0.20 * similaridade_dimensional
        + 0.10 * sobreposicao_anos
        + 0.05 * similaridade_header
    )

    mapa_resumido = [
        {
            "origem": (
                row[
                    "coluna_a"
                ]["nome"]
            ),
            "destino": (
                row[
                    "coluna_b"
                ]["nome"]
            ),
            "score": round(
                row["score"],
                6,
            ),
            "valor": round(
                row["valor"],
                6,
            ),
            "header": round(
                row["header"],
                6,
            ),
        }
        for row in mapeamento
    ]

    return {
        "media_mapeamento": (
            media_mapeamento
        ),
        "qtd_mapeamentos_fortes": (
            len(fortes)
        ),
        "similaridade_dimensional": (
            similaridade_dimensional
        ),
        "sobreposicao_linhas": (
            sobreposicao_linhas
        ),
        "sobreposicao_anos": (
            sobreposicao_anos
        ),
        "similaridade_header": (
            similaridade_header
        ),
        "score_conteudo": (
            score_conteudo
        ),
        "mesmo_header_canonico": (
            mesmo_header_canonico
        ),
        "mapa_colunas_json": (
            json.dumps(
                mapa_resumido,
                ensure_ascii=False,
            )
        ),
    }


def classificar_transicao_interna(
    classificacao_original: str,
    metricas: dict[str, Any],
) -> str:
    score = metricas[
        "score_conteudo"
    ]

    linhas = metricas[
        "sobreposicao_linhas"
    ]

    dimensional = metricas[
        "similaridade_dimensional"
    ]

    header = metricas[
        "similaridade_header"
    ]

    fortes = metricas[
        "qtd_mapeamentos_fortes"
    ]

    if metricas[
        "mesmo_header_canonico"
    ]:
        return (
            "continuidade_confirmada_"
            "normalizacao_nominal"
        )

    if linhas >= 0.65:
        return (
            "continuidade_confirmada_"
            "sobreposicao_linhas"
        )

    if (
        score >= 0.68
        and dimensional >= 0.62
        and fortes >= 2
    ):
        return (
            "continuidade_provavel_forte"
        )

    if (
        classificacao_original
        == "quebra_semantica_candidata"
        and score <= 0.28
        and linhas <= 0.10
        and dimensional <= 0.38
        and header <= 0.40
    ):
        return "quebra_confirmada"

    if (
        classificacao_original
        != "quebra_semantica_candidata"
        and score >= 0.42
    ):
        return "continuidade_mantida"

    return "revisar_fronteira"


def fmt(
    valor: float,
) -> str:
    return f"{valor:.6f}"


def chave_perfil(
    codigo: str,
    ano: str,
) -> tuple[str, str]:
    return (
        limpar(codigo),
        limpar(ano),
    )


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

    numero = (
        int(match.group(1))
        if match
        else 9999
    )

    return tipo, numero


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
        ARQ_TRANSICOES_ORIGINAIS,
        ARQ_CONTINUIDADES_ORIGINAIS,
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

    transicoes_originais = (
        ler_csv_catalogo(
            ARQ_TRANSICOES_ORIGINAIS
        )
    )

    continuidades_originais = (
        ler_csv_catalogo(
            ARQ_CONTINUIDADES_ORIGINAIS
        )
    )

    linhas_csv = [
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

    perfis: dict[
        tuple[str, str],
        dict[str, Any],
    ] = {}

    perfis_saida = []
    erros = []

    total_csv = len(
        linhas_csv
    )

    for indice, row in enumerate(
        linhas_csv,
        start=1,
    ):
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        ano = limpar(
            row.get("ano_anuario")
        )

        try:
            perfil = perfil_arquivo(
                row
            )

        except Exception as exc:
            erros.append(
                f"erro_perfil:{codigo}:{ano}:"
                f"{type(exc).__name__}:{exc}"
            )
            continue

        perfis[
            chave_perfil(
                codigo,
                ano,
            )
        ] = perfil

        perfis_saida.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_anuario": ano,
            "arquivo_relativo": (
                perfil[
                    "arquivo_relativo"
                ]
            ),
            "qtd_linhas": str(
                perfil["qtd_linhas"]
            ),
            "qtd_colunas": str(
                perfil["qtd_colunas"]
            ),
            "qtd_fingerprints_linha": str(
                len(
                    perfil[
                        "fingerprints"
                    ]
                )
            ),
            "qtd_anos_nos_dados": str(
                len(
                    perfil[
                        "anos_dados"
                    ]
                )
            ),
            "anos_nos_dados": "|".join(
                sorted(
                    perfil[
                        "anos_dados"
                    ]
                )
            ),
            "header_canonico_json": (
                json.dumps(
                    perfil[
                        "header_canonico"
                    ],
                    ensure_ascii=False,
                )
            ),
            "tokens_header": "|".join(
                sorted(
                    perfil[
                        "tokens_globais"
                    ]
                )
            ),
        })

        if (
            indice % 50 == 0
            or indice == total_csv
        ):
            print(
                f"[PROGRESSO PERFIS] "
                f"{indice}/{total_csv}"
            )

    transicoes_calibradas = []

    for indice, row in enumerate(
        transicoes_originais,
        start=1,
    ):
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        ano_anterior = limpar(
            row.get("ano_anterior")
        )

        ano_atual = limpar(
            row.get("ano_atual")
        )

        perfil_anterior = perfis.get(
            chave_perfil(
                codigo,
                ano_anterior,
            )
        )

        perfil_atual = perfis.get(
            chave_perfil(
                codigo,
                ano_atual,
            )
        )

        if (
            perfil_anterior is None
            or perfil_atual is None
        ):
            erros.append(
                "perfil_transicao_ausente:"
                f"{codigo}:"
                f"{ano_anterior}:"
                f"{ano_atual}"
            )
            continue

        metricas = comparar_perfis(
            perfil_anterior,
            perfil_atual,
        )

        classificacao_original = limpar(
            row.get(
                "classificacao_transicao"
            )
        )

        classificacao_calibrada = (
            classificar_transicao_interna(
                classificacao_original,
                metricas,
            )
        )

        transicoes_calibradas.append({
            **row,
            "media_mapeamento_colunas": (
                fmt(
                    metricas[
                        "media_mapeamento"
                    ]
                )
            ),
            "qtd_mapeamentos_fortes": str(
                metricas[
                    "qtd_mapeamentos_fortes"
                ]
            ),
            "similaridade_dimensional_conteudo": (
                fmt(
                    metricas[
                        "similaridade_dimensional"
                    ]
                )
            ),
            "sobreposicao_linhas": (
                fmt(
                    metricas[
                        "sobreposicao_linhas"
                    ]
                )
            ),
            "sobreposicao_anos_dados": (
                fmt(
                    metricas[
                        "sobreposicao_anos"
                    ]
                )
            ),
            "similaridade_header_calibrada": (
                fmt(
                    metricas[
                        "similaridade_header"
                    ]
                )
            ),
            "score_conteudo": (
                fmt(
                    metricas[
                        "score_conteudo"
                    ]
                )
            ),
            "fl_header_canonico_igual": (
                "1"
                if metricas[
                    "mesmo_header_canonico"
                ]
                else "0"
            ),
            "mapa_colunas_json": (
                metricas[
                    "mapa_colunas_json"
                ]
            ),
            "classificacao_calibrada": (
                classificacao_calibrada
            ),
            "decisao_calibrada": (
                "iniciar_novo_segmento"
                if classificacao_calibrada
                == "quebra_confirmada"
                else (
                    "revisar_manualmente"
                    if classificacao_calibrada
                    == "revisar_fronteira"
                    else "manter_mesmo_segmento"
                )
            ),
        })

        if (
            indice % 100 == 0
            or indice
            == len(
                transicoes_originais
            )
        ):
            print(
                f"[PROGRESSO TRANSICOES] "
                f"{indice}/"
                f"{len(transicoes_originais)}"
            )

    continuidades_metricas = []

    for row in continuidades_originais:
        codigo_origem = limpar(
            row.get("codigo_origem")
        )

        ano_origem = limpar(
            row.get("ano_origem")
        )

        codigo_destino = limpar(
            row.get("codigo_destino")
        )

        ano_destino = limpar(
            row.get("ano_destino")
        )

        perfil_origem = perfis.get(
            chave_perfil(
                codigo_origem,
                ano_origem,
            )
        )

        perfil_destino = perfis.get(
            chave_perfil(
                codigo_destino,
                ano_destino,
            )
        )

        if (
            perfil_origem is None
            or perfil_destino is None
        ):
            erros.append(
                "perfil_continuidade_ausente:"
                f"{codigo_origem}:"
                f"{ano_origem}:"
                f"{codigo_destino}:"
                f"{ano_destino}"
            )
            continue

        metricas = comparar_perfis(
            perfil_origem,
            perfil_destino,
        )

        score_migracao = (
            0.40
            * metricas[
                "score_conteudo"
            ]
            + 0.35
            * metricas[
                "sobreposicao_linhas"
            ]
            + 0.15
            * metricas[
                "similaridade_dimensional"
            ]
            + 0.10
            * metricas[
                "similaridade_header"
            ]
        )

        continuidades_metricas.append({
            **row,
            "media_mapeamento_colunas": (
                fmt(
                    metricas[
                        "media_mapeamento"
                    ]
                )
            ),
            "qtd_mapeamentos_fortes": str(
                metricas[
                    "qtd_mapeamentos_fortes"
                ]
            ),
            "similaridade_dimensional_conteudo": (
                fmt(
                    metricas[
                        "similaridade_dimensional"
                    ]
                )
            ),
            "sobreposicao_linhas": (
                fmt(
                    metricas[
                        "sobreposicao_linhas"
                    ]
                )
            ),
            "sobreposicao_anos_dados": (
                fmt(
                    metricas[
                        "sobreposicao_anos"
                    ]
                )
            ),
            "similaridade_header_calibrada": (
                fmt(
                    metricas[
                        "similaridade_header"
                    ]
                )
            ),
            "score_conteudo": (
                fmt(
                    metricas[
                        "score_conteudo"
                    ]
                )
            ),
            "score_migracao": (
                fmt(
                    score_migracao
                )
            ),
            "fl_header_canonico_igual": (
                "1"
                if metricas[
                    "mesmo_header_canonico"
                ]
                else "0"
            ),
            "mapa_colunas_json": (
                metricas[
                    "mapa_colunas_json"
                ]
            ),
        })

    por_destino: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in continuidades_metricas:
        por_destino[
            (
                row["codigo_destino"],
                row["ano_destino"],
            )
        ].append(row)

    continuidades_calibradas = []

    for chave, candidatos in sorted(
        por_destino.items()
    ):
        candidatos.sort(
            key=lambda row: float_seguro(
                row["score_migracao"]
            ),
            reverse=True,
        )

        melhor_score = (
            float_seguro(
                candidatos[0][
                    "score_migracao"
                ]
            )
            if candidatos
            else 0.0
        )

        segundo_score = (
            float_seguro(
                candidatos[1][
                    "score_migracao"
                ]
            )
            if len(candidatos) > 1
            else 0.0
        )

        margem = (
            melhor_score
            - segundo_score
        )

        for posicao, row in enumerate(
            candidatos,
            start=1,
        ):
            score = float_seguro(
                row["score_migracao"]
            )

            linhas = float_seguro(
                row["sobreposicao_linhas"]
            )

            dimensional = float_seguro(
                row[
                    "similaridade_dimensional_conteudo"
                ]
            )

            header_igual = (
                row[
                    "fl_header_canonico_igual"
                ]
                == "1"
            )

            candidato_forte = (
                (
                    linhas >= 0.60
                    or score >= 0.78
                    or header_igual
                )
                and dimensional >= 0.55
            )

            if (
                posicao == 1
                and candidato_forte
                and (
                    margem >= 0.08
                    or melhor_score
                    >= 0.98
                )
            ):
                classificacao = (
                    "candidato_forte_unico"
                )

            elif candidato_forte:
                classificacao = (
                    "candidato_forte_ambiguo"
                )

            else:
                classificacao = (
                    "candidato_fraco"
                )

            continuidades_calibradas.append({
                **row,
                "ordem_calibrada_destino": str(
                    posicao
                ),
                "melhor_score_destino": (
                    fmt(melhor_score)
                ),
                "segundo_score_destino": (
                    fmt(segundo_score)
                ),
                "margem_melhor_segundo": (
                    fmt(margem)
                ),
                "classificacao_calibrada": (
                    classificacao
                ),
                "status_decisao_calibrada": (
                    "aguarda_aprovacao_humana"
                ),
            })

    transicao_por_fronteira = {
        (
            row[
                "codigo_recurso_refinado"
            ],
            row["ano_atual"],
        ): row
        for row in transicoes_calibradas
    }

    anos_por_codigo: dict[
        str,
        list[str],
    ] = defaultdict(list)

    for codigo, ano in perfis:
        anos_por_codigo[
            codigo
        ].append(ano)

    segmentos = []
    fronteiras_revisao = []

    for codigo, anos in sorted(
        anos_por_codigo.items(),
        key=lambda item: (
            numero_codigo(
                item[0]
            )
        ),
    ):
        anos = sorted(
            set(anos),
            key=inteiro,
        )

        numero_segmento = 1
        anos_segmento = []
        revisoes_segmento = []

        def fechar_segmento() -> None:
            if not anos_segmento:
                return

            segmentos.append({
                "id_segmento_calibrado": (
                    codigo.replace(
                        " ",
                        "_",
                    ).replace(
                        ".",
                        "_",
                    )
                    + f"__c{numero_segmento:02d}"
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "numero_segmento_calibrado": str(
                    numero_segmento
                ),
                "primeiro_ano": (
                    anos_segmento[0]
                ),
                "ultimo_ano": (
                    anos_segmento[-1]
                ),
                "qtd_edicoes_csv": str(
                    len(anos_segmento)
                ),
                "anos_csv": "|".join(
                    anos_segmento
                ),
                "qtd_fronteiras_revisao": str(
                    len(
                        revisoes_segmento
                    )
                ),
                "fronteiras_revisao": "|".join(
                    revisoes_segmento
                ),
                "status_segmento": (
                    "possui_fronteira_em_revisao"
                    if revisoes_segmento
                    else "segmento_coerente_por_conteudo"
                ),
            })

        for indice, ano in enumerate(
            anos
        ):
            if indice == 0:
                anos_segmento.append(
                    ano
                )
                continue

            transicao = (
                transicao_por_fronteira.get(
                    (
                        codigo,
                        ano,
                    )
                )
            )

            classificacao = (
                transicao[
                    "classificacao_calibrada"
                ]
                if transicao
                else "revisar_fronteira"
            )

            if (
                classificacao
                == "quebra_confirmada"
            ):
                fechar_segmento()

                numero_segmento += 1
                anos_segmento = [
                    ano
                ]
                revisoes_segmento = []

            else:
                anos_segmento.append(
                    ano
                )

                if (
                    classificacao
                    == "revisar_fronteira"
                ):
                    fronteira = (
                        f"{anos[indice - 1]}"
                        f"->{ano}"
                    )

                    revisoes_segmento.append(
                        fronteira
                    )

                    if transicao:
                        fronteiras_revisao.append(
                            transicao
                        )

        fechar_segmento()

    contagem_original = Counter(
        row[
            "classificacao_transicao"
        ]
        for row in transicoes_originais
    )

    contagem_calibrada = Counter(
        row[
            "classificacao_calibrada"
        ]
        for row in transicoes_calibradas
    )

    contagem_continuidades = Counter(
        row[
            "classificacao_calibrada"
        ]
        for row in continuidades_calibradas
    )

    verificacoes_conhecidas = [
        (
            "Quadro 2.2",
            "2020",
            "2021",
        ),
        (
            "Tabela 2.17",
            "2018",
            "2019",
        ),
        (
            "Tabela 2.18",
            "2018",
            "2019",
        ),
        (
            "Tabela 2.17",
            "2023",
            "2024",
        ),
    ]

    resultados_verificacoes = []

    for (
        codigo,
        ano_anterior,
        ano_atual,
    ) in verificacoes_conhecidas:
        row = next(
            (
                item
                for item
                in transicoes_calibradas
                if (
                    item[
                        "codigo_recurso_refinado"
                    ]
                    == codigo
                    and item[
                        "ano_anterior"
                    ]
                    == ano_anterior
                    and item[
                        "ano_atual"
                    ]
                    == ano_atual
                )
            ),
            None,
        )

        resultados_verificacoes.append({
            "codigo": codigo,
            "ano_anterior": ano_anterior,
            "ano_atual": ano_atual,
            "classificacao": (
                row[
                    "classificacao_calibrada"
                ]
                if row
                else "nao_encontrada"
            ),
            "fl_corrigida_como_continuidade": (
                "1"
                if (
                    row
                    and row[
                        "classificacao_calibrada"
                    ]
                    != "quebra_confirmada"
                )
                else "0"
            ),
        })

    criterios = {
        "512_perfis_conteudo": (
            len(perfis) == 512
        ),
        "446_transicoes_calibradas": (
            len(
                transicoes_calibradas
            )
            == 446
        ),
        "80_continuidades_reavaliadas": (
            len(
                continuidades_calibradas
            )
            == 80
        ),
        "segmentos_nao_superam_162": (
            len(segmentos) <= 162
        ),
        "quadro_2_2_2020_2021_corrigido": (
            resultados_verificacoes[0][
                "fl_corrigida_como_continuidade"
            ]
            == "1"
        ),
        "tabela_2_17_2018_2019_corrigida": (
            resultados_verificacoes[1][
                "fl_corrigida_como_continuidade"
            ]
            == "1"
        ),
        "tabela_2_18_2018_2019_corrigida": (
            resultados_verificacoes[2][
                "fl_corrigida_como_continuidade"
            ]
            == "1"
        ),
        "tabela_2_17_2023_2024_corrigida": (
            resultados_verificacoes[3][
                "fl_corrigida_como_continuidade"
            ]
            == "1"
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_CURADORIA_DAS_FRONTEIRAS_SEMANTICAS_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_CALIBRACAO_SEGMENTACAO_SECAO_02"
    )

    campos_perfis = [
        "codigo_recurso_refinado",
        "ano_anuario",
        "arquivo_relativo",
        "qtd_linhas",
        "qtd_colunas",
        "qtd_fingerprints_linha",
        "qtd_anos_nos_dados",
        "anos_nos_dados",
        "header_canonico_json",
        "tokens_header",
    ]

    campos_transicoes = list(
        transicoes_calibradas[0].keys()
    ) if transicoes_calibradas else []

    campos_continuidades = list(
        continuidades_calibradas[0].keys()
    ) if continuidades_calibradas else []

    campos_segmentos = [
        "id_segmento_calibrado",
        "codigo_recurso_refinado",
        "numero_segmento_calibrado",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_edicoes_csv",
        "anos_csv",
        "qtd_fronteiras_revisao",
        "fronteiras_revisao",
        "status_segmento",
    ]

    resumo = [{
        "qtd_perfis_conteudo": str(
            len(perfis)
        ),
        "qtd_transicoes_calibradas": str(
            len(
                transicoes_calibradas
            )
        ),
        "qtd_quebras_originais": str(
            contagem_original[
                "quebra_semantica_candidata"
            ]
        ),
        "qtd_quebras_confirmadas": str(
            contagem_calibrada[
                "quebra_confirmada"
            ]
        ),
        "qtd_continuidades_confirmadas_normalizacao": str(
            contagem_calibrada[
                "continuidade_confirmada_normalizacao_nominal"
            ]
        ),
        "qtd_continuidades_confirmadas_linhas": str(
            contagem_calibrada[
                "continuidade_confirmada_sobreposicao_linhas"
            ]
        ),
        "qtd_continuidades_provaveis_fortes": str(
            contagem_calibrada[
                "continuidade_provavel_forte"
            ]
        ),
        "qtd_continuidades_mantidas": str(
            contagem_calibrada[
                "continuidade_mantida"
            ]
        ),
        "qtd_fronteiras_revisao": str(
            contagem_calibrada[
                "revisar_fronteira"
            ]
        ),
        "qtd_segmentos_originais": "162",
        "qtd_segmentos_calibrados": str(
            len(segmentos)
        ),
        "qtd_migracoes_fortes_unicas": str(
            contagem_continuidades[
                "candidato_forte_unico"
            ]
        ),
        "qtd_migracoes_fortes_ambiguas": str(
            contagem_continuidades[
                "candidato_forte_ambiguo"
            ]
        ),
        "qtd_migracoes_fracas": str(
            contagem_continuidades[
                "candidato_fraco"
            ]
        ),
        "qtd_erros": str(
            len(erros)
        ),
    }]

    escrever_csv_atomico(
        ARQ_PERFIS_CONTEUDO,
        perfis_saida,
        campos_perfis,
    )

    escrever_csv_atomico(
        ARQ_TRANSICOES_CALIBRADAS,
        transicoes_calibradas,
        campos_transicoes,
    )

    escrever_csv_atomico(
        ARQ_CONTINUIDADES_CALIBRADAS,
        continuidades_calibradas,
        campos_continuidades,
    )

    escrever_csv_atomico(
        ARQ_SEGMENTOS_CALIBRADOS,
        segmentos,
        campos_segmentos,
    )

    escrever_csv_atomico(
        ARQ_FRONTEIRAS_REVISAO,
        fronteiras_revisao,
        campos_transicoes,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        list(
            resumo[0].keys()
        ),
    )

    linhas = []
    linhas.append(
        "# Calibração da Segmentação Semântica — Seção 2"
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
    linhas.append("## Resultado")
    linhas.append("")
    linhas.append(
        f"- Perfis de conteúdo: "
        f"{len(perfis)}"
    )
    linhas.append(
        f"- Transições calibradas: "
        f"{len(transicoes_calibradas)}"
    )
    linhas.append(
        f"- Quebras candidatas originais: "
        f"{contagem_original['quebra_semantica_candidata']}"
    )
    linhas.append(
        f"- Quebras confirmadas por conteúdo: "
        f"{contagem_calibrada['quebra_confirmada']}"
    )
    linhas.append(
        f"- Continuidade por normalização nominal: "
        f"{contagem_calibrada['continuidade_confirmada_normalizacao_nominal']}"
    )
    linhas.append(
        f"- Continuidade por sobreposição de linhas: "
        f"{contagem_calibrada['continuidade_confirmada_sobreposicao_linhas']}"
    )
    linhas.append(
        f"- Continuidades prováveis fortes: "
        f"{contagem_calibrada['continuidade_provavel_forte']}"
    )
    linhas.append(
        f"- Fronteiras para revisão: "
        f"{contagem_calibrada['revisar_fronteira']}"
    )
    linhas.append(
        f"- Segmentos originais: 162"
    )
    linhas.append(
        f"- Segmentos calibrados: "
        f"{len(segmentos)}"
    )
    linhas.append("")
    linhas.append(
        "## Migrações entre códigos"
    )
    linhas.append("")
    linhas.append(
        f"- Candidatos fortes únicos: "
        f"{contagem_continuidades['candidato_forte_unico']}"
    )
    linhas.append(
        f"- Candidatos fortes ambíguos: "
        f"{contagem_continuidades['candidato_forte_ambiguo']}"
    )
    linhas.append(
        f"- Candidatos fracos: "
        f"{contagem_continuidades['candidato_fraco']}"
    )
    linhas.append("")
    linhas.append(
        "## Verificações de falsos positivos conhecidos"
    )
    linhas.append("")

    for row in resultados_verificacoes:
        linhas.append(
            f"- {row['codigo']} | "
            f"{row['ano_anterior']} → "
            f"{row['ano_atual']} | "
            f"{row['classificacao']}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "O resultado do 02H-D-B foi preservado como "
        "diagnóstico bruto de candidatos."
    )
    linhas.append(
        "A segmentação calibrada divide uma série somente "
        "quando a incompatibilidade também é sustentada "
        "pelo conteúdo dos CSVs."
    )
    linhas.append(
        "Fronteiras inconclusivas permanecem marcadas para "
        "revisão humana e não provocam divisão automática."
    )
    linhas.append(
        "Migrações entre códigos continuam sendo candidatas; "
        "nenhuma foi aprovada automaticamente."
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

        for erro in erros[:100]:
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
            f"perfis={len(perfis)} | "
            f"transicoes={len(transicoes_calibradas)} | "
            f"quebras_originais="
            f"{contagem_original['quebra_semantica_candidata']} | "
            f"quebras_confirmadas="
            f"{contagem_calibrada['quebra_confirmada']} | "
            f"revisoes="
            f"{contagem_calibrada['revisar_fronteira']} | "
            f"segmentos={len(segmentos)} | "
            f"migracoes_fortes="
            f"{contagem_continuidades['candidato_forte_unico']} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Calibracao por conteudo concluida."
    )
    print(
        f"[OK] Perfis: {len(perfis)}"
    )
    print(
        f"[OK] Transicoes: "
        f"{len(transicoes_calibradas)}"
    )
    print(
        f"[OK] Quebras originais: "
        f"{contagem_original['quebra_semantica_candidata']}"
    )
    print(
        f"[OK] Quebras confirmadas: "
        f"{contagem_calibrada['quebra_confirmada']}"
    )
    print(
        f"[OK] Fronteiras para revisao: "
        f"{contagem_calibrada['revisar_fronteira']}"
    )
    print(
        f"[OK] Segmentos calibrados: "
        f"{len(segmentos)}"
    )
    print(
        f"[OK] Migracoes fortes unicas: "
        f"{contagem_continuidades['candidato_forte_unico']}"
    )
    print(
        f"[OK] Migracoes fortes ambiguas: "
        f"{contagem_continuidades['candidato_forte_ambiguo']}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Perfis: "
        f"{ARQ_PERFIS_CONTEUDO}"
    )
    print(
        f"[OK] Transicoes calibradas: "
        f"{ARQ_TRANSICOES_CALIBRADAS}"
    )
    print(
        f"[OK] Continuidades calibradas: "
        f"{ARQ_CONTINUIDADES_CALIBRADAS}"
    )
    print(
        f"[OK] Segmentos calibrados: "
        f"{ARQ_SEGMENTOS_CALIBRADOS}"
    )
    print(
        f"[OK] Fronteiras revisao: "
        f"{ARQ_FRONTEIRAS_REVISAO}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
