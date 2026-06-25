from __future__ import annotations

import csv
import json
import os
import re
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

DOCS_DIR = (
    DATASET_DIR
    / "docs"
    / "decisoes"
    / "secao_02"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_TRANSICOES = (
    CATALOGO_DIR
    / "anp_anuario_transicoes_semanticas_calibradas_secao_02.csv"
)

ARQ_TRIAGEM_V2 = (
    CATALOGO_DIR
    / "anp_anuario_triagem_fronteiras_semanticas_secao_02_v2.csv"
)

ARQ_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_dossie_fronteiras_revisao_secao_02.csv"
)

ARQ_DECISOES_446 = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_fronteiras_semanticas_secao_02.csv"
)

ARQ_DECISOES_60 = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_60_fronteiras_curadas_secao_02.csv"
)

ARQ_DECISOES_10 = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_humanas_10_fronteiras_secao_02.csv"
)

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_internos_curados_secao_02.csv"
)

ARQ_MIGRACOES_DIRIGIDAS = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_dirigidas_dossie_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_fronteiras_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_curadoria_fronteiras_secao_02.md"
)

ARQ_DECISAO = (
    DOCS_DIR
    / "curadoria_fronteiras_internas_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_g_curadoria_fronteiras_secao_02.log"
)

CONTINUIDADES_D_C = {
    "continuidade_confirmada_normalizacao_nominal",
    "continuidade_confirmada_sobreposicao_linhas",
    "continuidade_provavel_forte",
    "continuidade_mantida",
}

DECISOES_HUMANAS = {
    ("Tabela 2.43", "2018", "2019"): {
        "decisao": "continuidade",
        "confianca": "alta",
        "tema_curado": "preco_oleo_combustivel_a2",
        "justificativa": (
            "Mesmo domínio regional, mesma unidade R$/kg e mesma "
            "posição editorial; o cabeçalho de 2019 omitiu o nome "
            "do produto."
        ),
    },
    ("Tabela 2.43", "2020", "2021"): {
        "decisao": "quebra",
        "confianca": "alta",
        "tema_curado": (
            "preco_oleo_combustivel_a2_para_preco_qav"
        ),
        "justificativa": (
            "A edição de 2020 mantém a série de óleo combustível "
            "A2, enquanto 2021 passa a medir querosene de aviação "
            "em R$/L."
        ),
    },
    ("Tabela 2.44", "2018", "2019"): {
        "decisao": "continuidade",
        "confianca": "alta",
        "tema_curado": "preco_oleo_combustivel_b1",
        "justificativa": (
            "Mesmo domínio regional e mesma unidade R$/kg; o "
            "cabeçalho de 2019 perdeu o nome do óleo combustível B1."
        ),
    },
    ("Tabela 2.44", "2020", "2021"): {
        "decisao": "quebra",
        "confianca": "alta",
        "tema_curado": (
            "preco_oleo_combustivel_b1_para_"
            "preco_oleo_combustivel_a1"
        ),
        "justificativa": (
            "A edição de 2020 pertence à série B1, enquanto 2021 "
            "passa explicitamente para óleo combustível A1."
        ),
    },
    ("Tabela 2.45", "2021", "2022"): {
        "decisao": "quebra",
        "confianca": "alta",
        "tema_curado": (
            "preco_oleo_combustivel_a2_para_"
            "preco_oleo_combustivel_a1"
        ),
        "justificativa": (
            "O conteúdo de 2021 acompanha a série A2, que migra "
            "para a Tabela 2.46 em 2022; a Tabela 2.45/2022 passa "
            "a representar A1."
        ),
    },
    ("Tabela 2.46", "2021", "2022"): {
        "decisao": "quebra",
        "confianca": "alta",
        "tema_curado": (
            "preco_oleo_combustivel_b1_para_"
            "preco_oleo_combustivel_a2"
        ),
        "justificativa": (
            "O conteúdo de 2021 acompanha a série B1, que migra "
            "para a Tabela 2.47 em 2022; a Tabela 2.46/2022 passa "
            "a representar A2."
        ),
    },
    ("Tabela 2.58", "2020", "2021"): {
        "decisao": "quebra",
        "confianca": "alta",
        "tema_curado": (
            "dispendio_importacao_gas_para_superavit_externo"
        ),
        "justificativa": (
            "2020 contém Gás Natural/GNL, dispêndio e valor médio; "
            "2021 passa a conter produção, exportação líquida, "
            "importação líquida e superávit externo."
        ),
    },
    ("Tabela 2.59", "2023", "2024"): {
        "decisao": "continuidade",
        "confianca": "alta",
        "tema_curado": (
            "superavit_externo_petroleo_derivados"
        ),
        "justificativa": (
            "As seis especificações da variável são equivalentes "
            "nas duas edições; 2024 apenas tornou explícito o nome "
            "da medida."
        ),
    },
    ("Tabela 2.60", "2021", "2022"): {
        "decisao": "quebra",
        "confianca": "alta",
        "tema_curado": (
            "dispendio_importacao_gas_para_"
            "volume_importado_por_pais"
        ),
        "justificativa": (
            "2021 mede dispêndio e valor médio de Gás Natural/GNL; "
            "2022 mede volume importado por tipo de produto e país."
        ),
    },
    ("Tabela 2.61", "2023", "2024"): {
        "decisao": "continuidade",
        "confianca": "alta",
        "tema_curado": (
            "dispendio_importacao_gas_natural"
        ),
        "justificativa": (
            "Produto, variável e unidades representam o mesmo "
            "domínio; 2024 apenas separou a unidade e explicitou "
            "o nome da medida."
        ),
    },
}

