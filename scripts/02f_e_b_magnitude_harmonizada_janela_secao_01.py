from __future__ import annotations

import csv
import json
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path


getcontext().prec = 50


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
    / "anp_anuario_historico_harmonizado_segmentado_piloto_secao_01.csv"
)

ARQ_CHAVES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_chaves_harmonizadas_piloto_secao_01.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_series_harmonizadas_piloto_secao_01.csv"
)

ARQ_MAGNITUDE = (
    CATALOGO_DIR
    / "anp_anuario_classificacao_magnitude_revisoes_harmonizadas_secao_01.csv"
)

ARQ_RESUMO_MAGNITUDE = (
    CATALOGO_DIR
    / "anp_anuario_resumo_magnitude_revisoes_harmonizadas_series_secao_01.csv"
)

ARQ_JANELA = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_janela_temporal_2024_2025_secao_01.csv"
)

ARQ_EXCLUSIVAS = (
    CATALOGO_DIR
    / "anp_anuario_chaves_exclusivas_2024_2025_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_magnitude_harmonizada_janela_temporal_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_e_b_magnitude_harmonizada_janela_secao_01.log"
)

AUSENTE = "__AUSENTE__"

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

    return str(valor).strip()


def inteiro(
    valor: str | None,
) -> int:
    texto = limpar(valor)

    return int(texto) if texto.isdigit() else 0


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


def decimal_ou_none(
    valor: str,
) -> Decimal | None:
    texto = limpar(valor)

    if texto in {
        "",
        AUSENTE,
    }:
        return None

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def formatar_decimal(
    valor: Decimal | None,
) -> str:
    if valor is None:
        return ""

    texto = format(
        valor,
        "f",
    )

    if "." in texto:
        texto = texto.rstrip(
            "0"
        ).rstrip(".")

    if texto in {
        "",
        "-0",
        "+0",
    }:
        return "0"

    return texto


def diferenca_relativa(
    valor_a: Decimal,
    valor_b: Decimal,
) -> Decimal:
    diferenca = abs(
        valor_a - valor_b
    )

    denominador = max(
        abs(valor_a),
        abs(valor_b),
        Decimal("1E-30"),
    )

    return diferenca / denominador


def classificar_magnitude(
    amplitude_relativa: Decimal,
) -> tuple[str, str]:
    if amplitude_relativa == 0:
        return (
            "sem_diferenca_numerica",
            "Valores numericamente idênticos.",
        )

    if amplitude_relativa <= Decimal(
        "0.000000000001"
    ):
        return (
            "equivalente_precisao_computacional",
            (
                "Diferença compatível com representação "
                "ou precisão computacional."
            ),
        )

    if amplitude_relativa <= Decimal(
        "0.0001"
    ):
        return (
            "equivalente_arredondamento",
            "Diferença relativa de até 0,01%.",
        )

    if amplitude_relativa <= Decimal(
        "0.001"
    ):
        return (
            "revisao_muito_pequena",
            (
                "Diferença relativa acima de 0,01% "
                "e até 0,1%."
            ),
        )

    if amplitude_relativa <= Decimal(
        "0.01"
    ):
        return (
            "revisao_pequena",
            (
                "Diferença relativa acima de 0,1% "
                "e até 1%."
            ),
        )

    if amplitude_relativa <= Decimal(
        "0.05"
    ):
        return (
            "revisao_moderada",
            (
                "Diferença relativa acima de 1% "
                "e até 5%."
            ),
        )

    return (
        "revisao_material",
        "Diferença relativa superior a 5%.",
    )


def percentual(
    numerador: int,
    denominador: int,
) -> str:
    if denominador == 0:
        return "0.0000"

    return f"{numerador / denominador:.4f}"


def ordenar_anos(
    valores: set[str],
) -> list[str]:
    return sorted(
        valores,
        key=inteiro,
    )


