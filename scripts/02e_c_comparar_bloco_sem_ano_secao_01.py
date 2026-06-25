from __future__ import annotations

import csv
import json
import os
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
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

ARQ_REJEICOES = (
    CATALOGO_DIR
    / "anp_anuario_rejeicoes_tratamento_piloto_secao_01.csv"
)

ARQ_ESTRUTURA = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_secao_01_aprovado.csv"
)

ARQ_COMPARACOES = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_bloco_sem_ano_tabela_1_2_2019.csv"
)

ARQ_RESUMO_ANOS = (
    CATALOGO_DIR
    / "anp_anuario_resumo_anos_candidatos_tabela_1_2_2019.csv"
)

ARQ_RESIDUAIS = (
    CATALOGO_DIR
    / "anp_anuario_rejeicoes_residuais_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_diagnostico_complementar_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02e_c_comparacao_bloco_sem_ano.log"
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


def limpar(valor: str | None) -> str:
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


def inteiro(valor: str | None) -> int:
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


def normalizar_texto(
    valor: str,
) -> str:
    valor = limpar(valor).casefold()

    valor = re.sub(
        r"\s*\(\d+\)\s*$",
        "",
        valor,
    )

    valor = unicodedata.normalize(
        "NFKD",
        valor,
    )

    valor = "".join(
        caractere
        for caractere in valor
        if not unicodedata.combining(
            caractere
        )
    )

    valor = re.sub(
        r"\s+",
        " ",
        valor,
    )

    return valor.strip()


def normalizar_decimal(
    valor: str,
) -> Decimal | None:
    texto = limpar(valor)

    if texto == "":
        return None

    texto = (
        texto
        .replace(" ", "")
        .replace("\u202f", "")
    )

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "")
            texto = texto.replace(",", ".")
        else:
            texto = texto.replace(",", "")

    elif "," in texto:
        texto = texto.replace(",", ".")

    elif texto.count(".") > 1:
        partes = texto.split(".")
        texto = "".join(partes[:-1]) + "." + partes[-1]

    if not re.fullmatch(
        r"[-+]?\d+(?:\.\d+)?",
        texto,
    ):
        return None

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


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
        Decimal("1"),
    )

    return diferenca / denominador


def linha_vazia(
    row: list[str],
) -> bool:
    return not row or all(
        limpar(valor) == ""
        for valor in row
    )


