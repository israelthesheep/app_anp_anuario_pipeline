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

ARQ_VARIANTES = (
    CATALOGO_DIR
    / "anp_anuario_variantes_dimensionais_candidatas_piloto_secao_01.csv"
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

ARQ_MAPA_PROPOSTO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_harmonizacao_dimensional_proposto_secao_01.csv"
)

ARQ_MARCADORES = (
    CATALOGO_DIR
    / "anp_anuario_marcadores_hierarquia_embutida_secao_01.csv"
)

ARQ_CONTEXTO = (
    CATALOGO_DIR
    / "anp_anuario_contexto_hierarquico_duplicidades_proposto_secao_01.csv"
)

ARQ_RESUMO_CONTEXTO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_contexto_hierarquico_duplicidades_secao_01.csv"
)

ARQ_COLISOES = (
    CATALOGO_DIR
    / "anp_anuario_colisoes_mapa_harmonizacao_proposto_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_proposta_harmonizacao_contexto_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_d_a_harmonizacao_contexto_secao_01.log"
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


def escolher_exibicao(
    frequencia_total: Counter,
    frequencia_edicao_recente: Counter,
) -> str:
    candidatos = list(
        frequencia_total
    )

    candidatos.sort(
        key=lambda valor: (
            -frequencia_edicao_recente[
                valor
            ],
            -frequencia_total[valor],
            valor.casefold(),
            valor,
        )
    )

    return candidatos[0]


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
        ARQ_VARIANTES,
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

    variantes_catalogadas = (
        ler_csv_catalogo(
            ARQ_VARIANTES
        )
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

    todos_registros = []

    registros_por_recurso: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    registro_por_id: dict[
        str,
        dict[str, str],
    ] = {}

    vocabulario_regiao: dict[
        str,
        set[str],
    ] = defaultdict(set)

    variantes_observadas: dict[
        tuple[str, str],
        dict[str, object],
    ] = {}

    grupos_colisao: dict[
        tuple[str, str, str],
        dict[str, set[str]],
    ] = {}

    erros = []
    total_linhas = 0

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
                f"arquivo_ausente:"
                f"{caminho_relativo}"
            )
            continue

        if medida == "":
            erros.append(
                f"medida_invalida:{codigo}"
            )
            continue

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

        total_linhas += len(registros)

        for row in registros:
            row["_codigo_recurso"] = codigo
            row["_nome_medida"] = medida

            todos_registros.append(
                row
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

            if "regiao_geografica" in dimensoes:
                regiao = limpar(
                    row.get(
                        "regiao_geografica"
                    )
                )

                if regiao:
                    vocabulario_regiao[
                        codigo
                    ].add(
                        normalizar_dimensao(
                            regiao
                        )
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
                    not in variantes_observadas
                ):
                    variantes_observadas[
                        chave_variante
                    ] = {
                        "frequencia": Counter(),
                        "por_edicao": defaultdict(
                            Counter
                        ),
                        "series": set(),
                        "edicoes": set(),
                    }

                grupo = variantes_observadas[
                    chave_variante
                ]

                edicao = limpar(
                    row.get("ano_anuario")
                )

                grupo["frequencia"][
                    original
                ] += 1

                grupo["por_edicao"][
                    edicao
                ][original] += 1

                grupo["series"].add(
                    codigo
                )

                grupo["edicoes"].add(
                    edicao
                )

            chave_raw = {
                dimensao: limpar(
                    row.get(dimensao)
                )
                for dimensao in dimensoes
            }

            chave_raw["ano"] = limpar(
                row.get("ano")
            )

            chave_normalizada = {
                dimensao: (
                    normalizar_dimensao(
                        row.get(dimensao)
                    )
                )
                for dimensao in dimensoes
            }

            chave_normalizada[
                "ano"
            ] = limpar(
                row.get("ano")
            )

            edicao = limpar(
                row.get("ano_anuario")
            )

            chave_grupo = (
                codigo,
                edicao,
                chave_json(
                    chave_normalizada
                ),
            )

            if chave_grupo not in grupos_colisao:
                grupos_colisao[
                    chave_grupo
                ] = {
                    "chaves_raw": set(),
                    "valores": set(),
                    "ids": set(),
                }

            grupo_colisao = (
                grupos_colisao[
                    chave_grupo
                ]
            )

            grupo_colisao[
                "chaves_raw"
            ].add(
                chave_json(chave_raw)
            )

            grupo_colisao[
                "valores"
            ].add(
                limpar(
                    row.get(medida)
                )
            )

            grupo_colisao[
                "ids"
            ].add(
                id_registro
            )

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(inventario)} | "
            f"{codigo} | "
            f"linhas={len(registros)}"
        )

    colisoes = []

    for (
        codigo,
        edicao,
        chave_normalizada,
    ), grupo in sorted(
        grupos_colisao.items()
    ):
        chaves_raw = sorted(
            grupo["chaves_raw"]
        )

        if len(chaves_raw) <= 1:
            continue

        colisoes.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "chave_normalizada_json": (
                chave_normalizada
            ),
            "qtd_chaves_raw_distintas": str(
                len(chaves_raw)
            ),
            "chaves_raw_json": json.dumps(
                chaves_raw,
                ensure_ascii=False,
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
                len(grupo["ids"])
            ),
            "ids_registro_json": (
                json.dumps(
                    sorted(
                        grupo["ids"]
                    ),
                    ensure_ascii=False,
                )
            ),
            "status": (
                "nao_harmonizar_"
                "automaticamente"
            ),
        })

    mapa_proposto = []

    for (
        dimensao,
        normalizado,
    ), grupo in sorted(
        variantes_observadas.items()
    ):
        frequencia = grupo[
            "frequencia"
        ]

        originais = sorted(
            frequencia
        )

        if len(originais) <= 1:
            continue

        edicoes = sorted(
            grupo["edicoes"],
            key=inteiro,
        )

        ultima_edicao = (
            edicoes[-1]
            if edicoes
            else ""
        )

        frequencia_recente = (
            grupo["por_edicao"].get(
                ultima_edicao,
                Counter(),
            )
        )

        valor_proposto = escolher_exibicao(
            frequencia,
            frequencia_recente,
        )

        mapa_proposto.append({
            "nome_dimensao": dimensao,
            "valor_normalizado_tecnico": (
                normalizado
            ),
            "valor_canonico_exibicao_proposto": (
                valor_proposto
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
            "frequencia_total_json": (
                json.dumps(
                    dict(
                        sorted(
                            frequencia.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "ultima_edicao_observada": (
                ultima_edicao
            ),
            "frequencia_ultima_edicao_json": (
                json.dumps(
                    dict(
                        sorted(
                            frequencia_recente.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "series_afetadas": "|".join(
                sorted(
                    grupo["series"]
                )
            ),
            "edicoes_afetadas": "|".join(
                edicoes
            ),
            "regra_selecao_exibicao": (
                "variante_mais_frequente_"
                "na_edicao_mais_recente"
            ),
            "fl_colisao_normalizacao": (
                "1"
                if colisoes
                else "0"
            ),
            "status_proposta": (
                "proposta_para_aprovacao"
                if not colisoes
                else "revisar_colisoes"
            ),
        })

    marcadores = []
    contexto_por_registro = {}

    contagem_chave_refinada = Counter()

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

        if not registros:
            continue

        codigo = limpar(
            registros[0].get(
                "_codigo_recurso"
            )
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

        possui_regiao = (
            "regiao_geografica"
            in dimensoes
        )

        possui_pais = (
            "pais" in dimensoes
        )

        contexto_atual = ""
        linha_marcador = ""
        valor_marcador = ""
        regiao_anterior = ""
        bloco_anterior = ""

        for row in registros:
            regiao = limpar(
                row.get(
                    "regiao_geografica"
                )
            )

            bloco = limpar(
                row.get("bloco")
            )

            pais = limpar(
                row.get("pais")
            )

            regiao_norm = (
                normalizar_dimensao(
                    regiao
                )
            )

            bloco_norm = (
                normalizar_dimensao(
                    bloco
                )
            )

            if (
                contexto_atual == ""
                or (
                    regiao_norm
                    != regiao_anterior
                )
                or (
                    bloco_norm
                    != bloco_anterior
                )
            ):
                contexto_atual = regiao
                linha_marcador = ""
                valor_marcador = ""

            pais_norm = (
                normalizar_dimensao(
                    pais
                )
            )

            eh_marcador_embutido = (
                possui_regiao
                and possui_pais
                and pais_norm != ""
                and pais_norm
                in vocabulario_regiao[
                    codigo
                ]
                and pais_norm
                != regiao_norm
            )

            if eh_marcador_embutido:
                contexto_atual = pais
                linha_marcador = limpar(
                    row.get(
                        "registro_logico_origem"
                    )
                )
                valor_marcador = pais

                marcadores.append({
                    "codigo_recurso": codigo,
                    "id_recurso": id_recurso,
                    "ano_anuario": limpar(
                        row.get(
                            "ano_anuario"
                        )
                    ),
                    "registro_logico_origem": (
                        linha_marcador
                    ),
                    "bloco_origem": bloco,
                    "regiao_geografica_origem": (
                        regiao
                    ),
                    "pais_origem": pais,
                    "ano_observacao": limpar(
                        row.get("ano")
                    ),
                    "nome_medida": limpar(
                        row.get(
                            "_nome_medida"
                        )
                    ),
                    "valor_medida": limpar(
                        row.get(
                            limpar(
                                row.get(
                                    "_nome_medida"
                                )
                            )
                        )
                    ),
                    "id_registro": limpar(
                        row.get("id_registro")
                    ),
                    "classificacao": (
                        "pais_corresponde_a_"
                        "valor_de_regiao"
                    ),
                })

            dimensoes_norm = {
                dimensao: (
                    normalizar_dimensao(
                        row.get(dimensao)
                    )
                )
                for dimensao in dimensoes
            }

            dimensoes_norm[
                "ano"
            ] = limpar(
                row.get("ano")
            )

            dimensoes_norm[
                "regiao_contextual"
            ] = normalizar_dimensao(
                contexto_atual
            )

            chave_refinada = chave_json(
                dimensoes_norm
            )

            id_registro = limpar(
                row.get("id_registro")
            )

            contexto_por_registro[
                id_registro
            ] = {
                "regiao_contextual": (
                    contexto_atual
                ),
                "linha_marcador": (
                    linha_marcador
                ),
                "valor_marcador": (
                    valor_marcador
                ),
                "fl_contexto_diferente_origem": (
                    "1"
                    if normalizar_dimensao(
                        contexto_atual
                    )
                    != regiao_norm
                    else "0"
                ),
                "chave_refinada_json": (
                    chave_refinada
                ),
            }

            chave_contagem = (
                codigo,
                limpar(
                    row.get("ano_anuario")
                ),
                chave_refinada,
            )

            contagem_chave_refinada[
                chave_contagem
            ] += 1

            regiao_anterior = regiao_norm
            bloco_anterior = bloco_norm

    contexto_duplicidades = []

    ocorrencias: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    ids_alvo = set()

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
            id_registro = limpar(
                id_registro
            )

            ids_alvo.add(
                id_registro
            )

            row = registro_por_id.get(
                id_registro
            )

            if row is None:
                erros.append(
                    f"registro_duplicidade_"
                    f"nao_encontrado:"
                    f"{id_registro}"
                )
                continue

            contexto = (
                contexto_por_registro.get(
                    id_registro,
                    {},
                )
            )

            chave_refinada = limpar(
                contexto.get(
                    "chave_refinada_json"
                )
            )

            qtd_refinada = (
                contagem_chave_refinada[
                    (
                        codigo,
                        edicao,
                        chave_refinada,
                    )
                ]
                if chave_refinada
                else 0
            )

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
                "bloco_origem": limpar(
                    row.get("bloco")
                ),
                "regiao_geografica_origem": (
                    limpar(
                        row.get(
                            "regiao_geografica"
                        )
                    )
                ),
                "pais_origem": limpar(
                    row.get("pais")
                ),
                "ano_observacao": limpar(
                    row.get("ano")
                ),
                "nome_medida": limpar(
                    row.get(
                        "_nome_medida"
                    )
                ),
                "valor_medida": limpar(
                    row.get(
                        limpar(
                            row.get(
                                "_nome_medida"
                            )
                        )
                    )
                ),
                "regiao_contextual_candidata": (
                    limpar(
                        contexto.get(
                            "regiao_contextual"
                        )
                    )
                ),
                "linha_marcador_contexto": (
                    limpar(
                        contexto.get(
                            "linha_marcador"
                        )
                    )
                ),
                "valor_marcador_contexto": (
                    limpar(
                        contexto.get(
                            "valor_marcador"
                        )
                    )
                ),
                "fl_contexto_diferente_origem": (
                    limpar(
                        contexto.get(
                            "fl_contexto_diferente_origem"
                        )
                    )
                ),
                "chave_refinada_candidata_json": (
                    chave_refinada
                ),
                "qtd_registros_mesma_chave_refinada_edicao": str(
                    qtd_refinada
                ),
                "status_resolucao_ocorrencia": "",
            }

            contexto_duplicidades.append(
                detalhe
            )

            ocorrencias[
                (
                    codigo,
                    id_chave,
                    edicao,
                )
            ].append(detalhe)

    resumo_contexto: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    for chave_ocorrencia, detalhes in (
        ocorrencias.items()
    ):
        codigo, _, _ = chave_ocorrencia

        chaves_refinadas = {
            row[
                "chave_refinada_candidata_json"
            ]
            for row in detalhes
            if row[
                "chave_refinada_candidata_json"
            ]
        }

        todos_unicos = all(
            inteiro(
                row[
                    "qtd_registros_mesma_chave_refinada_edicao"
                ]
            )
            == 1
            for row in detalhes
        )

        resolvida = (
            len(chaves_refinadas)
            == len(detalhes)
            and todos_unicos
        )

        status = (
            "resolvida_por_contexto_hierarquico"
            if resolvida
            else "nao_resolvida"
        )

        for row in detalhes:
            row[
                "status_resolucao_ocorrencia"
            ] = status

        resumo_contexto[
            codigo
        ]["ocorrencias"] += 1

        resumo_contexto[
            codigo
        ]["registros"] += len(
            detalhes
        )

        if resolvida:
            resumo_contexto[
                codigo
            ]["resolvidas"] += 1
        else:
            resumo_contexto[
                codigo
            ]["nao_resolvidas"] += 1

        resumo_contexto[
            codigo
        ]["contexto_diferente"] += sum(
            1
            for row in detalhes
            if row[
                "fl_contexto_diferente_origem"
            ]
            == "1"
        )

    contexto_duplicidades.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["ano_anuario"],
            row[
                "id_chave_observacao_original"
            ],
            inteiro(
                row[
                    "registro_logico_origem"
                ]
            ),
        )
    )

    resumo_contexto_saida = []

    for codigo in sorted(
        resumo_contexto
    ):
        contagem = resumo_contexto[
            codigo
        ]

        resumo_contexto_saida.append({
            "codigo_recurso": codigo,
            "qtd_ocorrencias_duplicidade": str(
                contagem["ocorrencias"]
            ),
            "qtd_registros_envolvidos": str(
                contagem["registros"]
            ),
            "qtd_ocorrencias_resolvidas": str(
                contagem["resolvidas"]
            ),
            "qtd_ocorrencias_nao_resolvidas": str(
                contagem[
                    "nao_resolvidas"
                ]
            ),
            "qtd_registros_contexto_diferente_origem": str(
                contagem[
                    "contexto_diferente"
                ]
            ),
        })

    campos_mapa = [
        "nome_dimensao",
        "valor_normalizado_tecnico",
        "valor_canonico_exibicao_proposto",
        "qtd_variantes_originais",
        "variantes_originais_json",
        "frequencia_total_json",
        "ultima_edicao_observada",
        "frequencia_ultima_edicao_json",
        "series_afetadas",
        "edicoes_afetadas",
        "regra_selecao_exibicao",
        "fl_colisao_normalizacao",
        "status_proposta",
    ]

    campos_marcadores = [
        "codigo_recurso",
        "id_recurso",
        "ano_anuario",
        "registro_logico_origem",
        "bloco_origem",
        "regiao_geografica_origem",
        "pais_origem",
        "ano_observacao",
        "nome_medida",
        "valor_medida",
        "id_registro",
        "classificacao",
    ]

    campos_contexto = [
        "codigo_recurso",
        "id_chave_observacao_original",
        "ano_anuario",
        "id_registro",
        "arquivo_origem",
        "registro_logico_origem",
        "bloco_origem",
        "regiao_geografica_origem",
        "pais_origem",
        "ano_observacao",
        "nome_medida",
        "valor_medida",
        "regiao_contextual_candidata",
        "linha_marcador_contexto",
        "valor_marcador_contexto",
        "fl_contexto_diferente_origem",
        "chave_refinada_candidata_json",
        "qtd_registros_mesma_chave_refinada_edicao",
        "status_resolucao_ocorrencia",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_ocorrencias_duplicidade",
        "qtd_registros_envolvidos",
        "qtd_ocorrencias_resolvidas",
        "qtd_ocorrencias_nao_resolvidas",
        "qtd_registros_contexto_diferente_origem",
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
        "status",
    ]

    escrever_csv_atomico(
        ARQ_MAPA_PROPOSTO,
        mapa_proposto,
        campos_mapa,
    )

    escrever_csv_atomico(
        ARQ_MARCADORES,
        marcadores,
        campos_marcadores,
    )

    escrever_csv_atomico(
        ARQ_CONTEXTO,
        contexto_duplicidades,
        campos_contexto,
    )

    escrever_csv_atomico(
        ARQ_RESUMO_CONTEXTO,
        resumo_contexto_saida,
        campos_resumo,
    )

    escrever_csv_atomico(
        ARQ_COLISOES,
        colisoes,
        campos_colisoes,
    )

    total_ocorrencias = len(
        ocorrencias
    )

    total_resolvidas = sum(
        1
        for detalhes in ocorrencias.values()
        if detalhes
        and detalhes[0][
            "status_resolucao_ocorrencia"
        ]
        == "resolvida_por_contexto_hierarquico"
    )

    total_nao_resolvidas = (
        total_ocorrencias
        - total_resolvidas
    )

    criterios = {
        "38299_linhas_lidas": (
            total_linhas == 38299
        ),
        "seis_grupos_propostos": (
            len(mapa_proposto) == 6
        ),
        "zero_colisoes_harmonizacao": (
            len(colisoes) == 0
        ),
        "trinta_ocorrencias_duplicidade": (
            total_ocorrencias == 30
        ),
        "sessenta_registros_duplicados": (
            len(ids_alvo) == 60
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_DECISAO_DE_MODELAGEM"
        if all(criterios.values())
        else "REVISAR_DIAGNOSTICO"
    )

    linhas = []
    linhas.append(
        "# Proposta de Harmonização e Contexto Hierárquico"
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
        f"- Grupos de harmonização propostos: "
        f"{len(mapa_proposto)}"
    )
    linhas.append(
        f"- Colisões da harmonização: "
        f"{len(colisoes)}"
    )
    linhas.append(
        f"- Marcadores de hierarquia embutida: "
        f"{len(marcadores)}"
    )
    linhas.append(
        f"- Ocorrências de duplicidade analisadas: "
        f"{total_ocorrencias}"
    )
    linhas.append(
        f"- Registros envolvidos: "
        f"{len(ids_alvo)}"
    )
    linhas.append(
        f"- Ocorrências resolvidas pela chave "
        f"contextual candidata: {total_resolvidas}"
    )
    linhas.append(
        f"- Ocorrências ainda não resolvidas: "
        f"{total_nao_resolvidas}"
    )
    linhas.append("")
    linhas.append(
        "## Valores canônicos de exibição propostos"
    )
    linhas.append("")

    for row in mapa_proposto:
        linhas.append(
            f"- {row['nome_dimensao']} | "
            f"`{row['valor_normalizado_tecnico']}` "
            f"→ `{row['valor_canonico_exibicao_proposto']}` | "
            f"variantes: "
            f"{row['variantes_originais_json']}"
        )

    linhas.append("")
    linhas.append(
        "## Resultado por série das duplicidades"
    )
    linhas.append("")

    for row in resumo_contexto_saida:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"ocorrências: "
            f"{row['qtd_ocorrencias_duplicidade']} | "
            f"resolvidas: "
            f"{row['qtd_ocorrencias_resolvidas']} | "
            f"não resolvidas: "
            f"{row['qtd_ocorrencias_nao_resolvidas']}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "A chave normalizada técnica pode ser usada "
        "para comparação sem substituir imediatamente "
        "o texto original de exibição."
    )
    linhas.append(
        "Os nomes de região encontrados no campo "
        "`pais` são tratados como evidência de uma "
        "hierarquia perdida ou deslocada no CSV."
    )
    linhas.append(
        "A região contextual é apenas candidata e "
        "não foi gravada nos arquivos tratados."
    )
    linhas.append(
        "Nenhum registro duplicado foi excluído ou "
        "selecionado como definitivo."
    )
    linhas.append(
        "Nenhum arquivo bruto ou tratado foi alterado."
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
            f"mapas={len(mapa_proposto)} | "
            f"colisoes={len(colisoes)} | "
            f"marcadores={len(marcadores)} | "
            f"ocorrencias={total_ocorrencias} | "
            f"registros={len(ids_alvo)} | "
            f"resolvidas={total_resolvidas} | "
            f"nao_resolvidas={total_nao_resolvidas} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Proposta de harmonizacao concluida."
    )
    print(
        f"[OK] Linhas analisadas: "
        f"{total_linhas}"
    )
    print(
        f"[OK] Grupos propostos: "
        f"{len(mapa_proposto)}"
    )
    print(
        f"[OK] Colisoes: "
        f"{len(colisoes)}"
    )
    print(
        f"[OK] Marcadores hierarquicos: "
        f"{len(marcadores)}"
    )
    print(
        f"[OK] Ocorrencias de duplicidade: "
        f"{total_ocorrencias}"
    )
    print(
        f"[OK] Registros envolvidos: "
        f"{len(ids_alvo)}"
    )
    print(
        f"[OK] Ocorrencias resolvidas: "
        f"{total_resolvidas}"
    )
    print(
        f"[OK] Ocorrencias nao resolvidas: "
        f"{total_nao_resolvidas}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Mapa proposto: "
        f"{ARQ_MAPA_PROPOSTO}"
    )
    print(
        f"[OK] Marcadores: "
        f"{ARQ_MARCADORES}"
    )
    print(
        f"[OK] Contexto: "
        f"{ARQ_CONTEXTO}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO_CONTEXTO}"
    )
    print(
        f"[OK] Colisoes: "
        f"{ARQ_COLISOES}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