MIGRACOES_DIRIGIDAS = [
    {
        "codigo_origem": "Tabela 2.43",
        "ano_origem": "2020",
        "codigo_destino": "Tabela 2.45",
        "ano_destino": "2021",
        "tema": "preco_oleo_combustivel_a2",
        "confianca": "alta",
        "evidencia": (
            "score 0.841613; sobreposição de linhas 0.615385; "
            "mesma unidade R$/kg"
        ),
    },
    {
        "codigo_origem": "Tabela 2.44",
        "ano_origem": "2020",
        "codigo_destino": "Tabela 2.46",
        "ano_destino": "2021",
        "tema": "preco_oleo_combustivel_b1",
        "confianca": "alta",
        "evidencia": (
            "score 0.861324; sobreposição de linhas 0.558824; "
            "mesma unidade R$/kg"
        ),
    },
    {
        "codigo_origem": "Tabela 2.45",
        "ano_origem": "2021",
        "codigo_destino": "Tabela 2.46",
        "ano_destino": "2022",
        "tema": "preco_oleo_combustivel_a2",
        "confianca": "media_alta",
        "evidencia": (
            "melhor candidato; score 0.663253; "
            "sobreposição de linhas 0.636364"
        ),
    },
    {
        "codigo_origem": "Tabela 2.46",
        "ano_origem": "2021",
        "codigo_destino": "Tabela 2.47",
        "ano_destino": "2022",
        "tema": "preco_oleo_combustivel_b1",
        "confianca": "media_alta",
        "evidencia": (
            "melhor candidato; score 0.684424; "
            "sobreposição de linhas 0.593750"
        ),
    },
    {
        "codigo_origem": "Tabela 2.58",
        "ano_origem": "2020",
        "codigo_destino": "Tabela 2.60",
        "ano_destino": "2021",
        "tema": "dispendio_e_valor_medio_importacao_gas",
        "confianca": "alta",
        "evidencia": (
            "score 0.590195; valores 0.638889; "
            "mesmos produtos e variáveis"
        ),
    },
    {
        "codigo_origem": "Tabela 2.60",
        "ano_origem": "2021",
        "codigo_destino": "Tabela 2.61",
        "ano_destino": "2022",
        "tema": "dispendio_e_valor_medio_importacao_gas",
        "confianca": "alta",
        "evidencia": (
            "score 0.793730; valores 0.777778; "
            "sobreposição de linhas 0.428571"
        ),
    },
]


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


