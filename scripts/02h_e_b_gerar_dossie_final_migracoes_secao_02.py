from __future__ import annotations

import csv
import json
import os
import re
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

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

LOG_DIR = APP_DIR / "logs"

ARQ_CANDIDATOS = (
    CATALOGO_DIR
    / "anp_anuario_candidatos_migracao_consolidados_secao_02.csv"
)

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_internos_curados_secao_02.csv"
)

ARQ_CADEIAS = (
    CATALOGO_DIR
    / "anp_anuario_cadeias_migracao_candidatas_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_dossie_final_migracoes_prioritarias_secao_02.csv"
)

ARQ_SUGERIDAS = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_sugeridas_para_aprovacao_secao_02.csv"
)

ARQ_REVISAO = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_revisao_humana_secao_02.csv"
)

ARQ_NAO_DIRETAS = (
    CATALOGO_DIR
    / "anp_anuario_similaridades_nao_migracao_direta_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_dossie_final_migracoes_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_dossie_final_migracoes_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_e_b_dossie_final_migracoes_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_b_dossie_final_migracoes_secao_02.log"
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


def numero(
    valor: str | None,
) -> float:
    try:
        return float(
            limpar(valor)
        )

    except Exception:
        return 0.0


def fmt(
    valor: float,
) -> str:
    return f"{valor:.6f}"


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


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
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
        return Decimal(texto)

    except InvalidOperation:
        return None


def jaccard(
    conjunto_a: set[str],
    conjunto_b: set[str],
) -> float:
    uniao = conjunto_a | conjunto_b

    if not uniao:
        return 1.0

    return (
        len(conjunto_a & conjunto_b)
        / len(uniao)
    )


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

    tokens_nome = set(
        tokenizar(nome)
    )

    if (
        "ano" in tokens_nome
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

    qtd_numericos = sum(
        1
        for valor in preenchidos
        if decimal_ou_none(
            valor
        )
        is not None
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

    regras = {
        "r_por_kg": {
            "r kg",
        },
        "r_por_litro": {
            "r l",
            "r litro",
        },
        "r_por_barril": {
            "r barril",
        },
        "usd_por_barril": {
            "us barril",
            "usd barril",
        },
        "r_por_mil_m3": {
            "r mil m3",
        },
        "usd_por_mil_m3": {
            "us mil m3",
            "usd mil m3",
        },
        "usd_por_milhao_btu": {
            "us milhao btu",
            "usd milhao btu",
        },
        "mil_m3": {
            "mil m3",
        },
        "mil_barris": {
            "mil barril",
            "mil barris",
        },
        "usd_fob": {
            "usd fob",
            "us fob",
        },
        "percentual": {
            "percentual",
            "participacao",
        },
    }

    unidades = set()

    for unidade, expressoes in (
        regras.items()
    ):
        if any(
            expressao in texto
            for expressao in expressoes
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
    indices_texto = []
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
            for valor in valores_originais
            if normalizar(valor)
        }

        contador = Counter(
            limpar(valor)
            for valor in valores_originais
            if limpar(valor)
        )

        if tipo != "ano":
            indices_nao_temporais.append(
                indice
            )

        if tipo == "texto":
            indices_texto.append(
                indice
            )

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
            "top_valores": (
                contador.most_common(15)
            ),
        })

    fingerprints_dimensoes = set()
    fingerprints_completos = set()

    for registro in registros:
        dimensoes = "||".join(
            normalizar(
                valor_posicao(
                    registro,
                    indice,
                )
            )
            for indice in indices_texto
        )

        completo = "||".join(
            normalizar(
                valor_posicao(
                    registro,
                    indice,
                )
            )
            for indice
            in indices_nao_temporais
        )

        if dimensoes:
            fingerprints_dimensoes.add(
                dimensoes
            )

        if completo:
            fingerprints_completos.add(
                completo
            )

    ancoras = set()

    for coluna in colunas:
        if coluna["tipo"] != "texto":
            continue

        if len(
            coluna["valores"]
        ) > 500:
            continue

        ancoras.update(
            coluna["valores"]
        )

    return {
        "header": header,
        "registros": registros,
        "colunas": colunas,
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
        "ancoras": ancoras,
        "fingerprints_dimensoes": (
            fingerprints_dimensoes
        ),
        "fingerprints_completos": (
            fingerprints_completos
        ),
        "qtd_linhas": len(
            registros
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
    similaridade_header = jaccard(
        coluna_a["tokens"],
        coluna_b["tokens"],
    )

    sobreposicao_valores = jaccard(
        coluna_a["valores"],
        coluna_b["valores"],
    )

    tipo = compatibilidade_tipo(
        coluna_a["tipo"],
        coluna_b["tipo"],
    )

    score = (
        0.35 * similaridade_header
        + 0.45 * sobreposicao_valores
        + 0.20 * tipo
    )

    return {
        "score": score,
        "header": (
            similaridade_header
        ),
        "valores": (
            sobreposicao_valores
        ),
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

    header = jaccard(
        perfil_a["tokens_header"],
        perfil_b["tokens_header"],
    )

    unidades = jaccard(
        perfil_a["unidades"],
        perfil_b["unidades"],
    )

    ancoras = jaccard(
        perfil_a["ancoras"],
        perfil_b["ancoras"],
    )

    linhas_dimensoes = jaccard(
        perfil_a[
            "fingerprints_dimensoes"
        ],
        perfil_b[
            "fingerprints_dimensoes"
        ],
    )

    linhas_completas = jaccard(
        perfil_a[
            "fingerprints_completos"
        ],
        perfil_b[
            "fingerprints_completos"
        ],
    )

    score_semantico = (
        0.25 * media_pares
        + 0.20 * media_valores
        + 0.20 * ancoras
        + 0.15 * linhas_dimensoes
        + 0.10 * header
        + 0.10 * unidades
    )

    mapa = [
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
            "valores": round(
                row["valores"],
                6,
            ),
            "header": round(
                row["header"],
                6,
            ),
        }
        for row in pares
    ]

    return {
        "media_pares": media_pares,
        "media_valores": media_valores,
        "header": header,
        "unidades": unidades,
        "ancoras": ancoras,
        "linhas_dimensoes": (
            linhas_dimensoes
        ),
        "linhas_completas": (
            linhas_completas
        ),
        "score_semantico": (
            score_semantico
        ),
        "mapa_json": json.dumps(
            mapa,
            ensure_ascii=False,
        ),
    }


def top_valores_texto(
    perfil: dict[str, Any],
) -> str:
    linhas = []

    for coluna in perfil[
        "colunas"
    ]:
        if coluna["tipo"] != "texto":
            continue

        valores = [
            valor
            for valor, _
            in coluna[
                "top_valores"
            ][:10]
        ]

        if not valores:
            continue

        linhas.append(
            coluna["nome"]
            + ": "
            + " | ".join(valores)
        )

    return json.dumps(
        linhas,
        ensure_ascii=False,
    )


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
        ARQ_CANDIDATOS,
        ARQ_EPISODIOS,
        ARQ_CADEIAS,
        ARQ_INVENTARIO,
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

    candidatos = ler_csv(
        ARQ_CANDIDATOS
    )

    episodios = ler_csv(
        ARQ_EPISODIOS
    )

    cadeias = ler_csv(
        ARQ_CADEIAS
    )

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    prioritarios = [
        row
        for row in candidatos
        if row[
            "fl_candidato_qualificado"
        ]
        == "1"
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
        for row in inventario
        if limpar(
            row.get("extensao")
        )
        == "csv"
    }

    cadeias_por_aresta: dict[
        str,
        list[str],
    ] = {}

    for cadeia in cadeias:
        id_cadeia = limpar(
            cadeia.get(
                "id_cadeia_candidata"
            )
        )

        arestas = [
            limpar(item)
            for item in limpar(
                cadeia.get("arestas")
            ).split("|")
            if limpar(item)
        ]

        for aresta in arestas:
            cadeias_por_aresta.setdefault(
                aresta,
                [],
            ).append(
                id_cadeia
            )

    cache_perfis: dict[
        tuple[str, str],
        dict[str, Any],
    ] = {}

    erros: list[str] = []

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
            inventario_por_codigo_ano.get(
                chave
            )
        )

        if row_inventario is None:
            erros.append(
                "arquivo_ausente:"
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

    dossie = []

    for indice, candidato in enumerate(
        prioritarios,
        start=1,
    ):
        codigo_origem = limpar(
            candidato.get(
                "codigo_origem"
            )
        )

        ano_origem = limpar(
            candidato.get(
                "ano_origem"
            )
        )

        codigo_destino = limpar(
            candidato.get(
                "codigo_destino"
            )
        )

        ano_destino = limpar(
            candidato.get(
                "ano_destino"
            )
        )

        perfil_origem = obter_perfil(
            codigo_origem,
            ano_origem,
        )

        perfil_destino = obter_perfil(
            codigo_destino,
            ano_destino,
        )

        if (
            perfil_origem is None
            or perfil_destino is None
        ):
            continue

        metricas = comparar_perfis(
            perfil_origem,
            perfil_destino,
        )

        alinhado = (
            candidato[
                "fl_alinhado_aos_episodios"
            ]
            == "1"
        )

        conflito = (
            candidato[
                "fl_conflito_origem"
            ]
            == "1"
            or candidato[
                "fl_conflito_destino"
            ]
            == "1"
        )

        dirigido = (
            "02H-D-F_dossie_dirigido"
            in candidato[
                "fontes_candidatura"
            ]
        )

        duas_fontes = (
            "02H-D-C_calibracao_global"
            in candidato[
                "fontes_candidatura"
            ]
            and dirigido
        )

        score_original = numero(
            candidato.get(
                "score_migracao"
            )
        )

        score_semantico = metricas[
            "score_semantico"
        ]

        if not alinhado:
            sugestao = (
                "nao_aprovar_como_migracao_direta"
            )
            confianca = "alta"
            motivo = (
                "origem_ou_destino_nao_coincide_"
                "com_fronteira_do_episodio"
            )

        elif conflito:
            sugestao = (
                "revisao_humana_conflito"
            )
            confianca = "indefinida"
            motivo = (
                "episodio_possui_mais_de_um_"
                "candidato_qualificado"
            )

        elif (
            duas_fontes
            and score_semantico >= 0.40
        ):
            sugestao = (
                "sugerir_aprovar_migracao"
            )
            confianca = "alta"
            motivo = (
                "evidencia_dirigida_e_global_"
                "compativeis"
            )

        elif (
            dirigido
            and score_semantico >= 0.42
        ):
            sugestao = (
                "sugerir_aprovar_migracao"
            )
            confianca = "media_alta"
            motivo = (
                "evidencia_dirigida_confirmada_"
                "por_recalculo"
            )

        elif (
            score_original >= 0.75
            and score_semantico >= 0.45
        ):
            sugestao = (
                "sugerir_aprovar_migracao"
            )
            confianca = "alta"
            motivo = (
                "score_global_e_perfil_semantico_fortes"
            )

        elif (
            score_original >= 0.50
            and score_semantico >= 0.48
            and (
                metricas[
                    "linhas_dimensoes"
                ]
                >= 0.20
                or metricas[
                    "ancoras"
                ]
                >= 0.25
            )
        ):
            sugestao = (
                "sugerir_aprovar_migracao"
            )
            confianca = "media"
            motivo = (
                "evidencia_global_e_dimensional_"
                "suficientes"
            )

        else:
            sugestao = (
                "revisao_humana_evidencia_limitada"
            )
            confianca = "indefinida"
            motivo = (
                "candidato_alinhado_mas_sem_"
                "evidencia_suficiente_para_lote"
            )

        aresta = (
            candidato[
                "id_episodio_origem"
            ]
            + "->"
            + candidato[
                "id_episodio_destino"
            ]
        )

        dossie.append({
            "ordem_dossie": str(
                indice
            ),
            "codigo_origem": (
                codigo_origem
            ),
            "ano_origem": (
                ano_origem
            ),
            "id_episodio_origem": (
                candidato[
                    "id_episodio_origem"
                ]
            ),
            "codigo_destino": (
                codigo_destino
            ),
            "ano_destino": (
                ano_destino
            ),
            "id_episodio_destino": (
                candidato[
                    "id_episodio_destino"
                ]
            ),
            "fontes_candidatura": (
                candidato[
                    "fontes_candidatura"
                ]
            ),
            "prioridade_revisao": (
                candidato[
                    "prioridade_revisao"
                ]
            ),
            "tema_dirigido": (
                candidato[
                    "tema_dirigido"
                ]
            ),
            "evidencia_dirigida": (
                candidato[
                    "evidencia_dirigida"
                ]
            ),
            "score_global_original": (
                candidato[
                    "score_migracao"
                ]
            ),
            "score_semantico_recalculado": (
                fmt(
                    score_semantico
                )
            ),
            "media_pareamento_colunas": (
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
            "similaridade_header": (
                fmt(
                    metricas["header"]
                )
            ),
            "similaridade_unidades": (
                fmt(
                    metricas[
                        "unidades"
                    ]
                )
            ),
            "sobreposicao_ancoras": (
                fmt(
                    metricas[
                        "ancoras"
                    ]
                )
            ),
            "sobreposicao_linhas_dimensoes": (
                fmt(
                    metricas[
                        "linhas_dimensoes"
                    ]
                )
            ),
            "sobreposicao_linhas_completas": (
                fmt(
                    metricas[
                        "linhas_completas"
                    ]
                )
            ),
            "header_origem_json": json.dumps(
                perfil_origem[
                    "header"
                ],
                ensure_ascii=False,
            ),
            "header_destino_json": json.dumps(
                perfil_destino[
                    "header"
                ],
                ensure_ascii=False,
            ),
            "top_valores_origem_json": (
                top_valores_texto(
                    perfil_origem
                )
            ),
            "top_valores_destino_json": (
                top_valores_texto(
                    perfil_destino
                )
            ),
            "mapa_colunas_json": (
                metricas[
                    "mapa_json"
                ]
            ),
            "fl_alinhado_aos_episodios": (
                candidato[
                    "fl_alinhado_aos_episodios"
                ]
            ),
            "fl_conflito_origem": (
                candidato[
                    "fl_conflito_origem"
                ]
            ),
            "fl_conflito_destino": (
                candidato[
                    "fl_conflito_destino"
                ]
            ),
            "cadeias_candidatas": "|".join(
                cadeias_por_aresta.get(
                    aresta,
                    [],
                )
            ),
            "sugestao_dossie": (
                sugestao
            ),
            "confianca_sugestao": (
                confianca
            ),
            "motivo_sugestao": (
                motivo
            ),
            "status_decisao": (
                "candidato_nao_aprovado"
            ),
        })

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(prioritarios)} | "
            f"{codigo_origem}/{ano_origem} -> "
            f"{codigo_destino}/{ano_destino} | "
            f"{sugestao}"
        )

    sugeridas = [
        row
        for row in dossie
        if row[
            "sugestao_dossie"
        ]
        == "sugerir_aprovar_migracao"
    ]

    revisao = [
        row
        for row in dossie
        if row[
            "sugestao_dossie"
        ]
        in {
            "revisao_humana_conflito",
            "revisao_humana_evidencia_limitada",
        }
    ]

    nao_diretas = [
        row
        for row in dossie
        if row[
            "sugestao_dossie"
        ]
        == "nao_aprovar_como_migracao_direta"
    ]

    campos = [
        "ordem_dossie",
        "codigo_origem",
        "ano_origem",
        "id_episodio_origem",
        "codigo_destino",
        "ano_destino",
        "id_episodio_destino",
        "fontes_candidatura",
        "prioridade_revisao",
        "tema_dirigido",
        "evidencia_dirigida",
        "score_global_original",
        "score_semantico_recalculado",
        "media_pareamento_colunas",
        "media_sobreposicao_valores",
        "similaridade_header",
        "similaridade_unidades",
        "sobreposicao_ancoras",
        "sobreposicao_linhas_dimensoes",
        "sobreposicao_linhas_completas",
        "header_origem_json",
        "header_destino_json",
        "top_valores_origem_json",
        "top_valores_destino_json",
        "mapa_colunas_json",
        "fl_alinhado_aos_episodios",
        "fl_conflito_origem",
        "fl_conflito_destino",
        "cadeias_candidatas",
        "sugestao_dossie",
        "confianca_sugestao",
        "motivo_sugestao",
        "status_decisao",
    ]

    escrever_csv_atomico(
        ARQ_DOSSIE,
        dossie,
        campos,
    )

    escrever_csv_atomico(
        ARQ_SUGERIDAS,
        sugeridas,
        campos,
    )

    escrever_csv_atomico(
        ARQ_REVISAO,
        revisao,
        campos,
    )

    escrever_csv_atomico(
        ARQ_NAO_DIRETAS,
        nao_diretas,
        campos,
    )

    contagem_sugestoes = Counter(
        row["sugestao_dossie"]
        for row in dossie
    )

    contagem_confianca = Counter(
        row["confianca_sugestao"]
        for row in dossie
    )

    criterios = {
        "50_candidatos_prioritarios_processados": (
            len(dossie) == 50
        ),
        "todos_com_perfil_origem_e_destino": (
            len(dossie)
            == len(prioritarios)
        ),
        "nenhuma_migracao_aprovada_automaticamente": (
            all(
                row[
                    "status_decisao"
                ]
                == "candidato_nao_aprovado"
                for row in dossie
            )
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DOSSIE_FINAL_PARA_CURADORIA_HUMANA_DAS_MIGRACOES_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_DOSSIE_FINAL_DAS_MIGRACOES_SECAO_02"
    )

    resumo = [{
        "qtd_candidatos_prioritarios": str(
            len(prioritarios)
        ),
        "qtd_processados": str(
            len(dossie)
        ),
        "qtd_sugeridos_aprovacao": str(
            len(sugeridas)
        ),
        "qtd_revisao_humana": str(
            len(revisao)
        ),
        "qtd_nao_migracao_direta": str(
            len(nao_diretas)
        ),
        "sugestoes_json": json.dumps(
            dict(
                sorted(
                    contagem_sugestoes.items()
                )
            ),
            ensure_ascii=False,
        ),
        "confiancas_json": json.dumps(
            dict(
                sorted(
                    contagem_confianca.items()
                )
            ),
            ensure_ascii=False,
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
        "# Dossiê Final das Migrações Prioritárias — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Candidatos prioritários recebidos: "
            f"{len(prioritarios)}"
        ),
        (
            f"- Candidatos processados: "
            f"{len(dossie)}"
        ),
        (
            f"- Sugeridos para aprovação humana: "
            f"{len(sugeridas)}"
        ),
        (
            f"- Revisão humana individual: "
            f"{len(revisao)}"
        ),
        (
            f"- Não tratar como migração direta: "
            f"{len(nao_diretas)}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "As métricas dos candidatos dirigidos foram "
            "recalculadas diretamente nos CSVs."
        ),
        (
            "Candidatos desalinhados com o início ou fim dos "
            "episódios foram separados como similaridade, "
            "duplicidade ou reorganização, não como migração direta."
        ),
        (
            "Conflitos de origem ou destino permanecem para "
            "decisão humana individual."
        ),
        (
            "Nenhuma migração foi aprovada automaticamente."
        ),
        (
            "Nenhum arquivo bruto ou tratado foi alterado."
        ),
        "",
        "## Sugestões",
        "",
    ]

    for nome, quantidade in sorted(
        contagem_sugestoes.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
        "",
        "## Critérios",
        "",
    ])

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
        "BLOCO 02H-E-B — DOSSIÊ FINAL DAS MIGRAÇÕES PRIORITÁRIAS",
        "=" * 94,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Candidatos processados: {len(dossie)}",
        f"Sugeridos para aprovação: {len(sugeridas)}",
        f"Revisão humana: {len(revisao)}",
        f"Não são migração direta: {len(nao_diretas)}",
        f"Erros: {len(erros)}",
        "",
    ]

    for row in dossie:
        relatorio.extend([
            "=" * 94,
            (
                f"{row['codigo_origem']}/{row['ano_origem']} "
                f"[{row['id_episodio_origem']}]"
            ),
            "  ->",
            (
                f"{row['codigo_destino']}/{row['ano_destino']} "
                f"[{row['id_episodio_destino']}]"
            ),
            (
                f"Sugestão: {row['sugestao_dossie']} | "
                f"Confiança: {row['confianca_sugestao']}"
            ),
            (
                f"Motivo: {row['motivo_sugestao']}"
            ),
            (
                f"Fontes: {row['fontes_candidatura']}"
            ),
            (
                f"Score global: {row['score_global_original']} | "
                f"Score recalculado: "
                f"{row['score_semantico_recalculado']}"
            ),
            (
                f"Linhas dimensionais: "
                f"{row['sobreposicao_linhas_dimensoes']} | "
                f"Âncoras: {row['sobreposicao_ancoras']} | "
                f"Unidades: {row['similaridade_unidades']}"
            ),
            (
                f"Alinhado: {row['fl_alinhado_aos_episodios']} | "
                f"Conflito origem: {row['fl_conflito_origem']} | "
                f"Conflito destino: {row['fl_conflito_destino']}"
            ),
            (
                f"Tema dirigido: "
                f"{row['tema_dirigido'] or '-'}"
            ),
            (
                f"Cadeias: "
                f"{row['cadeias_candidatas'] or '-'}"
            ),
            "",
            "Cabeçalho origem:",
            "  " + row["header_origem_json"],
            "Cabeçalho destino:",
            "  " + row["header_destino_json"],
            "",
            "Valores informativos origem:",
            "  " + row["top_valores_origem_json"],
            "Valores informativos destino:",
            "  " + row["top_valores_destino_json"],
            "",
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
            f"prioritarios={len(prioritarios)} | "
            f"processados={len(dossie)} | "
            f"sugeridos={len(sugeridas)} | "
            f"revisao={len(revisao)} | "
            f"nao_diretas={len(nao_diretas)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Dossie final concluido."
    )
    print(
        f"[OK] Candidatos prioritarios: "
        f"{len(prioritarios)}"
    )
    print(
        f"[OK] Processados: "
        f"{len(dossie)}"
    )
    print(
        f"[OK] Sugeridos para aprovacao: "
        f"{len(sugeridas)}"
    )
    print(
        f"[OK] Revisao humana: "
        f"{len(revisao)}"
    )
    print(
        f"[OK] Nao migracao direta: "
        f"{len(nao_diretas)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Dossie: {ARQ_DOSSIE}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
