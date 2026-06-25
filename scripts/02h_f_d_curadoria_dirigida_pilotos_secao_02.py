from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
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

ARQ_RESUMO_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_resumo_dossie_pilotos_secao_02.csv"
)

ARQ_DOSSIE_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_colunas_pilotos_secao_02.csv"
)

ARQ_TESTES_CHAVES = (
    CATALOGO_DIR
    / "anp_anuario_testes_chaves_pilotos_secao_02.csv"
)

ARQ_TESTES_REVISOES = (
    CATALOGO_DIR
    / "anp_anuario_testes_revisoes_pilotos_secao_02.csv"
)

ARQ_ESPECIFICACOES = (
    CATALOGO_DIR
    / "anp_anuario_especificacoes_candidatas_pilotos_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_COLUNAS_NAO_MAPEADAS = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_colunas_nao_mapeadas_pilotos_secao_02.csv"
)

ARQ_CONSISTENCIA = (
    CATALOGO_DIR
    / "anp_anuario_consistencia_mapeamentos_pilotos_secao_02.csv"
)

ARQ_DUPLICIDADES = (
    CATALOGO_DIR
    / "anp_anuario_duplicidades_detalhadas_serie_002_secao_02.csv"
)

ARQ_CANDIDATOS_CHAVE = (
    CATALOGO_DIR
    / "anp_anuario_candidatos_chave_serie_002_secao_02.csv"
)

ARQ_RECOMENDACOES = (
    CATALOGO_DIR
    / "anp_anuario_recomendacoes_curadoria_pilotos_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_dirigida_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_curadoria_dirigida_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_d_curadoria_dirigida_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_d_curadoria_dirigida_pilotos_secao_02.log"
)

STATUS_DOSSIE_ESPERADO = (
    "APROVADO_DOSSIE_TECNICO_DOS_PILOTOS_"
    "PARA_CURADORIA_DAS_ESPECIFICACOES_SECAO_02"
)

SERIES_PILOTO = [
    "serie_semantica_secao_02_086",
    "serie_semantica_secao_02_099",
    "serie_semantica_secao_02_090",
    "serie_semantica_secao_02_002",
]

SERIE_CADASTRO = (
    "serie_semantica_secao_02_002"
)

CHAVE_ATUAL_CADASTRO = [
    "campo",
    "estado",
]

TOKENS_METADATA = {
    "fonte",
    "nota",
    "notas",
    "observacao",
    "observacoes",
    "personalizar",
    "rodape",
}