def chave(
    row: dict[str, str],
) -> tuple[str, str, str]:
    return (
        limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        ),
        limpar(
            row.get("ano_anterior")
        ),
        limpar(
            row.get("ano_atual")
        ),
    )


def numero_codigo(
    codigo: str,
) -> tuple[int, int]:
    tipo = (
        0
        if codigo.startswith(
            "Quadro"
        )
        else 1
    )

    match = re.search(
        r"2\.(\d+)",
        codigo,
    )

    numero = (
        int(match.group(1))
        if match
        else 9999
    )

    return tipo, numero


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_INVENTARIO,
        ARQ_TRANSICOES,
        ARQ_TRIAGEM_V2,
        ARQ_DOSSIE,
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

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    transicoes = ler_csv(
        ARQ_TRANSICOES
    )

    triagem_v2 = ler_csv(
        ARQ_TRIAGEM_V2
    )

    dossie = ler_csv(
        ARQ_DOSSIE
    )

    triagem_por_chave = {
        chave(row): row
        for row in triagem_v2
    }

    dossie_chaves = {
        chave(row)
        for row in dossie
    }

    erros: list[str] = []
    decisoes_446 = []
    decisoes_60 = []
    decisoes_10 = []

    for row in transicoes:
        fronteira = chave(row)

        classificacao = limpar(
            row.get(
                "classificacao_calibrada"
            )
        )

        decisao = ""
        fonte_decisao = ""
        confianca = ""
        justificativa = ""
        tema_anterior_v2 = ""
        tema_atual_v2 = ""
        sugestao_v2 = ""
        motivo_v2 = ""
        tema_curado = ""

        if (
            classificacao
            == "quebra_confirmada"
        ):
            decisao = "quebra"
            fonte_decisao = (
                "02H-D-C_conteudo"
            )
            confianca = "alta"
            justificativa = (
                "Quebra já confirmada pela calibração "
                "estrutural e de conteúdo."
            )

        elif (
            classificacao
            in CONTINUIDADES_D_C
        ):
            decisao = "continuidade"
            fonte_decisao = (
                "02H-D-C_conteudo"
            )

            confianca = (
                "alta"
                if classificacao
                in {
                    "continuidade_confirmada_normalizacao_nominal",
                    "continuidade_confirmada_sobreposicao_linhas",
                }
                else "media_alta"
            )

            justificativa = (
                "Continuidade sustentada pela calibração "
                "estrutural e de conteúdo."
            )

        elif (
            classificacao
            == "revisar_fronteira"
        ):
            triagem = (
                triagem_por_chave.get(
                    fronteira
                )
            )

            if triagem is None:
                erros.append(
                    "triagem_v2_ausente:"
                    + "|".join(
                        fronteira
                    )
                )

                continue

            tema_anterior_v2 = limpar(
                triagem.get(
                    "tema_anterior"
                )
            )

            tema_atual_v2 = limpar(
                triagem.get(
                    "tema_atual"
                )
            )

            sugestao_v2 = limpar(
                triagem.get(
                    "sugestao_triagem"
                )
            )

            motivo_v2 = limpar(
                triagem.get(
                    "motivo_sugestao"
                )
            )

            if (
                sugestao_v2
                == "sugerir_continuidade"
            ):
                decisao = "continuidade"
                fonte_decisao = (
                    "02H-D-E_triagem_lexical_v2"
                )

                confianca = (
                    limpar(
                        triagem.get(
                            "confianca_sugestao"
                        )
                    )
                    or "media"
                )

                justificativa = motivo_v2

            elif (
                sugestao_v2
                == "sugerir_quebra"
            ):
                decisao = "quebra"
                fonte_decisao = (
                    "02H-D-E_triagem_lexical_v2"
                )

                confianca = (
                    limpar(
                        triagem.get(
                            "confianca_sugestao"
                        )
                    )
                    or "media"
                )

                justificativa = motivo_v2

            elif (
                sugestao_v2
                == "revisao_humana"
            ):
                humana = (
                    DECISOES_HUMANAS.get(
                        fronteira
                    )
                )

                if humana is None:
                    erros.append(
                        "decisao_humana_ausente:"
                        + "|".join(
                            fronteira
                        )
                    )

                    continue

                decisao = humana[
                    "decisao"
                ]

                fonte_decisao = (
                    "02H-D-F_dossie_curadoria_humana"
                )

                confianca = humana[
                    "confianca"
                ]

                justificativa = humana[
                    "justificativa"
                ]

                tema_curado = humana[
                    "tema_curado"
                ]

            else:
                erros.append(
                    "sugestao_v2_invalida:"
                    + "|".join(
                        fronteira
                    )
                    + ":"
                    + sugestao_v2
                )

                continue

        else:
            erros.append(
                "classificacao_calibrada_invalida:"
                + "|".join(
                    fronteira
                )
                + ":"
                + classificacao
            )

            continue

        registro = {
            "codigo_recurso_refinado": (
                fronteira[0]
            ),
            "ano_anterior": fronteira[1],
            "ano_atual": fronteira[2],
            "classificacao_calibrada": (
                classificacao
            ),
            "tema_anterior_v2": (
                tema_anterior_v2
            ),
            "tema_atual_v2": (
                tema_atual_v2
            ),
            "sugestao_v2": sugestao_v2,
            "motivo_v2": motivo_v2,
            "decisao_final": decisao,
            "fonte_decisao": (
                fonte_decisao
            ),
            "confianca_decisao": (
                confianca
            ),
            "tema_curado": tema_curado,
            "justificativa_decisao": (
                justificativa
            ),
            "status_decisao": (
                "aprovada_para_segmentacao_interna"
            ),
        }

        decisoes_446.append(
            registro
        )

        if (
            classificacao
            == "revisar_fronteira"
        ):
            decisoes_60.append(
                registro
            )

        if fronteira in dossie_chaves:
            decisoes_10.append(
                registro
            )

    decisoes_446.sort(
        key=lambda row: (
            numero_codigo(
                row[
                    "codigo_recurso_refinado"
                ]
            ),
            inteiro(
                row["ano_anterior"]
            ),
            inteiro(
                row["ano_atual"]
            ),
        )
    )

    decisoes_60.sort(
        key=lambda row: (
            numero_codigo(
                row[
                    "codigo_recurso_refinado"
                ]
            ),
            inteiro(
                row["ano_anterior"]
            ),
        )
    )

    decisoes_10.sort(
        key=lambda row: (
            numero_codigo(
                row[
                    "codigo_recurso_refinado"
                ]
            ),
            inteiro(
                row["ano_anterior"]
            ),
        )
    )

    decisao_por_fronteira = {
        (
            row[
                "codigo_recurso_refinado"
            ],
            row["ano_anterior"],
            row["ano_atual"],
        ): row
        for row in decisoes_446
    }

    csvs = [
        row
        for row in inventario
        if (
            limpar(
                row.get("extensao")
            )
            == "csv"
            and limpar(
                row.get("tipo_objeto")
            )
            in {
                "tabela",
                "quadro",
            }
        )
    ]

    anos_por_codigo: dict[
        str,
        list[str],
    ] = defaultdict(list)

    for row in csvs:
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        ano = limpar(
            row.get("ano_anuario")
        )

        if codigo and ano:
            anos_por_codigo[
                codigo
            ].append(
                ano
            )

    episodios = []

    for codigo, anos in sorted(
        anos_por_codigo.items(),
        key=lambda item: numero_codigo(
            item[0]
        ),
    ):
        anos = sorted(
            set(anos),
            key=inteiro,
        )

        numero_episodio = 1
        anos_episodio = []
        fronteira_inicio = ""
        fonte_fronteira_inicio = ""
        confianca_fronteira_inicio = ""

        def fechar_episodio() -> None:
            if not anos_episodio:
                return

            episodios.append({
                "id_episodio_interno": (
                    codigo.replace(
                        " ",
                        "_",
                    ).replace(
                        ".",
                        "_",
                    )
                    + f"__e{numero_episodio:02d}"
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "numero_episodio_interno": str(
                    numero_episodio
                ),
                "primeiro_ano": (
                    anos_episodio[0]
                ),
                "ultimo_ano": (
                    anos_episodio[-1]
                ),
                "qtd_edicoes_csv": str(
                    len(
                        anos_episodio
                    )
                ),
                "anos_csv": "|".join(
                    anos_episodio
                ),
                "fronteira_inicio": (
                    fronteira_inicio
                ),
                "fonte_fronteira_inicio": (
                    fonte_fronteira_inicio
                ),
                "confianca_fronteira_inicio": (
                    confianca_fronteira_inicio
                ),
                "status_episodio": (
                    "episodio_interno_curado_"
                    "aguarda_vinculo_entre_codigos"
                ),
            })

        for indice, ano in enumerate(
            anos
        ):
            if indice == 0:
                anos_episodio.append(
                    ano
                )

                continue

            ano_anterior = (
                anos[indice - 1]
            )

            decisao = (
                decisao_por_fronteira.get(
                    (
                        codigo,
                        ano_anterior,
                        ano,
                    )
                )
            )

            if decisao is None:
                erros.append(
                    "decisao_fronteira_ausente:"
                    f"{codigo}:"
                    f"{ano_anterior}:"
                    f"{ano}"
                )

                anos_episodio.append(
                    ano
                )

                continue

            if (
                decisao[
                    "decisao_final"
                ]
                == "quebra"
            ):
                fechar_episodio()

                numero_episodio += 1
                anos_episodio = [
                    ano
                ]

                fronteira_inicio = (
                    f"{ano_anterior}->{ano}"
                )

                fonte_fronteira_inicio = (
                    decisao[
                        "fonte_decisao"
                    ]
                )

                confianca_fronteira_inicio = (
                    decisao[
                        "confianca_decisao"
                    ]
                )

            else:
                anos_episodio.append(
                    ano
                )

        fechar_episodio()

    contagem_decisoes = Counter(
        row["decisao_final"]
        for row in decisoes_446
    )

    contagem_60 = Counter(
        row["decisao_final"]
        for row in decisoes_60
    )

    contagem_10 = Counter(
        row["decisao_final"]
        for row in decisoes_10
    )

    fontes_decisao = Counter(
        row["fonte_decisao"]
        for row in decisoes_446
    )

    campos_decisoes = [
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "classificacao_calibrada",
        "tema_anterior_v2",
        "tema_atual_v2",
        "sugestao_v2",
        "motivo_v2",
        "decisao_final",
        "fonte_decisao",
        "confianca_decisao",
        "tema_curado",
        "justificativa_decisao",
        "status_decisao",
    ]

    campos_episodios = [
        "id_episodio_interno",
        "codigo_recurso_refinado",
        "numero_episodio_interno",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_edicoes_csv",
        "anos_csv",
        "fronteira_inicio",
        "fonte_fronteira_inicio",
        "confianca_fronteira_inicio",
        "status_episodio",
    ]

    campos_migracoes = [
        "codigo_origem",
        "ano_origem",
        "codigo_destino",
        "ano_destino",
        "tema",
        "confianca",
        "evidencia",
        "status_migracao",
    ]

    migracoes_saida = [
        {
            **row,
            "status_migracao": (
                "candidato_dirigido_"
                "aguarda_validacao_global"
            ),
        }
        for row in MIGRACOES_DIRIGIDAS
    ]

    escrever_csv_atomico(
        ARQ_DECISOES_446,
        decisoes_446,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_DECISOES_60,
        decisoes_60,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_DECISOES_10,
        decisoes_10,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_EPISODIOS,
        episodios,
        campos_episodios,
    )

    escrever_csv_atomico(
        ARQ_MIGRACOES_DIRIGIDAS,
        migracoes_saida,
        campos_migracoes,
    )

    criterios = {
        "512_csvs_reconciliados": (
            len(csvs) == 512
        ),
        "66_codigos_reconciliados": (
            len(anos_por_codigo) == 66
        ),
        "446_fronteiras_decididas": (
            len(decisoes_446) == 446
        ),
        "360_continuidades": (
            contagem_decisoes[
                "continuidade"
            ]
            == 360
        ),
        "86_quebras": (
            contagem_decisoes[
                "quebra"
            ]
            == 86
        ),
        "60_fronteiras_curadas": (
            len(decisoes_60) == 60
        ),
        "13_continuidades_nas_60": (
            contagem_60[
                "continuidade"
            ]
            == 13
        ),
        "47_quebras_nas_60": (
            contagem_60[
                "quebra"
            ]
            == 47
        ),
        "10_decisoes_humanas": (
            len(decisoes_10) == 10
        ),
        "4_continuidades_humanas": (
            contagem_10[
                "continuidade"
            ]
            == 4
        ),
        "6_quebras_humanas": (
            contagem_10[
                "quebra"
            ]
            == 6
        ),
        "152_episodios_internos": (
            len(episodios) == 152
        ),
        "6_migracoes_dirigidas": (
            len(migracoes_saida) == 6
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_EPISODIOS_INTERNOS_PARA_"
        "VALIDACAO_DE_MIGRACOES_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_CURADORIA_DAS_FRONTEIRAS_SECAO_02"
    )

    resumo = [{
        "qtd_csvs": str(
            len(csvs)
        ),
        "qtd_codigos": str(
            len(
                anos_por_codigo
            )
        ),
        "qtd_fronteiras_decididas": str(
            len(
                decisoes_446
            )
        ),
        "qtd_continuidades": str(
            contagem_decisoes[
                "continuidade"
            ]
        ),
        "qtd_quebras": str(
            contagem_decisoes[
                "quebra"
            ]
        ),
        "qtd_fronteiras_curadas_v2": str(
            len(
                decisoes_60
            )
        ),
        "qtd_decisoes_humanas_dossie": str(
            len(
                decisoes_10
            )
        ),
        "qtd_episodios_internos": str(
            len(
                episodios
            )
        ),
        "qtd_migracoes_dirigidas": str(
            len(
                migracoes_saida
            )
        ),
        "fontes_decisao_json": json.dumps(
            dict(
                sorted(
                    fontes_decisao.items()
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

    linhas = [
        "# Curadoria das Fronteiras Internas — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado consolidado",
        "",
        f"- CSVs reconciliados: {len(csvs)}",
        f"- Códigos editoriais: {len(anos_por_codigo)}",
        f"- Fronteiras decididas: {len(decisoes_446)}",
        (
            f"- Continuidades: "
            f"{contagem_decisoes['continuidade']}"
        ),
        (
            f"- Quebras: "
            f"{contagem_decisoes['quebra']}"
        ),
        (
            f"- Episódios internos curados: "
            f"{len(episodios)}"
        ),
        (
            f"- Candidatos dirigidos de migração: "
            f"{len(migracoes_saida)}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "Os 152 episódios são segmentos coerentes dentro "
            "de cada número editorial."
        ),
        (
            "Eles ainda não representam necessariamente 152 "
            "séries estatísticas finais, porque episódios "
            "pertencentes a códigos diferentes podem formar "
            "uma única série histórica."
        ),
        "",
        (
            "As seis migrações encontradas no dossiê foram "
            "registradas apenas como candidatos dirigidos."
        ),
        (
            "A próxima etapa deverá validá-las junto com todas "
            "as candidaturas entre códigos."
        ),
        "",
        (
            "Nenhum arquivo bruto ou tratado foi alterado."
        ),
        "",
        "## Critérios",
        "",
    ]

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas.extend([
            "",
            "## Erros",
            "",
        ])

        linhas.extend(
            f"- {erro}"
            for erro in erros[:100]
        )

    linhas.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(
            linhas
        ),
    )

    linhas_decisao = [
        "# Decisões Humanas das Dez Fronteiras — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        (
            "As decisões abaixo encerram os dez casos que "
            "permaneceram inconclusivos após a triagem lexical V2."
        ),
        "",
    ]

    for row in decisoes_10:
        linhas_decisao.extend([
            (
                f"## {row['codigo_recurso_refinado']} — "
                f"{row['ano_anterior']} → {row['ano_atual']}"
            ),
            "",
            (
                f"- Decisão: "
                f"**{row['decisao_final']}**"
            ),
            (
                f"- Confiança: "
                f"{row['confianca_decisao']}"
            ),
            (
                f"- Tema curado: "
                f"`{row['tema_curado']}`"
            ),
            (
                f"- Justificativa: "
                f"{row['justificativa_decisao']}"
            ),
            "",
        ])

    linhas_decisao.extend([
        "## Observação sobre migrações",
        "",
        (
            "As migrações sugeridas pelo dossiê não foram "
            "incorporadas como vínculos definitivos."
        ),
        (
            "Elas aguardam validação global contra os demais "
            "candidatos entre códigos."
        ),
        "",
    ])

    escrever_texto_lf(
        ARQ_DECISAO,
        "\n".join(
            linhas_decisao
        ),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"csv={len(csvs)} | "
            f"codigos={len(anos_por_codigo)} | "
            f"fronteiras={len(decisoes_446)} | "
            f"continuidades="
            f"{contagem_decisoes['continuidade']} | "
            f"quebras="
            f"{contagem_decisoes['quebra']} | "
            f"episodios={len(episodios)} | "
            f"migracoes_dirigidas="
            f"{len(migracoes_saida)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Curadoria das fronteiras concluida."
    )
    print(
        f"[OK] CSVs reconciliados: "
        f"{len(csvs)}"
    )
    print(
        f"[OK] Codigos editoriais: "
        f"{len(anos_por_codigo)}"
    )
    print(
        f"[OK] Fronteiras decididas: "
        f"{len(decisoes_446)}"
    )
    print(
        f"[OK] Continuidades: "
        f"{contagem_decisoes['continuidade']}"
    )
    print(
        f"[OK] Quebras: "
        f"{contagem_decisoes['quebra']}"
    )
    print(
        f"[OK] Fronteiras V2 curadas: "
        f"{len(decisoes_60)}"
    )
    print(
        f"[OK] Decisoes humanas do dossie: "
        f"{len(decisoes_10)}"
    )
    print(
        f"[OK] Episodios internos: "
        f"{len(episodios)}"
    )
    print(
        f"[OK] Migracoes dirigidas: "
        f"{len(migracoes_saida)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Decisoes 446: "
        f"{ARQ_DECISOES_446}"
    )
    print(
        f"[OK] Decisoes 60: "
        f"{ARQ_DECISOES_60}"
    )
    print(
        f"[OK] Decisoes 10: "
        f"{ARQ_DECISOES_10}"
    )
    print(
        f"[OK] Episodios: "
        f"{ARQ_EPISODIOS}"
    )
    print(
        f"[OK] Migracoes dirigidas: "
        f"{ARQ_MIGRACOES_DIRIGIDAS}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(
        f"[OK] Decisao: "
        f"{ARQ_DECISAO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
