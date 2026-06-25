from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from collections import Counter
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

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_series_refinado_secao_02.csv"
)

ARQ_COBERTURA = (
    CATALOGO_DIR
    / "anp_anuario_cobertura_series_secao_02.csv"
)

ARQ_ANOMALIAS = (
    CATALOGO_DIR
    / "anp_anuario_anomalias_estruturais_secao_02.csv"
)

ARQ_DIAGNOSTICO_PERSONALIZAR = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_coluna_personalizar_quadro_2_1_2025.csv"
)

ARQ_FREQUENCIAS_PERSONALIZAR = (
    CATALOGO_DIR
    / "anp_anuario_frequencias_coluna_personalizar_quadro_2_1_2025.csv"
)

ARQ_COMPARACAO_PERSONALIZAR = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_coluna_personalizar_quadro_2_1_2025.csv"
)

ARQ_EXCECOES_COBERTURA = (
    CATALOGO_DIR
    / "anp_anuario_excecoes_cobertura_formatos_secao_02.csv"
)

ARQ_CICLO_VIDA = (
    CATALOGO_DIR
    / "anp_anuario_ciclo_vida_series_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_excecoes_pre_semanticas_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_c_a_excecoes_pre_semanticas_secao_02.log"
)

ANOS_GLOBAIS = [
    str(ano)
    for ano in range(2018, 2026)
]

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

    try:
        return int(texto)

    except Exception:
        return 0


def decimal_texto(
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


def normalizar(
    valor: str | None,
) -> str:
    texto = limpar(valor)
    texto = sem_acentos(texto)
    texto = texto.casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        "_",
        texto,
    )

    texto = re.sub(
        r"_+",
        "_",
        texto,
    )

    return texto.strip("_")


def lista_pipe(
    valor: str | None,
) -> list[str]:
    texto = limpar(valor)

    if not texto:
        return []

    return [
        limpar(item)
        for item in texto.split("|")
        if limpar(item)
    ]


def ler_csv(
    caminho: Path,
) -> tuple[
    list[dict[str, str]],
    list[str],
]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        reader = csv.DictReader(
            arquivo,
            delimiter=";",
        )

        registros = list(reader)
        campos = list(
            reader.fieldnames or []
        )

    return registros, campos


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


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


def ler_csv_fonte(
    caminho: Path,
    encoding: str,
    delimitador: str,
) -> tuple[
    list[str],
    list[list[str]],
]:
    with caminho.open(
        "r",
        encoding=encoding,
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=delimitador,
        )

        header = []
        registros = []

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

    return limpar(row[indice])


def classificar_tipo_valores(
    valores: list[str],
) -> str:
    preenchidos = [
        valor
        for valor in valores
        if valor
    ]

    if not preenchidos:
        return "vazio"

    numericos = 0
    urls = 0

    for valor in preenchidos:
        texto_numerico = (
            valor.replace(".", "")
            .replace(",", ".")
            .replace(" ", "")
        )

        try:
            float(texto_numerico)
            numericos += 1

        except Exception:
            pass

        if re.match(
            r"^https?://",
            valor,
            flags=re.IGNORECASE,
        ):
            urls += 1

    if numericos == len(preenchidos):
        return "numerico"

    if urls == len(preenchidos):
        return "url"

    if urls > 0:
        return "texto_com_urls"

    return "texto"