def distribuicao_anos(
    ids: set[str],
    mapa: dict[str, dict[str, str]],
) -> Counter:
    return Counter(
        limpar(
            mapa[id_chave].get(
                "ano_observacao"
            )
        )
        for id_chave in ids
        if id_chave in mapa
    )


def resumo_distribuicao(
    contagem: Counter,
) -> tuple[str, int, str]:
    if not contagem:
        return "", 0, "0.0000"

    ano_modal, quantidade = (
        contagem.most_common(1)[0]
    )

    total = sum(
        contagem.values()
    )

    return (
        ano_modal,
        quantidade,
        percentual(
            quantidade,
            total,
        ),
    )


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
        ARQ_CHAVES,
        ARQ_SERIES,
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

    historico = ler_csv(
        ARQ_HISTORICO
    )

    chaves = ler_csv(
        ARQ_CHAVES
    )

    series = ler_csv(
        ARQ_SERIES
    )

    erros = []

    historico_por_chave: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in historico:
        historico_por_chave[
            (
                limpar(
                    row.get(
                        "codigo_recurso"
                    )
                ),
                limpar(
                    row.get(
                        "id_chave_observacao_harmonizada"
                    )
                ),
            )
        ].append(row)

    chaves_revisadas = [
        row
        for row in chaves
        if limpar(
            row.get(
                "classificacao_historica"
            )
        )
        == "revisada_entre_edicoes"
    ]

    classificacoes = []
    resumo_por_serie: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    for indice, chave_row in enumerate(
        chaves_revisadas,
        start=1,
    ):
        codigo = limpar(
            chave_row.get(
                "codigo_recurso"
            )
        )

        id_chave = limpar(
            chave_row.get(
                "id_chave_observacao_harmonizada"
            )
        )

        registros = historico_por_chave.get(
            (
                codigo,
                id_chave,
            ),
            [],
        )

        if not registros:
            erros.append(
                f"historico_ausente:"
                f"{codigo}:{id_chave}"
            )
            continue

        registros.sort(
            key=lambda row: (
                inteiro(
                    row.get(
                        "ano_anuario"
                    )
                ),
                limpar(
                    row.get(
                        "id_registro"
                    )
                ),
            )
        )

        por_edicao: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        for row in registros:
            por_edicao[
                limpar(
                    row.get("ano_anuario")
                )
            ].append(row)

        edicoes = sorted(
            por_edicao,
            key=inteiro,
        )

        valores_por_edicao = {}
        representantes = []

        possui_ausente = False
        possui_nao_numerico = False
        edicoes_ambiguas = []

        for edicao in edicoes:
            valores = sorted({
                limpar(
                    row.get(
                        "valor_medida_comparacao"
                    )
                )
                for row in por_edicao[
                    edicao
                ]
            })

            valores_por_edicao[
                edicao
            ] = valores

            if len(valores) != 1:
                edicoes_ambiguas.append(
                    edicao
                )
                continue

            valor_texto = valores[0]

            if valor_texto == AUSENTE:
                possui_ausente = True
                continue

            valor_decimal = decimal_ou_none(
                valor_texto
            )

            if valor_decimal is None:
                possui_nao_numerico = True
                continue

            representantes.append(
                (
                    edicao,
                    valor_decimal,
                    valor_texto,
                )
            )

        valores_decimais = [
            item[1]
            for item in representantes
        ]

        valor_minimo = (
            min(valores_decimais)
            if valores_decimais
            else None
        )

        valor_maximo = (
            max(valores_decimais)
            if valores_decimais
            else None
        )

        amplitude_absoluta = None
        amplitude_relativa = None

        if (
            valor_minimo is not None
            and valor_maximo is not None
        ):
            amplitude_absoluta = (
                valor_maximo
                - valor_minimo
            )

            amplitude_relativa = (
                diferenca_relativa(
                    valor_minimo,
                    valor_maximo,
                )
            )

        primeira_edicao = ""
        ultima_edicao = ""
        valor_primeira = None
        valor_ultima = None
        diferenca_primeira_ultima = None
        diferenca_rel_primeira_ultima = None

        if representantes:
            primeira_edicao = (
                representantes[0][0]
            )

            ultima_edicao = (
                representantes[-1][0]
            )

            valor_primeira = (
                representantes[0][1]
            )

            valor_ultima = (
                representantes[-1][1]
            )

            diferenca_primeira_ultima = abs(
                valor_ultima
                - valor_primeira
            )

            diferenca_rel_primeira_ultima = (
                diferenca_relativa(
                    valor_primeira,
                    valor_ultima,
                )
            )

        mudancas_sequenciais = []

        for anterior, atual in zip(
            representantes,
            representantes[1:],
        ):
            mudancas_sequenciais.append(
                diferenca_relativa(
                    anterior[1],
                    atual[1],
                )
            )

        max_mudanca_sequencial = (
            max(mudancas_sequenciais)
            if mudancas_sequenciais
            else None
        )

        mediana_mudanca_sequencial = (
            Decimal(
                str(
                    statistics.median(
                        [
                            float(valor)
                            for valor
                            in mudancas_sequenciais
                        ]
                    )
                )
            )
            if mudancas_sequenciais
            else None
        )

        if edicoes_ambiguas:
            classificacao = (
                "revisar_edicao_ambigua"
            )

            justificativa = (
                "Uma edição possui mais de um "
                "valor para a chave."
            )

        elif possui_ausente:
            classificacao = (
                "revisar_medida_ausente"
            )

            justificativa = (
                "A medida está ausente em pelo "
                "menos uma edição."
            )

        elif possui_nao_numerico:
            classificacao = (
                "revisar_valor_nao_numerico"
            )

            justificativa = (
                "Foi encontrado valor não numérico."
            )

        elif amplitude_relativa is None:
            classificacao = (
                "revisar_historico_insuficiente"
            )

            justificativa = (
                "Não há valores numéricos suficientes."
            )

        else:
            (
                classificacao,
                justificativa,
            ) = classificar_magnitude(
                amplitude_relativa
            )

        classificacoes.append({
            "codigo_recurso": codigo,
            "id_chave_observacao_harmonizada": (
                id_chave
            ),
            "chave_final_json": limpar(
                chave_row.get(
                    "chave_final_json"
                )
            ),
            "nome_medida": limpar(
                chave_row.get(
                    "nome_medida"
                )
            ),
            "qtd_registros": str(
                len(registros)
            ),
            "qtd_edicoes": str(
                len(edicoes)
            ),
            "edicoes_anuario": "|".join(
                edicoes
            ),
            "valores_por_edicao_json": (
                json.dumps(
                    valores_por_edicao,
                    ensure_ascii=False,
                )
            ),
            "fl_medida_ausente": (
                "1"
                if possui_ausente
                else "0"
            ),
            "fl_valor_nao_numerico": (
                "1"
                if possui_nao_numerico
                else "0"
            ),
            "edicoes_ambiguas": (
                "|".join(
                    edicoes_ambiguas
                )
            ),
            "primeira_edicao_numerica": (
                primeira_edicao
            ),
            "ultima_edicao_numerica": (
                ultima_edicao
            ),
            "valor_primeira_edicao": (
                formatar_decimal(
                    valor_primeira
                )
            ),
            "valor_ultima_edicao": (
                formatar_decimal(
                    valor_ultima
                )
            ),
            "valor_minimo": (
                formatar_decimal(
                    valor_minimo
                )
            ),
            "valor_maximo": (
                formatar_decimal(
                    valor_maximo
                )
            ),
            "amplitude_absoluta": (
                formatar_decimal(
                    amplitude_absoluta
                )
            ),
            "amplitude_relativa": (
                formatar_decimal(
                    amplitude_relativa
                )
            ),
            "amplitude_percentual": (
                formatar_decimal(
                    (
                        amplitude_relativa
                        * Decimal("100")
                    )
                    if amplitude_relativa
                    is not None
                    else None
                )
            ),
            "diferenca_primeira_ultima": (
                formatar_decimal(
                    diferenca_primeira_ultima
                )
            ),
            "diferenca_relativa_primeira_ultima": (
                formatar_decimal(
                    diferenca_rel_primeira_ultima
                )
            ),
            "max_mudanca_sequencial_relativa": (
                formatar_decimal(
                    max_mudanca_sequencial
                )
            ),
            "mediana_mudanca_sequencial_relativa": (
                formatar_decimal(
                    mediana_mudanca_sequencial
                )
            ),
            "classificacao_magnitude": (
                classificacao
            ),
            "justificativa_classificacao": (
                justificativa
            ),
        })

        resumo_por_serie[
            codigo
        ]["chaves_revisadas"] += 1

        resumo_por_serie[
            codigo
        ][classificacao] += 1

        if (
            indice == 1
            or indice % 1000 == 0
        ):
            print(
                f"[PROGRESSO REVISOES] "
                f"{indice}/"
                f"{len(chaves_revisadas)} | "
                f"{codigo} | "
                f"{classificacao}"
            )

    classificacoes_possiveis = [
        "sem_diferenca_numerica",
        "equivalente_precisao_computacional",
        "equivalente_arredondamento",
        "revisao_muito_pequena",
        "revisao_pequena",
        "revisao_moderada",
        "revisao_material",
        "revisar_medida_ausente",
        "revisar_valor_nao_numerico",
        "revisar_edicao_ambigua",
        "revisar_historico_insuficiente",
    ]

    resumo_magnitude = []

    for codigo in sorted(
        resumo_por_serie
    ):
        contagem = resumo_por_serie[
            codigo
        ]

        row = {
            "codigo_recurso": codigo,
            "qtd_chaves_revisadas": str(
                contagem[
                    "chaves_revisadas"
                ]
            ),
        }

        for classificacao in (
            classificacoes_possiveis
        ):
            row[classificacao] = str(
                contagem[classificacao]
            )

        row[
            "qtd_equivalencias_numericas"
        ] = str(
            contagem[
                "sem_diferenca_numerica"
            ]
            + contagem[
                "equivalente_precisao_computacional"
            ]
            + contagem[
                "equivalente_arredondamento"
            ]
        )

        row[
            "qtd_revisoes_efetivas"
        ] = str(
            contagem[
                "revisao_muito_pequena"
            ]
            + contagem[
                "revisao_pequena"
            ]
            + contagem[
                "revisao_moderada"
            ]
            + contagem[
                "revisao_material"
            ]
        )

        resumo_magnitude.append(
            row
        )

    por_serie_edicao: dict[
        str,
        dict[
            str,
            dict[str, dict[str, str]],
        ],
    ] = defaultdict(
        lambda: defaultdict(dict)
    )

    for row in historico:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        edicao = limpar(
            row.get("ano_anuario")
        )

        id_chave = limpar(
            row.get(
                "id_chave_observacao_harmonizada"
            )
        )

        if (
            id_chave
            in por_serie_edicao[
                codigo
            ][edicao]
        ):
            erros.append(
                f"duplicidade_edicao:"
                f"{codigo}:{edicao}:{id_chave}"
            )

        por_serie_edicao[
            codigo
        ][edicao][id_chave] = row

    diagnostico_janela = []
    exclusivas_saida = []

    codigos = sorted({
        limpar(
            row.get("codigo_recurso")
        )
        for row in series
    })

    for codigo in codigos:
        mapa_2024 = (
            por_serie_edicao[
                codigo
            ].get("2024", {})
        )

        mapa_2025 = (
            por_serie_edicao[
                codigo
            ].get("2025", {})
        )

        ids_2024 = set(
            mapa_2024
        )

        ids_2025 = set(
            mapa_2025
        )

        sobrepostas = (
            ids_2024 & ids_2025
        )

        somente_2024 = (
            ids_2024 - ids_2025
        )

        somente_2025 = (
            ids_2025 - ids_2024
        )

        anos_2024 = {
            limpar(
                row.get(
                    "ano_observacao"
                )
            )
            for row in mapa_2024.values()
        }

        anos_2025 = {
            limpar(
                row.get(
                    "ano_observacao"
                )
            )
            for row in mapa_2025.values()
        }

        anos_comuns = (
            anos_2024 & anos_2025
        )

        anos_apenas_2024 = (
            anos_2024 - anos_2025
        )

        anos_apenas_2025 = (
            anos_2025 - anos_2024
        )

        distribuicao_2024 = (
            distribuicao_anos(
                somente_2024,
                mapa_2024,
            )
        )

        distribuicao_2025 = (
            distribuicao_anos(
                somente_2025,
                mapa_2025,
            )
        )

        (
            ano_modal_2024,
            qtd_modal_2024,
            proporcao_modal_2024,
        ) = resumo_distribuicao(
            distribuicao_2024
        )

        (
            ano_modal_2025,
            qtd_modal_2025,
            proporcao_modal_2025,
        ) = resumo_distribuicao(
            distribuicao_2025
        )

        exclusivas_janela_2024 = sum(
            quantidade
            for ano, quantidade
            in distribuicao_2024.items()
            if ano in anos_apenas_2024
        )

        exclusivas_comuns_2024 = sum(
            quantidade
            for ano, quantidade
            in distribuicao_2024.items()
            if ano in anos_comuns
        )

        exclusivas_janela_2025 = sum(
            quantidade
            for ano, quantidade
            in distribuicao_2025.items()
            if ano in anos_apenas_2025
        )

        exclusivas_comuns_2025 = sum(
            quantidade
            for ano, quantidade
            in distribuicao_2025.items()
            if ano in anos_comuns
        )

        total_exclusivas = (
            len(somente_2024)
            + len(somente_2025)
        )

        explicadas_janela = (
            exclusivas_janela_2024
            + exclusivas_janela_2025
        )

        proporcao_explicada = (
            explicadas_janela
            / total_exclusivas
            if total_exclusivas
            else 1
        )

        if proporcao_explicada >= 0.90:
            classificacao_janela = (
                "janela_temporal_predominante"
            )

        elif proporcao_explicada >= 0.60:
            classificacao_janela = (
                "janela_temporal_com_"
                "mudancas_adicionais"
            )

        else:
            classificacao_janela = (
                "mudancas_dimensionais_ou_"
                "de_cobertura_relevantes"
            )

        diagnostico_janela.append({
            "codigo_recurso": codigo,
            "qtd_chaves_2024": str(
                len(ids_2024)
            ),
            "qtd_chaves_2025": str(
                len(ids_2025)
            ),
            "qtd_chaves_sobrepostas": str(
                len(sobrepostas)
            ),
            "taxa_sobreposicao_sobre_2024": (
                percentual(
                    len(sobrepostas),
                    len(ids_2024),
                )
            ),
            "taxa_sobreposicao_sobre_2025": (
                percentual(
                    len(sobrepostas),
                    len(ids_2025),
                )
            ),
            "anos_2024": "|".join(
                ordenar_anos(
                    anos_2024
                )
            ),
            "anos_2025": "|".join(
                ordenar_anos(
                    anos_2025
                )
            ),
            "anos_comuns": "|".join(
                ordenar_anos(
                    anos_comuns
                )
            ),
            "anos_apenas_2024": "|".join(
                ordenar_anos(
                    anos_apenas_2024
                )
            ),
            "anos_apenas_2025": "|".join(
                ordenar_anos(
                    anos_apenas_2025
                )
            ),
            "qtd_somente_2024": str(
                len(somente_2024)
            ),
            "qtd_somente_2025": str(
                len(somente_2025)
            ),
            "qtd_somente_2024_explicada_por_ano": str(
                exclusivas_janela_2024
            ),
            "qtd_somente_2024_em_ano_comum": str(
                exclusivas_comuns_2024
            ),
            "qtd_somente_2025_explicada_por_ano": str(
                exclusivas_janela_2025
            ),
            "qtd_somente_2025_em_ano_comum": str(
                exclusivas_comuns_2025
            ),
            "ano_modal_somente_2024": (
                ano_modal_2024
            ),
            "qtd_ano_modal_somente_2024": str(
                qtd_modal_2024
            ),
            "proporcao_ano_modal_somente_2024": (
                proporcao_modal_2024
            ),
            "ano_modal_somente_2025": (
                ano_modal_2025
            ),
            "qtd_ano_modal_somente_2025": str(
                qtd_modal_2025
            ),
            "proporcao_ano_modal_somente_2025": (
                proporcao_modal_2025
            ),
            "proporcao_exclusivas_explicadas_pela_janela": (
                f"{proporcao_explicada:.4f}"
            ),
            "distribuicao_somente_2024_json": (
                json.dumps(
                    dict(
                        sorted(
                            distribuicao_2024.items(),
                            key=lambda item: inteiro(
                                item[0]
                            ),
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "distribuicao_somente_2025_json": (
                json.dumps(
                    dict(
                        sorted(
                            distribuicao_2025.items(),
                            key=lambda item: inteiro(
                                item[0]
                            ),
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "classificacao_janela": (
                classificacao_janela
            ),
        })

        for lado, ids, mapa, anos_exclusivos in [
            (
                "somente_2024",
                somente_2024,
                mapa_2024,
                anos_apenas_2024,
            ),
            (
                "somente_2025",
                somente_2025,
                mapa_2025,
                anos_apenas_2025,
            ),
        ]:
            for id_chave in sorted(ids):
                row = mapa[id_chave]

                ano_observacao = limpar(
                    row.get(
                        "ano_observacao"
                    )
                )

                if ano_observacao in anos_exclusivos:
                    motivo = (
                        "movimento_da_janela_temporal"
                    )
                else:
                    motivo = (
                        "chave_exclusiva_em_ano_comum"
                    )

                exclusivas_saida.append({
                    "codigo_recurso": codigo,
                    "lado_exclusividade": lado,
                    "id_chave_observacao_harmonizada": (
                        id_chave
                    ),
                    "ano_observacao": (
                        ano_observacao
                    ),
                    "ano_anuario": limpar(
                        row.get(
                            "ano_anuario"
                        )
                    ),
                    "chave_final_json": limpar(
                        row.get(
                            "chave_final_json"
                        )
                    ),
                    "dimensoes_comparacao_json": (
                        limpar(
                            row.get(
                                "dimensoes_comparacao_json"
                            )
                        )
                    ),
                    "nome_medida": limpar(
                        row.get(
                            "nome_medida"
                        )
                    ),
                    "valor_medida": limpar(
                        row.get(
                            "valor_medida"
                        )
                    ),
                    "id_registro": limpar(
                        row.get(
                            "id_registro"
                        )
                    ),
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
                    "motivo_diagnostico": motivo,
                })

    classificacoes.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row[
                "classificacao_magnitude"
            ],
            row[
                "id_chave_observacao_harmonizada"
            ],
        )
    )

    exclusivas_saida.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row[
                "lado_exclusividade"
            ],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_chave_observacao_harmonizada"
            ],
        )
    )

    campos_magnitude = [
        "codigo_recurso",
        "id_chave_observacao_harmonizada",
        "chave_final_json",
        "nome_medida",
        "qtd_registros",
        "qtd_edicoes",
        "edicoes_anuario",
        "valores_por_edicao_json",
        "fl_medida_ausente",
        "fl_valor_nao_numerico",
        "edicoes_ambiguas",
        "primeira_edicao_numerica",
        "ultima_edicao_numerica",
        "valor_primeira_edicao",
        "valor_ultima_edicao",
        "valor_minimo",
        "valor_maximo",
        "amplitude_absoluta",
        "amplitude_relativa",
        "amplitude_percentual",
        "diferenca_primeira_ultima",
        "diferenca_relativa_primeira_ultima",
        "max_mudanca_sequencial_relativa",
        "mediana_mudanca_sequencial_relativa",
        "classificacao_magnitude",
        "justificativa_classificacao",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_chaves_revisadas",
        *classificacoes_possiveis,
        "qtd_equivalencias_numericas",
        "qtd_revisoes_efetivas",
    ]

    campos_janela = [
        "codigo_recurso",
        "qtd_chaves_2024",
        "qtd_chaves_2025",
        "qtd_chaves_sobrepostas",
        "taxa_sobreposicao_sobre_2024",
        "taxa_sobreposicao_sobre_2025",
        "anos_2024",
        "anos_2025",
        "anos_comuns",
        "anos_apenas_2024",
        "anos_apenas_2025",
        "qtd_somente_2024",
        "qtd_somente_2025",
        "qtd_somente_2024_explicada_por_ano",
        "qtd_somente_2024_em_ano_comum",
        "qtd_somente_2025_explicada_por_ano",
        "qtd_somente_2025_em_ano_comum",
        "ano_modal_somente_2024",
        "qtd_ano_modal_somente_2024",
        "proporcao_ano_modal_somente_2024",
        "ano_modal_somente_2025",
        "qtd_ano_modal_somente_2025",
        "proporcao_ano_modal_somente_2025",
        "proporcao_exclusivas_explicadas_pela_janela",
        "distribuicao_somente_2024_json",
        "distribuicao_somente_2025_json",
        "classificacao_janela",
    ]

    campos_exclusivas = [
        "codigo_recurso",
        "lado_exclusividade",
        "id_chave_observacao_harmonizada",
        "ano_observacao",
        "ano_anuario",
        "chave_final_json",
        "dimensoes_comparacao_json",
        "nome_medida",
        "valor_medida",
        "id_registro",
        "arquivo_origem",
        "registro_logico_origem",
        "motivo_diagnostico",
    ]

    escrever_csv_atomico(
        ARQ_MAGNITUDE,
        classificacoes,
        campos_magnitude,
    )

    escrever_csv_atomico(
        ARQ_RESUMO_MAGNITUDE,
        resumo_magnitude,
        campos_resumo,
    )

    escrever_csv_atomico(
        ARQ_JANELA,
        diagnostico_janela,
        campos_janela,
    )

    escrever_csv_atomico(
        ARQ_EXCLUSIVAS,
        exclusivas_saida,
        campos_exclusivas,
    )

    total_classificacao = Counter(
        row["classificacao_magnitude"]
        for row in classificacoes
    )

    total_equivalencias = sum(
        total_classificacao[
            classificacao
        ]
        for classificacao in {
            "sem_diferenca_numerica",
            "equivalente_precisao_computacional",
            "equivalente_arredondamento",
        }
    )

    total_revisoes_efetivas = sum(
        total_classificacao[
            classificacao
        ]
        for classificacao in {
            "revisao_muito_pequena",
            "revisao_pequena",
            "revisao_moderada",
            "revisao_material",
        }
    )

    motivos_exclusivas = Counter(
        row["motivo_diagnostico"]
        for row in exclusivas_saida
    )

    criterios = {
        "38299_linhas_historicas": (
            len(historico) == 38299
        ),
        "6399_chaves_revisadas": (
            len(chaves_revisadas) == 6399
        ),
        "6399_chaves_classificadas": (
            len(classificacoes) == 6399
        ),
        "oito_series_resumidas": (
            len(resumo_magnitude) == 8
        ),
        "oito_series_na_janela": (
            len(diagnostico_janela) == 8
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_DEFINICAO_DA_REGRA_DE_CURADORIA"
        if all(criterios.values())
        else "REVISAR_DIAGNOSTICO"
    )

    linhas = []
    linhas.append(
        "# Magnitude Harmonizada e Janela Temporal — Seção 1"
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
    linhas.append("## Magnitude das revisões")
    linhas.append("")
    linhas.append(
        f"- Chaves revisadas recebidas: "
        f"{len(chaves_revisadas)}"
    )
    linhas.append(
        f"- Chaves classificadas: "
        f"{len(classificacoes)}"
    )
    linhas.append(
        f"- Equivalências numéricas: "
        f"{total_equivalencias}"
    )
    linhas.append(
        f"- Revisões efetivas: "
        f"{total_revisoes_efetivas}"
    )
    linhas.append("")

    for classificacao, quantidade in sorted(
        total_classificacao.items()
    ):
        linhas.append(
            f"- {classificacao}: "
            f"{quantidade}"
        )

    linhas.append("")
    linhas.append("## Resumo por série")
    linhas.append("")

    for row in resumo_magnitude:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"revisadas: "
            f"{row['qtd_chaves_revisadas']} | "
            f"equivalências: "
            f"{row['qtd_equivalencias_numericas']} | "
            f"revisões efetivas: "
            f"{row['qtd_revisoes_efetivas']} | "
            f"materiais: "
            f"{row['revisao_material']}"
        )

    linhas.append("")
    linhas.append(
        "## Janela temporal 2024–2025"
    )
    linhas.append("")

    for row in diagnostico_janela:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"anos somente em 2024: "
            f"`{row['anos_apenas_2024'] or 'nenhum'}` | "
            f"anos somente em 2025: "
            f"`{row['anos_apenas_2025'] or 'nenhum'}` | "
            f"exclusivas explicadas pela janela: "
            f"{row['proporcao_exclusivas_explicadas_pela_janela']} | "
            f"classificação: "
            f"{row['classificacao_janela']}"
        )

    linhas.append("")
    linhas.append(
        "## Exclusividades entre 2024 e 2025"
    )
    linhas.append("")

    for motivo, quantidade in sorted(
        motivos_exclusivas.items()
    ):
        linhas.append(
            f"- {motivo}: "
            f"{quantidade}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "As revisões foram recalculadas depois da "
        "harmonização dimensional e do enriquecimento "
        "controlado das regiões."
    )
    linhas.append(
        "As chaves presentes apenas em um anuário foram "
        "separadas entre movimento da janela temporal e "
        "diferenças ocorridas em anos comuns."
    )
    linhas.append(
        "Exclusividades em anos comuns indicam mudanças "
        "dimensionais, entrada ou saída de entidades, "
        "ou alterações na cobertura da fonte."
    )
    linhas.append(
        "Nenhuma edição foi escolhida como definitiva."
    )
    linhas.append(
        "Nenhum CSV bruto ou tratado foi alterado."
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
            f"historico={len(historico)} | "
            f"revisadas={len(chaves_revisadas)} | "
            f"classificadas={len(classificacoes)} | "
            f"equivalencias={total_equivalencias} | "
            f"revisoes_efetivas={total_revisoes_efetivas} | "
            f"exclusivas={len(exclusivas_saida)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Magnitude harmonizada concluida."
    )
    print(
        f"[OK] Chaves revisadas: "
        f"{len(chaves_revisadas)}"
    )
    print(
        f"[OK] Chaves classificadas: "
        f"{len(classificacoes)}"
    )
    print(
        f"[OK] Equivalencias numericas: "
        f"{total_equivalencias}"
    )
    print(
        f"[OK] Revisoes efetivas: "
        f"{total_revisoes_efetivas}"
    )
    print(
        f"[OK] Series na janela: "
        f"{len(diagnostico_janela)}"
    )
    print(
        f"[OK] Chaves exclusivas detalhadas: "
        f"{len(exclusivas_saida)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Magnitude: {ARQ_MAGNITUDE}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO_MAGNITUDE}"
    )
    print(
        f"[OK] Janela: {ARQ_JANELA}"
    )
    print(
        f"[OK] Exclusivas: "
        f"{ARQ_EXCLUSIVAS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