def ler_arquivo_bruto(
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

        for numero_linha, row in enumerate(
            reader,
            start=1,
        ):
            if numero_linha == 1:
                continue

            if linha_vazia(row):
                continue

            linhas[numero_linha] = row

    return linhas


def obter_valor(
    row: list[str],
    posicao: int,
) -> str:
    if posicao <= 0:
        return ""

    if posicao > len(row):
        return ""

    return limpar(
        row[posicao - 1]
    )


def chave_dimensoes(
    row: list[str],
    dimensoes: list[str],
    posicoes: dict[str, int],
) -> tuple[str, ...]:
    return tuple(
        normalizar_texto(
            obter_valor(
                row,
                posicoes.get(
                    dimensao,
                    0,
                ),
            )
        )
        for dimensao in dimensoes
    )


def mapear_linha(
    row: list[str],
    posicoes: dict[str, int],
) -> dict[str, str]:
    return {
        canonica: obter_valor(
            row,
            posicao,
        )
        for canonica, posicao in sorted(
            posicoes.items(),
            key=lambda item: item[1],
        )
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
        ARQ_REJEICOES,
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

    rejeicoes = ler_csv(
        ARQ_REJEICOES
    )

    estrutura = ler_csv(
        ARQ_ESTRUTURA
    )

    mapa = ler_csv(
        ARQ_MAPA
    )

    estrutura_por_id = {
        limpar(row.get("id_recurso")): row
        for row in estrutura
        if limpar(row.get("id_recurso"))
    }

    mapa_por_id: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in mapa:
        mapa_por_id[
            limpar(row.get("id_recurso"))
        ].append(row)

    rejeicoes_bloco = [
        row
        for row in rejeicoes
        if (
            limpar(
                row.get("codigo_recurso")
            )
            == "Tabela 1.2"
            and limpar(
                row.get("ano_anuario")
            )
            == "2019"
            and limpar(
                row.get("campo")
            )
            == "ano"
            and limpar(
                row.get("valor_original")
            )
            == ""
        )
    ]

    rejeicoes_residuais = [
        row
        for row in rejeicoes
        if row not in rejeicoes_bloco
    ]

    comparacoes = []
    resumo_anos = []
    residuais_saida = []

    id_recurso_bloco = (
        limpar(
            rejeicoes_bloco[0].get(
                "id_recurso"
            )
        )
        if rejeicoes_bloco
        else ""
    )

    if id_recurso_bloco:
        estrutura_alvo = (
            estrutura_por_id[
                id_recurso_bloco
            ]
        )

        caminho_relativo = limpar(
            estrutura_alvo.get(
                "caminho_relativo"
            )
        )

        caminho = (
            DATASET_DIR
            / Path(caminho_relativo)
        )

        encoding = limpar(
            estrutura_alvo.get(
                "encoding_detectado"
            )
        )

        linhas = ler_arquivo_bruto(
            caminho,
            encoding,
        )

        mapa_alvo = mapa_por_id[
            id_recurso_bloco
        ]

        posicoes = {
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            ): inteiro(
                row.get("posicao_origem")
            )
            for row in mapa_alvo
        }

        dimensoes = [
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            )
            for row in mapa_alvo
            if limpar(
                row.get("papel_canonico")
            )
            == "dimensao"
        ]

        medida = next(
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            )
            for row in mapa_alvo
            if limpar(
                row.get("papel_canonico")
            )
            == "medida"
        )

        posicao_ano = posicoes["ano"]
        posicao_medida = posicoes[
            medida
        ]

        linhas_bloco = sorted(
            inteiro(
                row.get(
                    "registro_logico_origem"
                )
            )
            for row in rejeicoes_bloco
        )

        indices_por_ano: dict[
            str,
            dict[
                tuple[str, ...],
                list[
                    tuple[int, Decimal, list[str]]
                ],
            ],
        ] = defaultdict(
            lambda: defaultdict(list)
        )

        for numero_linha, raw_row in linhas.items():
            ano = obter_valor(
                raw_row,
                posicao_ano,
            )

            if not re.fullmatch(
                r"\d{4}",
                ano,
            ):
                continue

            valor = normalizar_decimal(
                obter_valor(
                    raw_row,
                    posicao_medida,
                )
            )

            if valor is None:
                continue

            chave = chave_dimensoes(
                raw_row,
                dimensoes,
                posicoes,
            )

            indices_por_ano[
                ano
            ][chave].append(
                (
                    numero_linha,
                    valor,
                    raw_row,
                )
            )

        metricas_por_ano: dict[
            str,
            dict[str, object],
        ] = {}

        for ano in sorted(
            indices_por_ano
        ):
            metricas_por_ano[ano] = {
                "comparadas": 0,
                "sem_correspondencia": 0,
                "exatas": 0,
                "proximas_001": 0,
                "proximas_01": 0,
                "diferencas": [],
            }

        consenso_melhor_ano = Counter()

        for numero_linha in linhas_bloco:
            raw_row = linhas.get(
                numero_linha,
                [],
            )

            chave = chave_dimensoes(
                raw_row,
                dimensoes,
                posicoes,
            )

            valor_bloco = normalizar_decimal(
                obter_valor(
                    raw_row,
                    posicao_medida,
                )
            )

            melhores_linha = []

            for ano in sorted(
                indices_por_ano
            ):
                candidatos = (
                    indices_por_ano[
                        ano
                    ].get(
                        chave,
                        [],
                    )
                )

                melhor = None

                if (
                    valor_bloco is not None
                    and candidatos
                ):
                    melhor = min(
                        candidatos,
                        key=lambda item: (
                            diferenca_relativa(
                                valor_bloco,
                                item[1],
                            )
                        ),
                    )

                if melhor is None:
                    metricas_por_ano[
                        ano
                    ][
                        "sem_correspondencia"
                    ] += 1

                    comparacoes.append({
                        "registro_logico_sem_ano": str(
                            numero_linha
                        ),
                        "ano_comparado": ano,
                        "fl_dimensoes_correspondentes": "0",
                        "linha_correspondente": "",
                        "valor_bloco_sem_ano": (
                            str(valor_bloco)
                            if valor_bloco is not None
                            else ""
                        ),
                        "valor_ano_comparado": "",
                        "diferenca_absoluta": "",
                        "diferenca_relativa": "",
                        "fl_valor_exato": "0",
                        "fl_valor_proximo_0_01_pct": "0",
                        "fl_valor_proximo_0_1_pct": "0",
                        "dimensoes_json": json.dumps(
                            mapear_linha(
                                raw_row,
                                {
                                    dimensao: (
                                        posicoes[
                                            dimensao
                                        ]
                                    )
                                    for dimensao
                                    in dimensoes
                                },
                            ),
                            ensure_ascii=False,
                        ),
                    })
                    continue

                (
                    linha_correspondente,
                    valor_comparado,
                    _,
                ) = melhor

                diferenca_abs = abs(
                    valor_bloco
                    - valor_comparado
                )

                diferenca_rel = (
                    diferenca_relativa(
                        valor_bloco,
                        valor_comparado,
                    )
                )

                exato = (
                    diferenca_abs
                    <= Decimal(
                        "0.000000000001"
                    )
                )

                proximo_001 = (
                    diferenca_rel
                    <= Decimal("0.0001")
                )

                proximo_01 = (
                    diferenca_rel
                    <= Decimal("0.001")
                )

                metricas_por_ano[
                    ano
                ]["comparadas"] += 1

                metricas_por_ano[
                    ano
                ]["diferencas"].append(
                    float(diferenca_rel)
                )

                if exato:
                    metricas_por_ano[
                        ano
                    ]["exatas"] += 1

                if proximo_001:
                    metricas_por_ano[
                        ano
                    ][
                        "proximas_001"
                    ] += 1

                if proximo_01:
                    metricas_por_ano[
                        ano
                    ][
                        "proximas_01"
                    ] += 1

                melhores_linha.append(
                    (
                        diferenca_rel,
                        ano,
                    )
                )

                comparacoes.append({
                    "registro_logico_sem_ano": str(
                        numero_linha
                    ),
                    "ano_comparado": ano,
                    "fl_dimensoes_correspondentes": "1",
                    "linha_correspondente": str(
                        linha_correspondente
                    ),
                    "valor_bloco_sem_ano": str(
                        valor_bloco
                    ),
                    "valor_ano_comparado": str(
                        valor_comparado
                    ),
                    "diferenca_absoluta": str(
                        diferenca_abs
                    ),
                    "diferenca_relativa": (
                        f"{float(diferenca_rel):.12f}"
                    ),
                    "fl_valor_exato": (
                        "1" if exato else "0"
                    ),
                    "fl_valor_proximo_0_01_pct": (
                        "1"
                        if proximo_001
                        else "0"
                    ),
                    "fl_valor_proximo_0_1_pct": (
                        "1"
                        if proximo_01
                        else "0"
                    ),
                    "dimensoes_json": json.dumps(
                        mapear_linha(
                            raw_row,
                            {
                                dimensao: (
                                    posicoes[
                                        dimensao
                                    ]
                                )
                                for dimensao
                                in dimensoes
                            },
                        ),
                        ensure_ascii=False,
                    ),
                })

            if melhores_linha:
                _, melhor_ano = min(
                    melhores_linha,
                    key=lambda item: item[0],
                )

                consenso_melhor_ano[
                    melhor_ano
                ] += 1

        for ano, metricas in sorted(
            metricas_por_ano.items()
        ):
            diferencas = metricas[
                "diferencas"
            ]

            mediana = (
                statistics.median(
                    diferencas
                )
                if diferencas
                else None
            )

            resumo_anos.append({
                "ano_comparado": ano,
                "qtd_linhas_bloco": str(
                    len(linhas_bloco)
                ),
                "qtd_dimensoes_correspondentes": str(
                    metricas[
                        "comparadas"
                    ]
                ),
                "qtd_sem_correspondencia": str(
                    metricas[
                        "sem_correspondencia"
                    ]
                ),
                "qtd_valores_exatos": str(
                    metricas["exatas"]
                ),
                "qtd_valores_proximos_0_01_pct": str(
                    metricas[
                        "proximas_001"
                    ]
                ),
                "qtd_valores_proximos_0_1_pct": str(
                    metricas[
                        "proximas_01"
                    ]
                ),
                "mediana_diferenca_relativa": (
                    f"{mediana:.12f}"
                    if mediana is not None
                    else ""
                ),
                "qtd_linhas_que_escolheram_ano_como_melhor": str(
                    consenso_melhor_ano.get(
                        ano,
                        0,
                    )
                ),
            })

    for rejeicao in rejeicoes_residuais:
        id_recurso = limpar(
            rejeicao.get("id_recurso")
        )

        numero_linha = inteiro(
            rejeicao.get(
                "registro_logico_origem"
            )
        )

        estrutura_row = (
            estrutura_por_id.get(
                id_recurso,
                {},
            )
        )

        caminho_relativo = limpar(
            estrutura_row.get(
                "caminho_relativo"
            )
        )

        encoding = limpar(
            estrutura_row.get(
                "encoding_detectado"
            )
        )

        mapa_arquivo = (
            mapa_por_id.get(
                id_recurso,
                [],
            )
        )

        posicoes = {
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            ): inteiro(
                row.get("posicao_origem")
            )
            for row in mapa_arquivo
        }

        linha_anterior_json = ""
        linha_atual_json = ""
        linha_posterior_json = ""
        linha_mapeada_json = ""

        caminho = (
            DATASET_DIR
            / Path(caminho_relativo)
        )

        if caminho.exists():
            linhas = ler_arquivo_bruto(
                caminho,
                encoding,
            )

            linha_anterior = linhas.get(
                numero_linha - 1,
                [],
            )

            linha_atual = linhas.get(
                numero_linha,
                [],
            )

            linha_posterior = linhas.get(
                numero_linha + 1,
                [],
            )

            linha_anterior_json = (
                json.dumps(
                    linha_anterior,
                    ensure_ascii=False,
                )
            )

            linha_atual_json = json.dumps(
                linha_atual,
                ensure_ascii=False,
            )

            linha_posterior_json = (
                json.dumps(
                    linha_posterior,
                    ensure_ascii=False,
                )
            )

            linha_mapeada_json = (
                json.dumps(
                    mapear_linha(
                        linha_atual,
                        posicoes,
                    ),
                    ensure_ascii=False,
                )
            )

        residuais_saida.append({
            **rejeicao,
            "linha_anterior_json": (
                linha_anterior_json
            ),
            "linha_atual_json": (
                linha_atual_json
            ),
            "linha_posterior_json": (
                linha_posterior_json
            ),
            "linha_mapeada_json": (
                linha_mapeada_json
            ),
            "status_diagnostico": (
                "aguardar_classificacao"
            ),
        })

    campos_comparacoes = [
        "registro_logico_sem_ano",
        "ano_comparado",
        "fl_dimensoes_correspondentes",
        "linha_correspondente",
        "valor_bloco_sem_ano",
        "valor_ano_comparado",
        "diferenca_absoluta",
        "diferenca_relativa",
        "fl_valor_exato",
        "fl_valor_proximo_0_01_pct",
        "fl_valor_proximo_0_1_pct",
        "dimensoes_json",
    ]

    campos_resumo_anos = [
        "ano_comparado",
        "qtd_linhas_bloco",
        "qtd_dimensoes_correspondentes",
        "qtd_sem_correspondencia",
        "qtd_valores_exatos",
        "qtd_valores_proximos_0_01_pct",
        "qtd_valores_proximos_0_1_pct",
        "mediana_diferenca_relativa",
        "qtd_linhas_que_escolheram_ano_como_melhor",
    ]

    campos_residuais = (
        list(rejeicoes[0].keys())
        + [
            "linha_anterior_json",
            "linha_atual_json",
            "linha_posterior_json",
            "linha_mapeada_json",
            "status_diagnostico",
        ]
    )

    escrever_csv_atomico(
        ARQ_COMPARACOES,
        comparacoes,
        campos_comparacoes,
    )

    escrever_csv_atomico(
        ARQ_RESUMO_ANOS,
        resumo_anos,
        campos_resumo_anos,
    )

    escrever_csv_atomico(
        ARQ_RESIDUAIS,
        residuais_saida,
        campos_residuais,
    )

    ranking = sorted(
        resumo_anos,
        key=lambda row: (
            -inteiro(
                row[
                    "qtd_valores_proximos_0_1_pct"
                ]
            ),
            -inteiro(
                row[
                    "qtd_dimensoes_correspondentes"
                ]
            ),
            float(
                row[
                    "mediana_diferenca_relativa"
                ]
                or "999"
            ),
        ),
    )

    melhor_ano = (
        ranking[0]["ano_comparado"]
        if ranking
        else ""
    )

    melhor_proximas = (
        inteiro(
            ranking[0][
                "qtd_valores_proximos_0_1_pct"
            ]
        )
        if ranking
        else 0
    )

    proporcao_proxima = (
        melhor_proximas
        / len(rejeicoes_bloco)
        if rejeicoes_bloco
        else 0
    )

    if proporcao_proxima >= 0.80:
        classificacao_bloco = (
            "provavel_duplicacao_ou_versao_"
            f"alternativa_do_ano_{melhor_ano}"
        )
    else:
        classificacao_bloco = (
            "sem_classificacao_segura"
        )

    status = (
        "APROVADO_DIAGNOSTICO_COMPLEMENTAR"
        if (
            len(rejeicoes_bloco) == 55
            and len(residuais_saida) == 2
            and len(resumo_anos) > 0
        )
        else "REVISAR_DIAGNOSTICO"
    )

    linhas = []
    linhas.append(
        "# Diagnóstico Complementar — Seção 1"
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
    linhas.append("## Reconciliação")
    linhas.append("")
    linhas.append(
        f"- Rejeições totais: "
        f"{len(rejeicoes)}"
    )
    linhas.append(
        f"- Linhas do bloco sem ano: "
        f"{len(rejeicoes_bloco)}"
    )
    linhas.append(
        f"- Rejeições residuais: "
        f"{len(residuais_saida)}"
    )
    linhas.append("")
    linhas.append(
        "## Comparação do bloco sem ano"
    )
    linhas.append("")
    linhas.append(
        f"- Melhor ano comparado: "
        f"{melhor_ano or 'não identificado'}"
    )
    linhas.append(
        f"- Valores próximos em até 0,1%: "
        f"{melhor_proximas} de "
        f"{len(rejeicoes_bloco)}"
    )
    linhas.append(
        f"- Classificação provisória: "
        f"`{classificacao_bloco}`"
    )
    linhas.append("")
    linhas.append(
        "### Ranking dos anos"
    )
    linhas.append("")

    for row in ranking:
        linhas.append(
            f"- {row['ano_comparado']} | "
            f"dimensões correspondentes: "
            f"{row['qtd_dimensoes_correspondentes']} | "
            f"exatos: "
            f"{row['qtd_valores_exatos']} | "
            f"próximos até 0,1%: "
            f"{row['qtd_valores_proximos_0_1_pct']} | "
            f"mediana relativa: "
            f"{row['mediana_diferenca_relativa']} | "
            f"melhor por linha: "
            f"{row['qtd_linhas_que_escolheram_ano_como_melhor']}"
        )

    linhas.append("")
    linhas.append(
        "## Rejeições residuais"
    )
    linhas.append("")

    for row in residuais_saida:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"anuário {row['ano_anuario']} | "
            f"linha {row['registro_logico_origem']} | "
            f"campo `{row['campo']}` | "
            f"valor `{row['valor_original']}` | "
            f"{row['detalhe']}"
        )

    linhas.append("")
    linhas.append("## Regra")
    linhas.append("")
    linhas.append(
        "A semelhança com um ano existente não "
        "autoriza automaticamente preencher o ano."
    )
    linhas.append(
        "Quando todos os anos já estão presentes, "
        "um bloco semelhante a um ano existente deve "
        "ser investigado como possível duplicação, "
        "versão alternativa ou erro de exportação."
    )
    linhas.append(
        "Nenhuma linha foi incluída, excluída ou alterada."
    )
    linhas.append("")

    ARQ_RESUMO.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"rejeicoes={len(rejeicoes)} | "
            f"bloco_sem_ano={len(rejeicoes_bloco)} | "
            f"residuais={len(residuais_saida)} | "
            f"melhor_ano={melhor_ano} | "
            f"proximas={melhor_proximas} | "
            f"classificacao={classificacao_bloco} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico complementar concluido."
    )
    print(
        f"[OK] Bloco sem ano: "
        f"{len(rejeicoes_bloco)}"
    )
    print(
        f"[OK] Rejeicoes residuais: "
        f"{len(residuais_saida)}"
    )
    print(
        f"[OK] Anos comparados: "
        f"{len(resumo_anos)}"
    )
    print(
        f"[OK] Melhor ano comparado: "
        f"{melhor_ano}"
    )
    print(
        f"[OK] Classificacao provisoria: "
        f"{classificacao_bloco}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Comparacoes: "
        f"{ARQ_COMPARACOES}"
    )
    print(
        f"[OK] Resumo por ano: "
        f"{ARQ_RESUMO_ANOS}"
    )
    print(
        f"[OK] Rejeicoes residuais: "
        f"{ARQ_RESIDUAIS}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
