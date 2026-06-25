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

ARQ_MAPA_PROPOSTO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_harmonizacao_dimensional_proposto_secao_01.csv"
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

ARQ_MAPA_APROVADO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_harmonizacao_dimensional_aprovado_secao_01.csv"
)

ARQ_DETALHE = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_segmentos_fonte_duplicidades_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_segmentos_fonte_duplicidades_secao_01.csv"
)

ARQ_ESTABILIDADE = (
    CATALOGO_DIR
    / "anp_anuario_estabilidade_ancoras_duplicidades_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_segmentos_fonte_duplicidades_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_d_b_segmentos_fonte_duplicidades_secao_01.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

GENERICO = {
    "",
    "outro",
    "outros",
    "total",
    "totais",
    "mundo",
    "total mundial",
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


def chave_json(
    valores: dict[str, str],
) -> str:
    return json.dumps(
        valores,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def localizar_ancora(
    registros: list[dict[str, str]],
    indice_inicio: int,
    direcao: int,
    regioes_normalizadas: set[str],
    limite: int = 100,
) -> dict[str, str]:
    indice = indice_inicio + direcao
    passos = 0

    while (
        0 <= indice < len(registros)
        and passos < limite
    ):
        row = registros[indice]

        pais = limpar(
            row.get("pais")
        )

        pais_norm = normalizar(
            pais
        )

        if (
            pais_norm not in GENERICO
            and pais_norm
            not in regioes_normalizadas
        ):
            return {
                "pais": pais,
                "pais_normalizado": (
                    pais_norm
                ),
                "linha": limpar(
                    row.get(
                        "registro_logico_origem"
                    )
                ),
                "ano": limpar(
                    row.get("ano")
                ),
                "distancia": str(
                    abs(
                        indice
                        - indice_inicio
                    )
                ),
            }

        indice += direcao
        passos += 1

    return {
        "pais": "",
        "pais_normalizado": "",
        "linha": "",
        "ano": "",
        "distancia": "",
    }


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
        ARQ_MAPA_PROPOSTO,
        ARQ_DUPLICIDADES,
        ARQ_DICIONARIO,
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

    mapa_proposto = ler_csv_catalogo(
        ARQ_MAPA_PROPOSTO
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

    dicionario_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dicionario:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        dicionario_por_serie[
            codigo
        ].append(row)

    for grupo in dicionario_por_serie.values():
        grupo.sort(
            key=lambda row: inteiro(
                row.get("ordem_canonica")
            )
        )

    registros_por_recurso: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    registro_por_id: dict[
        str,
        dict[str, str],
    ] = {}

    indice_por_id: dict[
        str,
        int,
    ] = {}

    regioes_2025: dict[
        str,
        set[str],
    ] = defaultdict(set)

    pais_regiao_2025: dict[
        str,
        dict[str, Counter],
    ] = defaultdict(
        lambda: defaultdict(Counter)
    )

    total_linhas = 0
    erros = []

    for indice_arquivo, item in enumerate(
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

        if not caminho.exists():
            erros.append(
                f"arquivo_ausente:"
                f"{caminho_relativo}"
            )
            continue

        try:
            registros = ler_csv_tratado(
                caminho
            )

        except Exception as exc:
            erros.append(
                f"erro_leitura:"
                f"{codigo}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )
            continue

        total_linhas += len(
            registros
        )

        for row in registros:
            row["_codigo_recurso"] = (
                codigo
            )

            id_recurso = limpar(
                row.get("id_recurso")
            )

            registros_por_recurso[
                id_recurso
            ].append(row)

            id_registro = limpar(
                row.get("id_registro")
            )

            if id_registro:
                registro_por_id[
                    id_registro
                ] = row

            if (
                limpar(
                    row.get("ano_anuario")
                )
                == "2025"
            ):
                regiao = limpar(
                    row.get(
                        "regiao_geografica"
                    )
                )

                pais = limpar(
                    row.get("pais")
                )

                regiao_norm = normalizar(
                    regiao
                )

                pais_norm = normalizar(
                    pais
                )

                if regiao_norm:
                    regioes_2025[
                        codigo
                    ].add(
                        regiao_norm
                    )

                if (
                    regiao_norm
                    and pais_norm
                    and pais_norm
                    not in GENERICO
                ):
                    pais_regiao_2025[
                        codigo
                    ][pais_norm][
                        regiao
                    ] += 1

        print(
            f"[PROGRESSO] "
            f"{indice_arquivo}/"
            f"{len(inventario)} | "
            f"{codigo} | "
            f"linhas={len(registros)}"
        )

    for id_recurso, registros in (
        registros_por_recurso.items()
    ):
        registros.sort(
            key=lambda row: inteiro(
                row.get(
                    "registro_logico_origem"
                )
            )
        )

        for indice, row in enumerate(
            registros
        ):
            id_registro = limpar(
                row.get("id_registro")
            )

            if id_registro:
                indice_por_id[
                    id_registro
                ] = indice

    mapa_aprovado = []

    for row in mapa_proposto:
        mapa_aprovado.append({
            **row,
            "status_aprovacao": (
                "aprovado_para_"
                "harmonizacao_controlada"
            ),
            "fl_aplicar_no_bruto": "0",
            "fl_preservar_valor_original": (
                "1"
            ),
            "data_aprovacao_utc": (
                agora_utc()
            ),
        })

    detalhe_saida = []
    resumo_saida = []

    estabilidade_agregada: dict[
        tuple[str, str, str],
        dict[str, object],
    ] = {}

    total_ocorrencias = 0
    total_registros = 0
    resolvidas_ancora = 0
    resolvidas_ordem = 0

    for duplicidade in duplicidades:
        codigo = limpar(
            duplicidade.get(
                "codigo_recurso"
            )
        )

        id_chave = limpar(
            duplicidade.get(
                "id_chave_observacao"
            )
        )

        edicao = limpar(
            duplicidade.get(
                "ano_anuario"
            )
        )

        try:
            ids = json.loads(
                limpar(
                    duplicidade.get(
                        "ids_registro_json"
                    )
                )
                or "[]"
            )

        except Exception:
            ids = []

        registros_grupo = []

        for id_registro in ids:
            id_registro = limpar(
                id_registro
            )

            row = registro_por_id.get(
                id_registro
            )

            if row is None:
                erros.append(
                    f"registro_nao_encontrado:"
                    f"{id_registro}"
                )
                continue

            registros_grupo.append(
                row
            )

        registros_grupo.sort(
            key=lambda row: inteiro(
                row.get(
                    "registro_logico_origem"
                )
            )
        )

        total_ocorrencias += 1
        total_registros += len(
            registros_grupo
        )

        segmentos_ancora = []
        chaves_ordem = []
        detalhes_grupo = []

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

        for ordem, row in enumerate(
            registros_grupo,
            start=1,
        ):
            id_registro = limpar(
                row.get("id_registro")
            )

            id_recurso = limpar(
                row.get("id_recurso")
            )

            registros_recurso = (
                registros_por_recurso.get(
                    id_recurso,
                    [],
                )
            )

            indice_atual = indice_por_id.get(
                id_registro,
                -1,
            )

            regioes = regioes_2025.get(
                codigo,
                set(),
            )

            ancora_anterior = localizar_ancora(
                registros_recurso,
                indice_atual,
                -1,
                regioes,
            )

            ancora_posterior = localizar_ancora(
                registros_recurso,
                indice_atual,
                1,
                regioes,
            )

            pais_ancora = (
                ancora_anterior[
                    "pais"
                ]
                or ancora_posterior[
                    "pais"
                ]
            )

            pais_ancora_norm = (
                ancora_anterior[
                    "pais_normalizado"
                ]
                or ancora_posterior[
                    "pais_normalizado"
                ]
            )

            regioes_referencia = (
                pais_regiao_2025[
                    codigo
                ].get(
                    pais_ancora_norm,
                    Counter(),
                )
            )

            regiao_referencia = ""

            if regioes_referencia:
                regiao_referencia = (
                    regioes_referencia
                    .most_common(1)[0][0]
                )

            segmento_ancora = (
                pais_ancora_norm
                if pais_ancora_norm
                else (
                    f"ocorrencia_{ordem}"
                )
            )

            chave_base = {
                dimensao: normalizar(
                    row.get(dimensao)
                )
                for dimensao in dimensoes
            }

            chave_base["ano"] = limpar(
                row.get("ano")
            )

            chave_ancora = {
                **chave_base,
                "segmento_fonte": (
                    segmento_ancora
                ),
            }

            chave_ordem = {
                **chave_base,
                "ordem_ocorrencia_fonte": (
                    str(ordem)
                ),
            }

            chave_ancora_json = chave_json(
                chave_ancora
            )

            chave_ordem_json = chave_json(
                chave_ordem
            )

            segmentos_ancora.append(
                segmento_ancora
            )

            chaves_ordem.append(
                chave_ordem_json
            )

            if (
                ancora_anterior["pais"]
                and ancora_posterior["pais"]
                and regiao_referencia
            ):
                confianca = "alta"

            elif (
                ancora_anterior["pais"]
                or ancora_posterior["pais"]
            ):
                confianca = "media"

            else:
                confianca = "baixa"

            detalhe = {
                "codigo_recurso": codigo,
                "id_chave_observacao_original": (
                    id_chave
                ),
                "ano_anuario": edicao,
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
                "ano_observacao": limpar(
                    row.get("ano")
                ),
                "pais_origem": limpar(
                    row.get("pais")
                ),
                "regiao_geografica_origem": (
                    limpar(
                        row.get(
                            "regiao_geografica"
                        )
                    )
                ),
                "ordem_ocorrencia_fonte": str(
                    ordem
                ),
                "pais_ancora_anterior": (
                    ancora_anterior["pais"]
                ),
                "linha_ancora_anterior": (
                    ancora_anterior["linha"]
                ),
                "distancia_ancora_anterior": (
                    ancora_anterior[
                        "distancia"
                    ]
                ),
                "pais_ancora_posterior": (
                    ancora_posterior["pais"]
                ),
                "linha_ancora_posterior": (
                    ancora_posterior["linha"]
                ),
                "distancia_ancora_posterior": (
                    ancora_posterior[
                        "distancia"
                    ]
                ),
                "pais_ancora_selecionado": (
                    pais_ancora
                ),
                "segmento_fonte_candidato": (
                    segmento_ancora
                ),
                "regiao_referencia_2025": (
                    regiao_referencia
                ),
                "confianca_ancora": (
                    confianca
                ),
                "chave_enriquecida_ancora_json": (
                    chave_ancora_json
                ),
                "chave_enriquecida_ordem_json": (
                    chave_ordem_json
                ),
                "status_resolucao_ancora": "",
                "status_resolucao_ordem": "",
            }

            detalhes_grupo.append(
                detalhe
            )

            chave_estabilidade = (
                codigo,
                id_chave,
                str(ordem),
            )

            if (
                chave_estabilidade
                not in estabilidade_agregada
            ):
                estabilidade_agregada[
                    chave_estabilidade
                ] = {
                    "edicoes": set(),
                    "ancoras": Counter(),
                    "regioes": Counter(),
                }

            estabilidade = (
                estabilidade_agregada[
                    chave_estabilidade
                ]
            )

            estabilidade["edicoes"].add(
                edicao
            )

            estabilidade["ancoras"][
                segmento_ancora
            ] += 1

            if regiao_referencia:
                estabilidade["regioes"][
                    regiao_referencia
                ] += 1

        ancora_resolve = (
            len(registros_grupo) > 1
            and len(set(segmentos_ancora))
            == len(registros_grupo)
        )

        ordem_resolve = (
            len(registros_grupo) > 1
            and len(set(chaves_ordem))
            == len(registros_grupo)
        )

        if ancora_resolve:
            resolvidas_ancora += 1

        if ordem_resolve:
            resolvidas_ordem += 1

        status_ancora = (
            "resolvida_por_segmento_ancora"
            if ancora_resolve
            else "nao_resolvida_por_ancora"
        )

        status_ordem = (
            "resolvida_por_ordem_fonte"
            if ordem_resolve
            else "nao_resolvida_por_ordem"
        )

        for detalhe in detalhes_grupo:
            detalhe[
                "status_resolucao_ancora"
            ] = status_ancora

            detalhe[
                "status_resolucao_ordem"
            ] = status_ordem

            detalhe_saida.append(
                detalhe
            )

        resumo_saida.append({
            "codigo_recurso": codigo,
            "id_chave_observacao_original": (
                id_chave
            ),
            "ano_anuario": edicao,
            "qtd_registros": str(
                len(registros_grupo)
            ),
            "segmentos_ancora_json": (
                json.dumps(
                    segmentos_ancora,
                    ensure_ascii=False,
                )
            ),
            "qtd_segmentos_ancora_distintos": str(
                len(
                    set(
                        segmentos_ancora
                    )
                )
            ),
            "fl_resolvida_por_ancora": (
                "1"
                if ancora_resolve
                else "0"
            ),
            "fl_resolvida_por_ordem_fonte": (
                "1"
                if ordem_resolve
                else "0"
            ),
            "decisao_modelagem_candidata": (
                "usar_segmento_ancora"
                if ancora_resolve
                else (
                    "usar_ordem_ocorrencia_"
                    "fonte_como_chave_tecnica"
                )
            ),
        })

    estabilidade_saida = []

    for (
        codigo,
        id_chave,
        ordem,
    ), grupo in sorted(
        estabilidade_agregada.items()
    ):
        ancora_principal = ""

        if grupo["ancoras"]:
            ancora_principal = (
                grupo["ancoras"]
                .most_common(1)[0][0]
            )

        regiao_principal = ""

        if grupo["regioes"]:
            regiao_principal = (
                grupo["regioes"]
                .most_common(1)[0][0]
            )

        estabilidade_saida.append({
            "codigo_recurso": codigo,
            "id_chave_observacao_original": (
                id_chave
            ),
            "ordem_ocorrencia_fonte": ordem,
            "edicoes_anuario": "|".join(
                sorted(
                    grupo["edicoes"],
                    key=inteiro,
                )
            ),
            "qtd_edicoes": str(
                len(
                    grupo["edicoes"]
                )
            ),
            "ancoras_observadas_json": (
                json.dumps(
                    dict(
                        sorted(
                            grupo[
                                "ancoras"
                            ].items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "ancora_principal": (
                ancora_principal
            ),
            "regioes_referencia_json": (
                json.dumps(
                    dict(
                        sorted(
                            grupo[
                                "regioes"
                            ].items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "regiao_referencia_principal": (
                regiao_principal
            ),
            "fl_ancora_estavel": (
                "1"
                if len(
                    grupo["ancoras"]
                )
                == 1
                else "0"
            ),
        })

    campos_mapa = list(
        mapa_proposto[0].keys()
    ) + [
        "status_aprovacao",
        "fl_aplicar_no_bruto",
        "fl_preservar_valor_original",
        "data_aprovacao_utc",
    ]

    campos_detalhe = [
        "codigo_recurso",
        "id_chave_observacao_original",
        "ano_anuario",
        "id_registro",
        "arquivo_origem",
        "registro_logico_origem",
        "ano_observacao",
        "pais_origem",
        "regiao_geografica_origem",
        "ordem_ocorrencia_fonte",
        "pais_ancora_anterior",
        "linha_ancora_anterior",
        "distancia_ancora_anterior",
        "pais_ancora_posterior",
        "linha_ancora_posterior",
        "distancia_ancora_posterior",
        "pais_ancora_selecionado",
        "segmento_fonte_candidato",
        "regiao_referencia_2025",
        "confianca_ancora",
        "chave_enriquecida_ancora_json",
        "chave_enriquecida_ordem_json",
        "status_resolucao_ancora",
        "status_resolucao_ordem",
    ]

    campos_resumo = [
        "codigo_recurso",
        "id_chave_observacao_original",
        "ano_anuario",
        "qtd_registros",
        "segmentos_ancora_json",
        "qtd_segmentos_ancora_distintos",
        "fl_resolvida_por_ancora",
        "fl_resolvida_por_ordem_fonte",
        "decisao_modelagem_candidata",
    ]

    campos_estabilidade = [
        "codigo_recurso",
        "id_chave_observacao_original",
        "ordem_ocorrencia_fonte",
        "edicoes_anuario",
        "qtd_edicoes",
        "ancoras_observadas_json",
        "ancora_principal",
        "regioes_referencia_json",
        "regiao_referencia_principal",
        "fl_ancora_estavel",
    ]

    escrever_csv_atomico(
        ARQ_MAPA_APROVADO,
        mapa_aprovado,
        campos_mapa,
    )

    escrever_csv_atomico(
        ARQ_DETALHE,
        detalhe_saida,
        campos_detalhe,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo_saida,
        campos_resumo,
    )

    escrever_csv_atomico(
        ARQ_ESTABILIDADE,
        estabilidade_saida,
        campos_estabilidade,
    )

    por_serie = Counter(
        row["codigo_recurso"]
        for row in resumo_saida
    )

    resolvidas_ancora_serie = Counter(
        row["codigo_recurso"]
        for row in resumo_saida
        if row[
            "fl_resolvida_por_ancora"
        ]
        == "1"
    )

    resolvidas_ordem_serie = Counter(
        row["codigo_recurso"]
        for row in resumo_saida
        if row[
            "fl_resolvida_por_ordem_fonte"
        ]
        == "1"
    )

    criterios = {
        "38299_linhas_lidas": (
            total_linhas == 38299
        ),
        "seis_harmonizacoes_aprovadas": (
            len(mapa_aprovado) == 6
        ),
        "trinta_ocorrencias_analisadas": (
            total_ocorrencias == 30
        ),
        "sessenta_registros_analisados": (
            total_registros == 60
        ),
        "trinta_resolvidas_por_ordem": (
            resolvidas_ordem == 30
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_MODELAGEM_COM_SEGMENTO_TECNICO"
        if all(criterios.values())
        else "REVISAR_DIAGNOSTICO"
    )

    linhas = []
    linhas.append(
        "# Segmentos da Fonte e Âncoras Vizinhas"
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
        f"{total_linhas}"
    )
    linhas.append(
        f"- Harmonizações aprovadas: "
        f"{len(mapa_aprovado)}"
    )
    linhas.append(
        f"- Ocorrências de duplicidade: "
        f"{total_ocorrencias}"
    )
    linhas.append(
        f"- Registros envolvidos: "
        f"{total_registros}"
    )
    linhas.append(
        f"- Ocorrências resolvidas por âncora: "
        f"{resolvidas_ancora}"
    )
    linhas.append(
        f"- Ocorrências resolvidas pela ordem "
        f"da fonte: {resolvidas_ordem}"
    )
    linhas.append("")
    linhas.append("## Resultado por série")
    linhas.append("")

    for codigo, quantidade in sorted(
        por_serie.items()
    ):
        linhas.append(
            f"- {codigo} | "
            f"ocorrências: {quantidade} | "
            f"âncora: "
            f"{resolvidas_ancora_serie[codigo]} | "
            f"ordem da fonte: "
            f"{resolvidas_ordem_serie[codigo]}"
        )

    linhas.append("")
    linhas.append("## Decisão de modelagem")
    linhas.append("")
    linhas.append(
        "As seis harmonizações dimensionais foram "
        "aprovadas para uma camada controlada, mantendo "
        "sempre os valores originais para linhagem."
    )
    linhas.append(
        "A região contextual simples não será utilizada "
        "como solução das duplicidades."
    )
    linhas.append(
        "Quando a âncora vizinha distinguir os grupos, "
        "`segmento_fonte` poderá ser usado como atributo "
        "técnico explicativo."
    )
    linhas.append(
        "Quando a âncora não for suficiente, "
        "`ordem_ocorrencia_fonte` preservará os registros "
        "sem afirmar um significado semântico inexistente."
    )
    linhas.append(
        "Os registros com nomes de região no campo "
        "`pais` serão tratados como agregados regionais "
        "candidatos, não como simples cabeçalhos."
    )
    linhas.append(
        "Nenhum registro foi excluído, consolidado ou "
        "alterado."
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
            f"linhas={total_linhas} | "
            f"harmonizacoes={len(mapa_aprovado)} | "
            f"ocorrencias={total_ocorrencias} | "
            f"registros={total_registros} | "
            f"resolvidas_ancora={resolvidas_ancora} | "
            f"resolvidas_ordem={resolvidas_ordem} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico de segmentos concluido."
    )
    print(
        f"[OK] Linhas analisadas: "
        f"{total_linhas}"
    )
    print(
        f"[OK] Harmonizacoes aprovadas: "
        f"{len(mapa_aprovado)}"
    )
    print(
        f"[OK] Ocorrencias analisadas: "
        f"{total_ocorrencias}"
    )
    print(
        f"[OK] Registros envolvidos: "
        f"{total_registros}"
    )
    print(
        f"[OK] Resolvidas por ancora: "
        f"{resolvidas_ancora}"
    )
    print(
        f"[OK] Resolvidas por ordem da fonte: "
        f"{resolvidas_ordem}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Mapa aprovado: "
        f"{ARQ_MAPA_APROVADO}"
    )
    print(
        f"[OK] Detalhe: {ARQ_DETALHE}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(
        f"[OK] Estabilidade: "
        f"{ARQ_ESTABILIDADE}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