def classificar_ciclo_vida(
    anos: list[str],
) -> tuple[
    str,
    list[str],
    list[str],
    list[str],
]:
    anos_validos = sorted(
        {
            ano
            for ano in anos
            if inteiro(ano) > 0
        },
        key=inteiro,
    )

    if not anos_validos:
        return (
            "sem_cobertura_temporal",
            [],
            [],
            [],
        )

    primeiro = inteiro(
        anos_validos[0]
    )

    ultimo = inteiro(
        anos_validos[-1]
    )

    intervalo = [
        str(ano)
        for ano in range(
            primeiro,
            ultimo + 1,
        )
    ]

    ausentes_internos = [
        ano
        for ano in intervalo
        if ano not in anos_validos
    ]

    anteriores = [
        ano
        for ano in ANOS_GLOBAIS
        if inteiro(ano) < primeiro
    ]

    posteriores = [
        ano
        for ano in ANOS_GLOBAIS
        if inteiro(ano) > ultimo
    ]

    if ausentes_internos:
        classificacao = (
            "serie_intermitente_ou_"
            "ausencia_interna"
        )

    elif (
        primeiro == 2018
        and ultimo == 2025
    ):
        classificacao = (
            "serie_continua_2018_2025"
        )

    elif (
        primeiro > 2018
        and ultimo == 2025
    ):
        classificacao = (
            "serie_criada_depois_de_2018"
        )

    elif (
        primeiro == 2018
        and ultimo < 2025
    ):
        classificacao = (
            "serie_descontinuada_antes_de_2025"
        )

    elif (
        primeiro > 2018
        and ultimo < 2025
    ):
        classificacao = (
            "serie_criada_e_descontinuada_"
            "no_periodo"
        )

    else:
        classificacao = (
            "serie_com_cobertura_parcial"
        )

    return (
        classificacao,
        ausentes_internos,
        anteriores,
        posteriores,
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

    entradas = [
        ARQ_INVENTARIO,
        ARQ_RESUMO,
        ARQ_COBERTURA,
        ARQ_ANOMALIAS,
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

    inventario, _ = ler_csv(
        ARQ_INVENTARIO
    )

    resumo, _ = ler_csv(
        ARQ_RESUMO
    )

    cobertura, _ = ler_csv(
        ARQ_COBERTURA
    )

    anomalias, _ = ler_csv(
        ARQ_ANOMALIAS
    )

    erros: list[str] = []

    row_personalizar = next(
        (
            row
            for row in inventario
            if (
                limpar(
                    row.get(
                        "codigo_recurso_refinado"
                    )
                )
                == "Quadro 2.1"
                and limpar(
                    row.get("ano_anuario")
                )
                == "2025"
                and limpar(
                    row.get("extensao")
                )
                == "csv"
            )
        ),
        None,
    )

    diagnostico_personalizar = []
    frequencias_personalizar = []
    comparacoes_personalizar = []

    total_registros_personalizar = 0
    nao_vazios_personalizar = 0
    vazios_personalizar = 0
    distintos_personalizar = 0
    tipo_personalizar = ""
    melhor_coluna_comparacao = ""
    melhor_taxa_comparacao = 0.0
    decisao_personalizar = ""

    if row_personalizar is None:
        erros.append(
            "quadro_2_1_2025_csv_nao_encontrado"
        )

    else:
        caminho_fonte = (
            DATASET_DIR
            / limpar(
                row_personalizar.get(
                    "arquivo_relativo"
                )
            )
        )

        if not caminho_fonte.exists():
            erros.append(
                "arquivo_quadro_2_1_2025_ausente:"
                + str(caminho_fonte)
            )

        else:
            encoding = (
                limpar(
                    row_personalizar.get(
                        "encoding"
                    )
                )
                or "utf-8-sig"
            )

            delimitador = delimitador_real(
                row_personalizar.get(
                    "delimitador"
                )
            )

            try:
                (
                    header,
                    registros_fonte,
                ) = ler_csv_fonte(
                    caminho_fonte,
                    encoding,
                    delimitador,
                )

            except Exception as exc:
                erros.append(
                    "erro_leitura_quadro_2_1_2025:"
                    f"{type(exc).__name__}:{exc}"
                )

                header = []
                registros_fonte = []

            header_normalizado = [
                normalizar(valor)
                for valor in header
            ]

            if (
                "personalizar"
                not in header_normalizado
            ):
                erros.append(
                    "coluna_personalizar_nao_encontrada"
                )

            else:
                indice_personalizar = (
                    header_normalizado.index(
                        "personalizar"
                    )
                )

                valores_personalizar = [
                    valor_posicao(
                        row,
                        indice_personalizar,
                    )
                    for row in registros_fonte
                ]

                total_registros_personalizar = (
                    len(valores_personalizar)
                )

                preenchidos = [
                    valor
                    for valor
                    in valores_personalizar
                    if valor
                ]

                nao_vazios_personalizar = len(
                    preenchidos
                )

                vazios_personalizar = (
                    total_registros_personalizar
                    - nao_vazios_personalizar
                )

                contador = Counter(
                    preenchidos
                )

                distintos_personalizar = len(
                    contador
                )

                tipo_personalizar = (
                    classificar_tipo_valores(
                        valores_personalizar
                    )
                )

                for valor, quantidade in (
                    contador.most_common()
                ):
                    frequencias_personalizar.append({
                        "valor_personalizar": valor,
                        "quantidade": str(
                            quantidade
                        ),
                        "percentual_sobre_preenchidos": (
                            decimal_texto(
                                quantidade
                                / nao_vazios_personalizar
                                if nao_vazios_personalizar
                                else 0.0
                            )
                        ),
                    })

                for indice_coluna, nome_coluna in enumerate(
                    header
                ):
                    if (
                        indice_coluna
                        == indice_personalizar
                    ):
                        continue

                    comparaveis = 0
                    iguais = 0
                    mesmo_padrao_vazio = 0

                    for row in registros_fonte:
                        valor_personalizar = (
                            valor_posicao(
                                row,
                                indice_personalizar,
                            )
                        )

                        valor_comparado = (
                            valor_posicao(
                                row,
                                indice_coluna,
                            )
                        )

                        if bool(
                            valor_personalizar
                        ) == bool(
                            valor_comparado
                        ):
                            mesmo_padrao_vazio += 1

                        if (
                            valor_personalizar
                            and valor_comparado
                        ):
                            comparaveis += 1

                            if (
                                valor_personalizar
                                == valor_comparado
                            ):
                                iguais += 1

                    taxa_igualdade = (
                        iguais / comparaveis
                        if comparaveis
                        else 0.0
                    )

                    taxa_padrao_vazio = (
                        mesmo_padrao_vazio
                        / len(registros_fonte)
                        if registros_fonte
                        else 0.0
                    )

                    comparacoes_personalizar.append({
                        "coluna_comparada": (
                            nome_coluna
                        ),
                        "posicao_coluna": str(
                            indice_coluna + 1
                        ),
                        "qtd_linhas_comparaveis": str(
                            comparaveis
                        ),
                        "qtd_valores_iguais": str(
                            iguais
                        ),
                        "taxa_igualdade": (
                            decimal_texto(
                                taxa_igualdade
                            )
                        ),
                        "taxa_mesmo_padrao_vazio": (
                            decimal_texto(
                                taxa_padrao_vazio
                            )
                        ),
                        "fl_duplicacao_exata": (
                            "1"
                            if (
                                comparaveis
                                == nao_vazios_personalizar
                                and taxa_igualdade
                                == 1.0
                                and taxa_padrao_vazio
                                == 1.0
                            )
                            else "0"
                        ),
                    })

                    if (
                        taxa_igualdade
                        > melhor_taxa_comparacao
                    ):
                        melhor_taxa_comparacao = (
                            taxa_igualdade
                        )

                        melhor_coluna_comparacao = (
                            nome_coluna
                        )

                duplicacao_exata = next(
                    (
                        row
                        for row
                        in comparacoes_personalizar
                        if row[
                            "fl_duplicacao_exata"
                        ]
                        == "1"
                    ),
                    None,
                )

                if (
                    nao_vazios_personalizar
                    == 0
                ):
                    decisao_personalizar = (
                        "remover_apenas_na_"
                        "camada_tratada"
                    )

                elif duplicacao_exata:
                    decisao_personalizar = (
                        "revisar_como_coluna_"
                        "duplicada_de_"
                        + normalizar(
                            duplicacao_exata[
                                "coluna_comparada"
                            ]
                        )
                    )

                else:
                    decisao_personalizar = (
                        "preservar_ate_mapeamento_"
                        "semantico"
                    )

                diagnostico_personalizar.append({
                    "codigo_recurso": (
                        "Quadro 2.1"
                    ),
                    "ano_anuario": "2025",
                    "arquivo_relativo": limpar(
                        row_personalizar.get(
                            "arquivo_relativo"
                        )
                    ),
                    "nome_coluna": (
                        header[
                            indice_personalizar
                        ]
                    ),
                    "posicao_coluna": str(
                        indice_personalizar + 1
                    ),
                    "qtd_registros": str(
                        total_registros_personalizar
                    ),
                    "qtd_valores_preenchidos": str(
                        nao_vazios_personalizar
                    ),
                    "qtd_valores_vazios": str(
                        vazios_personalizar
                    ),
                    "qtd_valores_distintos": str(
                        distintos_personalizar
                    ),
                    "tipo_valor_inferido": (
                        tipo_personalizar
                    ),
                    "valor_mais_frequente": (
                        frequencias_personalizar[0][
                            "valor_personalizar"
                        ]
                        if frequencias_personalizar
                        else ""
                    ),
                    "frequencia_valor_mais_frequente": (
                        frequencias_personalizar[0][
                            "quantidade"
                        ]
                        if frequencias_personalizar
                        else "0"
                    ),
                    "melhor_coluna_comparacao": (
                        melhor_coluna_comparacao
                    ),
                    "melhor_taxa_igualdade": (
                        decimal_texto(
                            melhor_taxa_comparacao
                        )
                    ),
                    "decisao_candidata": (
                        decisao_personalizar
                    ),
                })

    series_dados = [
        row
        for row in resumo
        if limpar(
            row.get("tipo_objeto")
        )
        in {
            "tabela",
            "quadro",
        }
    ]

    ciclo_vida = []
    ciclo_por_codigo = {}

    for row in series_dados:
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        anos_total = lista_pipe(
            row.get("anos_total")
        )

        (
            classificacao,
            ausentes_internos,
            anteriores,
            posteriores,
        ) = classificar_ciclo_vida(
            anos_total
        )

        ciclo_row = {
            "codigo_recurso_refinado": (
                codigo
            ),
            "tipo_objeto": limpar(
                row.get("tipo_objeto")
            ),
            "primeiro_ano": limpar(
                row.get("primeiro_ano")
            ),
            "ultimo_ano": limpar(
                row.get("ultimo_ano")
            ),
            "anos_presentes": "|".join(
                anos_total
            ),
            "anos_ausentes_internos": (
                "|".join(
                    ausentes_internos
                )
            ),
            "anos_anteriores_criacao": (
                "|".join(
                    anteriores
                )
            ),
            "anos_posteriores_descontinuidade": (
                "|".join(
                    posteriores
                )
            ),
            "classificacao_ciclo_vida": (
                classificacao
            ),
            "qtd_csv": limpar(
                row.get("qtd_csv")
            ),
            "qtd_pdf": limpar(
                row.get("qtd_pdf")
            ),
            "classificacao_deriva": limpar(
                row.get(
                    "classificacao_deriva"
                )
            ),
        }

        ciclo_vida.append(
            ciclo_row
        )

        ciclo_por_codigo[
            codigo
        ] = ciclo_row

    excecoes_cobertura = []

    for row in cobertura:
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        if codigo not in ciclo_por_codigo:
            continue

        status_cobertura = limpar(
            row.get(
                "status_cobertura"
            )
        )

        if status_cobertura == "csv_e_pdf":
            continue

        ano = limpar(
            row.get("ano_anuario")
        )

        ciclo = ciclo_por_codigo[
            codigo
        ]

        primeiro_ano = inteiro(
            ciclo["primeiro_ano"]
        )

        ultimo_ano = inteiro(
            ciclo["ultimo_ano"]
        )

        ano_numero = inteiro(
            ano
        )

        if status_cobertura in {
            "somente_csv",
            "somente_pdf",
        }:
            categoria = (
                "assimetria_formato"
            )

            decisao = (
                "preservar_formato_disponivel_"
                "e_documentar"
            )

        elif (
            status_cobertura == "ausente"
            and primeiro_ano
            <= ano_numero
            <= ultimo_ano
        ):
            categoria = (
                "ausencia_interna_da_serie"
            )

            decisao = (
                "revisar_fonte_e_historico_"
                "da_serie"
            )

        else:
            continue

        excecoes_cobertura.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "tipo_objeto": limpar(
                row.get("tipo_objeto")
            ),
            "ano_anuario": ano,
            "qtd_csv": limpar(
                row.get("qtd_csv")
            ),
            "qtd_pdf": limpar(
                row.get("qtd_pdf")
            ),
            "status_cobertura": (
                status_cobertura
            ),
            "categoria_excecao": (
                categoria
            ),
            "classificacao_ciclo_vida": (
                ciclo[
                    "classificacao_ciclo_vida"
                ]
            ),
            "decisao_candidata": (
                decisao
            ),
        })

    excecoes_cobertura.sort(
        key=lambda row: (
            row["categoria_excecao"],
            row[
                "codigo_recurso_refinado"
            ],
            inteiro(
                row["ano_anuario"]
            ),
        )
    )

    ciclo_vida.sort(
        key=lambda row: (
            row["tipo_objeto"],
            inteiro(
                re.search(
                    r"2\.(\d+)",
                    row[
                        "codigo_recurso_refinado"
                    ],
                ).group(1)
                if re.search(
                    r"2\.(\d+)",
                    row[
                        "codigo_recurso_refinado"
                    ],
                )
                else "0"
            ),
        )
    )

    campos_diagnostico = [
        "codigo_recurso",
        "ano_anuario",
        "arquivo_relativo",
        "nome_coluna",
        "posicao_coluna",
        "qtd_registros",
        "qtd_valores_preenchidos",
        "qtd_valores_vazios",
        "qtd_valores_distintos",
        "tipo_valor_inferido",
        "valor_mais_frequente",
        "frequencia_valor_mais_frequente",
        "melhor_coluna_comparacao",
        "melhor_taxa_igualdade",
        "decisao_candidata",
    ]

    campos_frequencias = [
        "valor_personalizar",
        "quantidade",
        "percentual_sobre_preenchidos",
    ]

    campos_comparacao = [
        "coluna_comparada",
        "posicao_coluna",
        "qtd_linhas_comparaveis",
        "qtd_valores_iguais",
        "taxa_igualdade",
        "taxa_mesmo_padrao_vazio",
        "fl_duplicacao_exata",
    ]

    campos_excecoes = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_anuario",
        "qtd_csv",
        "qtd_pdf",
        "status_cobertura",
        "categoria_excecao",
        "classificacao_ciclo_vida",
        "decisao_candidata",
    ]

    campos_ciclo = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "primeiro_ano",
        "ultimo_ano",
        "anos_presentes",
        "anos_ausentes_internos",
        "anos_anteriores_criacao",
        "anos_posteriores_descontinuidade",
        "classificacao_ciclo_vida",
        "qtd_csv",
        "qtd_pdf",
        "classificacao_deriva",
    ]

    escrever_csv_atomico(
        ARQ_DIAGNOSTICO_PERSONALIZAR,
        diagnostico_personalizar,
        campos_diagnostico,
    )

    escrever_csv_atomico(
        ARQ_FREQUENCIAS_PERSONALIZAR,
        frequencias_personalizar,
        campos_frequencias,
    )

    escrever_csv_atomico(
        ARQ_COMPARACAO_PERSONALIZAR,
        comparacoes_personalizar,
        campos_comparacao,
    )

    escrever_csv_atomico(
        ARQ_EXCECOES_COBERTURA,
        excecoes_cobertura,
        campos_excecoes,
    )

    escrever_csv_atomico(
        ARQ_CICLO_VIDA,
        ciclo_vida,
        campos_ciclo,
    )

    contagem_ciclo = Counter(
        row[
            "classificacao_ciclo_vida"
        ]
        for row in ciclo_vida
    )

    qtd_assimetrias = sum(
        1
        for row in excecoes_cobertura
        if row[
            "categoria_excecao"
        ]
        == "assimetria_formato"
    )

    qtd_ausencias_internas = sum(
        1
        for row in excecoes_cobertura
        if row[
            "categoria_excecao"
        ]
        == "ausencia_interna_da_serie"
    )

    anomalias_personalizar = [
        row
        for row in anomalias
        if (
            limpar(
                row.get("tipo_anomalia")
            )
            == "coluna_personalizar"
        )
    ]

    criterios = {
        "1028_linhas_inventario": (
            len(inventario) == 1028
        ),
        "66_series_de_dados": (
            len(series_dados) == 66
        ),
        "uma_anomalia_personalizar": (
            len(anomalias_personalizar)
            == 1
        ),
        "quadro_2_1_2025_encontrado": (
            row_personalizar is not None
        ),
        "569_valores_personalizar_preenchidos": (
            nao_vazios_personalizar
            == 569
        ),
        "sete_assimetrias_de_formato": (
            qtd_assimetrias == 7
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_AGRUPAMENTO_"
        "SEMANTICO_CONTROLADO_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_EXCECOES_"
        "PRE_SEMANTICAS_SECAO_02"
    )

    linhas = []
    linhas.append(
        "# Exceções Pré-semânticas — Seção 2"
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
    linhas.append(
        "## Coluna Personalizar — Quadro 2.1 / 2025"
    )
    linhas.append("")
    linhas.append(
        f"- Registros avaliados: "
        f"{total_registros_personalizar}"
    )
    linhas.append(
        f"- Valores preenchidos: "
        f"{nao_vazios_personalizar}"
    )
    linhas.append(
        f"- Valores vazios: "
        f"{vazios_personalizar}"
    )
    linhas.append(
        f"- Valores distintos: "
        f"{distintos_personalizar}"
    )
    linhas.append(
        f"- Tipo inferido: "
        f"`{tipo_personalizar or 'não avaliado'}`"
    )
    linhas.append(
        f"- Melhor comparação: "
        f"`{melhor_coluna_comparacao or 'nenhuma'}`"
    )
    linhas.append(
        f"- Melhor taxa de igualdade: "
        f"{decimal_texto(melhor_taxa_comparacao)}"
    )
    linhas.append(
        f"- Decisão candidata: "
        f"`{decisao_personalizar or 'revisar'}`"
    )
    linhas.append("")
    linhas.append(
        "### Valores mais frequentes"
    )
    linhas.append("")

    for row in (
        frequencias_personalizar[:20]
    ):
        linhas.append(
            f"- `{row['valor_personalizar']}`: "
            f"{row['quantidade']}"
        )

    linhas.append("")
    linhas.append(
        "## Cobertura e formatos"
    )
    linhas.append("")
    linhas.append(
        f"- Assimetrias CSV/PDF: "
        f"{qtd_assimetrias}"
    )
    linhas.append(
        f"- Ausências internas: "
        f"{qtd_ausencias_internas}"
    )
    linhas.append("")

    for row in excecoes_cobertura:
        linhas.append(
            f"- {row['codigo_recurso_refinado']} / "
            f"{row['ano_anuario']} | "
            f"{row['status_cobertura']} | "
            f"{row['categoria_excecao']}"
        )

    linhas.append("")
    linhas.append(
        "## Ciclo de vida das séries"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        contagem_ciclo.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "As assimetrias de formato não foram tratadas "
        "como perda automática de dados."
    )
    linhas.append(
        "Séries criadas após 2018 ou encerradas antes de "
        "2025 foram separadas de ausências internas."
    )
    linhas.append(
        "A coluna `Personalizar` somente poderá ser removida "
        "caso o diagnóstico demonstre vazio ou duplicação "
        "exata de outra coluna."
    )
    linhas.append(
        "Nenhum arquivo bruto ou publicado foi alterado."
    )
    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in (
        criterios.items()
    ):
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

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"series={len(series_dados)} | "
            f"personalizar_preenchidos="
            f"{nao_vazios_personalizar} | "
            f"personalizar_distintos="
            f"{distintos_personalizar} | "
            f"assimetrias={qtd_assimetrias} | "
            f"ausencias_internas="
            f"{qtd_ausencias_internas} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico pre-semantico concluido."
    )
    print(
        f"[OK] Series avaliadas: "
        f"{len(series_dados)}"
    )
    print(
        f"[OK] Registros Personalizar: "
        f"{total_registros_personalizar}"
    )
    print(
        f"[OK] Personalizar preenchidos: "
        f"{nao_vazios_personalizar}"
    )
    print(
        f"[OK] Personalizar distintos: "
        f"{distintos_personalizar}"
    )
    print(
        f"[OK] Tipo Personalizar: "
        f"{tipo_personalizar or 'nao avaliado'}"
    )
    print(
        f"[OK] Decisao Personalizar: "
        f"{decisao_personalizar or 'revisar'}"
    )
    print(
        f"[OK] Assimetrias de formato: "
        f"{qtd_assimetrias}"
    )
    print(
        f"[OK] Ausencias internas: "
        f"{qtd_ausencias_internas}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Diagnostico Personalizar: "
        f"{ARQ_DIAGNOSTICO_PERSONALIZAR}"
    )
    print(
        f"[OK] Frequencias Personalizar: "
        f"{ARQ_FREQUENCIAS_PERSONALIZAR}"
    )
    print(
        f"[OK] Comparacao Personalizar: "
        f"{ARQ_COMPARACAO_PERSONALIZAR}"
    )
    print(
        f"[OK] Excecoes de cobertura: "
        f"{ARQ_EXCECOES_COBERTURA}"
    )
    print(
        f"[OK] Ciclo de vida: "
        f"{ARQ_CICLO_VIDA}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
