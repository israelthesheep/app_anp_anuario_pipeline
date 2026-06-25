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

ARQ_EQUIVALENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_equivalencias_sobrepostas_candidatas_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_MAPA_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_mapa_episodio_serie_provisoria_secao_02.csv"
)

ARQ_COMPARACOES_ANO = (
    CATALOGO_DIR
    / "anp_anuario_comparacoes_anos_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_PAREAMENTOS = (
    CATALOGO_DIR
    / "anp_anuario_pareamentos_colunas_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_dossie_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_SUGERIDAS_UNIAO = (
    CATALOGO_DIR
    / "anp_anuario_equivalencias_sugeridas_para_uniao_secao_02.csv"
)

ARQ_SUGERIDAS_REVISAO = (
    CATALOGO_DIR
    / "anp_anuario_equivalencias_sugeridas_revisao_humana_secao_02.csv"
)

ARQ_SUGERIDAS_REJEICAO = (
    CATALOGO_DIR
    / "anp_anuario_equivalencias_sugeridas_rejeicao_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_auditoria_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_auditoria_equivalencias_sobrepostas_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_e_d_auditoria_equivalencias_sobrepostas_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_d_auditoria_equivalencias_sobrepostas_secao_02.log"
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

ALIASES = {
    "anos": "ano",
    "regioes": "regiao",
    "paises": "pais",
    "estados": "estado",
    "municipios": "municipio",
    "produtos": "produto",
    "variaveis": "variavel",
    "beneficiarios": "beneficiario",
    "concessionarios": "concessionario",
    "refinarias": "refinaria",
    "terminais": "terminal",
    "derivados": "derivado",
    "tanques": "tanque",
    "quantidades": "quantidade",
}

CODIGOS_NUMERICOS_VALIDOS = {
    "a1",
    "a2",
    "b1",
    "c5",
    "c5+",
    "glp",
    "qav",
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


def tokenizar_header(
    valor: str | None,
) -> set[str]:
    tokens = []

    for token in normalizar_texto(
        valor
    ).split():
        token = ALIASES.get(
            token,
            token,
        )

        if token in STOPWORDS_HEADER:
            continue

        tokens.append(
            token
        )

    return set(tokens)


def remover_nota_final(
    texto_original: str,
) -> str:
    texto = limpar(
        texto_original
    )

    if not texto:
        return ""

    texto = texto.replace(
        "¹",
        "__NOTA1",
    ).replace(
        "²",
        "__NOTA2",
    ).replace(
        "³",
        "__NOTA3",
    ).replace(
        "⁴",
        "__NOTA4",
    ).replace(
        "⁵",
        "__NOTA5",
    ).replace(
        "⁶",
        "__NOTA6",
    ).replace(
        "⁷",
        "__NOTA7",
    ).replace(
        "⁸",
        "__NOTA8",
    ).replace(
        "⁹",
        "__NOTA9",
    )

    texto = re.sub(
        r"(?:__NOTA\d+)+$",
        "",
        texto,
    ).strip()

    normalizado = normalizar_texto(
        texto
    )

    if normalizado in CODIGOS_NUMERICOS_VALIDOS:
        return texto

    texto = re.sub(
        r"(?<=\s)[\(\[]?\d+[\)\]]?$",
        "",
        texto,
    ).strip()

    return texto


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
        ).normalize()

    except InvalidOperation:
        return None


def normalizar_celula(
    valor: str | None,
) -> str:
    texto = remover_nota_final(
        limpar(valor)
    )

    numero = decimal_ou_none(
        texto
    )

    if numero is not None:
        return format(
            numero,
            "f",
        )

    return normalizar_texto(
        texto
    )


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


def multiset_metricas(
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
        sum(contador_a.values()),
        sum(contador_b.values()),
    )

    jaccard_multiset = (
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
        jaccard_multiset,
        contencao,
    )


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

    if (
        "ano"
        in tokenizar_header(nome)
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

    taxa = (
        qtd_numericos
        / len(preenchidos)
    )

    if taxa >= 0.95:
        return "numerico"

    if taxa >= 0.70:
        return "misto_numerico"

    return "texto"


def perfil_arquivo(
    row_inventario: dict[str, str],
) -> dict[str, Any]:
    header, registros = ler_fonte(
        row_inventario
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

        valores_normalizados = {
            normalizar_celula(
                valor
            )
            for valor in valores_originais
            if normalizar_celula(
                valor
            )
        }

        colunas.append({
            "indice": indice,
            "nome": nome,
            "tokens": (
                tokenizar_header(
                    nome
                )
            ),
            "tipo": inferir_tipo(
                nome,
                valores_originais,
            ),
            "valores": (
                valores_normalizados
            ),
            "top_valores": Counter(
                limpar(valor)
                for valor in valores_originais
                if limpar(valor)
            ).most_common(12),
        })

    return {
        "header": header,
        "registros": registros,
        "colunas": colunas,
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
        return 0.80

    return 0.0


def comparar_colunas(
    coluna_a: dict[str, Any],
    coluna_b: dict[str, Any],
    qtd_colunas_a: int,
    qtd_colunas_b: int,
) -> dict[str, float]:
    header_score = jaccard(
        coluna_a["tokens"],
        coluna_b["tokens"],
    )

    valores_score = jaccard(
        coluna_a["valores"],
        coluna_b["valores"],
    )

    tipo_score = compatibilidade_tipo(
        coluna_a["tipo"],
        coluna_b["tipo"],
    )

    posicao_a = (
        coluna_a["indice"]
        / max(
            qtd_colunas_a - 1,
            1,
        )
    )

    posicao_b = (
        coluna_b["indice"]
        / max(
            qtd_colunas_b - 1,
            1,
        )
    )

    posicao_score = max(
        0.0,
        1.0
        - abs(
            posicao_a
            - posicao_b
        ),
    )

    score = (
        0.40 * header_score
        + 0.40 * valores_score
        + 0.15 * tipo_score
        + 0.05 * posicao_score
    )

    return {
        "score": score,
        "header": header_score,
        "valores": valores_score,
        "tipo": tipo_score,
        "posicao": posicao_score,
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
            metricas = comparar_colunas(
                coluna_a,
                coluna_b,
                perfil_a[
                    "qtd_colunas"
                ],
                perfil_b[
                    "qtd_colunas"
                ],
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

        aceita = (
            candidato["score"] >= 0.35
            or candidato["header"] >= 0.50
            or candidato["valores"] >= 0.50
        )

        if not aceita:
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

    resultado.sort(
        key=lambda row: row[
            "coluna_a"
        ]["indice"]
    )

    return resultado


def assinaturas_mapeadas(
    perfil: dict[str, Any],
    pares: list[dict[str, Any]],
    lado: str,
    somente_texto: bool,
) -> Counter[str]:
    assinaturas: Counter[str] = Counter()

    for registro in perfil[
        "registros"
    ]:
        valores = []

        for par in pares:
            coluna = (
                par["coluna_a"]
                if lado == "a"
                else par["coluna_b"]
            )

            if (
                somente_texto
                and coluna["tipo"]
                not in {
                    "texto",
                    "ano",
                }
            ):
                continue

            valores.append(
                normalizar_celula(
                    valor_posicao(
                        registro,
                        coluna["indice"],
                    )
                )
            )

        if not valores:
            continue

        assinatura = "||".join(
            valores
        )

        if assinatura.replace(
            "|",
            "",
        ):
            assinaturas[
                assinatura
            ] += 1

    return assinaturas


def comparar_perfis(
    perfil_a: dict[str, Any],
    perfil_b: dict[str, Any],
) -> dict[str, Any]:
    pares = mapear_colunas(
        perfil_a,
        perfil_b,
    )

    cobertura = (
        len(pares)
        / max(
            perfil_a["qtd_colunas"],
            perfil_b["qtd_colunas"],
            1,
        )
    )

    if pares:
        media_header = sum(
            par["header"]
            for par in pares
        ) / len(pares)

        media_valores = sum(
            par["valores"]
            for par in pares
        ) / len(pares)

        media_score = sum(
            par["score"]
            for par in pares
        ) / len(pares)

    else:
        media_header = 0.0
        media_valores = 0.0
        media_score = 0.0

    contador_a = assinaturas_mapeadas(
        perfil_a,
        pares,
        "a",
        False,
    )

    contador_b = assinaturas_mapeadas(
        perfil_b,
        pares,
        "b",
        False,
    )

    (
        jaccard_linhas,
        contencao_linhas,
    ) = multiset_metricas(
        contador_a,
        contador_b,
    )

    contador_texto_a = (
        assinaturas_mapeadas(
            perfil_a,
            pares,
            "a",
            True,
        )
    )

    contador_texto_b = (
        assinaturas_mapeadas(
            perfil_b,
            pares,
            "b",
            True,
        )
    )

    (
        jaccard_dimensoes,
        contencao_dimensoes,
    ) = multiset_metricas(
        contador_texto_a,
        contador_texto_b,
    )

    pareamentos_por_valor = sum(
        1
        for par in pares
        if (
            par["header"] <= 0.20
            and par["valores"] >= 0.70
        )
    )

    if (
        cobertura >= 0.80
        and jaccard_linhas >= 0.995
    ):
        classificacao = (
            "duplicata_normalizada_exata"
        )

    elif (
        cobertura >= 0.75
        and contencao_linhas >= 0.95
        and jaccard_linhas >= 0.85
    ):
        classificacao = (
            "equivalencia_normalizada_forte"
        )

    elif (
        cobertura >= 0.70
        and contencao_dimensoes >= 0.90
        and jaccard_linhas < 0.85
    ):
        classificacao = (
            "mesmas_dimensoes_com_valores_revisados"
        )

    elif (
        cobertura >= 0.65
        and (
            contencao_dimensoes >= 0.70
            or media_valores >= 0.70
        )
        and media_header >= 0.45
    ):
        classificacao = (
            "equivalencia_provavel"
        )

    elif (
        cobertura < 0.45
        or (
            media_header < 0.30
            and media_valores < 0.25
            and contencao_dimensoes < 0.20
        )
    ):
        classificacao = (
            "series_distintas"
        )

    else:
        classificacao = (
            "revisao_humana"
        )

    return {
        "pares": pares,
        "cobertura": cobertura,
        "media_header": media_header,
        "media_valores": media_valores,
        "media_score": media_score,
        "jaccard_linhas": (
            jaccard_linhas
        ),
        "contencao_linhas": (
            contencao_linhas
        ),
        "jaccard_dimensoes": (
            jaccard_dimensoes
        ),
        "contencao_dimensoes": (
            contencao_dimensoes
        ),
        "pareamentos_por_valor": (
            pareamentos_por_valor
        ),
        "classificacao": (
            classificacao
        ),
    }


def top_valores_texto(
    perfil: dict[str, Any],
) -> str:
    saida = []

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
            ]
        ]

        if not valores:
            continue

        saida.append(
            coluna["nome"]
            + ": "
            + " | ".join(valores)
        )

    return json.dumps(
        saida,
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
        ARQ_EQUIVALENCIAS,
        ARQ_INVENTARIO,
        ARQ_MAPA_SERIES,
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

    equivalencias = ler_csv_catalogo(
        ARQ_EQUIVALENCIAS
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    mapa_series = ler_csv_catalogo(
        ARQ_MAPA_SERIES
    )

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

    serie_por_episodio = {
        limpar(
            row.get(
                "id_episodio_interno"
            )
        ): limpar(
            row.get(
                "id_serie_provisoria"
            )
        )
        for row in mapa_series
    }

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

    comparacoes_ano = []
    pareamentos_saida = []
    dossie = []

    for numero_relacao, relacao in enumerate(
        equivalencias,
        start=1,
    ):
        id_relacao = (
            f"equivalencia_{numero_relacao:02d}"
        )

        codigo_origem = limpar(
            relacao.get(
                "codigo_origem"
            )
        )

        codigo_destino = limpar(
            relacao.get(
                "codigo_destino"
            )
        )

        id_episodio_origem = limpar(
            relacao.get(
                "id_episodio_origem"
            )
        )

        id_episodio_destino = limpar(
            relacao.get(
                "id_episodio_destino"
            )
        )

        anos_sobrepostos = [
            limpar(ano)
            for ano in limpar(
                relacao.get(
                    "anos_sobrepostos"
                )
            ).split("|")
            if limpar(ano)
        ]

        resultados_relacao = []

        for ano in anos_sobrepostos:
            perfil_origem = obter_perfil(
                codigo_origem,
                ano,
            )

            perfil_destino = obter_perfil(
                codigo_destino,
                ano,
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

            resultados_relacao.append(
                metricas
            )

            comparacoes_ano.append({
                "id_relacao": id_relacao,
                "codigo_origem": (
                    codigo_origem
                ),
                "codigo_destino": (
                    codigo_destino
                ),
                "ano_anuario": ano,
                "qtd_linhas_origem": str(
                    perfil_origem[
                        "qtd_linhas"
                    ]
                ),
                "qtd_linhas_destino": str(
                    perfil_destino[
                        "qtd_linhas"
                    ]
                ),
                "qtd_colunas_origem": str(
                    perfil_origem[
                        "qtd_colunas"
                    ]
                ),
                "qtd_colunas_destino": str(
                    perfil_destino[
                        "qtd_colunas"
                    ]
                ),
                "qtd_colunas_pareadas": str(
                    len(
                        metricas[
                            "pares"
                        ]
                    )
                ),
                "cobertura_colunas": (
                    fmt(
                        metricas[
                            "cobertura"
                        ]
                    )
                ),
                "media_similaridade_header": (
                    fmt(
                        metricas[
                            "media_header"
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
                "media_score_pareamento": (
                    fmt(
                        metricas[
                            "media_score"
                        ]
                    )
                ),
                "jaccard_linhas_mapeadas": (
                    fmt(
                        metricas[
                            "jaccard_linhas"
                        ]
                    )
                ),
                "contencao_linhas_mapeadas": (
                    fmt(
                        metricas[
                            "contencao_linhas"
                        ]
                    )
                ),
                "jaccard_dimensoes": (
                    fmt(
                        metricas[
                            "jaccard_dimensoes"
                        ]
                    )
                ),
                "contencao_dimensoes": (
                    fmt(
                        metricas[
                            "contencao_dimensoes"
                        ]
                    )
                ),
                "qtd_pareamentos_por_valor_sem_nome": str(
                    metricas[
                        "pareamentos_por_valor"
                    ]
                ),
                "classificacao_ano": (
                    metricas[
                        "classificacao"
                    ]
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
                "status_decisao": (
                    "diagnostico_nao_aprovado"
                ),
            })

            for ordem, par in enumerate(
                metricas["pares"],
                start=1,
            ):
                pareamentos_saida.append({
                    "id_relacao": (
                        id_relacao
                    ),
                    "ano_anuario": ano,
                    "ordem_pareamento": str(
                        ordem
                    ),
                    "coluna_origem": (
                        par[
                            "coluna_a"
                        ]["nome"]
                    ),
                    "tipo_origem": (
                        par[
                            "coluna_a"
                        ]["tipo"]
                    ),
                    "coluna_destino": (
                        par[
                            "coluna_b"
                        ]["nome"]
                    ),
                    "tipo_destino": (
                        par[
                            "coluna_b"
                        ]["tipo"]
                    ),
                    "score_pareamento": (
                        fmt(
                            par["score"]
                        )
                    ),
                    "similaridade_header": (
                        fmt(
                            par["header"]
                        )
                    ),
                    "sobreposicao_valores": (
                        fmt(
                            par["valores"]
                        )
                    ),
                    "compatibilidade_tipo": (
                        fmt(
                            par["tipo"]
                        )
                    ),
                    "similaridade_posicao": (
                        fmt(
                            par["posicao"]
                        )
                    ),
                    "fl_pareamento_por_valor_sem_nome": (
                        "1"
                        if (
                            par["header"]
                            <= 0.20
                            and par["valores"]
                            >= 0.70
                        )
                        else "0"
                    ),
                })

        contagem_classes = Counter(
            resultado[
                "classificacao"
            ]
            for resultado
            in resultados_relacao
        )

        qtd_comparacoes = len(
            resultados_relacao
        )

        qtd_fortes = sum(
            contagem_classes[
                classe
            ]
            for classe in {
                "duplicata_normalizada_exata",
                "equivalencia_normalizada_forte",
            }
        )

        qtd_revisadas = (
            contagem_classes[
                "mesmas_dimensoes_com_valores_revisados"
            ]
        )

        qtd_provaveis = (
            contagem_classes[
                "equivalencia_provavel"
            ]
        )

        qtd_distintas = (
            contagem_classes[
                "series_distintas"
            ]
        )

        qtd_inconclusivas = (
            contagem_classes[
                "revisao_humana"
            ]
        )

        possui_colunas_trocadas = any(
            resultado[
                "pareamentos_por_valor"
            ]
            > 0
            for resultado
            in resultados_relacao
        )

        if (
            qtd_comparacoes > 0
            and qtd_fortes
            == qtd_comparacoes
        ):
            sugestao = (
                "sugerir_unir_series_com_deduplicacao"
            )

            confianca = "alta"

            motivo = (
                "todos_os_anos_sobrepostos_sao_"
                "duplicatas_ou_equivalencias_fortes"
            )

        elif (
            qtd_comparacoes > 0
            and qtd_distintas == 0
            and (
                qtd_fortes
                + qtd_revisadas
                + qtd_provaveis
            )
            == qtd_comparacoes
            and qtd_revisadas > 0
        ):
            sugestao = (
                "sugerir_unir_com_regra_de_precedencia"
            )

            confianca = "media_alta"

            motivo = (
                "mesmas_dimensoes_com_revisoes_"
                "de_valores_em_parte_dos_anos"
            )

        elif (
            qtd_comparacoes > 0
            and qtd_distintas == 0
            and (
                qtd_fortes
                + qtd_revisadas
                + qtd_provaveis
            )
            >= max(
                1,
                int(
                    qtd_comparacoes
                    * 0.75
                ),
            )
        ):
            sugestao = (
                "revisao_humana_para_possivel_uniao"
            )

            confianca = "media"

            motivo = (
                "maioria_dos_anos_compativel_"
                "mas_sem_unanimidade_forte"
            )

        elif (
            qtd_comparacoes > 0
            and qtd_distintas
            == qtd_comparacoes
        ):
            sugestao = (
                "sugerir_nao_unir_series"
            )

            confianca = "alta"

            motivo = (
                "todos_os_anos_sobrepostos_"
                "representam_series_distintas"
            )

        elif qtd_distintas > 0:
            sugestao = (
                "revisao_humana_por_resultado_misto"
            )

            confianca = "indefinida"

            motivo = (
                "anos_sobrepostos_apresentam_"
                "classificacoes_incompatíveis"
            )

        else:
            sugestao = (
                "revisao_humana_inconclusiva"
            )

            confianca = "indefinida"

            motivo = (
                "evidencia_insuficiente_para_decisao"
            )

        dossie.append({
            "id_relacao": id_relacao,
            "codigo_origem": (
                codigo_origem
            ),
            "id_episodio_origem": (
                id_episodio_origem
            ),
            "id_serie_provisoria_origem": (
                serie_por_episodio.get(
                    id_episodio_origem,
                    "",
                )
            ),
            "codigo_destino": (
                codigo_destino
            ),
            "id_episodio_destino": (
                id_episodio_destino
            ),
            "id_serie_provisoria_destino": (
                serie_por_episodio.get(
                    id_episodio_destino,
                    "",
                )
            ),
            "anos_sobrepostos": "|".join(
                anos_sobrepostos
            ),
            "qtd_anos_sobrepostos": str(
                len(
                    anos_sobrepostos
                )
            ),
            "qtd_comparacoes_realizadas": str(
                qtd_comparacoes
            ),
            "qtd_duplicatas_ou_equivalencias_fortes": str(
                qtd_fortes
            ),
            "qtd_anos_com_valores_revisados": str(
                qtd_revisadas
            ),
            "qtd_equivalencias_provaveis": str(
                qtd_provaveis
            ),
            "qtd_series_distintas": str(
                qtd_distintas
            ),
            "qtd_inconclusivos": str(
                qtd_inconclusivas
            ),
            "fl_colunas_possivelmente_trocadas": (
                "1"
                if possui_colunas_trocadas
                else "0"
            ),
            "classificacoes_json": json.dumps(
                dict(
                    sorted(
                        contagem_classes.items()
                    )
                ),
                ensure_ascii=False,
            ),
            "sugestao_auditoria": (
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
            f"{numero_relacao}/"
            f"{len(equivalencias)} | "
            f"{codigo_origem} x "
            f"{codigo_destino} | "
            f"anos={qtd_comparacoes} | "
            f"{sugestao}"
        )

    sugeridas_uniao = [
        row
        for row in dossie
        if row[
            "sugestao_auditoria"
        ]
        in {
            "sugerir_unir_series_com_deduplicacao",
            "sugerir_unir_com_regra_de_precedencia",
        }
    ]

    sugeridas_rejeicao = [
        row
        for row in dossie
        if row[
            "sugestao_auditoria"
        ]
        == "sugerir_nao_unir_series"
    ]

    sugeridas_revisao = [
        row
        for row in dossie
        if row
        not in sugeridas_uniao
        and row
        not in sugeridas_rejeicao
    ]

    campos_comparacoes = [
        "id_relacao",
        "codigo_origem",
        "codigo_destino",
        "ano_anuario",
        "qtd_linhas_origem",
        "qtd_linhas_destino",
        "qtd_colunas_origem",
        "qtd_colunas_destino",
        "qtd_colunas_pareadas",
        "cobertura_colunas",
        "media_similaridade_header",
        "media_sobreposicao_valores",
        "media_score_pareamento",
        "jaccard_linhas_mapeadas",
        "contencao_linhas_mapeadas",
        "jaccard_dimensoes",
        "contencao_dimensoes",
        "qtd_pareamentos_por_valor_sem_nome",
        "classificacao_ano",
        "header_origem_json",
        "header_destino_json",
        "top_valores_origem_json",
        "top_valores_destino_json",
        "status_decisao",
    ]

    campos_pareamentos = [
        "id_relacao",
        "ano_anuario",
        "ordem_pareamento",
        "coluna_origem",
        "tipo_origem",
        "coluna_destino",
        "tipo_destino",
        "score_pareamento",
        "similaridade_header",
        "sobreposicao_valores",
        "compatibilidade_tipo",
        "similaridade_posicao",
        "fl_pareamento_por_valor_sem_nome",
    ]

    campos_dossie = [
        "id_relacao",
        "codigo_origem",
        "id_episodio_origem",
        "id_serie_provisoria_origem",
        "codigo_destino",
        "id_episodio_destino",
        "id_serie_provisoria_destino",
        "anos_sobrepostos",
        "qtd_anos_sobrepostos",
        "qtd_comparacoes_realizadas",
        "qtd_duplicatas_ou_equivalencias_fortes",
        "qtd_anos_com_valores_revisados",
        "qtd_equivalencias_provaveis",
        "qtd_series_distintas",
        "qtd_inconclusivos",
        "fl_colunas_possivelmente_trocadas",
        "classificacoes_json",
        "sugestao_auditoria",
        "confianca_sugestao",
        "motivo_sugestao",
        "status_decisao",
    ]

    escrever_csv_atomico(
        ARQ_COMPARACOES_ANO,
        comparacoes_ano,
        campos_comparacoes,
    )

    escrever_csv_atomico(
        ARQ_PAREAMENTOS,
        pareamentos_saida,
        campos_pareamentos,
    )

    escrever_csv_atomico(
        ARQ_DOSSIE,
        dossie,
        campos_dossie,
    )

    escrever_csv_atomico(
        ARQ_SUGERIDAS_UNIAO,
        sugeridas_uniao,
        campos_dossie,
    )

    escrever_csv_atomico(
        ARQ_SUGERIDAS_REVISAO,
        sugeridas_revisao,
        campos_dossie,
    )

    escrever_csv_atomico(
        ARQ_SUGERIDAS_REJEICAO,
        sugeridas_rejeicao,
        campos_dossie,
    )

    contagem_sugestoes = Counter(
        row["sugestao_auditoria"]
        for row in dossie
    )

    contagem_anos = Counter(
        row["classificacao_ano"]
        for row in comparacoes_ano
    )

    criterios = {
        "10_relacoes_auditadas": (
            len(dossie) == 10
        ),
        "39_comparacoes_de_anos_sobrepostos": (
            len(comparacoes_ano)
            == 39
        ),
        "todas_as_relacoes_sem_decisao_automatica": (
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
        "APROVADO_DOSSIE_DE_EQUIVALENCIAS_PARA_CURADORIA_FINAL_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_AUDITORIA_DAS_EQUIVALENCIAS_SOBREPOSTAS_SECAO_02"
    )

    resumo = [{
        "qtd_relacoes_auditadas": str(
            len(dossie)
        ),
        "qtd_comparacoes_anos": str(
            len(comparacoes_ano)
        ),
        "qtd_sugeridas_uniao": str(
            len(sugeridas_uniao)
        ),
        "qtd_sugeridas_revisao": str(
            len(sugeridas_revisao)
        ),
        "qtd_sugeridas_rejeicao": str(
            len(sugeridas_rejeicao)
        ),
        "sugestoes_json": json.dumps(
            dict(
                sorted(
                    contagem_sugestoes.items()
                )
            ),
            ensure_ascii=False,
        ),
        "classificacoes_anos_json": json.dumps(
            dict(
                sorted(
                    contagem_anos.items()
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
        "# Auditoria das Equivalências Sobrepostas — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Relações auditadas: "
            f"{len(dossie)}"
        ),
        (
            f"- Comparações de arquivos do mesmo ano: "
            f"{len(comparacoes_ano)}"
        ),
        (
            f"- Sugeridas para união: "
            f"{len(sugeridas_uniao)}"
        ),
        (
            f"- Revisão humana: "
            f"{len(sugeridas_revisao)}"
        ),
        (
            f"- Sugeridas para rejeição: "
            f"{len(sugeridas_rejeicao)}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "Os pares foram comparados dentro do mesmo ano "
            "de edição, evitando tratar coexistência como migração."
        ),
        (
            "A auditoria distingue duplicata normalizada, "
            "equivalência forte, revisão de valores e séries distintas."
        ),
        (
            "Pareamentos guiados pelos valores permitem detectar "
            "colunas renomeadas ou possivelmente trocadas."
        ),
        (
            "Nenhuma série foi unida automaticamente."
        ),
        (
            "Nenhum arquivo bruto ou tratado foi alterado."
        ),
        "",
        "## Sugestões por relação",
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
        "## Classificações por ano",
        "",
    ])

    for nome, quantidade in sorted(
        contagem_anos.items()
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
        "BLOCO 02H-E-D — AUDITORIA DAS EQUIVALÊNCIAS SOBREPOSTAS",
        "=" * 96,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Relações auditadas: {len(dossie)}",
        f"Comparações de anos: {len(comparacoes_ano)}",
        f"Sugeridas para união: {len(sugeridas_uniao)}",
        f"Revisão humana: {len(sugeridas_revisao)}",
        f"Sugeridas para rejeição: {len(sugeridas_rejeicao)}",
        f"Erros: {len(erros)}",
        "",
    ]

    comparacoes_por_relacao: dict[
        str,
        list[dict[str, str]],
    ] = {}

    for row in comparacoes_ano:
        comparacoes_por_relacao.setdefault(
            row["id_relacao"],
            [],
        ).append(row)

    for row in dossie:
        relatorio.extend([
            "=" * 96,
            (
                f"{row['id_relacao']} | "
                f"{row['codigo_origem']} "
                f"x {row['codigo_destino']}"
            ),
            (
                f"Séries provisórias: "
                f"{row['id_serie_provisoria_origem']} "
                f"x {row['id_serie_provisoria_destino']}"
            ),
            (
                f"Anos sobrepostos: "
                f"{row['anos_sobrepostos']}"
            ),
            (
                f"Sugestão: "
                f"{row['sugestao_auditoria']} | "
                f"Confiança: {row['confianca_sugestao']}"
            ),
            (
                f"Motivo: {row['motivo_sugestao']}"
            ),
            (
                f"Colunas possivelmente trocadas: "
                f"{row['fl_colunas_possivelmente_trocadas']}"
            ),
            "",
            "Comparações anuais:",
        ])

        for comparacao in (
            comparacoes_por_relacao.get(
                row["id_relacao"],
                [],
            )
        ):
            relatorio.extend([
                (
                    f"  {comparacao['ano_anuario']} | "
                    f"{comparacao['classificacao_ano']}"
                ),
                (
                    f"    linhas: "
                    f"{comparacao['qtd_linhas_origem']} x "
                    f"{comparacao['qtd_linhas_destino']}"
                ),
                (
                    f"    cobertura colunas: "
                    f"{comparacao['cobertura_colunas']} | "
                    f"header: "
                    f"{comparacao['media_similaridade_header']} | "
                    f"valores: "
                    f"{comparacao['media_sobreposicao_valores']}"
                ),
                (
                    f"    jaccard linhas: "
                    f"{comparacao['jaccard_linhas_mapeadas']} | "
                    f"contenção linhas: "
                    f"{comparacao['contencao_linhas_mapeadas']}"
                ),
                (
                    f"    jaccard dimensões: "
                    f"{comparacao['jaccard_dimensoes']} | "
                    f"contenção dimensões: "
                    f"{comparacao['contencao_dimensoes']}"
                ),
                (
                    f"    pareamentos por valor sem nome: "
                    f"{comparacao['qtd_pareamentos_por_valor_sem_nome']}"
                ),
                (
                    f"    cabeçalho origem: "
                    f"{comparacao['header_origem_json']}"
                ),
                (
                    f"    cabeçalho destino: "
                    f"{comparacao['header_destino_json']}"
                ),
            ])

        relatorio.append("")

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
            f"relacoes={len(dossie)} | "
            f"comparacoes_anos={len(comparacoes_ano)} | "
            f"uniao={len(sugeridas_uniao)} | "
            f"revisao={len(sugeridas_revisao)} | "
            f"rejeicao={len(sugeridas_rejeicao)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Auditoria das equivalencias concluida."
    )
    print(
        f"[OK] Relacoes auditadas: "
        f"{len(dossie)}"
    )
    print(
        f"[OK] Comparacoes de anos: "
        f"{len(comparacoes_ano)}"
    )
    print(
        f"[OK] Sugeridas para uniao: "
        f"{len(sugeridas_uniao)}"
    )
    print(
        f"[OK] Revisao humana: "
        f"{len(sugeridas_revisao)}"
    )
    print(
        f"[OK] Sugeridas para rejeicao: "
        f"{len(sugeridas_rejeicao)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Dossie: {ARQ_DOSSIE}"
    )
    print(
        f"[OK] Comparacoes por ano: "
        f"{ARQ_COMPARACOES_ANO}"
    )
    print(
        f"[OK] Pareamentos: "
        f"{ARQ_PAREAMENTOS}"
    )
    print(
        f"[OK] Relatorio: "
        f"{ARQ_RELATORIO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )


if __name__ == "__main__":
    main()
