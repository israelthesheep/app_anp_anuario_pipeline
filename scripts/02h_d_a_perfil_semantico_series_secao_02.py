from __future__ import annotations

import csv
import json
import os
import re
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

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_RESUMO_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_series_refinado_secao_02.csv"
)

ARQ_CICLO = (
    CATALOGO_DIR
    / "anp_anuario_ciclo_vida_series_secao_02.csv"
)

ARQ_QA_PERSONALIZAR = (
    CATALOGO_DIR
    / "anp_anuario_qa_equivalencia_personalizar_concessionario_quadro_2_1_2025.md"
)

ARQ_PERFIL_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_perfil_colunas_secao_02.csv"
)

ARQ_AMOSTRAS_VALORES = (
    CATALOGO_DIR
    / "anp_anuario_amostras_valores_colunas_secao_02.csv"
)

ARQ_PERFIL_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_perfil_series_secao_02.csv"
)

ARQ_GRUPOS = (
    CATALOGO_DIR
    / "anp_anuario_grupos_semanticos_preliminares_secao_02.csv"
)

ARQ_REVISAO_MANUAL = (
    CATALOGO_DIR
    / "anp_anuario_series_revisao_semantica_manual_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_perfil_semantico_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_a_perfil_semantico_secao_02.log"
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


def inteiro(
    valor: str | None,
) -> int:
    texto = limpar(valor)

    try:
        return int(texto)

    except Exception:
        return 0


def taxa(
    numerador: int,
    denominador: int,
) -> str:
    if denominador == 0:
        return "0.000000"

    return f"{numerador / denominador:.6f}"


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


def ler_json_lista(
    valor: str | None,
) -> list[str]:
    texto = limpar(valor)

    if not texto:
        return []

    try:
        objeto = json.loads(texto)

    except Exception:
        return []

    if not isinstance(objeto, list):
        return []

    return [
        limpar(item)
        for item in objeto
    ]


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


def eh_ano_coluna(
    nome: str,
) -> bool:
    texto = limpar(nome)

    return bool(
        re.fullmatch(
            r"(?:19|20)\d{2}",
            texto,
        )
    )


def converter_decimal(
    valor: str,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    texto = texto.replace(
        "%",
        "",
    ).replace(
        " ",
        "",
    )

    if "," in texto and "." in texto:
        texto = texto.replace(
            ".",
            "",
        ).replace(
            ",",
            ".",
        )

    elif "," in texto:
        texto = texto.replace(
            ",",
            ".",
        )

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def inferir_tipo(
    valores: list[str],
) -> str:
    preenchidos = [
        valor
        for valor in valores
        if limpar(valor)
    ]

    if not preenchidos:
        return "vazio"

    if all(
        re.fullmatch(
            r"(?:19|20)\d{2}",
            limpar(valor),
        )
        for valor in preenchidos
    ):
        return "ano"

    numericos = [
        converter_decimal(valor)
        for valor in preenchidos
    ]

    qtd_numericos = sum(
        1
        for valor in numericos
        if valor is not None
    )

    if qtd_numericos == len(
        preenchidos
    ):
        if all(
            valor is not None
            and valor
            == valor.to_integral_value()
            for valor in numericos
        ):
            return "inteiro"

        return "decimal"

    if (
        qtd_numericos
        / len(preenchidos)
        >= 0.90
    ):
        return "majoritariamente_numerico"

    if all(
        re.match(
            r"^https?://",
            limpar(valor),
            flags=re.IGNORECASE,
        )
        for valor in preenchidos
    ):
        return "url"

    return "texto"


def nome_canonico_candidato(
    nome_original: str,
) -> str:
    nome = normalizar(
        nome_original
    )

    aliases = {
        "ano_referencia": "ano",
        "anos": "ano",
        "ano": "ano",
        "uf": "uf",
        "estado": "uf",
        "unidade_da_federacao": "uf",
        "municipio": "municipio",
        "regiao": "regiao_geografica",
        "regiao_geografica": "regiao_geografica",
        "bacia": "bacia_sedimentar",
        "bacias_sedimentares": "bacia_sedimentar",
        "bacia_sedimentar": "bacia_sedimentar",
        "terra_mar": "localizacao",
        "localizacao": "localizacao",
        "contratos": "contrato",
        "contrato": "contrato",
        "blocos": "bloco",
        "bloco": "bloco",
        "rodadas": "rodada",
        "rodada": "rodada",
        "concessionarios": "concessionario",
        "concessionario": "concessionario",
        "convessionarios": "concessionario",
        "contratados": "concessionario",
        "percentual": "participacao_percentual",
        "participacao": "participacao_percentual",
        "personalizar": "personalizar",
        "pais": "pais",
        "produto": "produto",
        "tipo": "tipo",
        "categoria": "categoria",
        "mes": "mes",
    }

    return aliases.get(
        nome,
        nome,
    )


def inferir_papel(
    nome_original: str,
    nome_canonico: str,
    tipo_inferido: str,
) -> str:
    nome = normalizar(
        nome_original
    )

    if nome_canonico == "personalizar":
        return "tecnico_duplicata"

    if eh_ano_coluna(
        nome_original
    ):
        return "medida_ano_coluna"

    if nome_canonico == "ano":
        return "dimensao_temporal"

    if nome_canonico in {
        "uf",
        "municipio",
        "regiao_geografica",
        "bacia_sedimentar",
        "localizacao",
        "pais",
    }:
        return "dimensao_geografica"

    if nome_canonico in {
        "contrato",
        "bloco",
        "rodada",
        "concessionario",
    }:
        return "identificador_dominio"

    if nome_canonico in {
        "produto",
        "tipo",
        "categoria",
        "mes",
    }:
        return "dimensao_categorica"

    termos_medida = {
        "quantidade",
        "numero",
        "total",
        "volume",
        "producao",
        "consumo",
        "reserva",
        "capacidade",
        "preco",
        "valor",
        "percentual",
        "participacao",
        "receita",
        "arrecadacao",
        "importacao",
        "exportacao",
        "venda",
        "carga",
        "processamento",
        "movimentacao",
    }

    if any(
        termo in nome
        for termo in termos_medida
    ):
        return "medida"

    if tipo_inferido in {
        "inteiro",
        "decimal",
        "majoritariamente_numerico",
    }:
        return "medida_candidata"

    return "dimensao_categorica_candidata"


def estrutura_candidata(
    perfil_colunas: list[
        dict[str, str]
    ],
) -> str:
    qtd_anos_wide = sum(
        1
        for row in perfil_colunas
        if row["papel_candidato"]
        == "medida_ano_coluna"
    )

    possui_ano = any(
        row["papel_candidato"]
        == "dimensao_temporal"
        for row in perfil_colunas
    )

    qtd_medidas = sum(
        1
        for row in perfil_colunas
        if row["papel_candidato"]
        in {
            "medida",
            "medida_candidata",
        }
    )

    qtd_identificadores = sum(
        1
        for row in perfil_colunas
        if row["papel_candidato"]
        == "identificador_dominio"
    )

    if qtd_anos_wide >= 2:
        return "larga_anos_em_colunas"

    if possui_ano and qtd_medidas >= 1:
        return "longa_ano_em_linha"

    if qtd_identificadores >= 2:
        return "cadastro_relacional"

    if qtd_medidas >= 2:
        return "tabela_multimedidas"

    return "estrutura_a_revisar"


def tokens_colunas(
    nomes: list[str],
) -> set[str]:
    resultado = set()

    for nome in nomes:
        resultado.update(
            token
            for token in normalizar(
                nome
            ).split("_")
            if token
        )

    return resultado


def classificar_familia(
    codigo: str,
    nomes_colunas: list[str],
) -> tuple[str, str, str]:
    tokens = tokens_colunas(
        nomes_colunas
    )

    texto = "_".join(
        sorted(tokens)
    )

    regras = [
        (
            "exploracao_contratos_blocos",
            {
                "bacia",
                "bloco",
                "contrato",
                "rodada",
                "concessionario",
                "concessionarios",
                "contratados",
            },
        ),
        (
            "levantamentos_geofisicos",
            {
                "levantamento",
                "levantamentos",
                "geofisico",
                "geofisicos",
                "sismica",
                "sismico",
            },
        ),
        (
            "pocos_e_perfuracao",
            {
                "poco",
                "pocos",
                "perfurado",
                "perfurados",
                "perfuracao",
            },
        ),
        (
            "reservas_e_recursos",
            {
                "reserva",
                "reservas",
                "recurso",
                "recursos",
            },
        ),
        (
            "producao_petroleo_gas",
            {
                "producao",
                "produzido",
                "produzida",
                "petroleo",
                "gas",
            },
        ),
        (
            "refino_e_processamento",
            {
                "refinaria",
                "refinarias",
                "refino",
                "processamento",
                "upgn",
            },
        ),
        (
            "comercio_exterior",
            {
                "importacao",
                "importacoes",
                "exportacao",
                "exportacoes",
            },
        ),
        (
            "mercado_consumo_vendas",
            {
                "consumo",
                "venda",
                "vendas",
                "comercializacao",
            },
        ),
        (
            "precos_valores_arrecadacao",
            {
                "preco",
                "precos",
                "valor",
                "valores",
                "receita",
                "arrecadacao",
                "royalties",
            },
        ),
        (
            "distribuicao_e_infraestrutura",
            {
                "distribuidora",
                "distribuidoras",
                "revendedor",
                "revendedores",
                "posto",
                "postos",
                "terminal",
                "terminais",
                "duto",
                "dutos",
            },
        ),
        (
            "biocombustiveis",
            {
                "etanol",
                "biodiesel",
                "biocombustivel",
                "biocombustiveis",
            },
        ),
    ]

    melhor_familia = (
        "revisao_manual"
    )

    melhor_pontuacao = 0
    termos_encontrados: set[str] = set()

    for familia, termos in regras:
        encontrados = tokens & termos
        pontuacao = len(
            encontrados
        )

        if pontuacao > melhor_pontuacao:
            melhor_familia = familia
            melhor_pontuacao = (
                pontuacao
            )
            termos_encontrados = (
                encontrados
            )

    if (
        codigo == "Quadro 2.1"
        and melhor_pontuacao < 2
    ):
        melhor_familia = (
            "exploracao_contratos_blocos"
        )
        melhor_pontuacao = 3
        termos_encontrados = {
            "contrato",
            "bloco",
            "concessionario",
        }

    if melhor_pontuacao >= 3:
        confianca = "alta"

    elif melhor_pontuacao == 2:
        confianca = "media"

    elif melhor_pontuacao == 1:
        confianca = "baixa"

    else:
        confianca = "insuficiente"

    evidencia = (
        "|".join(
            sorted(
                termos_encontrados
            )
        )
        or texto[:250]
    )

    return (
        melhor_familia,
        confianca,
        evidencia,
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
        ARQ_RESUMO_SERIES,
        ARQ_CICLO,
        ARQ_QA_PERSONALIZAR,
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

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    resumo_series = (
        ler_csv_catalogo(
            ARQ_RESUMO_SERIES
        )
    )

    ciclo = ler_csv_catalogo(
        ARQ_CICLO
    )

    ciclo_por_codigo = {
        limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        ): row
        for row in ciclo
    }

    series_dados = [
        row
        for row in resumo_series
        if limpar(
            row.get("tipo_objeto")
        )
        in {
            "tabela",
            "quadro",
        }
    ]

    arquivos_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in inventario:
        if limpar(
            row.get("extensao")
        ) != "csv":
            continue

        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        if not codigo:
            continue

        arquivos_por_serie[
            codigo
        ].append(row)

    perfil_colunas = []
    amostras_valores = []
    perfil_series = []
    erros: list[str] = []

    total = len(series_dados)

    for indice_serie, serie in enumerate(
        sorted(
            series_dados,
            key=lambda row: (
                limpar(
                    row.get(
                        "tipo_objeto"
                    )
                ),
                inteiro(
                    re.search(
                        r"2\.(\d+)",
                        limpar(
                            row.get(
                                "codigo_recurso_refinado"
                            )
                        ),
                    ).group(1)
                    if re.search(
                        r"2\.(\d+)",
                        limpar(
                            row.get(
                                "codigo_recurso_refinado"
                            )
                        ),
                    )
                    else "0"
                ),
            ),
        ),
        start=1,
    ):
        codigo = limpar(
            serie.get(
                "codigo_recurso_refinado"
            )
        )

        arquivos = sorted(
            arquivos_por_serie.get(
                codigo,
                []
            ),
            key=lambda row: inteiro(
                row.get("ano_anuario")
            ),
        )

        if not arquivos:
            erros.append(
                f"serie_sem_csv:{codigo}"
            )
            continue

        arquivo_amostra = arquivos[-1]

        ano_amostra = limpar(
            arquivo_amostra.get(
                "ano_anuario"
            )
        )

        caminho_fonte = (
            DATASET_DIR
            / limpar(
                arquivo_amostra.get(
                    "arquivo_relativo"
                )
            )
        )

        if not caminho_fonte.exists():
            erros.append(
                f"arquivo_amostra_ausente:"
                f"{codigo}:{caminho_fonte}"
            )
            continue

        try:
            (
                header,
                registros,
            ) = ler_csv_fonte(
                caminho_fonte,
                limpar(
                    arquivo_amostra.get(
                        "encoding"
                    )
                )
                or "utf-8-sig",
                delimitador_real(
                    arquivo_amostra.get(
                        "delimitador"
                    )
                ),
            )

        except Exception as exc:
            erros.append(
                f"erro_leitura_amostra:"
                f"{codigo}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )
            continue

        variantes_header = []

        for arquivo in arquivos:
            header_historico = (
                ler_json_lista(
                    arquivo.get(
                        "header_json"
                    )
                )
            )

            if header_historico:
                variantes_header.append(
                    header_historico
                )

        nomes_historicos = sorted({
            nome
            for variante
            in variantes_header
            for nome in variante
            if limpar(nome)
        })

        perfis_serie = []

        for indice_coluna, nome_original in enumerate(
            header
        ):
            valores = [
                valor_posicao(
                    row,
                    indice_coluna,
                )
                for row in registros
            ]

            preenchidos = [
                valor
                for valor in valores
                if valor
            ]

            contador = Counter(
                preenchidos
            )

            tipo = inferir_tipo(
                valores
            )

            canonico = (
                nome_canonico_candidato(
                    nome_original
                )
            )

            papel = inferir_papel(
                nome_original,
                canonico,
                tipo,
            )

            acao = (
                "excluir_schema_tratado"
                if (
                    codigo == "Quadro 2.1"
                    and canonico
                    == "personalizar"
                )
                else (
                    "limpar_marcador_nota_final"
                    if (
                        codigo == "Quadro 2.1"
                        and canonico
                        == "concessionario"
                    )
                    else "preservar_para_mapeamento"
                )
            )

            row_perfil = {
                "codigo_recurso_refinado": (
                    codigo
                ),
                "tipo_objeto": limpar(
                    serie.get(
                        "tipo_objeto"
                    )
                ),
                "ano_amostra": ano_amostra,
                "arquivo_amostra": limpar(
                    arquivo_amostra.get(
                        "arquivo_relativo"
                    )
                ),
                "posicao_coluna": str(
                    indice_coluna + 1
                ),
                "nome_original": (
                    nome_original
                ),
                "nome_normalizado": (
                    normalizar(
                        nome_original
                    )
                ),
                "nome_canonico_candidato": (
                    canonico
                ),
                "papel_candidato": (
                    papel
                ),
                "tipo_inferido": tipo,
                "qtd_linhas_amostra": str(
                    len(registros)
                ),
                "qtd_preenchidos": str(
                    len(preenchidos)
                ),
                "taxa_preenchimento": taxa(
                    len(preenchidos),
                    len(registros),
                ),
                "qtd_valores_distintos": str(
                    len(contador)
                ),
                "valor_mais_frequente": (
                    contador.most_common(
                        1
                    )[0][0]
                    if contador
                    else ""
                ),
                "frequencia_valor_mais_frequente": (
                    str(
                        contador.most_common(
                            1
                        )[0][1]
                    )
                    if contador
                    else "0"
                ),
                "acao_tratamento_candidata": (
                    acao
                ),
            }

            perfil_colunas.append(
                row_perfil
            )

            perfis_serie.append(
                row_perfil
            )

            for valor, quantidade in (
                contador.most_common(10)
            ):
                amostras_valores.append({
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "ano_amostra": (
                        ano_amostra
                    ),
                    "posicao_coluna": str(
                        indice_coluna + 1
                    ),
                    "nome_original": (
                        nome_original
                    ),
                    "nome_canonico_candidato": (
                        canonico
                    ),
                    "valor_amostra": valor,
                    "quantidade": str(
                        quantidade
                    ),
                })

        estrutura = (
            estrutura_candidata(
                perfis_serie
            )
        )

        dimensoes = [
            row[
                "nome_canonico_candidato"
            ]
            for row in perfis_serie
            if row[
                "papel_candidato"
            ].startswith("dimensao")
        ]

        identificadores = [
            row[
                "nome_canonico_candidato"
            ]
            for row in perfis_serie
            if row[
                "papel_candidato"
            ]
            == "identificador_dominio"
        ]

        medidas = [
            row[
                "nome_canonico_candidato"
            ]
            for row in perfis_serie
            if row[
                "papel_candidato"
            ]
            in {
                "medida",
                "medida_candidata",
                "medida_ano_coluna",
            }
        ]

        tecnicas = [
            row[
                "nome_canonico_candidato"
            ]
            for row in perfis_serie
            if row[
                "papel_candidato"
            ].startswith("tecnico")
        ]

        anos_wide = [
            row["nome_original"]
            for row in perfis_serie
            if row[
                "papel_candidato"
            ]
            == "medida_ano_coluna"
        ]

        (
            familia,
            confianca,
            evidencia,
        ) = classificar_familia(
            codigo,
            nomes_historicos
            + header,
        )

        ciclo_row = ciclo_por_codigo.get(
            codigo,
            {},
        )

        precisa_revisao = (
            familia == "revisao_manual"
            or confianca
            in {
                "baixa",
                "insuficiente",
            }
            or estrutura
            == "estrutura_a_revisar"
        )

        perfil_series.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "tipo_objeto": limpar(
                serie.get("tipo_objeto")
            ),
            "ano_amostra": ano_amostra,
            "arquivo_amostra": limpar(
                arquivo_amostra.get(
                    "arquivo_relativo"
                )
            ),
            "qtd_anos_com_csv": str(
                len(arquivos)
            ),
            "anos_com_csv": "|".join(
                limpar(
                    row.get("ano_anuario")
                )
                for row in arquivos
            ),
            "qtd_linhas_amostra": str(
                len(registros)
            ),
            "qtd_colunas_amostra": str(
                len(header)
            ),
            "qtd_variantes_header": limpar(
                serie.get(
                    "qtd_assinaturas_header"
                )
            ),
            "classificacao_deriva": limpar(
                serie.get(
                    "classificacao_deriva"
                )
            ),
            "estrutura_candidata": (
                estrutura
            ),
            "dimensoes_candidatas": (
                "|".join(
                    dict.fromkeys(
                        dimensoes
                    )
                )
            ),
            "identificadores_candidatos": (
                "|".join(
                    dict.fromkeys(
                        identificadores
                    )
                )
            ),
            "medidas_candidatas": (
                "|".join(
                    dict.fromkeys(
                        medidas
                    )
                )
            ),
            "colunas_tecnicas": (
                "|".join(
                    dict.fromkeys(
                        tecnicas
                    )
                )
            ),
            "anos_em_colunas": (
                "|".join(
                    anos_wide
                )
            ),
            "grupo_semantico_preliminar": (
                familia
            ),
            "confianca_grupo": (
                confianca
            ),
            "evidencia_grupo": (
                evidencia
            ),
            "classificacao_ciclo_vida": (
                limpar(
                    ciclo_row.get(
                        "classificacao_ciclo_vida"
                    )
                )
            ),
            "status_revisao_semantica": (
                "revisao_manual_prioritaria"
                if precisa_revisao
                else "apto_para_mapeamento_em_familia"
            ),
            "headers_historicos_json": (
                json.dumps(
                    variantes_header,
                    ensure_ascii=False,
                )
            ),
        })

        print(
            f"[PROGRESSO] "
            f"{indice_serie}/{total} | "
            f"{codigo} | "
            f"ano={ano_amostra} | "
            f"colunas={len(header)} | "
            f"familia={familia} | "
            f"confianca={confianca}"
        )

    grupos_agregados: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in perfil_series:
        grupos_agregados[
            row[
                "grupo_semantico_preliminar"
            ]
        ].append(row)

    grupos_saida = []

    for grupo, registros_grupo in sorted(
        grupos_agregados.items()
    ):
        estruturas = Counter(
            row["estrutura_candidata"]
            for row in registros_grupo
        )

        confiancas = Counter(
            row["confianca_grupo"]
            for row in registros_grupo
        )

        grupos_saida.append({
            "grupo_semantico_preliminar": (
                grupo
            ),
            "qtd_series": str(
                len(registros_grupo)
            ),
            "series": "|".join(
                sorted(
                    row[
                        "codigo_recurso_refinado"
                    ]
                    for row
                    in registros_grupo
                )
            ),
            "tipos_objeto": "|".join(
                sorted({
                    row["tipo_objeto"]
                    for row
                    in registros_grupo
                })
            ),
            "estruturas_json": (
                json.dumps(
                    dict(
                        sorted(
                            estruturas.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "confiancas_json": (
                json.dumps(
                    dict(
                        sorted(
                            confiancas.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "qtd_revisao_manual": str(
                sum(
                    1
                    for row
                    in registros_grupo
                    if row[
                        "status_revisao_semantica"
                    ]
                    == "revisao_manual_prioritaria"
                )
            ),
        })

    revisao_manual = [
        row
        for row in perfil_series
        if row[
            "status_revisao_semantica"
        ]
        == "revisao_manual_prioritaria"
    ]

    campos_colunas = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_amostra",
        "arquivo_amostra",
        "posicao_coluna",
        "nome_original",
        "nome_normalizado",
        "nome_canonico_candidato",
        "papel_candidato",
        "tipo_inferido",
        "qtd_linhas_amostra",
        "qtd_preenchidos",
        "taxa_preenchimento",
        "qtd_valores_distintos",
        "valor_mais_frequente",
        "frequencia_valor_mais_frequente",
        "acao_tratamento_candidata",
    ]

    campos_amostras = [
        "codigo_recurso_refinado",
        "ano_amostra",
        "posicao_coluna",
        "nome_original",
        "nome_canonico_candidato",
        "valor_amostra",
        "quantidade",
    ]

    campos_series = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_amostra",
        "arquivo_amostra",
        "qtd_anos_com_csv",
        "anos_com_csv",
        "qtd_linhas_amostra",
        "qtd_colunas_amostra",
        "qtd_variantes_header",
        "classificacao_deriva",
        "estrutura_candidata",
        "dimensoes_candidatas",
        "identificadores_candidatos",
        "medidas_candidatas",
        "colunas_tecnicas",
        "anos_em_colunas",
        "grupo_semantico_preliminar",
        "confianca_grupo",
        "evidencia_grupo",
        "classificacao_ciclo_vida",
        "status_revisao_semantica",
        "headers_historicos_json",
    ]

    campos_grupos = [
        "grupo_semantico_preliminar",
        "qtd_series",
        "series",
        "tipos_objeto",
        "estruturas_json",
        "confiancas_json",
        "qtd_revisao_manual",
    ]

    escrever_csv_atomico(
        ARQ_PERFIL_COLUNAS,
        perfil_colunas,
        campos_colunas,
    )

    escrever_csv_atomico(
        ARQ_AMOSTRAS_VALORES,
        amostras_valores,
        campos_amostras,
    )

    escrever_csv_atomico(
        ARQ_PERFIL_SERIES,
        perfil_series,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_GRUPOS,
        grupos_saida,
        campos_grupos,
    )

    escrever_csv_atomico(
        ARQ_REVISAO_MANUAL,
        revisao_manual,
        campos_series,
    )

    personalizar_perfil = [
        row
        for row in perfil_colunas
        if (
            row[
                "codigo_recurso_refinado"
            ]
            == "Quadro 2.1"
            and row[
                "nome_canonico_candidato"
            ]
            == "personalizar"
        )
    ]

    concessionario_quadro = [
        row
        for row in perfil_colunas
        if (
            row[
                "codigo_recurso_refinado"
            ]
            == "Quadro 2.1"
            and row[
                "nome_canonico_candidato"
            ]
            == "concessionario"
        )
    ]

    contagem_estruturas = Counter(
        row["estrutura_candidata"]
        for row in perfil_series
    )

    contagem_familias = Counter(
        row[
            "grupo_semantico_preliminar"
        ]
        for row in perfil_series
    )

    contagem_confianca = Counter(
        row["confianca_grupo"]
        for row in perfil_series
    )

    criterios = {
        "66_series_perfiladas": (
            len(perfil_series) == 66
        ),
        "66_series_com_csv_amostra": (
            len(perfil_series)
            == len(series_dados)
        ),
        "ao_menos_uma_coluna_por_serie": (
            len(perfil_colunas) >= 66
        ),
        "personalizar_marcada_tecnica": (
            len(personalizar_perfil) == 1
            and personalizar_perfil[0][
                "papel_candidato"
            ]
            == "tecnico_duplicata"
            and personalizar_perfil[0][
                "acao_tratamento_candidata"
            ]
            == "excluir_schema_tratado"
        ),
        "concessionario_com_limpeza_controlada": (
            len(concessionario_quadro) == 1
            and concessionario_quadro[0][
                "acao_tratamento_candidata"
            ]
            == "limpar_marcador_nota_final"
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_PLANEJAMENTO_DE_FAMILIAS_SEMANTICAS_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_PERFIL_SEMANTICO_SECAO_02"
    )

    linhas = []
    linhas.append(
        "# Perfil Semântico Preliminar — Seção 2"
    )
    linhas.append("")
    linhas.append(
        f"Data UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Séries previstas: "
        f"{len(series_dados)}"
    )
    linhas.append(
        f"- Séries perfiladas: "
        f"{len(perfil_series)}"
    )
    linhas.append(
        f"- Colunas perfiladas: "
        f"{len(perfil_colunas)}"
    )
    linhas.append(
        f"- Amostras de valores: "
        f"{len(amostras_valores)}"
    )
    linhas.append(
        f"- Grupos preliminares: "
        f"{len(grupos_saida)}"
    )
    linhas.append(
        f"- Séries para revisão manual prioritária: "
        f"{len(revisao_manual)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Estruturas candidatas"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        contagem_estruturas.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Famílias preliminares"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        contagem_familias.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Confiança dos agrupamentos"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        contagem_confianca.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Tratamento especial do Quadro 2.1"
    )
    linhas.append("")
    linhas.append(
        "- `Personalizar`: duplicata técnica; "
        "não publicar como variável independente."
    )
    linhas.append(
        "- `concessionario`: remover somente marcadores "
        "finais de nota na camada tratada."
    )
    linhas.append(
        "- Valores originais permanecem preservados "
        "na linhagem."
    )
    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "Os grupos são preliminares e foram inferidos "
        "a partir dos cabeçalhos e amostras."
    )
    linhas.append(
        "Nenhuma família foi aprovada ainda como modelo "
        "definitivo."
    )
    linhas.append(
        "As séries de baixa confiança deverão ser revisadas "
        "antes do mapeamento canônico."
    )
    linhas.append(
        "Nenhum arquivo bruto, tratado ou publicado foi alterado."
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
            f"series_previstas={len(series_dados)} | "
            f"series_perfiladas={len(perfil_series)} | "
            f"colunas={len(perfil_colunas)} | "
            f"amostras={len(amostras_valores)} | "
            f"grupos={len(grupos_saida)} | "
            f"revisao_manual={len(revisao_manual)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Perfil semantico concluido."
    )
    print(
        f"[OK] Series previstas: "
        f"{len(series_dados)}"
    )
    print(
        f"[OK] Series perfiladas: "
        f"{len(perfil_series)}"
    )
    print(
        f"[OK] Colunas perfiladas: "
        f"{len(perfil_colunas)}"
    )
    print(
        f"[OK] Amostras de valores: "
        f"{len(amostras_valores)}"
    )
    print(
        f"[OK] Grupos preliminares: "
        f"{len(grupos_saida)}"
    )
    print(
        f"[OK] Revisao manual: "
        f"{len(revisao_manual)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Perfil colunas: "
        f"{ARQ_PERFIL_COLUNAS}"
    )
    print(
        f"[OK] Amostras: "
        f"{ARQ_AMOSTRAS_VALORES}"
    )
    print(
        f"[OK] Perfil series: "
        f"{ARQ_PERFIL_SERIES}"
    )
    print(
        f"[OK] Grupos: "
        f"{ARQ_GRUPOS}"
    )
    print(
        f"[OK] Revisao manual: "
        f"{ARQ_REVISAO_MANUAL}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
