from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

PILOTO_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_piloto_secao_01"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_DICIONARIO = (
    CATALOGO_DIR
    / "anp_anuario_dicionario_semantico_secao_01.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_tratado_piloto_secao_01.csv"
)

ARQ_HISTORICO = (
    CATALOGO_DIR
    / "anp_anuario_historico_observacoes_piloto_secao_01.csv"
)

ARQ_CHAVES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_chaves_historicas_piloto_secao_01.csv"
)

ARQ_REVISOES = (
    CATALOGO_DIR
    / "anp_anuario_chaves_revisadas_piloto_secao_01.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_sobreposicao_series_piloto_secao_01.csv"
)

ARQ_PARES = (
    CATALOGO_DIR
    / "anp_anuario_pares_edicoes_sobreposicao_piloto_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_sobreposicao_historica_piloto_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02f_a_sobreposicao_edicoes_secao_01.log"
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

    return str(valor).strip()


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


def chave_hash(
    codigo_recurso: str,
    chave_json: str,
) -> str:
    conteudo = (
        f"{codigo_recurso}|{chave_json}"
    )

    return hashlib.sha256(
        conteudo.encode("utf-8")
    ).hexdigest()[:24]


def numero_decimal(
    valor: str,
) -> Decimal | None:
    texto = limpar(valor)

    if texto == "":
        return None

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def valor_comparacao(
    valor: str,
) -> str:
    texto = limpar(valor)

    if texto == "":
        return "__AUSENTE__"

    numero = numero_decimal(texto)

    if numero is None:
        return texto

    return format(
        numero.normalize(),
        "f",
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
    print(f"[INFO] Diretório piloto: {PILOTO_DIR}")

    entradas = [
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

    historico = []
    erros_leitura = []

    grupos_chaves: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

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

        if not caminho.exists():
            erros_leitura.append(
                f"arquivo_ausente:{caminho}"
            )
            continue

        if len(medidas) != 1:
            erros_leitura.append(
                f"medida_invalida:{codigo}"
            )
            continue

        medida = medidas[0]

        try:
            registros = ler_csv_tratado(
                caminho
            )

        except Exception as exc:
            erros_leitura.append(
                f"erro_leitura:{codigo}:"
                f"{type(exc).__name__}:{exc}"
            )
            continue

        for row in registros:
            chave = {
                dimensao: limpar(
                    row.get(dimensao)
                )
                for dimensao in dimensoes
            }

            chave["ano"] = limpar(
                row.get("ano")
            )

            chave_json = json.dumps(
                chave,
                ensure_ascii=False,
                separators=(",", ":"),
            )

            id_chave = chave_hash(
                codigo,
                chave_json,
            )

            medida_valor = limpar(
                row.get(medida)
            )

            registro_historico = {
                "codigo_recurso": codigo,
                "id_chave_observacao": (
                    id_chave
                ),
                "chave_natural_json": (
                    chave_json
                ),
                "colunas_chave": (
                    "|".join(
                        dimensoes + ["ano"]
                    )
                ),
                "nome_medida": medida,
                "valor_medida": medida_valor,
                "valor_medida_comparacao": (
                    valor_comparacao(
                        medida_valor
                    )
                ),
                "ano_observacao": limpar(
                    row.get("ano")
                ),
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "id_registro": limpar(
                    row.get("id_registro")
                ),
                "arquivo_origem": limpar(
                    row.get("arquivo_origem")
                ),
                "registro_logico_origem": (
                    limpar(
                        row.get(
                            "registro_logico_origem"
                        )
                    )
                ),
                "valor_medida_original": (
                    limpar(
                        row.get(
                            "valor_medida_original"
                        )
                    )
                ),
                "status_semantico_origem": (
                    limpar(
                        row.get(
                            "status_semantico_origem"
                        )
                    )
                ),
            }

            historico.append(
                registro_historico
            )

            grupos_chaves[
                (
                    codigo,
                    id_chave,
                )
            ].append(
                registro_historico
            )

        total_linhas += len(registros)

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(inventario)} | "
            f"{codigo} | "
            f"linhas={len(registros)}"
        )

    resumo_chaves = []
    revisoes = []

    resumo_por_serie: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    registros_por_serie_edicao: dict[
        str,
        dict[
            str,
            dict[str, set[str]],
        ],
    ] = defaultdict(
        lambda: defaultdict(
            lambda: defaultdict(set)
        )
    )

    for (
        codigo,
        id_chave,
    ), registros in grupos_chaves.items():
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

        edicoes = sorted({
            limpar(
                row.get("ano_anuario")
            )
            for row in registros
        })

        valores = {
            limpar(
                row.get(
                    "valor_medida_comparacao"
                )
            )
            for row in registros
        }

        contagem_edicao = Counter(
            limpar(
                row.get("ano_anuario")
            )
            for row in registros
        )

        edicoes_duplicadas = sorted(
            edicao
            for edicao, quantidade
            in contagem_edicao.items()
            if quantidade > 1
        )

        valores_por_edicao: dict[
            str,
            list[str],
        ] = defaultdict(list)

        for row in registros:
            edicao = limpar(
                row.get("ano_anuario")
            )

            valor = limpar(
                row.get(
                    "valor_medida_comparacao"
                )
            )

            if valor not in valores_por_edicao[
                edicao
            ]:
                valores_por_edicao[
                    edicao
                ].append(valor)

            registros_por_serie_edicao[
                codigo
            ][edicao][id_chave].add(
                valor
            )

        qtd_mudancas = 0
        valor_anterior = None

        for edicao in edicoes:
            valores_edicao = sorted(
                valores_por_edicao[edicao]
            )

            valor_edicao = (
                "|".join(valores_edicao)
            )

            if (
                valor_anterior is not None
                and valor_edicao
                != valor_anterior
            ):
                qtd_mudancas += 1

            valor_anterior = valor_edicao

        possui_ausencia = (
            "__AUSENTE__" in valores
        )

        if edicoes_duplicadas:
            classificacao = (
                "revisar_duplicidade_"
                "interna_na_edicao"
            )

        elif len(edicoes) == 1:
            classificacao = (
                "observacao_unica"
            )

        elif len(valores) == 1:
            classificacao = (
                "repetida_sem_revisao"
            )

        else:
            classificacao = (
                "revisada_entre_edicoes"
            )

        resumo = {
            "codigo_recurso": codigo,
            "id_chave_observacao": (
                id_chave
            ),
            "chave_natural_json": (
                registros[0][
                    "chave_natural_json"
                ]
            ),
            "colunas_chave": (
                registros[0]["colunas_chave"]
            ),
            "nome_medida": (
                registros[0]["nome_medida"]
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
            "qtd_valores_distintos": str(
                len(valores)
            ),
            "valores_distintos_json": (
                json.dumps(
                    sorted(valores),
                    ensure_ascii=False,
                )
            ),
            "valores_por_edicao_json": (
                json.dumps(
                    {
                        edicao: valores_por_edicao[
                            edicao
                        ]
                        for edicao in edicoes
                    },
                    ensure_ascii=False,
                )
            ),
            "primeira_edicao": (
                edicoes[0]
            ),
            "ultima_edicao": (
                edicoes[-1]
            ),
            "valor_primeira_edicao": (
                "|".join(
                    valores_por_edicao[
                        edicoes[0]
                    ]
                )
            ),
            "valor_ultima_edicao": (
                "|".join(
                    valores_por_edicao[
                        edicoes[-1]
                    ]
                )
            ),
            "qtd_mudancas_sequenciais": str(
                qtd_mudancas
            ),
            "fl_medida_ausente_em_alguma_edicao": (
                "1"
                if possui_ausencia
                else "0"
            ),
            "fl_duplicidade_mesma_edicao": (
                "1"
                if edicoes_duplicadas
                else "0"
            ),
            "edicoes_com_duplicidade": (
                "|".join(
                    edicoes_duplicadas
                )
            ),
            "classificacao_historica": (
                classificacao
            ),
        }

        resumo_chaves.append(
            resumo
        )

        resumo_por_serie[
            codigo
        ]["chaves"] += 1

        resumo_por_serie[
            codigo
        ]["registros"] += len(
            registros
        )

        resumo_por_serie[
            codigo
        ][classificacao] += 1

        if len(edicoes) > 1:
            resumo_por_serie[
                codigo
            ]["chaves_sobrepostas"] += 1

        if classificacao in {
            "revisada_entre_edicoes",
            "revisar_duplicidade_interna_na_edicao",
        }:
            revisoes.append(resumo)

    resumo_series = []

    for codigo in sorted(
        resumo_por_serie
    ):
        contagem = resumo_por_serie[
            codigo
        ]

        chaves = contagem["chaves"]

        sobrepostas = contagem[
            "chaves_sobrepostas"
        ]

        resumo_series.append({
            "codigo_recurso": codigo,
            "qtd_registros": str(
                contagem["registros"]
            ),
            "qtd_chaves_naturais": str(
                chaves
            ),
            "qtd_observacoes_unicas": str(
                contagem[
                    "observacao_unica"
                ]
            ),
            "qtd_repetidas_sem_revisao": str(
                contagem[
                    "repetida_sem_revisao"
                ]
            ),
            "qtd_revisadas_entre_edicoes": str(
                contagem[
                    "revisada_entre_edicoes"
                ]
            ),
            "qtd_duplicidades_internas": str(
                contagem[
                    "revisar_duplicidade_"
                    "interna_na_edicao"
                ]
            ),
            "qtd_chaves_sobrepostas": str(
                sobrepostas
            ),
            "percentual_chaves_sobrepostas": (
                percentual(
                    sobrepostas,
                    chaves,
                )
            ),
        })

    pares_edicoes = []

    for codigo, por_edicao in sorted(
        registros_por_serie_edicao.items()
    ):
        edicoes = sorted(
            por_edicao,
            key=inteiro,
        )

        for edicao_a, edicao_b in combinations(
            edicoes,
            2,
        ):
            mapa_a = por_edicao[
                edicao_a
            ]

            mapa_b = por_edicao[
                edicao_b
            ]

            chaves_a = set(
                mapa_a
            )

            chaves_b = set(
                mapa_b
            )

            intersecao = (
                chaves_a & chaves_b
            )

            iguais = 0
            diferentes = 0
            ambiguos = 0

            for id_chave in intersecao:
                valores_a = mapa_a[
                    id_chave
                ]

                valores_b = mapa_b[
                    id_chave
                ]

                if (
                    len(valores_a) > 1
                    or len(valores_b) > 1
                ):
                    ambiguos += 1

                elif valores_a == valores_b:
                    iguais += 1

                else:
                    diferentes += 1

            pares_edicoes.append({
                "codigo_recurso": codigo,
                "edicao_a": edicao_a,
                "edicao_b": edicao_b,
                "qtd_chaves_edicao_a": str(
                    len(chaves_a)
                ),
                "qtd_chaves_edicao_b": str(
                    len(chaves_b)
                ),
                "qtd_chaves_sobrepostas": str(
                    len(intersecao)
                ),
                "qtd_apenas_edicao_a": str(
                    len(
                        chaves_a - chaves_b
                    )
                ),
                "qtd_apenas_edicao_b": str(
                    len(
                        chaves_b - chaves_a
                    )
                ),
                "qtd_sobrepostas_mesmo_valor": str(
                    iguais
                ),
                "qtd_sobrepostas_valor_diferente": str(
                    diferentes
                ),
                "qtd_sobrepostas_ambiguas": str(
                    ambiguos
                ),
                "taxa_sobreposicao_sobre_a": (
                    percentual(
                        len(intersecao),
                        len(chaves_a),
                    )
                ),
                "taxa_sobreposicao_sobre_b": (
                    percentual(
                        len(intersecao),
                        len(chaves_b),
                    )
                ),
            })

    historico.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["id_chave_observacao"],
            inteiro(row["ano_anuario"]),
            row["id_registro"],
        )
    )

    resumo_chaves.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["id_chave_observacao"],
        )
    )

    revisoes.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row["id_chave_observacao"],
        )
    )

    campos_historico = [
        "codigo_recurso",
        "id_chave_observacao",
        "chave_natural_json",
        "colunas_chave",
        "nome_medida",
        "valor_medida",
        "valor_medida_comparacao",
        "ano_observacao",
        "ano_anuario",
        "id_recurso",
        "id_registro",
        "arquivo_origem",
        "registro_logico_origem",
        "valor_medida_original",
        "status_semantico_origem",
    ]

    campos_chaves = [
        "codigo_recurso",
        "id_chave_observacao",
        "chave_natural_json",
        "colunas_chave",
        "nome_medida",
        "qtd_registros",
        "qtd_edicoes",
        "edicoes_anuario",
        "qtd_valores_distintos",
        "valores_distintos_json",
        "valores_por_edicao_json",
        "primeira_edicao",
        "ultima_edicao",
        "valor_primeira_edicao",
        "valor_ultima_edicao",
        "qtd_mudancas_sequenciais",
        "fl_medida_ausente_em_alguma_edicao",
        "fl_duplicidade_mesma_edicao",
        "edicoes_com_duplicidade",
        "classificacao_historica",
    ]

    campos_series = [
        "codigo_recurso",
        "qtd_registros",
        "qtd_chaves_naturais",
        "qtd_observacoes_unicas",
        "qtd_repetidas_sem_revisao",
        "qtd_revisadas_entre_edicoes",
        "qtd_duplicidades_internas",
        "qtd_chaves_sobrepostas",
        "percentual_chaves_sobrepostas",
    ]

    campos_pares = [
        "codigo_recurso",
        "edicao_a",
        "edicao_b",
        "qtd_chaves_edicao_a",
        "qtd_chaves_edicao_b",
        "qtd_chaves_sobrepostas",
        "qtd_apenas_edicao_a",
        "qtd_apenas_edicao_b",
        "qtd_sobrepostas_mesmo_valor",
        "qtd_sobrepostas_valor_diferente",
        "qtd_sobrepostas_ambiguas",
        "taxa_sobreposicao_sobre_a",
        "taxa_sobreposicao_sobre_b",
    ]

    escrever_csv_atomico(
        ARQ_HISTORICO,
        historico,
        campos_historico,
    )

    escrever_csv_atomico(
        ARQ_CHAVES,
        resumo_chaves,
        campos_chaves,
    )

    escrever_csv_atomico(
        ARQ_REVISOES,
        revisoes,
        campos_chaves,
    )

    escrever_csv_atomico(
        ARQ_SERIES,
        resumo_series,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_PARES,
        pares_edicoes,
        campos_pares,
    )

    classificacoes = Counter(
        row["classificacao_historica"]
        for row in resumo_chaves
    )

    total_chaves = len(
        resumo_chaves
    )

    total_sobrepostas = sum(
        1
        for row in resumo_chaves
        if inteiro(
            row.get("qtd_edicoes")
        )
        > 1
    )

    total_revisadas = classificacoes[
        "revisada_entre_edicoes"
    ]

    total_duplicidades = classificacoes[
        "revisar_duplicidade_interna_na_edicao"
    ]

    criterios = {
        "oito_series_lidas": (
            len(resumo_series) == 8
        ),
        "38299_linhas_lidas": (
            total_linhas == 38299
        ),
        "historico_38299_linhas": (
            len(historico) == 38299
        ),
        "nenhum_erro_leitura": (
            len(erros_leitura) == 0
        ),
        "chaves_historicas_geradas": (
            total_chaves > 0
        ),
        "pares_edicoes_gerados": (
            len(pares_edicoes) > 0
        ),
    }

    status = (
        "APROVADO_PARA_ANALISE_DE_CURADORIA"
        if all(criterios.values())
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# Sobreposição Histórica — Piloto da Seção 1"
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
        f"- Séries analisadas: "
        f"{len(resumo_series)}"
    )
    linhas.append(
        f"- Linhas tratadas analisadas: "
        f"{total_linhas}"
    )
    linhas.append(
        f"- Chaves naturais distintas: "
        f"{total_chaves}"
    )
    linhas.append(
        f"- Chaves presentes em várias edições: "
        f"{total_sobrepostas}"
    )
    linhas.append(
        f"- Chaves revisadas entre edições: "
        f"{total_revisadas}"
    )
    linhas.append(
        f"- Chaves com duplicidade interna: "
        f"{total_duplicidades}"
    )
    linhas.append("")
    linhas.append(
        "## Classificação das chaves"
    )
    linhas.append("")

    for classificacao, quantidade in sorted(
        classificacoes.items()
    ):
        linhas.append(
            f"- {classificacao}: "
            f"{quantidade}"
        )

    linhas.append("")
    linhas.append("## Resumo por série")
    linhas.append("")

    for row in resumo_series:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"registros: {row['qtd_registros']} | "
            f"chaves: {row['qtd_chaves_naturais']} | "
            f"sobrepostas: {row['qtd_chaves_sobrepostas']} | "
            f"revisadas: {row['qtd_revisadas_entre_edicoes']} | "
            f"duplicidades internas: "
            f"{row['qtd_duplicidades_internas']}"
        )

    linhas.append("")
    linhas.append("## Limitação desta etapa")
    linhas.append("")
    linhas.append(
        "As chaves foram comparadas com os valores "
        "textuais exatamente como aparecem nos arquivos "
        "tratados."
    )
    linhas.append(
        "Variações como `Brasil` e `Brasil (1)`, mudanças "
        "de região, grafia, pontuação ou classificação de "
        "bloco podem reduzir artificialmente a sobreposição."
    )
    linhas.append(
        "Nenhuma harmonização dimensional foi aplicada "
        "neste bloco."
    )
    linhas.append("")
    linhas.append("## Decisão")
    linhas.append("")
    linhas.append(
        "Nenhuma edição foi descartada e nenhum valor "
        "foi escolhido como definitivo."
    )
    linhas.append(
        "O próximo passo será diagnosticar variantes "
        "dimensionais antes de definir uma regra de "
        "curadoria histórica."
    )
    linhas.append("")

    if erros_leitura:
        linhas.append("## Erros")
        linhas.append("")

        for erro in erros_leitura:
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
            f"series={len(resumo_series)} | "
            f"linhas={total_linhas} | "
            f"chaves={total_chaves} | "
            f"sobrepostas={total_sobrepostas} | "
            f"revisadas={total_revisadas} | "
            f"duplicidades={total_duplicidades} | "
            f"erros={len(erros_leitura)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Analise de sobreposicao concluida."
    )
    print(
        f"[OK] Series analisadas: "
        f"{len(resumo_series)}"
    )
    print(
        f"[OK] Linhas analisadas: "
        f"{total_linhas}"
    )
    print(
        f"[OK] Chaves naturais: "
        f"{total_chaves}"
    )
    print(
        f"[OK] Chaves sobrepostas: "
        f"{total_sobrepostas}"
    )
    print(
        f"[OK] Chaves revisadas: "
        f"{total_revisadas}"
    )
    print(
        f"[OK] Duplicidades internas: "
        f"{total_duplicidades}"
    )
    print(
        f"[OK] Erros de leitura: "
        f"{len(erros_leitura)}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] Historico: {ARQ_HISTORICO}")
    print(f"[OK] Chaves: {ARQ_CHAVES}")
    print(f"[OK] Revisoes: {ARQ_REVISOES}")
    print(f"[OK] Series: {ARQ_SERIES}")
    print(f"[OK] Pares: {ARQ_PARES}")
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