TOKENS_MEDIDA = {
    "percentual",
    "participacao",
    "valor",
    "quantidade",
    "volume",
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


def flutuante(
    valor: str | None,
) -> float:
    try:
        return float(
            limpar(valor).replace(",", ".")
        )

    except Exception:
        return 0.0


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


def normalizar_texto(
    valor: str | None,
) -> str:
    texto = sem_acentos(
        limpar(valor)
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    return re.sub(
        r"\s+",
        " ",
        texto,
    ).strip()


def normalizar_valor(
    valor: str | None,
) -> str:
    return normalizar_texto(valor)


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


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


def ler_fonte(
    row_inventario: dict[str, str],
) -> tuple[list[str], list[list[str]]]:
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
        rows: list[list[str]] = []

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

            rows.append([
                limpar(valor)
                for valor in row
            ])

    return header, rows


def valor_indice(
    row: list[str],
    indice: int,
) -> str:
    if indice >= len(row):
        return ""

    return limpar(row[indice])


def parse_json_lista(
    valor: str | None,
) -> list[dict[str, Any]]:
    texto = limpar(valor)

    if not texto:
        return []

    try:
        dado = json.loads(texto)

        if isinstance(dado, list):
            return dado

    except Exception:
        pass

    return []


def classificar_nao_mapeada(
    nome_normalizado: str,
    taxa_numerica_max: float,
    qtd_distintos_max: int,
) -> str:
    tokens = set(
        nome_normalizado.split("_")
    )

    if tokens & TOKENS_METADATA:
        return "metadado_candidato"

    if tokens & TOKENS_MEDIDA:
        return "medida_candidata"

    if taxa_numerica_max >= 0.90:
        return "medida_numerica_candidata"

    if qtd_distintos_max <= 50:
        return "dimensao_categorica_candidata"

    return "dimensao_textual_candidata"


def avaliar_chave(
    rows: list[list[str]],
    posicoes_chave: list[int],
    posicoes_payload: list[int],
) -> dict[str, int]:
    payloads_por_chave: dict[
        tuple[str, ...],
        set[tuple[str, ...]],
    ] = defaultdict(set)

    componentes_vazios = 0

    for row in rows:
        chave = tuple(
            normalizar_valor(
                valor_indice(
                    row,
                    indice,
                )
            )
            for indice in posicoes_chave
        )

        if any(
            not componente
            for componente in chave
        ):
            componentes_vazios += 1

        payload = tuple(
            normalizar_valor(
                valor_indice(
                    row,
                    indice,
                )
            )
            for indice in posicoes_payload
        )

        payloads_por_chave[
            chave
        ].add(payload)

    grupos_ambiguos = sum(
        1
        for payloads
        in payloads_por_chave.values()
        if len(payloads) > 1
    )

    registros_distintos_ambiguos = sum(
        len(payloads)
        for payloads
        in payloads_por_chave.values()
        if len(payloads) > 1
    )

    return {
        "qtd_chaves": len(
            payloads_por_chave
        ),
        "qtd_grupos_ambiguos": (
            grupos_ambiguos
        ),
        "qtd_registros_distintos_ambiguos": (
            registros_distintos_ambiguos
        ),
        "qtd_componentes_vazios": (
            componentes_vazios
        ),
    }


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
        ARQ_RESUMO_DOSSIE,
        ARQ_DOSSIE_COLUNAS,
        ARQ_TESTES_CHAVES,
        ARQ_TESTES_REVISOES,
        ARQ_ESPECIFICACOES,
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

    resumo_dossie = ler_csv(
        ARQ_RESUMO_DOSSIE
    )

    dossie_colunas = ler_csv(
        ARQ_DOSSIE_COLUNAS
    )

    testes_chaves = ler_csv(
        ARQ_TESTES_CHAVES
    )

    testes_revisoes = ler_csv(
        ARQ_TESTES_REVISOES
    )

    especificacoes = ler_csv(
        ARQ_ESPECIFICACOES
    )

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    erros: list[str] = []

    status_dossie = (
        limpar(
            resumo_dossie[0].get(
                "status"
            )
        )
        if resumo_dossie
        else ""
    )

    if (
        status_dossie
        != STATUS_DOSSIE_ESPERADO
    ):
        erros.append(
            "dossie_nao_aprovado:"
            + status_dossie
        )

    especificacao_por_serie = {
        limpar(
            row.get(
                "id_serie_semantica"
            )
        ): row
        for row in especificacoes
    }

    inventario_por_edicao = {
        (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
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
    }

    colunas_por_edicao: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dossie_colunas:
        chave = (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get(
                    "ano_edicao"
                )
            ),
        )

        colunas_por_edicao[
            chave
        ].append(row)

    for rows in colunas_por_edicao.values():
        rows.sort(
            key=lambda row: inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
        )

    # ---------------------------------------------------------------
    # Colunas não mapeadas
    # ---------------------------------------------------------------

    grupos_nao_mapeadas: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dossie_colunas:
        if (
            limpar(
                row.get(
                    "papel_candidato"
                )
            )
            != "nao_mapeado"
        ):
            continue

        chave = (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            limpar(
                row.get(
                    "nome_coluna_normalizado"
                )
            ),
        )

        grupos_nao_mapeadas[
            chave
        ].append(row)

    colunas_nao_mapeadas = []

    for (
        serie,
        nome_normalizado,
    ), rows in sorted(
        grupos_nao_mapeadas.items()
    ):
        nomes_originais = sorted({
            limpar(
                row.get(
                    "nome_coluna_original"
                )
            )
            for row in rows
        })

        anos = sorted(
            {
                limpar(
                    row.get(
                        "ano_edicao"
                    )
                )
                for row in rows
            },
            key=inteiro,
        )

        codigos = sorted({
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            )
            for row in rows
        })

        taxas = [
            flutuante(
                row.get(
                    "taxa_numerica"
                )
            )
            for row in rows
        ]

        distintos = [
            inteiro(
                row.get(
                    "qtd_distintos"
                )
            )
            for row in rows
        ]

        unidades = sorted({
            limpar(
                row.get(
                    "unidade_candidata"
                )
            )
            for row in rows
            if limpar(
                row.get(
                    "unidade_candidata"
                )
            )
        })

        frequencias = Counter()

        for row in rows:
            for item in parse_json_lista(
                row.get(
                    "valores_frequentes_json"
                )
            ):
                valor = limpar(
                    item.get("valor")
                )

                quantidade = inteiro(
                    str(
                        item.get(
                            "quantidade",
                            0,
                        )
                    )
                )

                if valor:
                    frequencias[
                        valor
                    ] += quantidade

        classificacao = (
            classificar_nao_mapeada(
                nome_normalizado,
                max(taxas)
                if taxas
                else 0.0,
                max(distintos)
                if distintos
                else 0,
            )
        )

        colunas_nao_mapeadas.append({
            "id_serie_semantica": (
                serie
            ),
            "nome_coluna_normalizado": (
                nome_normalizado
            ),
            "nomes_originais": "|".join(
                nomes_originais
            ),
            "codigos_editoriais": "|".join(
                codigos
            ),
            "anos_edicao": "|".join(
                anos
            ),
            "qtd_ocorrencias": str(
                len(rows)
            ),
            "taxa_numerica_min": (
                f"{min(taxas):.6f}"
                if taxas
                else "0.000000"
            ),
            "taxa_numerica_max": (
                f"{max(taxas):.6f}"
                if taxas
                else "0.000000"
            ),
            "qtd_distintos_max": str(
                max(distintos)
                if distintos
                else 0
            ),
            "unidades_candidatas": (
                "|".join(unidades)
            ),
            "valores_frequentes_json": (
                json.dumps(
                    [
                        {
                            "valor": valor,
                            "quantidade": quantidade,
                        }
                        for valor, quantidade
                        in frequencias.most_common(12)
                    ],
                    ensure_ascii=False,
                )
            ),
            "classificacao_automatica": (
                classificacao
            ),
            "decisao_pendente": (
                "classificar_como_dimensao_medida_"
                "metadado_ou_exclusao_tecnica"
            ),
            "status_curadoria": (
                "aguarda_decisao_humana"
            ),
        })

    # ---------------------------------------------------------------
    # Consistência dos mapeamentos
    # ---------------------------------------------------------------

    grupos_consistencia: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dossie_colunas:
        chave = (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            ),
            limpar(
                row.get(
                    "papel_candidato"
                )
            ),
        )

        grupos_consistencia[
            chave
        ].append(row)

    consistencia = []

    for (
        serie,
        canonico,
        papel,
    ), rows in sorted(
        grupos_consistencia.items()
    ):
        edicoes = {
            (
                limpar(
                    row.get(
                        "codigo_recurso_refinado"
                    )
                ),
                limpar(
                    row.get(
                        "ano_edicao"
                    )
                ),
            )
            for row in rows
        }

        nomes_originais = sorted({
            limpar(
                row.get(
                    "nome_coluna_original"
                )
            )
            for row in rows
        })

        normalizados = sorted({
            limpar(
                row.get(
                    "nome_coluna_normalizado"
                )
            )
            for row in rows
        })

        unidades = sorted({
            limpar(
                row.get(
                    "unidade_candidata"
                )
            )
            for row in rows
            if limpar(
                row.get(
                    "unidade_candidata"
                )
            )
            not in {
                "",
                "unidade_nao_identificada",
            }
        })

        esperadas = inteiro(
            especificacao_por_serie.get(
                serie,
                {},
            ).get(
                "qtd_edicoes_esperadas"
            )
        )

        if papel == "nao_mapeado":
            status = (
                "revisar_coluna_nao_mapeada"
            )

        elif len(unidades) > 1:
            status = (
                "revisar_unidades_divergentes"
            )

        elif (
            esperadas > 0
            and len(edicoes) == esperadas
        ):
            status = (
                "mapeamento_consistente_em_todas_edicoes"
            )

        else:
            status = (
                "revisar_cobertura_do_mapeamento"
            )

        consistencia.append({
            "id_serie_semantica": (
                serie
            ),
            "nome_canonico_candidato": (
                canonico
            ),
            "papel_candidato": papel,
            "qtd_edicoes_cobertas": str(
                len(edicoes)
            ),
            "qtd_edicoes_esperadas": str(
                esperadas
            ),
            "nomes_originais": "|".join(
                nomes_originais
            ),
            "nomes_normalizados": "|".join(
                normalizados
            ),
            "unidades_identificadas": (
                "|".join(unidades)
            ),
            "status_consistencia": (
                status
            ),
        })

    # ---------------------------------------------------------------
    # Duplicidades e candidatos de chave da série 002
    # ---------------------------------------------------------------

    edicoes_cadastro = sorted(
        [
            chave
            for chave in colunas_por_edicao
            if chave[0] == SERIE_CADASTRO
        ],
        key=lambda item: (
            inteiro(item[2]),
            item[1],
        ),
    )

    duplicidades = []
    candidatos_chave = []
    melhores_por_edicao = {}

    for (
        serie,
        codigo,
        ano,
    ) in edicoes_cadastro:
        row_inventario = (
            inventario_por_edicao.get(
                (
                    serie,
                    codigo,
                    ano,
                )
            )
        )

        if row_inventario is None:
            erros.append(
                "inventario_ausente_serie_002:"
                f"{codigo}:{ano}"
            )

            continue

        try:
            header, rows = ler_fonte(
                row_inventario
            )

        except Exception as exc:
            erros.append(
                "erro_leitura_serie_002:"
                f"{codigo}:{ano}:"
                f"{type(exc).__name__}:{exc}"
            )

            continue

        metadados_colunas = (
            colunas_por_edicao[
                (
                    serie,
                    codigo,
                    ano,
                )
            ]
        )

        mapa_posicoes = {
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            ): inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
            - 1
            for row in metadados_colunas
        }

        posicoes_chave_base = []

        for campo in CHAVE_ATUAL_CADASTRO:
            if campo not in mapa_posicoes:
                erros.append(
                    "campo_chave_base_ausente:"
                    f"{codigo}:{ano}:{campo}"
                )

                continue

            posicoes_chave_base.append(
                mapa_posicoes[campo]
            )

        if len(posicoes_chave_base) != 2:
            continue

        posicoes_payload = [
            inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
            - 1
            for row in metadados_colunas
            if limpar(
                row.get(
                    "papel_candidato"
                )
            )
            != "metadado"
        ]

        candidatos_posicoes = []

        rotulos_usados = Counter()

        for row in metadados_colunas:
            posicao = (
                inteiro(
                    row.get(
                        "posicao_coluna"
                    )
                )
                - 1
            )

            canonico = limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            )

            papel = limpar(
                row.get(
                    "papel_candidato"
                )
            )

            nome_normalizado = limpar(
                row.get(
                    "nome_coluna_normalizado"
                )
            )

            taxa_numerica = flutuante(
                row.get(
                    "taxa_numerica"
                )
            )

            tokens = set(
                nome_normalizado.split("_")
            )

            if posicao in posicoes_chave_base:
                continue

            if papel == "metadado":
                continue

            if canonico == (
                "percentual_participacao"
            ):
                continue

            if tokens & TOKENS_METADATA:
                continue

            if tokens & TOKENS_MEDIDA:
                continue

            if taxa_numerica >= 0.80:
                continue

            rotulo_base = (
                nome_normalizado
                or canonico
                or f"coluna_{posicao + 1}"
            )

            rotulos_usados[
                rotulo_base
            ] += 1

            rotulo = rotulo_base

            if (
                rotulos_usados[
                    rotulo_base
                ]
                > 1
            ):
                rotulo = (
                    f"{rotulo_base}"
                    f"__c{posicao + 1}"
                )

            candidatos_posicoes.append({
                "posicao": posicao,
                "rotulo": rotulo,
                "nome_original": limpar(
                    row.get(
                        "nome_coluna_original"
                    )
                ),
            })

        # Detalhamento dos grupos da chave atual
        grupos_base: dict[
            tuple[str, ...],
            list[list[str]],
        ] = defaultdict(list)

        for row in rows:
            chave_base = tuple(
                normalizar_valor(
                    valor_indice(
                        row,
                        posicao,
                    )
                )
                for posicao
                in posicoes_chave_base
            )

            grupos_base[
                chave_base
            ].append(row)

        contador_grupo = 0

        for chave_base, rows_grupo in (
            grupos_base.items()
        ):
            if len(rows_grupo) <= 1:
                continue

            contador_grupo += 1

            payloads = [
                tuple(
                    normalizar_valor(
                        valor_indice(
                            row,
                            posicao,
                        )
                    )
                    for posicao
                    in posicoes_payload
                )
                for row in rows_grupo
            ]

            contador_payload = Counter(
                payloads
            )

            qtd_linhas_exatas_excedentes = sum(
                quantidade - 1
                for quantidade
                in contador_payload.values()
                if quantidade > 1
            )

            payloads_unicos = list(
                contador_payload
            )

            colunas_diferentes = []
            valores_diferentes = {}

            for row_meta in metadados_colunas:
                posicao = (
                    inteiro(
                        row_meta.get(
                            "posicao_coluna"
                        )
                    )
                    - 1
                )

                if posicao in posicoes_chave_base:
                    continue

                valores = sorted({
                    valor_indice(
                        row,
                        posicao,
                    )
                    for row in rows_grupo
                })

                if len(valores) > 1:
                    nome = (
                        limpar(
                            row_meta.get(
                                "nome_coluna_normalizado"
                            )
                        )
                        or limpar(
                            row_meta.get(
                                "nome_coluna_original"
                            )
                        )
                        or f"coluna_{posicao + 1}"
                    )

                    colunas_diferentes.append(
                        nome
                    )

                    valores_diferentes[
                        nome
                    ] = valores[:20]

            duplicidades.append({
                "codigo_recurso_refinado": (
                    codigo
                ),
                "ano_edicao": ano,
                "numero_grupo": str(
                    contador_grupo
                ),
                "campo_normalizado": (
                    chave_base[0]
                    if len(chave_base) > 0
                    else ""
                ),
                "estado_normalizado": (
                    chave_base[1]
                    if len(chave_base) > 1
                    else ""
                ),
                "qtd_linhas_grupo": str(
                    len(rows_grupo)
                ),
                "qtd_registros_distintos": str(
                    len(payloads_unicos)
                ),
                "qtd_linhas_exatas_excedentes": str(
                    qtd_linhas_exatas_excedentes
                ),
                "tipo_duplicidade": (
                    "duplicidade_exata"
                    if len(payloads_unicos) == 1
                    else "duplicidade_substantiva"
                ),
                "colunas_com_valores_diferentes": (
                    "|".join(
                        colunas_diferentes
                    )
                ),
                "valores_diferentes_json": (
                    json.dumps(
                        valores_diferentes,
                        ensure_ascii=False,
                    )
                ),
                "status_curadoria": (
                    "aguarda_definicao_da_chave"
                ),
            })

        avaliacao_base = avaliar_chave(
            rows,
            posicoes_chave_base,
            posicoes_payload,
        )

        candidatos_chave.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_edicao": ano,
            "qtd_colunas_adicionais": "0",
            "colunas_adicionais": "",
            "qtd_chaves": str(
                avaliacao_base[
                    "qtd_chaves"
                ]
            ),
            "qtd_grupos_ambiguos": str(
                avaliacao_base[
                    "qtd_grupos_ambiguos"
                ]
            ),
            "qtd_registros_distintos_ambiguos": str(
                avaliacao_base[
                    "qtd_registros_distintos_ambiguos"
                ]
            ),
            "qtd_componentes_vazios": str(
                avaliacao_base[
                    "qtd_componentes_vazios"
                ]
            ),
            "fl_elimina_ambiguidades": (
                "1"
                if avaliacao_base[
                    "qtd_grupos_ambiguos"
                ]
                == 0
                else "0"
            ),
            "classificacao": (
                "chave_atual"
            ),
        })

        resultados_combinacoes = []

        # Primeiro ranqueia candidatos individuais
        individuais = []

        for candidato in candidatos_posicoes:
            avaliacao = avaliar_chave(
                rows,
                posicoes_chave_base
                + [
                    candidato[
                        "posicao"
                    ]
                ],
                posicoes_payload,
            )

            individuais.append(
                (
                    avaliacao[
                        "qtd_grupos_ambiguos"
                    ],
                    avaliacao[
                        "qtd_componentes_vazios"
                    ],
                    candidato,
                )
            )

        individuais.sort(
            key=lambda item: (
                item[0],
                item[1],
                item[2]["rotulo"],
            )
        )

        candidatos_reduzidos = [
            item[2]
            for item in individuais[:10]
        ]

        max_tamanho = min(
            3,
            len(candidatos_reduzidos),
        )

        for tamanho in range(
            1,
            max_tamanho + 1,
        ):
            for combo in combinations(
                candidatos_reduzidos,
                tamanho,
            ):
                posicoes = [
                    item["posicao"]
                    for item in combo
                ]

                rotulos = [
                    item["rotulo"]
                    for item in combo
                ]

                avaliacao = avaliar_chave(
                    rows,
                    posicoes_chave_base
                    + posicoes,
                    posicoes_payload,
                )

                resultados_combinacoes.append({
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "ano_edicao": ano,
                    "qtd_colunas_adicionais": str(
                        tamanho
                    ),
                    "colunas_adicionais": (
                        "|".join(rotulos)
                    ),
                    "qtd_chaves": str(
                        avaliacao[
                            "qtd_chaves"
                        ]
                    ),
                    "qtd_grupos_ambiguos": str(
                        avaliacao[
                            "qtd_grupos_ambiguos"
                        ]
                    ),
                    "qtd_registros_distintos_ambiguos": str(
                        avaliacao[
                            "qtd_registros_distintos_ambiguos"
                        ]
                    ),
                    "qtd_componentes_vazios": str(
                        avaliacao[
                            "qtd_componentes_vazios"
                        ]
                    ),
                    "fl_elimina_ambiguidades": (
                        "1"
                        if avaliacao[
                            "qtd_grupos_ambiguos"
                        ]
                        == 0
                        else "0"
                    ),
                    "classificacao": (
                        "candidato_dimensoes_adicionais"
                    ),
                })

        resultados_combinacoes.sort(
            key=lambda row: (
                inteiro(
                    row[
                        "qtd_grupos_ambiguos"
                    ]
                ),
                inteiro(
                    row[
                        "qtd_componentes_vazios"
                    ]
                ),
                inteiro(
                    row[
                        "qtd_colunas_adicionais"
                    ]
                ),
                row[
                    "colunas_adicionais"
                ],
            )
        )

        melhores = (
            resultados_combinacoes[:20]
        )

        candidatos_chave.extend(
            melhores
        )

        sem_ambiguidade = [
            row
            for row
            in resultados_combinacoes
            if row[
                "fl_elimina_ambiguidades"
            ]
            == "1"
        ]

        melhores_por_edicao[
            ano
        ] = (
            sem_ambiguidade[0]
            if sem_ambiguidade
            else (
                resultados_combinacoes[0]
                if resultados_combinacoes
                else None
            )
        )

    # ---------------------------------------------------------------
    # Recomendações
    # ---------------------------------------------------------------

    revisao_por_serie = {
        limpar(
            row.get(
                "id_serie_semantica"
            )
        ): row
        for row in testes_revisoes
    }

    nao_mapeadas_por_serie = Counter(
        limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        for row in dossie_colunas
        if limpar(
            row.get(
                "papel_candidato"
            )
        )
        == "nao_mapeado"
    )

    duplicidades_por_serie = Counter()

    for row in testes_chaves:
        duplicidades_por_serie[
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
        ] += inteiro(
            row.get(
                "qtd_grupos_duplicados"
            )
        )

    unidades_divergentes_por_serie = Counter()

    for row in consistencia:
        if (
            row[
                "status_consistencia"
            ]
            == "revisar_unidades_divergentes"
        ):
            unidades_divergentes_por_serie[
                row[
                    "id_serie_semantica"
                ]
            ] += 1

    recomendacoes = []

    for serie in SERIES_PILOTO:
        qtd_nao_mapeadas = (
            nao_mapeadas_por_serie[
                serie
            ]
        )

        qtd_duplicidades = (
            duplicidades_por_serie[
                serie
            ]
        )

        qtd_unidades_divergentes = (
            unidades_divergentes_por_serie[
                serie
            ]
        )

        revisao = revisao_por_serie.get(
            serie,
            {},
        )

        if serie == SERIE_CADASTRO:
            edicoes_com_solucao = sum(
                1
                for row
                in melhores_por_edicao.values()
                if row
                and row[
                    "fl_elimina_ambiguidades"
                ]
                == "1"
            )

            recomendacao = (
                "rejeitar_chave_campo_estado_e_"
                "avaliar_dimensoes_adicionais"
            )

            justificativa = (
                "A chave atual possui duplicidades em todas as "
                "edicoes. As revisoes devem ser recalculadas "
                "somente apos a aprovacao da nova identidade."
            )

        elif qtd_nao_mapeadas > 0:
            edicoes_com_solucao = 0

            recomendacao = (
                "classificar_colunas_nao_mapeadas_"
                "antes_da_aprovacao"
            )

            justificativa = (
                "A chave nao apresentou duplicidades, mas existem "
                "colunas ainda sem papel canonico aprovado."
            )

        elif qtd_unidades_divergentes > 0:
            edicoes_com_solucao = 0

            recomendacao = (
                "revisar_unidades_antes_da_aprovacao"
            )

            justificativa = (
                "A identidade e estruturalmente consistente, "
                "mas ha divergencia de unidade candidata."
            )

        else:
            edicoes_com_solucao = 0

            recomendacao = (
                "especificacao_estruturalmente_pronta_"
                "para_aprovacao_humana"
            )

            justificativa = (
                "Todas as edicoes foram mapeadas, sem duplicidades "
                "internas e sem colunas nao mapeadas."
            )

        recomendacoes.append({
            "id_serie_semantica": (
                serie
            ),
            "qtd_ocorrencias_colunas_nao_mapeadas": str(
                qtd_nao_mapeadas
            ),
            "qtd_grupos_duplicados": str(
                qtd_duplicidades
            ),
            "qtd_unidades_divergentes": str(
                qtd_unidades_divergentes
            ),
            "qtd_chaves_revisadas_diagnostico_anterior": limpar(
                revisao.get(
                    "qtd_chaves_com_valores_revisados"
                )
            ),
            "qtd_edicoes_serie_002_com_candidato_sem_ambiguidade": str(
                edicoes_com_solucao
            ),
            "recomendacao": (
                recomendacao
            ),
            "justificativa": (
                justificativa
            ),
            "status_decisao": (
                "aguarda_curadoria_humana"
            ),
        })

    # ---------------------------------------------------------------
    # Escrita
    # ---------------------------------------------------------------

    campos_nao_mapeadas = [
        "id_serie_semantica",
        "nome_coluna_normalizado",
        "nomes_originais",
        "codigos_editoriais",
        "anos_edicao",
        "qtd_ocorrencias",
        "taxa_numerica_min",
        "taxa_numerica_max",
        "qtd_distintos_max",
        "unidades_candidatas",
        "valores_frequentes_json",
        "classificacao_automatica",
        "decisao_pendente",
        "status_curadoria",
    ]

    campos_consistencia = [
        "id_serie_semantica",
        "nome_canonico_candidato",
        "papel_candidato",
        "qtd_edicoes_cobertas",
        "qtd_edicoes_esperadas",
        "nomes_originais",
        "nomes_normalizados",
        "unidades_identificadas",
        "status_consistencia",
    ]

    campos_duplicidades = [
        "codigo_recurso_refinado",
        "ano_edicao",
        "numero_grupo",
        "campo_normalizado",
        "estado_normalizado",
        "qtd_linhas_grupo",
        "qtd_registros_distintos",
        "qtd_linhas_exatas_excedentes",
        "tipo_duplicidade",
        "colunas_com_valores_diferentes",
        "valores_diferentes_json",
        "status_curadoria",
    ]

    campos_candidatos = [
        "codigo_recurso_refinado",
        "ano_edicao",
        "qtd_colunas_adicionais",
        "colunas_adicionais",
        "qtd_chaves",
        "qtd_grupos_ambiguos",
        "qtd_registros_distintos_ambiguos",
        "qtd_componentes_vazios",
        "fl_elimina_ambiguidades",
        "classificacao",
    ]

    campos_recomendacoes = [
        "id_serie_semantica",
        "qtd_ocorrencias_colunas_nao_mapeadas",
        "qtd_grupos_duplicados",
        "qtd_unidades_divergentes",
        "qtd_chaves_revisadas_diagnostico_anterior",
        "qtd_edicoes_serie_002_com_candidato_sem_ambiguidade",
        "recomendacao",
        "justificativa",
        "status_decisao",
    ]

    escrever_csv_atomico(
        ARQ_COLUNAS_NAO_MAPEADAS,
        colunas_nao_mapeadas,
        campos_nao_mapeadas,
    )

    escrever_csv_atomico(
        ARQ_CONSISTENCIA,
        consistencia,
        campos_consistencia,
    )

    escrever_csv_atomico(
        ARQ_DUPLICIDADES,
        duplicidades,
        campos_duplicidades,
    )

    escrever_csv_atomico(
        ARQ_CANDIDATOS_CHAVE,
        candidatos_chave,
        campos_candidatos,
    )

    escrever_csv_atomico(
        ARQ_RECOMENDACOES,
        recomendacoes,
        campos_recomendacoes,
    )

    qtd_ocorrencias_nao_mapeadas = sum(
        inteiro(
            row.get(
                "qtd_ocorrencias"
            )
        )
        for row in colunas_nao_mapeadas
    )

    qtd_duplicidades_exatas = sum(
        1
        for row in duplicidades
        if row[
            "tipo_duplicidade"
        ]
        == "duplicidade_exata"
    )

    qtd_duplicidades_substantivas = sum(
        1
        for row in duplicidades
        if row[
            "tipo_duplicidade"
        ]
        == "duplicidade_substantiva"
    )

    qtd_edicoes_com_candidato_sem_ambiguidade = sum(
        1
        for row in melhores_por_edicao.values()
        if row
        and row[
            "fl_elimina_ambiguidades"
        ]
        == "1"
    )

    criterios = {
        "dossie_tecnico_aprovado": (
            status_dossie
            == STATUS_DOSSIE_ESPERADO
        ),
        "4_series_piloto_recebidas": (
            len(especificacoes) == 4
        ),
        "20_edicoes_recebidas": (
            len(testes_chaves) == 20
        ),
        "28_ocorrencias_nao_mapeadas_diagnosticadas": (
            qtd_ocorrencias_nao_mapeadas
            == 28
        ),
        "8_edicoes_da_serie_002_analisadas": (
            len(edicoes_cadastro) == 8
        ),
        "duplicidades_da_serie_002_detalhadas": (
            len(duplicidades) > 0
        ),
        "candidatos_de_chave_gerados": (
            len(candidatos_chave) > 8
        ),
        "4_recomendacoes_geradas": (
            len(recomendacoes) == 4
        ),
        "nenhum_csv_transformado": True,
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DIAGNOSTICO_DE_CURADORIA_DOS_"
        "PILOTOS_PARA_DECISAO_HUMANA_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_DIAGNOSTICO_DE_CURADORIA_PILOTOS_SECAO_02"
    )

    resumo = [{
        "qtd_series_piloto": str(
            len(especificacoes)
        ),
        "qtd_edicoes_analisadas": str(
            len(testes_chaves)
        ),
        "qtd_conceitos_nao_mapeados": str(
            len(colunas_nao_mapeadas)
        ),
        "qtd_ocorrencias_colunas_nao_mapeadas": str(
            qtd_ocorrencias_nao_mapeadas
        ),
        "qtd_grupos_duplicados_detalhados_serie_002": str(
            len(duplicidades)
        ),
        "qtd_grupos_duplicidade_exata": str(
            qtd_duplicidades_exatas
        ),
        "qtd_grupos_duplicidade_substantiva": str(
            qtd_duplicidades_substantivas
        ),
        "qtd_candidatos_chave_testados": str(
            len(candidatos_chave)
        ),
        "qtd_edicoes_serie_002_com_candidato_sem_ambiguidade": str(
            qtd_edicoes_com_candidato_sem_ambiguidade
        ),
        "qtd_recomendacoes": str(
            len(recomendacoes)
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
        "# Curadoria Dirigida dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Séries piloto: "
            f"{len(especificacoes)}"
        ),
        (
            f"- Edições analisadas: "
            f"{len(testes_chaves)}"
        ),
        (
            f"- Conceitos não mapeados: "
            f"{len(colunas_nao_mapeadas)}"
        ),
        (
            f"- Ocorrências de colunas não mapeadas: "
            f"{qtd_ocorrencias_nao_mapeadas}"
        ),
        (
            f"- Grupos detalhados da série 002: "
            f"{len(duplicidades)}"
        ),
        (
            f"- Grupos de duplicidade exata: "
            f"{qtd_duplicidades_exatas}"
        ),
        (
            f"- Grupos de duplicidade substantiva: "
            f"{qtd_duplicidades_substantivas}"
        ),
        (
            f"- Candidatos de chave testados: "
            f"{len(candidatos_chave)}"
        ),
        (
            "- Edições da série 002 com candidato "
            f"sem ambiguidade: "
            f"{qtd_edicoes_com_candidato_sem_ambiguidade}/8"
        ),
        f"- Erros técnicos: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "Duplicidade exata significa repetição integral "
            "do conteúdo de negócio."
        ),
        (
            "Duplicidade substantiva significa que a chave atual "
            "agrupa registros diferentes."
        ),
        (
            "Os candidatos de chave são evidências técnicas e "
            "não foram aprovados automaticamente."
        ),
        (
            "Nenhum CSV tratado foi produzido."
        ),
        "",
        "## Recomendações por série",
        "",
    ]

    for row in recomendacoes:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Colunas não mapeadas: "
                f"{row['qtd_ocorrencias_colunas_nao_mapeadas']}"
            ),
            (
                f"- Grupos duplicados: "
                f"{row['qtd_grupos_duplicados']}"
            ),
            (
                f"- Recomendação: "
                f"{row['recomendacao']}"
            ),
            (
                f"- Justificativa: "
                f"{row['justificativa']}"
            ),
            "",
        ])

    linhas_qa.extend([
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
            "## Erros técnicos",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:200]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas_qa),
    )

    relatorio = [
        "BLOCO 02H-F-D — CURADORIA DIRIGIDA DOS PILOTOS",
        "=" * 108,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Séries piloto: {len(especificacoes)}",
        f"Edições analisadas: {len(testes_chaves)}",
        (
            "Ocorrências não mapeadas: "
            f"{qtd_ocorrencias_nao_mapeadas}"
        ),
        (
            "Duplicidades detalhadas série 002: "
            f"{len(duplicidades)}"
        ),
        (
            "Duplicidades exatas: "
            f"{qtd_duplicidades_exatas}"
        ),
        (
            "Duplicidades substantivas: "
            f"{qtd_duplicidades_substantivas}"
        ),
        (
            "Candidatos de chave testados: "
            f"{len(candidatos_chave)}"
        ),
        (
            "Edições com candidato sem ambiguidade: "
            f"{qtd_edicoes_com_candidato_sem_ambiguidade}/8"
        ),
        f"Erros: {len(erros)}",
        "",
        "COLUNAS NÃO MAPEADAS",
        "=" * 108,
    ]

    for row in colunas_nao_mapeadas:
        relatorio.extend([
            "",
            (
                f"{row['id_serie_semantica']} | "
                f"{row['nome_coluna_normalizado']}"
            ),
            (
                f"  originais={row['nomes_originais']}"
            ),
            (
                f"  anos={row['anos_edicao']} | "
                f"ocorrências={row['qtd_ocorrencias']}"
            ),
            (
                f"  classificação="
                f"{row['classificacao_automatica']}"
            ),
            (
                f"  valores="
                f"{row['valores_frequentes_json']}"
            ),
        ])

    relatorio.extend([
        "",
        "MELHOR CANDIDATO DE CHAVE POR EDIÇÃO — SÉRIE 002",
        "=" * 108,
    ])

    for ano in sorted(
        melhores_por_edicao,
        key=inteiro,
    ):
        row = melhores_por_edicao[
            ano
        ]

        if row is None:
            relatorio.append(
                f"{ano}: nenhum candidato disponível"
            )

            continue

        relatorio.append(
            " | ".join([
                ano,
                (
                    row[
                        "colunas_adicionais"
                    ]
                    or "sem_coluna_adicional"
                ),
                (
                    "ambiguidades="
                    + row[
                        "qtd_grupos_ambiguos"
                    ]
                ),
                (
                    "vazios="
                    + row[
                        "qtd_componentes_vazios"
                    ]
                ),
                (
                    "elimina="
                    + row[
                        "fl_elimina_ambiguidades"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "RECOMENDAÇÕES",
        "=" * 108,
    ])

    for row in recomendacoes:
        relatorio.extend([
            "",
            row[
                "id_serie_semantica"
            ],
            (
                "  recomendação="
                + row["recomendacao"]
            ),
            (
                "  justificativa="
                + row["justificativa"]
            ),
        ])

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 108,
        ])

        relatorio.extend(erros)

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(relatorio)
        + "\n",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"series={len(especificacoes)} | "
            f"edicoes={len(testes_chaves)} | "
            f"nao_mapeadas={qtd_ocorrencias_nao_mapeadas} | "
            f"duplicidades={len(duplicidades)} | "
            f"exatas={qtd_duplicidades_exatas} | "
            f"substantivas={qtd_duplicidades_substantivas} | "
            f"candidatos={len(candidatos_chave)} | "
            f"solucoes={qtd_edicoes_com_candidato_sem_ambiguidade} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Curadoria dirigida processada."
    )
    print(
        f"[OK] Series: "
        f"{len(especificacoes)}"
    )
    print(
        f"[OK] Edicoes: "
        f"{len(testes_chaves)}"
    )
    print(
        f"[OK] Ocorrencias nao mapeadas: "
        f"{qtd_ocorrencias_nao_mapeadas}"
    )
    print(
        f"[OK] Duplicidades detalhadas: "
        f"{len(duplicidades)}"
    )
    print(
        f"[OK] Duplicidades exatas: "
        f"{qtd_duplicidades_exatas}"
    )
    print(
        f"[OK] Duplicidades substantivas: "
        f"{qtd_duplicidades_substantivas}"
    )
    print(
        f"[OK] Candidatos de chave: "
        f"{len(candidatos_chave)}"
    )
    print(
        f"[OK] Edicoes com solucao: "
        f"{qtd_edicoes_com_candidato_sem_ambiguidade}/8"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Nao mapeadas: "
        f"{ARQ_COLUNAS_NAO_MAPEADAS}"
    )
    print(
        f"[OK] Duplicidades: "
        f"{ARQ_DUPLICIDADES}"
    )
    print(
        f"[OK] Candidatos: "
        f"{ARQ_CANDIDATOS_CHAVE}"
    )
    print(
        f"[OK] Recomendacoes: "
        f"{ARQ_RECOMENDACOES}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
