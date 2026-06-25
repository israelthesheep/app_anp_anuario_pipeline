from __future__ import annotations

import csv
import json
import os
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
    / "anp_anuario_historico_observacoes_piloto_secao_01.csv"
)

ARQ_REVISOES = (
    CATALOGO_DIR
    / "anp_anuario_chaves_revisadas_piloto_secao_01.csv"
)

ARQ_CLASSIFICACAO = (
    CATALOGO_DIR
    / "anp_anuario_classificacao_magnitude_revisoes_piloto_secao_01.csv"
)

ARQ_RESUMO_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_magnitude_revisoes_series_piloto_secao_01.csv"
)

ARQ_DUPLICIDADES = (
    CATALOGO_DIR
    / "anp_anuario_duplicidades_internas_detalhe_piloto_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_magnitude_revisoes_piloto_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_b_magnitude_revisoes_secao_01.log"
)

AUSENTE = "__AUSENTE__"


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
            "Diferença relativa acima de 0,01% e até 0,1%.",
        )

    if amplitude_relativa <= Decimal(
        "0.01"
    ):
        return (
            "revisao_pequena",
            "Diferença relativa acima de 0,1% e até 1%.",
        )

    if amplitude_relativa <= Decimal(
        "0.05"
    ):
        return (
            "revisao_moderada",
            "Diferença relativa acima de 1% e até 5%.",
        )

    return (
        "revisao_material",
        "Diferença relativa superior a 5%.",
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
        ARQ_REVISOES,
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

    revisoes = ler_csv(
        ARQ_REVISOES
    )

    historico_por_chave: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in historico:
        chave = (
            limpar(
                row.get("codigo_recurso")
            ),
            limpar(
                row.get(
                    "id_chave_observacao"
                )
            ),
        )

        historico_por_chave[
            chave
        ].append(row)

    classificacoes = []
    duplicidades = []
    erros = []

    resumo_series: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    chaves_duplicadas = set()

    for indice, resumo in enumerate(
        revisoes,
        start=1,
    ):
        codigo = limpar(
            resumo.get("codigo_recurso")
        )

        id_chave = limpar(
            resumo.get(
                "id_chave_observacao"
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
                    row.get("ano_anuario")
                ),
                limpar(
                    row.get("id_registro")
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

        possui_duplicidade = False
        possui_duplicidade_conflitante = False
        edicoes_duplicadas = []

        valores_unicos_por_edicao: dict[
            str,
            list[str],
        ] = {}

        for edicao in edicoes:
            registros_edicao = (
                por_edicao[edicao]
            )

            valores_edicao = [
                limpar(
                    row.get(
                        "valor_medida_comparacao"
                    )
                )
                for row in registros_edicao
            ]

            valores_distintos = sorted(
                set(valores_edicao)
            )

            valores_unicos_por_edicao[
                edicao
            ] = valores_distintos

            if len(registros_edicao) > 1:
                possui_duplicidade = True
                edicoes_duplicadas.append(
                    edicao
                )

                chaves_duplicadas.add(
                    (
                        codigo,
                        id_chave,
                    )
                )

                if (
                    len(valores_distintos)
                    == 1
                ):
                    classificacao_dup = (
                        "duplicidade_exata"
                    )
                else:
                    classificacao_dup = (
                        "duplicidade_conflitante"
                    )

                    possui_duplicidade_conflitante = True

                duplicidades.append({
                    "codigo_recurso": codigo,
                    "id_chave_observacao": (
                        id_chave
                    ),
                    "chave_natural_json": limpar(
                        resumo.get(
                            "chave_natural_json"
                        )
                    ),
                    "ano_anuario": edicao,
                    "qtd_registros_edicao": str(
                        len(registros_edicao)
                    ),
                    "qtd_valores_distintos": str(
                        len(valores_distintos)
                    ),
                    "valores_distintos_json": (
                        json.dumps(
                            valores_distintos,
                            ensure_ascii=False,
                        )
                    ),
                    "ids_registro_json": (
                        json.dumps(
                            [
                                limpar(
                                    row.get(
                                        "id_registro"
                                    )
                                )
                                for row
                                in registros_edicao
                            ],
                            ensure_ascii=False,
                        )
                    ),
                    "linhas_origem_json": (
                        json.dumps(
                            [
                                limpar(
                                    row.get(
                                        "registro_logico_origem"
                                    )
                                )
                                for row
                                in registros_edicao
                            ],
                            ensure_ascii=False,
                        )
                    ),
                    "classificacao_duplicidade": (
                        classificacao_dup
                    ),
                })

        representantes = []
        possui_ausente = False
        possui_nao_numerico = False
        edicoes_ambiguas = []

        for edicao in edicoes:
            valores = (
                valores_unicos_por_edicao[
                    edicao
                ]
            )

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
        max_mudanca_sequencial = None

        primeira_edicao_numerica = ""
        ultima_edicao_numerica = ""
        valor_primeira_edicao = None
        valor_ultima_edicao = None
        diferenca_primeira_ultima = None
        diferenca_rel_primeira_ultima = None

        if len(representantes) >= 1:
            primeira_edicao_numerica = (
                representantes[0][0]
            )

            ultima_edicao_numerica = (
                representantes[-1][0]
            )

            valor_primeira_edicao = (
                representantes[0][1]
            )

            valor_ultima_edicao = (
                representantes[-1][1]
            )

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

        if (
            valor_primeira_edicao is not None
            and valor_ultima_edicao is not None
        ):
            diferenca_primeira_ultima = abs(
                valor_ultima_edicao
                - valor_primeira_edicao
            )

            diferenca_rel_primeira_ultima = (
                diferenca_relativa(
                    valor_primeira_edicao,
                    valor_ultima_edicao,
                )
            )

        mudancas_sequenciais = []

        for (
            edicao_anterior,
            valor_anterior,
            _,
        ), (
            edicao_atual,
            valor_atual,
            _,
        ) in zip(
            representantes,
            representantes[1:],
        ):
            mudancas_sequenciais.append(
                diferenca_relativa(
                    valor_anterior,
                    valor_atual,
                )
            )

        if mudancas_sequenciais:
            max_mudanca_sequencial = max(
                mudancas_sequenciais
            )

        if possui_duplicidade_conflitante:
            classificacao = (
                "revisar_duplicidade_conflitante"
            )

            justificativa = (
                "A mesma chave possui mais de um "
                "valor dentro da mesma edição."
            )

        elif edicoes_ambiguas:
            classificacao = (
                "revisar_duplicidade_ambigua"
            )

            justificativa = (
                "Não foi possível escolher um valor "
                "único em uma ou mais edições."
            )

        elif possui_ausente:
            classificacao = (
                "revisar_medida_ausente"
            )

            justificativa = (
                "A medida está ausente em pelo menos "
                "uma edição."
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
                "Não há valores suficientes para "
                "calcular a magnitude."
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
            "id_chave_observacao": (
                id_chave
            ),
            "chave_natural_json": limpar(
                resumo.get(
                    "chave_natural_json"
                )
            ),
            "nome_medida": limpar(
                resumo.get("nome_medida")
            ),
            "classificacao_historica_original": (
                limpar(
                    resumo.get(
                        "classificacao_historica"
                    )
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
            "qtd_edicoes_numericas_univocas": str(
                len(representantes)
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
            "fl_duplicidade_interna": (
                "1"
                if possui_duplicidade
                else "0"
            ),
            "fl_duplicidade_conflitante": (
                "1"
                if possui_duplicidade_conflitante
                else "0"
            ),
            "edicoes_duplicadas": (
                "|".join(
                    edicoes_duplicadas
                )
            ),
            "edicoes_ambiguas": (
                "|".join(
                    edicoes_ambiguas
                )
            ),
            "primeira_edicao_numerica": (
                primeira_edicao_numerica
            ),
            "ultima_edicao_numerica": (
                ultima_edicao_numerica
            ),
            "valor_primeira_edicao": (
                formatar_decimal(
                    valor_primeira_edicao
                )
            ),
            "valor_ultima_edicao": (
                formatar_decimal(
                    valor_ultima_edicao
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
                    amplitude_relativa
                    * Decimal("100")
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
            "classificacao_magnitude": (
                classificacao
            ),
            "justificativa_classificacao": (
                justificativa
            ),
        })

        resumo_series[
            codigo
        ]["chaves_avaliadas"] += 1

        resumo_series[
            codigo
        ][classificacao] += 1

        if possui_duplicidade:
            resumo_series[
                codigo
            ]["chaves_duplicadas"] += 1

        if possui_duplicidade_conflitante:
            resumo_series[
                codigo
            ][
                "chaves_duplicadas_conflitantes"
            ] += 1

        if (
            indice == 1
            or indice % 1000 == 0
            or possui_duplicidade_conflitante
        ):
            print(
                f"[PROGRESSO] "
                f"{indice}/{len(revisoes)} | "
                f"{codigo} | "
                f"classificacao={classificacao}"
            )

    classificacoes.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["classificacao_magnitude"],
            row["id_chave_observacao"],
        )
    )

    duplicidades.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["id_chave_observacao"],
            inteiro(row["ano_anuario"]),
        )
    )

    resumo_series_saida = []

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
        "revisar_duplicidade_ambigua",
        "revisar_duplicidade_conflitante",
        "revisar_historico_insuficiente",
    ]

    for codigo in sorted(
        resumo_series
    ):
        contagem = resumo_series[
            codigo
        ]

        row = {
            "codigo_recurso": codigo,
            "qtd_chaves_avaliadas": str(
                contagem[
                    "chaves_avaliadas"
                ]
            ),
            "qtd_chaves_duplicadas": str(
                contagem[
                    "chaves_duplicadas"
                ]
            ),
            "qtd_chaves_duplicadas_conflitantes": str(
                contagem[
                    "chaves_duplicadas_conflitantes"
                ]
            ),
        }

        for classificacao in (
            classificacoes_possiveis
        ):
            row[classificacao] = str(
                contagem[classificacao]
            )

        resumo_series_saida.append(
            row
        )

    campos_classificacao = [
        "codigo_recurso",
        "id_chave_observacao",
        "chave_natural_json",
        "nome_medida",
        "classificacao_historica_original",
        "qtd_registros",
        "qtd_edicoes",
        "edicoes_anuario",
        "qtd_edicoes_numericas_univocas",
        "fl_medida_ausente",
        "fl_valor_nao_numerico",
        "fl_duplicidade_interna",
        "fl_duplicidade_conflitante",
        "edicoes_duplicadas",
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
        "classificacao_magnitude",
        "justificativa_classificacao",
    ]

    campos_duplicidades = [
        "codigo_recurso",
        "id_chave_observacao",
        "chave_natural_json",
        "ano_anuario",
        "qtd_registros_edicao",
        "qtd_valores_distintos",
        "valores_distintos_json",
        "ids_registro_json",
        "linhas_origem_json",
        "classificacao_duplicidade",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_chaves_avaliadas",
        "qtd_chaves_duplicadas",
        "qtd_chaves_duplicadas_conflitantes",
        *classificacoes_possiveis,
    ]

    escrever_csv_atomico(
        ARQ_CLASSIFICACAO,
        classificacoes,
        campos_classificacao,
    )

    escrever_csv_atomico(
        ARQ_DUPLICIDADES,
        duplicidades,
        campos_duplicidades,
    )

    escrever_csv_atomico(
        ARQ_RESUMO_SERIES,
        resumo_series_saida,
        campos_resumo,
    )

    total_por_classificacao = Counter(
        row["classificacao_magnitude"]
        for row in classificacoes
    )

    duplicidades_por_tipo = Counter(
        row["classificacao_duplicidade"]
        for row in duplicidades
    )

    qtd_chaves_duplicadas = len(
        chaves_duplicadas
    )

    total_equivalencias = sum(
        total_por_classificacao[
            classificacao
        ]
        for classificacao in {
            "sem_diferenca_numerica",
            "equivalente_precisao_computacional",
            "equivalente_arredondamento",
        }
    )

    total_revisoes_reais = sum(
        total_por_classificacao[
            classificacao
        ]
        for classificacao in {
            "revisao_muito_pequena",
            "revisao_pequena",
            "revisao_moderada",
            "revisao_material",
        }
    )

    criterios = {
        "6999_chaves_avaliadas": (
            len(classificacoes) == 6999
        ),
        "21_chaves_com_duplicidade": (
            qtd_chaves_duplicadas == 21
        ),
        "nenhum_historico_ausente": (
            len(erros) == 0
        ),
        "oito_series_resumidas": (
            len(resumo_series_saida) == 8
        ),
    }

    status = (
        "APROVADO_PARA_DIAGNOSTICO_DIMENSIONAL"
        if all(criterios.values())
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# Magnitude das Revisões — Piloto da Seção 1"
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
        f"- Chaves avaliadas: "
        f"{len(classificacoes)}"
    )
    linhas.append(
        f"- Chaves com duplicidade interna: "
        f"{qtd_chaves_duplicadas}"
    )
    linhas.append(
        f"- Ocorrências de duplicidade por edição: "
        f"{len(duplicidades)}"
    )
    linhas.append(
        f"- Diferenças classificadas como equivalência: "
        f"{total_equivalencias}"
    )
    linhas.append(
        f"- Diferenças classificadas como revisão: "
        f"{total_revisoes_reais}"
    )
    linhas.append("")
    linhas.append(
        "## Classificação da magnitude"
    )
    linhas.append("")

    for classificacao, quantidade in sorted(
        total_por_classificacao.items()
    ):
        linhas.append(
            f"- {classificacao}: "
            f"{quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Duplicidades internas"
    )
    linhas.append("")

    if duplicidades_por_tipo:
        for classificacao, quantidade in sorted(
            duplicidades_por_tipo.items()
        ):
            linhas.append(
                f"- {classificacao}: "
                f"{quantidade}"
            )
    else:
        linhas.append(
            "- Nenhuma duplicidade encontrada."
        )

    linhas.append("")
    linhas.append("## Resumo por série")
    linhas.append("")

    for row in resumo_series_saida:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"avaliadas: {row['qtd_chaves_avaliadas']} | "
            f"precisão: "
            f"{row['equivalente_precisao_computacional']} | "
            f"arredondamento: "
            f"{row['equivalente_arredondamento']} | "
            f"moderadas: "
            f"{row['revisao_moderada']} | "
            f"materiais: "
            f"{row['revisao_material']} | "
            f"duplicadas: "
            f"{row['qtd_chaves_duplicadas']} | "
            f"duplicadas conflitantes: "
            f"{row['qtd_chaves_duplicadas_conflitantes']}"
        )

    linhas.append("")
    linhas.append("## Limites diagnósticos")
    linhas.append("")
    linhas.append(
        "- Até 0,0000000001%: "
        "precisão computacional."
    )
    linhas.append(
        "- Até 0,01%: arredondamento."
    )
    linhas.append(
        "- Acima de 0,01% e até 0,1%: "
        "revisão muito pequena."
    )
    linhas.append(
        "- Acima de 0,1% e até 1%: "
        "revisão pequena."
    )
    linhas.append(
        "- Acima de 1% e até 5%: "
        "revisão moderada."
    )
    linhas.append(
        "- Acima de 5%: revisão material."
    )
    linhas.append("")
    linhas.append("## Decisão")
    linhas.append("")
    linhas.append(
        "Os limites servem apenas para diagnóstico "
        "e não autorizam substituir ou descartar valores."
    )
    linhas.append(
        "Nenhuma edição foi escolhida como definitiva."
    )
    linhas.append(
        "Nenhum arquivo bruto ou tratado foi alterado."
    )
    linhas.append(
        "O próximo passo será diagnosticar variantes "
        "dimensionais que reduzem artificialmente "
        "a sobreposição entre edições."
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
            f"avaliadas={len(classificacoes)} | "
            f"duplicadas={qtd_chaves_duplicadas} | "
            f"ocorrencias_duplicidade={len(duplicidades)} | "
            f"equivalencias={total_equivalencias} | "
            f"revisoes={total_revisoes_reais} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Classificacao de magnitude concluida."
    )
    print(
        f"[OK] Chaves avaliadas: "
        f"{len(classificacoes)}"
    )
    print(
        f"[OK] Chaves com duplicidade: "
        f"{qtd_chaves_duplicadas}"
    )
    print(
        f"[OK] Ocorrencias de duplicidade: "
        f"{len(duplicidades)}"
    )
    print(
        f"[OK] Equivalencias numericas: "
        f"{total_equivalencias}"
    )
    print(
        f"[OK] Revisoes numericas: "
        f"{total_revisoes_reais}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Classificacao: "
        f"{ARQ_CLASSIFICACAO}"
    )
    print(
        f"[OK] Resumo por serie: "
        f"{ARQ_RESUMO_SERIES}"
    )
    print(
        f"[OK] Duplicidades: "
        f"{ARQ_DUPLICIDADES}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
