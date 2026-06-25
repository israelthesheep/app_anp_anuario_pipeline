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

ARQ_HISTORICO = (
    CATALOGO_DIR
    / "anp_anuario_historico_observacoes_piloto_secao_01.csv"
)

ARQ_DUPLICIDADES = (
    CATALOGO_DIR
    / "anp_anuario_duplicidades_internas_detalhe_piloto_secao_01.csv"
)

ARQ_DICIONARIO = (
    CATALOGO_DIR
    / "anp_anuario_dicionario_semantico_secao_01.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_tratado_piloto_secao_01.csv"
)

ARQ_ESTRUTURA = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_secao_01_aprovado.csv"
)

ARQ_CONTEXTO_DUPLICIDADES = (
    CATALOGO_DIR
    / "anp_anuario_contexto_duplicidades_internas_piloto_secao_01.csv"
)

ARQ_VARIANTES = (
    CATALOGO_DIR
    / "anp_anuario_variantes_dimensionais_candidatas_piloto_secao_01.csv"
)

ARQ_SOBREPOSICAO = (
    CATALOGO_DIR
    / "anp_anuario_sobreposicao_normalizacao_conservadora_2024_2025_secao_01.csv"
)

ARQ_COLISOES = (
    CATALOGO_DIR
    / "anp_anuario_colisoes_normalizacao_conservadora_piloto_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_diagnostico_dimensional_piloto_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_c_diagnostico_dimensional_secao_01.log"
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


def normalizar_dimensao(
    valor: str,
) -> str:
    valor = limpar(valor)
    valor = remover_nota(valor)
    valor = sem_acentos(valor)
    valor = valor.casefold()

    valor = re.sub(
        r"[^a-z0-9]+",
        " ",
        valor,
    )

    valor = re.sub(
        r"\s+",
        " ",
        valor,
    )

    return valor.strip()


def classificar_variacao(
    originais: list[str],
) -> str:
    if any(
        remover_nota(valor) != limpar(valor)
        for valor in originais
    ):
        return "sufixo_nota"

    caixa = {
        limpar(valor).casefold()
        for valor in originais
    }

    if len(caixa) == 1:
        return "variacao_caixa"

    acentos = {
        sem_acentos(
            limpar(valor).casefold()
        )
        for valor in originais
    }

    if len(acentos) == 1:
        return "variacao_acentuacao"

    pontuacao = {
        re.sub(
            r"[^a-z0-9]+",
            " ",
            sem_acentos(
                limpar(valor).casefold()
            ),
        ).strip()
        for valor in originais
    }

    if len(pontuacao) == 1:
        return "variacao_pontuacao_hifen"

    return "variacao_mista"


def mapear_linha_raw(
    row: list[str],
    posicoes: dict[str, int],
) -> dict[str, str]:
    resultado = {}

    for canonica, posicao in sorted(
        posicoes.items(),
        key=lambda item: item[1],
    ):
        resultado[canonica] = (
            limpar(row[posicao - 1])
            if (
                posicao > 0
                and posicao <= len(row)
            )
            else ""
        )

    return resultado


def ler_raw(
    caminho: Path,
    encoding: str,
) -> dict[int, list[str]]:
    linhas = {}

    with caminho.open(
        "r",
        encoding=encoding,
        errors="strict",
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=";",
        )

        for numero, row in enumerate(
            reader,
            start=1,
        ):
            linhas[numero] = row

    return linhas


def chave_json(
    valores: dict[str, str],
) -> str:
    return json.dumps(
        valores,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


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
        ARQ_HISTORICO,
        ARQ_DUPLICIDADES,
        ARQ_DICIONARIO,
        ARQ_INVENTARIO,
        ARQ_ESTRUTURA,
        ARQ_MAPA,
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

    historico = ler_csv_catalogo(
        ARQ_HISTORICO
    )

    duplicidades = ler_csv_catalogo(
        ARQ_DUPLICIDADES
    )

    dicionario = ler_csv_catalogo(
        ARQ_DICIONARIO
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    estrutura = ler_csv_catalogo(
        ARQ_ESTRUTURA
    )

    mapa = ler_csv_catalogo(
        ARQ_MAPA
    )

    erros = []

    historico_por_registro = {
        limpar(row.get("id_registro")): row
        for row in historico
        if limpar(row.get("id_registro"))
    }

    estrutura_por_recurso = {
        limpar(row.get("id_recurso")): row
        for row in estrutura
        if limpar(row.get("id_recurso"))
    }

    mapa_por_recurso: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in mapa:
        mapa_por_recurso[
            limpar(row.get("id_recurso"))
        ].append(row)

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

    raw_cache: dict[
        tuple[str, str],
        dict[int, list[str]],
    ] = {}

    contexto_duplicidades = []

    for duplicidade in duplicidades:
        try:
            ids_registro = json.loads(
                limpar(
                    duplicidade.get(
                        "ids_registro_json"
                    )
                )
                or "[]"
            )
        except Exception:
            ids_registro = []

        for id_registro in ids_registro:
            historico_row = (
                historico_por_registro.get(
                    limpar(id_registro)
                )
            )

            if historico_row is None:
                erros.append(
                    f"historico_ausente:"
                    f"{id_registro}"
                )
                continue

            id_recurso = limpar(
                historico_row.get(
                    "id_recurso"
                )
            )

            estrutura_row = (
                estrutura_por_recurso.get(
                    id_recurso,
                    {},
                )
            )

            encoding = limpar(
                estrutura_row.get(
                    "encoding_detectado"
                )
            )

            caminho_relativo = limpar(
                historico_row.get(
                    "arquivo_origem"
                )
            )

            caminho = (
                DATASET_DIR
                / Path(caminho_relativo)
            )

            chave_cache = (
                str(caminho),
                encoding,
            )

            if chave_cache not in raw_cache:
                try:
                    raw_cache[
                        chave_cache
                    ] = ler_raw(
                        caminho,
                        encoding,
                    )
                except Exception as exc:
                    erros.append(
                        f"erro_leitura_raw:"
                        f"{caminho_relativo}:"
                        f"{type(exc).__name__}:"
                        f"{exc}"
                    )
                    continue

            linhas_raw = raw_cache[
                chave_cache
            ]

            posicoes = {
                limpar(
                    row.get(
                        "nome_canonico_candidato"
                    )
                ): inteiro(
                    row.get("posicao_origem")
                )
                for row in mapa_por_recurso.get(
                    id_recurso,
                    [],
                )
            }

            linha_alvo = inteiro(
                historico_row.get(
                    "registro_logico_origem"
                )
            )

            for deslocamento in range(
                -3,
                4,
            ):
                numero_linha = (
                    linha_alvo
                    + deslocamento
                )

                raw_row = linhas_raw.get(
                    numero_linha
                )

                if raw_row is None:
                    continue

                if deslocamento == 0:
                    posicao_contexto = (
                        "duplicidade"
                    )
                elif deslocamento < 0:
                    posicao_contexto = (
                        "antes"
                    )
                else:
                    posicao_contexto = (
                        "depois"
                    )

                contexto_duplicidades.append({
                    "codigo_recurso": limpar(
                        duplicidade.get(
                            "codigo_recurso"
                        )
                    ),
                    "id_chave_observacao": limpar(
                        duplicidade.get(
                            "id_chave_observacao"
                        )
                    ),
                    "ano_anuario": limpar(
                        duplicidade.get(
                            "ano_anuario"
                        )
                    ),
                    "classificacao_duplicidade": limpar(
                        duplicidade.get(
                            "classificacao_duplicidade"
                        )
                    ),
                    "id_registro_alvo": limpar(
                        id_registro
                    ),
                    "arquivo_origem": (
                        caminho_relativo
                    ),
                    "linha_alvo": str(
                        linha_alvo
                    ),
                    "numero_linha_contexto": str(
                        numero_linha
                    ),
                    "deslocamento": str(
                        deslocamento
                    ),
                    "posicao_contexto": (
                        posicao_contexto
                    ),
                    "linha_mapeada_json": (
                        json.dumps(
                            mapear_linha_raw(
                                raw_row,
                                posicoes,
                            ),
                            ensure_ascii=False,
                        )
                    ),
                    "linha_original_json": (
                        json.dumps(
                            raw_row,
                            ensure_ascii=False,
                        )
                    ),
                })

    variantes_agregadas: dict[
        tuple[str, str],
        dict[str, object],
    ] = {}

    chaves_raw_por_serie_edicao: dict[
        str,
        dict[str, set[str]],
    ] = defaultdict(
        lambda: defaultdict(set)
    )

    chaves_norm_por_serie_edicao: dict[
        str,
        dict[str, set[str]],
    ] = defaultdict(
        lambda: defaultdict(set)
    )

    colisoes_agregadas: dict[
        tuple[str, str, str],
        dict[str, object],
    ] = {}

    total_linhas_tratadas = 0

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

        medida = (
            medidas[0]
            if len(medidas) == 1
            else ""
        )

        if not caminho.exists():
            erros.append(
                f"tratado_ausente:"
                f"{caminho_relativo}"
            )
            continue

        try:
            registros = ler_csv_tratado(
                caminho
            )
        except Exception as exc:
            erros.append(
                f"erro_leitura_tratado:"
                f"{codigo}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )
            continue

        total_linhas_tratadas += len(
            registros
        )

        for row in registros:
            edicao = limpar(
                row.get("ano_anuario")
            )

            for dimensao in dimensoes:
                original = limpar(
                    row.get(dimensao)
                )

                if original == "":
                    continue

                normalizado = (
                    normalizar_dimensao(
                        original
                    )
                )

                chave_variante = (
                    dimensao,
                    normalizado,
                )

                if (
                    chave_variante
                    not in variantes_agregadas
                ):
                    variantes_agregadas[
                        chave_variante
                    ] = {
                        "originais": Counter(),
                        "series": set(),
                        "edicoes": set(),
                        "registros": 0,
                    }

                grupo = variantes_agregadas[
                    chave_variante
                ]

                grupo["originais"][
                    original
                ] += 1

                grupo["series"].add(
                    codigo
                )

                grupo["edicoes"].add(
                    edicao
                )

                grupo["registros"] += 1

            chave_raw = {
                dimensao: limpar(
                    row.get(dimensao)
                )
                for dimensao in dimensoes
            }

            chave_raw["ano"] = limpar(
                row.get("ano")
            )

            chave_norm = {
                dimensao: (
                    normalizar_dimensao(
                        row.get(
                            dimensao,
                            "",
                        )
                    )
                )
                for dimensao in dimensoes
            }

            chave_norm["ano"] = limpar(
                row.get("ano")
            )

            chave_raw_texto = chave_json(
                chave_raw
            )

            chave_norm_texto = chave_json(
                chave_norm
            )

            chaves_raw_por_serie_edicao[
                codigo
            ][edicao].add(
                chave_raw_texto
            )

            chaves_norm_por_serie_edicao[
                codigo
            ][edicao].add(
                chave_norm_texto
            )

            chave_colisao = (
                codigo,
                edicao,
                chave_norm_texto,
            )

            if (
                chave_colisao
                not in colisoes_agregadas
            ):
                colisoes_agregadas[
                    chave_colisao
                ] = {
                    "chaves_raw": set(),
                    "valores": set(),
                    "ids_registro": set(),
                }

            colisao = colisoes_agregadas[
                chave_colisao
            ]

            colisao["chaves_raw"].add(
                chave_raw_texto
            )

            colisao["valores"].add(
                limpar(
                    row.get(medida)
                )
            )

            colisao["ids_registro"].add(
                limpar(
                    row.get("id_registro")
                )
            )

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(inventario)} | "
            f"{codigo} | "
            f"linhas={len(registros)}"
        )

    variantes_saida = []

    for (
        nome_dimensao,
        valor_normalizado,
    ), grupo in sorted(
        variantes_agregadas.items()
    ):
        originais_counter = grupo[
            "originais"
        ]

        originais = sorted(
            originais_counter
        )

        if len(originais) <= 1:
            continue

        variantes_saida.append({
            "nome_dimensao": (
                nome_dimensao
            ),
            "valor_normalizado_candidato": (
                valor_normalizado
            ),
            "qtd_variantes_originais": str(
                len(originais)
            ),
            "variantes_originais_json": (
                json.dumps(
                    originais,
                    ensure_ascii=False,
                )
            ),
            "frequencia_por_variante_json": (
                json.dumps(
                    dict(
                        sorted(
                            originais_counter.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "qtd_registros": str(
                grupo["registros"]
            ),
            "series_afetadas": "|".join(
                sorted(
                    grupo["series"]
                )
            ),
            "edicoes_afetadas": "|".join(
                sorted(
                    grupo["edicoes"],
                    key=inteiro,
                )
            ),
            "classificacao_variacao": (
                classificar_variacao(
                    originais
                )
            ),
            "regra_proposta": (
                "normalizacao_conservadora_"
                "candidata"
            ),
            "status_aplicacao": (
                "nao_aplicada"
            ),
        })

    sobreposicao_saida = []

    codigos = sorted(
        dicionario_por_serie
    )

    for codigo in codigos:
        raw_2024 = (
            chaves_raw_por_serie_edicao[
                codigo
            ].get("2024", set())
        )

        raw_2025 = (
            chaves_raw_por_serie_edicao[
                codigo
            ].get("2025", set())
        )

        norm_2024 = (
            chaves_norm_por_serie_edicao[
                codigo
            ].get("2024", set())
        )

        norm_2025 = (
            chaves_norm_por_serie_edicao[
                codigo
            ].get("2025", set())
        )

        inter_raw = raw_2024 & raw_2025
        inter_norm = norm_2024 & norm_2025

        sobreposicao_saida.append({
            "codigo_recurso": codigo,
            "qtd_chaves_raw_2024": str(
                len(raw_2024)
            ),
            "qtd_chaves_raw_2025": str(
                len(raw_2025)
            ),
            "qtd_sobrepostas_raw": str(
                len(inter_raw)
            ),
            "taxa_raw_sobre_2024": (
                percentual(
                    len(inter_raw),
                    len(raw_2024),
                )
            ),
            "taxa_raw_sobre_2025": (
                percentual(
                    len(inter_raw),
                    len(raw_2025),
                )
            ),
            "qtd_chaves_normalizadas_2024": str(
                len(norm_2024)
            ),
            "qtd_chaves_normalizadas_2025": str(
                len(norm_2025)
            ),
            "qtd_sobrepostas_normalizadas": str(
                len(inter_norm)
            ),
            "taxa_normalizada_sobre_2024": (
                percentual(
                    len(inter_norm),
                    len(norm_2024),
                )
            ),
            "taxa_normalizada_sobre_2025": (
                percentual(
                    len(inter_norm),
                    len(norm_2025),
                )
            ),
            "ganho_absoluto_sobreposicao": str(
                len(inter_norm)
                - len(inter_raw)
            ),
        })

    colisoes_saida = []

    for (
        codigo,
        edicao,
        chave_normalizada,
    ), grupo in sorted(
        colisoes_agregadas.items()
    ):
        chaves_raw = sorted(
            grupo["chaves_raw"]
        )

        if len(chaves_raw) <= 1:
            continue

        colisoes_saida.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "chave_normalizada_json": (
                chave_normalizada
            ),
            "qtd_chaves_raw_distintas": str(
                len(chaves_raw)
            ),
            "chaves_raw_json": (
                json.dumps(
                    chaves_raw,
                    ensure_ascii=False,
                )
            ),
            "qtd_valores_distintos": str(
                len(grupo["valores"])
            ),
            "valores_distintos_json": (
                json.dumps(
                    sorted(
                        grupo["valores"]
                    ),
                    ensure_ascii=False,
                )
            ),
            "qtd_registros": str(
                len(
                    grupo["ids_registro"]
                )
            ),
            "ids_registro_json": (
                json.dumps(
                    sorted(
                        grupo["ids_registro"]
                    ),
                    ensure_ascii=False,
                )
            ),
            "classificacao": (
                "colisao_candidata_"
                "normalizacao"
            ),
            "status": (
                "nao_mesclar_automaticamente"
            ),
        })

    campos_contexto = [
        "codigo_recurso",
        "id_chave_observacao",
        "ano_anuario",
        "classificacao_duplicidade",
        "id_registro_alvo",
        "arquivo_origem",
        "linha_alvo",
        "numero_linha_contexto",
        "deslocamento",
        "posicao_contexto",
        "linha_mapeada_json",
        "linha_original_json",
    ]

    campos_variantes = [
        "nome_dimensao",
        "valor_normalizado_candidato",
        "qtd_variantes_originais",
        "variantes_originais_json",
        "frequencia_por_variante_json",
        "qtd_registros",
        "series_afetadas",
        "edicoes_afetadas",
        "classificacao_variacao",
        "regra_proposta",
        "status_aplicacao",
    ]

    campos_sobreposicao = [
        "codigo_recurso",
        "qtd_chaves_raw_2024",
        "qtd_chaves_raw_2025",
        "qtd_sobrepostas_raw",
        "taxa_raw_sobre_2024",
        "taxa_raw_sobre_2025",
        "qtd_chaves_normalizadas_2024",
        "qtd_chaves_normalizadas_2025",
        "qtd_sobrepostas_normalizadas",
        "taxa_normalizada_sobre_2024",
        "taxa_normalizada_sobre_2025",
        "ganho_absoluto_sobreposicao",
    ]

    campos_colisoes = [
        "codigo_recurso",
        "ano_anuario",
        "chave_normalizada_json",
        "qtd_chaves_raw_distintas",
        "chaves_raw_json",
        "qtd_valores_distintos",
        "valores_distintos_json",
        "qtd_registros",
        "ids_registro_json",
        "classificacao",
        "status",
    ]

    escrever_csv_atomico(
        ARQ_CONTEXTO_DUPLICIDADES,
        contexto_duplicidades,
        campos_contexto,
    )

    escrever_csv_atomico(
        ARQ_VARIANTES,
        variantes_saida,
        campos_variantes,
    )

    escrever_csv_atomico(
        ARQ_SOBREPOSICAO,
        sobreposicao_saida,
        campos_sobreposicao,
    )

    escrever_csv_atomico(
        ARQ_COLISOES,
        colisoes_saida,
        campos_colisoes,
    )

    chaves_duplicadas = {
        (
            limpar(
                row.get("codigo_recurso")
            ),
            limpar(
                row.get(
                    "id_chave_observacao"
                )
            ),
        )
        for row in duplicidades
    }

    duplicidades_por_serie = Counter(
        limpar(
            row.get("codigo_recurso")
        )
        for row in duplicidades
    )

    ganho_total = sum(
        inteiro(
            row.get(
                "ganho_absoluto_sobreposicao"
            )
        )
        for row in sobreposicao_saida
    )

    criterios = {
        "38299_linhas_tratadas": (
            total_linhas_tratadas
            == 38299
        ),
        "21_chaves_duplicadas": (
            len(chaves_duplicadas)
            == 21
        ),
        "30_ocorrencias_duplicidade": (
            len(duplicidades) == 30
        ),
        "oito_series_comparadas": (
            len(sobreposicao_saida)
            == 8
        ),
        "contexto_duplicidades_gerado": (
            len(contexto_duplicidades)
            > 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_PROPOSTA_DE_HARMONIZACAO"
        if all(criterios.values())
        else "REVISAR_DIAGNOSTICO"
    )

    linhas = []
    linhas.append(
        "# Diagnóstico Dimensional — Piloto da Seção 1"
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
        f"- Linhas tratadas analisadas: "
        f"{total_linhas_tratadas}"
    )
    linhas.append(
        f"- Chaves com duplicidade interna: "
        f"{len(chaves_duplicadas)}"
    )
    linhas.append(
        f"- Ocorrências de duplicidade por edição: "
        f"{len(duplicidades)}"
    )
    linhas.append(
        f"- Linhas de contexto extraídas: "
        f"{len(contexto_duplicidades)}"
    )
    linhas.append(
        f"- Grupos candidatos de variantes: "
        f"{len(variantes_saida)}"
    )
    linhas.append(
        f"- Colisões candidatas da normalização: "
        f"{len(colisoes_saida)}"
    )
    linhas.append(
        f"- Ganho total de sobreposição "
        f"2024–2025: {ganho_total}"
    )
    linhas.append("")
    linhas.append(
        "## Duplicidades por série"
    )
    linhas.append("")

    for codigo, quantidade in sorted(
        duplicidades_por_serie.items()
    ):
        linhas.append(
            f"- {codigo}: "
            f"{quantidade} ocorrências por edição"
        )

    linhas.append("")
    linhas.append(
        "## Sobreposição 2024–2025"
    )
    linhas.append("")

    for row in sobreposicao_saida:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"bruta: {row['qtd_sobrepostas_raw']} | "
            f"normalizada: "
            f"{row['qtd_sobrepostas_normalizadas']} | "
            f"ganho: "
            f"{row['ganho_absoluto_sobreposicao']}"
        )

    linhas.append("")
    linhas.append("## Regras")
    linhas.append("")
    linhas.append(
        "A normalização é apenas candidata e não foi "
        "aplicada aos arquivos tratados."
    )
    linhas.append(
        "Foram tratados somente caixa, acentuação, "
        "espaços, pontuação, hífen e sufixos numéricos "
        "de nota."
    )
    linhas.append(
        "Valores genéricos como `Outros` não foram "
        "mesclados entre contextos distintos."
    )
    linhas.append(
        "Colisões produzidas pela normalização foram "
        "separadas para revisão."
    )
    linhas.append(
        "Nenhum arquivo bruto ou tratado foi alterado."
    )
    linhas.append("")

    if erros:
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
            f"linhas={total_linhas_tratadas} | "
            f"chaves_duplicadas={len(chaves_duplicadas)} | "
            f"ocorrencias={len(duplicidades)} | "
            f"contexto={len(contexto_duplicidades)} | "
            f"variantes={len(variantes_saida)} | "
            f"colisoes={len(colisoes_saida)} | "
            f"ganho_sobreposicao={ganho_total} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico dimensional concluido."
    )
    print(
        f"[OK] Linhas tratadas: "
        f"{total_linhas_tratadas}"
    )
    print(
        f"[OK] Chaves duplicadas: "
        f"{len(chaves_duplicadas)}"
    )
    print(
        f"[OK] Ocorrencias de duplicidade: "
        f"{len(duplicidades)}"
    )
    print(
        f"[OK] Linhas de contexto: "
        f"{len(contexto_duplicidades)}"
    )
    print(
        f"[OK] Grupos de variantes: "
        f"{len(variantes_saida)}"
    )
    print(
        f"[OK] Colisoes candidatas: "
        f"{len(colisoes_saida)}"
    )
    print(
        f"[OK] Ganho de sobreposicao: "
        f"{ganho_total}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Contexto: "
        f"{ARQ_CONTEXTO_DUPLICIDADES}"
    )
    print(
        f"[OK] Variantes: "
        f"{ARQ_VARIANTES}"
    )
    print(
        f"[OK] Sobreposicao: "
        f"{ARQ_SOBREPOSICAO}"
    )
    print(
        f"[OK] Colisoes: "
        f"{ARQ_COLISOES}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
