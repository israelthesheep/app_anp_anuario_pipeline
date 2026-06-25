from __future__ import annotations

import csv
import hashlib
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

ARQ_LINHAGEM_HEADER = (
    CATALOGO_DIR
    / "anp_anuario_linhagem_cabecalhos_quadro_2_1.csv"
)

ARQ_GRUPOS = (
    CATALOGO_DIR
    / "anp_anuario_grupos_semantica_personalizar_quadro_2_1_2025.csv"
)

ARQ_EXCECOES = (
    CATALOGO_DIR
    / "anp_anuario_excecoes_semantica_personalizar_quadro_2_1_2025.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_semantica_personalizar_quadro_2_1_2025.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_semantica_personalizar_quadro_2_1.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_c_b_semantica_personalizar_quadro_2_1.log"
)

ANOS_ESPERADOS = [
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


def decimal_ou_none(
    valor: str | None,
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

    return texto


def taxa(
    numerador: int,
    denominador: int,
) -> str:
    if denominador == 0:
        return "0.000000"

    return f"{numerador / denominador:.6f}"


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


def localizar_indice(
    header_normalizado: list[str],
    aliases: set[str],
) -> int | None:
    for indice, nome in enumerate(
        header_normalizado
    ):
        if nome in aliases:
            return indice

    return None


def papel_por_nome(
    nome_normalizado: str,
) -> str:
    if (
        "operador" in nome_normalizado
        or "operadora" in nome_normalizado
    ):
        return "operador"

    if "concession" in nome_normalizado:
        return "concessionario"

    if (
        "participacao" in nome_normalizado
        or "percentual" in nome_normalizado
    ):
        return "participacao_percentual"

    if "bacia" in nome_normalizado:
        return "bacia"

    if "localizacao" in nome_normalizado:
        return "localizacao"

    if "contrato" in nome_normalizado:
        return "contrato"

    if nome_normalizado == "bloco":
        return "bloco"

    if "rodada" in nome_normalizado:
        return "rodada"

    if nome_normalizado == "personalizar":
        return "indefinido_personalizar"

    return "nao_inferido"


def id_grupo(
    valores: list[str],
) -> str:
    texto = "|".join(
        normalizar(valor)
        for valor in valores
    )

    return hashlib.sha256(
        texto.encode("utf-8")
    ).hexdigest()[:20]


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not ARQ_INVENTARIO.exists():
        print(
            f"[ERRO] Entrada ausente: "
            f"{ARQ_INVENTARIO}"
        )
        return

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    arquivos_quadro = sorted(
        [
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
                    row.get("extensao")
                )
                == "csv"
            )
        ],
        key=lambda row: inteiro(
            row.get("ano_anuario")
        ),
    )

    erros: list[str] = []
    linhagem = []
    dados_por_ano: dict[
        str,
        tuple[list[str], list[list[str]]],
    ] = {}

    for row in arquivos_quadro:
        ano = limpar(
            row.get("ano_anuario")
        )

        caminho = (
            DATASET_DIR
            / limpar(
                row.get("arquivo_relativo")
            )
        )

        if not caminho.exists():
            erros.append(
                f"arquivo_ausente:{ano}:{caminho}"
            )
            continue

        try:
            header, registros = ler_csv_fonte(
                caminho,
                limpar(
                    row.get("encoding")
                )
                or "utf-8-sig",
                delimitador_real(
                    row.get("delimitador")
                ),
            )

        except Exception as exc:
            erros.append(
                f"erro_leitura:{ano}:"
                f"{type(exc).__name__}:{exc}"
            )
            continue

        dados_por_ano[
            ano
        ] = (
            header,
            registros,
        )

        for indice, nome in enumerate(
            header
        ):
            valores = [
                valor_posicao(
                    registro,
                    indice,
                )
                for registro in registros
            ]

            preenchidos = [
                valor
                for valor in valores
                if valor
            ]

            nome_normalizado = normalizar(
                nome
            )

            linhagem.append({
                "ano_anuario": ano,
                "arquivo_relativo": limpar(
                    row.get("arquivo_relativo")
                ),
                "qtd_linhas_dados": str(
                    len(registros)
                ),
                "qtd_colunas": str(
                    len(header)
                ),
                "posicao_coluna": str(
                    indice + 1
                ),
                "nome_coluna": nome,
                "nome_normalizado": (
                    nome_normalizado
                ),
                "papel_candidato_por_nome": (
                    papel_por_nome(
                        nome_normalizado
                    )
                ),
                "qtd_valores_preenchidos": str(
                    len(preenchidos)
                ),
                "qtd_valores_distintos": str(
                    len(set(preenchidos))
                ),
            })

    arquivo_2025 = next(
        (
            row
            for row in arquivos_quadro
            if limpar(
                row.get("ano_anuario")
            )
            == "2025"
        ),
        None,
    )

    grupos_saida = []
    excecoes = []
    resumo_saida = []

    total_linhas_2025 = 0
    total_personalizar_distintos = 0
    total_igual_concessionario = 0
    total_grupos = 0
    grupos_personalizar_constante = 0
    grupos_personalizar_no_conjunto = 0
    grupos_personalizar_maior_percentual = 0
    grupos_personalizar_fora_conjunto = 0
    grupos_personalizar_variavel = 0
    grupos_sem_percentual_valido = 0

    if arquivo_2025 is None:
        erros.append(
            "arquivo_quadro_2_1_2025_nao_encontrado"
        )

    elif "2025" not in dados_por_ano:
        erros.append(
            "dados_quadro_2_1_2025_nao_carregados"
        )

    else:
        (
            header_2025,
            registros_2025,
        ) = dados_por_ano["2025"]

        total_linhas_2025 = len(
            registros_2025
        )

        header_normalizado = [
            normalizar(nome)
            for nome in header_2025
        ]

        aliases = {
            "bacia": {
                "bacia",
                "bacia_sedimentar",
            },
            "localizacao": {
                "localizacao",
            },
            "contrato": {
                "contrato",
            },
            "bloco": {
                "bloco",
            },
            "rodada": {
                "rodada",
            },
            "concessionario": {
                "concessionario",
                "concessionaria",
                "empresa_concessionaria",
            },
            "percentual": {
                "percentual",
                "participacao",
                "percentual_de_participacao",
                "participacao_percentual",
            },
            "personalizar": {
                "personalizar",
            },
        }

        indices = {
            chave: localizar_indice(
                header_normalizado,
                valores,
            )
            for chave, valores
            in aliases.items()
        }

        obrigatorios = [
            "bacia",
            "localizacao",
            "contrato",
            "bloco",
            "rodada",
            "concessionario",
            "percentual",
            "personalizar",
        ]

        ausentes = [
            nome
            for nome in obrigatorios
            if indices[nome] is None
        ]

        if ausentes:
            erros.append(
                "colunas_2025_ausentes:"
                + "|".join(ausentes)
            )

        else:
            idx = {
                chave: int(valor)
                for chave, valor
                in indices.items()
                if valor is not None
            }

            agrupados: dict[
                tuple[str, ...],
                list[list[str]],
            ] = defaultdict(list)

            for registro in registros_2025:
                chave = (
                    valor_posicao(
                        registro,
                        idx["bacia"],
                    ),
                    valor_posicao(
                        registro,
                        idx["localizacao"],
                    ),
                    valor_posicao(
                        registro,
                        idx["contrato"],
                    ),
                    valor_posicao(
                        registro,
                        idx["bloco"],
                    ),
                    valor_posicao(
                        registro,
                        idx["rodada"],
                    ),
                )

                agrupados[chave].append(
                    registro
                )

            todos_personalizar = set()

            for chave, registros_grupo in sorted(
                agrupados.items()
            ):
                personalizar_valores = sorted({
                    valor_posicao(
                        registro,
                        idx["personalizar"],
                    )
                    for registro in registros_grupo
                    if valor_posicao(
                        registro,
                        idx["personalizar"],
                    )
                })

                concessionarios = sorted({
                    valor_posicao(
                        registro,
                        idx["concessionario"],
                    )
                    for registro in registros_grupo
                    if valor_posicao(
                        registro,
                        idx["concessionario"],
                    )
                })

                todos_personalizar.update(
                    personalizar_valores
                )

                percentuais_por_empresa: dict[
                    str,
                    list[Decimal],
                ] = defaultdict(list)

                for registro in registros_grupo:
                    empresa = valor_posicao(
                        registro,
                        idx["concessionario"],
                    )

                    percentual = decimal_ou_none(
                        valor_posicao(
                            registro,
                            idx["percentual"],
                        )
                    )

                    if (
                        empresa
                        and percentual is not None
                    ):
                        percentuais_por_empresa[
                            empresa
                        ].append(
                            percentual
                        )

                totais_percentuais = {
                    empresa: sum(
                        valores,
                        Decimal("0"),
                    )
                    for empresa, valores
                    in percentuais_por_empresa.items()
                }

                maior_percentual = (
                    max(
                        totais_percentuais.values()
                    )
                    if totais_percentuais
                    else None
                )

                empresas_maior_percentual = sorted(
                    empresa
                    for empresa, percentual
                    in totais_percentuais.items()
                    if percentual
                    == maior_percentual
                )

                personalizar_constante = (
                    len(
                        personalizar_valores
                    )
                    == 1
                )

                personalizar_unico = (
                    personalizar_valores[0]
                    if personalizar_constante
                    else ""
                )

                personalizar_no_conjunto = (
                    personalizar_constante
                    and personalizar_unico
                    in concessionarios
                )

                personalizar_maior_percentual = (
                    personalizar_constante
                    and personalizar_unico
                    in empresas_maior_percentual
                )

                qtd_igual = sum(
                    1
                    for registro in registros_grupo
                    if (
                        personalizar_unico
                        and valor_posicao(
                            registro,
                            idx["concessionario"],
                        )
                        == personalizar_unico
                    )
                )

                total_igual_concessionario += (
                    qtd_igual
                )

                if personalizar_constante:
                    grupos_personalizar_constante += 1

                else:
                    grupos_personalizar_variavel += 1

                if personalizar_no_conjunto:
                    grupos_personalizar_no_conjunto += 1

                elif personalizar_constante:
                    grupos_personalizar_fora_conjunto += 1

                if personalizar_maior_percentual:
                    grupos_personalizar_maior_percentual += 1

                if maior_percentual is None:
                    grupos_sem_percentual_valido += 1

                if not personalizar_constante:
                    classificacao = (
                        "personalizar_variavel_no_grupo"
                    )

                elif personalizar_no_conjunto:
                    if personalizar_maior_percentual:
                        classificacao = (
                            "candidato_concessionario_"
                            "lider_ou_operador"
                        )

                    else:
                        classificacao = (
                            "candidato_operador_"
                            "nao_majoritario"
                        )

                else:
                    classificacao = (
                        "empresa_referencia_fora_"
                        "do_conjunto_concessionarios"
                    )

                grupo_row = {
                    "id_grupo": id_grupo(
                        list(chave)
                    ),
                    "bacia_sedimentar": chave[0],
                    "localizacao": chave[1],
                    "contrato": chave[2],
                    "bloco": chave[3],
                    "rodada": chave[4],
                    "qtd_linhas_grupo": str(
                        len(registros_grupo)
                    ),
                    "qtd_concessionarios": str(
                        len(concessionarios)
                    ),
                    "concessionarios_json": (
                        json.dumps(
                            concessionarios,
                            ensure_ascii=False,
                        )
                    ),
                    "qtd_valores_personalizar": str(
                        len(
                            personalizar_valores
                        )
                    ),
                    "personalizar_valores_json": (
                        json.dumps(
                            personalizar_valores,
                            ensure_ascii=False,
                        )
                    ),
                    "personalizar_unico": (
                        personalizar_unico
                    ),
                    "fl_personalizar_constante": (
                        "1"
                        if personalizar_constante
                        else "0"
                    ),
                    "fl_personalizar_entre_concessionarios": (
                        "1"
                        if personalizar_no_conjunto
                        else "0"
                    ),
                    "qtd_linhas_concessionario_igual_personalizar": (
                        str(qtd_igual)
                    ),
                    "taxa_linhas_concessionario_igual_personalizar": (
                        taxa(
                            qtd_igual,
                            len(registros_grupo),
                        )
                    ),
                    "maior_percentual_grupo": (
                        formatar_decimal(
                            maior_percentual
                        )
                    ),
                    "empresas_maior_percentual_json": (
                        json.dumps(
                            empresas_maior_percentual,
                            ensure_ascii=False,
                        )
                    ),
                    "fl_personalizar_maior_percentual": (
                        "1"
                        if personalizar_maior_percentual
                        else "0"
                    ),
                    "classificacao_evidencia": (
                        classificacao
                    ),
                }

                grupos_saida.append(
                    grupo_row
                )

                if (
                    not personalizar_constante
                    or not personalizar_no_conjunto
                ):
                    excecoes.append(
                        grupo_row
                    )

            total_grupos = len(
                grupos_saida
            )

            total_personalizar_distintos = len(
                todos_personalizar
            )

    headers_por_ano = {}

    for ano in sorted(
        dados_por_ano,
        key=inteiro,
    ):
        header = dados_por_ano[
            ano
        ][0]

        headers_por_ano[ano] = header

    nomes_candidatos_operador = sorted({
        row["nome_coluna"]
        for row in linhagem
        if row[
            "papel_candidato_por_nome"
        ]
        == "operador"
    })

    posicao_personalizar_2025 = next(
        (
            inteiro(
                row["posicao_coluna"]
            )
            for row in linhagem
            if (
                row["ano_anuario"] == "2025"
                and row[
                    "nome_normalizado"
                ]
                == "personalizar"
            )
        ),
        0,
    )

    nomes_mesma_posicao_anos_anteriores = sorted({
        row["nome_coluna"]
        for row in linhagem
        if (
            inteiro(
                row["posicao_coluna"]
            )
            == posicao_personalizar_2025
            and row["ano_anuario"] != "2025"
        )
    })

    resumo_saida.append({
        "qtd_arquivos_quadro_2_1": str(
            len(arquivos_quadro)
        ),
        "anos_encontrados": "|".join(
            sorted(
                dados_por_ano,
                key=inteiro,
            )
        ),
        "qtd_linhas_2025": str(
            total_linhas_2025
        ),
        "qtd_grupos_2025": str(
            total_grupos
        ),
        "qtd_personalizar_distintos": str(
            total_personalizar_distintos
        ),
        "qtd_grupos_personalizar_constante": str(
            grupos_personalizar_constante
        ),
        "taxa_grupos_personalizar_constante": (
            taxa(
                grupos_personalizar_constante,
                total_grupos,
            )
        ),
        "qtd_grupos_personalizar_entre_concessionarios": str(
            grupos_personalizar_no_conjunto
        ),
        "taxa_grupos_personalizar_entre_concessionarios": (
            taxa(
                grupos_personalizar_no_conjunto,
                total_grupos,
            )
        ),
        "qtd_grupos_personalizar_maior_percentual": str(
            grupos_personalizar_maior_percentual
        ),
        "taxa_grupos_personalizar_maior_percentual": (
            taxa(
                grupos_personalizar_maior_percentual,
                total_grupos,
            )
        ),
        "qtd_grupos_personalizar_fora_conjunto": str(
            grupos_personalizar_fora_conjunto
        ),
        "qtd_grupos_personalizar_variavel": str(
            grupos_personalizar_variavel
        ),
        "qtd_grupos_sem_percentual_valido": str(
            grupos_sem_percentual_valido
        ),
        "qtd_linhas_concessionario_igual_personalizar": str(
            total_igual_concessionario
        ),
        "nomes_candidatos_operador_anos_anteriores": (
            "|".join(
                nomes_candidatos_operador
            )
        ),
        "posicao_personalizar_2025": str(
            posicao_personalizar_2025
        ),
        "nomes_mesma_posicao_anos_anteriores": (
            "|".join(
                nomes_mesma_posicao_anos_anteriores
            )
        ),
        "headers_por_ano_json": (
            json.dumps(
                headers_por_ano,
                ensure_ascii=False,
                sort_keys=True,
            )
        ),
    })

    campos_linhagem = [
        "ano_anuario",
        "arquivo_relativo",
        "qtd_linhas_dados",
        "qtd_colunas",
        "posicao_coluna",
        "nome_coluna",
        "nome_normalizado",
        "papel_candidato_por_nome",
        "qtd_valores_preenchidos",
        "qtd_valores_distintos",
    ]

    campos_grupos = [
        "id_grupo",
        "bacia_sedimentar",
        "localizacao",
        "contrato",
        "bloco",
        "rodada",
        "qtd_linhas_grupo",
        "qtd_concessionarios",
        "concessionarios_json",
        "qtd_valores_personalizar",
        "personalizar_valores_json",
        "personalizar_unico",
        "fl_personalizar_constante",
        "fl_personalizar_entre_concessionarios",
        "qtd_linhas_concessionario_igual_personalizar",
        "taxa_linhas_concessionario_igual_personalizar",
        "maior_percentual_grupo",
        "empresas_maior_percentual_json",
        "fl_personalizar_maior_percentual",
        "classificacao_evidencia",
    ]

    campos_resumo = [
        "qtd_arquivos_quadro_2_1",
        "anos_encontrados",
        "qtd_linhas_2025",
        "qtd_grupos_2025",
        "qtd_personalizar_distintos",
        "qtd_grupos_personalizar_constante",
        "taxa_grupos_personalizar_constante",
        "qtd_grupos_personalizar_entre_concessionarios",
        "taxa_grupos_personalizar_entre_concessionarios",
        "qtd_grupos_personalizar_maior_percentual",
        "taxa_grupos_personalizar_maior_percentual",
        "qtd_grupos_personalizar_fora_conjunto",
        "qtd_grupos_personalizar_variavel",
        "qtd_grupos_sem_percentual_valido",
        "qtd_linhas_concessionario_igual_personalizar",
        "nomes_candidatos_operador_anos_anteriores",
        "posicao_personalizar_2025",
        "nomes_mesma_posicao_anos_anteriores",
        "headers_por_ano_json",
    ]

    escrever_csv_atomico(
        ARQ_LINHAGEM_HEADER,
        linhagem,
        campos_linhagem,
    )

    escrever_csv_atomico(
        ARQ_GRUPOS,
        grupos_saida,
        campos_grupos,
    )

    escrever_csv_atomico(
        ARQ_EXCECOES,
        excecoes,
        campos_grupos,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo_saida,
        campos_resumo,
    )

    criterios = {
        "oito_csv_quadro_2_1": (
            len(arquivos_quadro) == 8
        ),
        "anos_2018_2025": (
            sorted(
                dados_por_ano,
                key=inteiro,
            )
            == ANOS_ESPERADOS
        ),
        "569_linhas_2025": (
            total_linhas_2025 == 569
        ),
        "65_valores_personalizar": (
            total_personalizar_distintos
            == 65
        ),
        "coluna_personalizar_encontrada": (
            posicao_personalizar_2025 > 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DIAGNOSTICO_SEMANTICO_PERSONALIZAR"
        if all(
            criterios.values()
        )
        else "REVISAR_DIAGNOSTICO_SEMANTICO_PERSONALIZAR"
    )

    linhas = []
    linhas.append(
        "# Diagnóstico Semântico da Coluna Personalizar"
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
    linhas.append("## Linhagem dos cabeçalhos")
    linhas.append("")
    linhas.append(
        f"- Arquivos do Quadro 2.1: "
        f"{len(arquivos_quadro)}"
    )
    linhas.append(
        f"- Anos encontrados: "
        f"{'|'.join(sorted(dados_por_ano, key=inteiro))}"
    )
    linhas.append(
        f"- Posição de `Personalizar` em 2025: "
        f"{posicao_personalizar_2025}"
    )
    linhas.append(
        f"- Nomes na mesma posição em anos anteriores: "
        f"{'|'.join(nomes_mesma_posicao_anos_anteriores) or 'nenhum'}"
    )
    linhas.append(
        f"- Cabeçalhos candidatos a operador: "
        f"{'|'.join(nomes_candidatos_operador) or 'nenhum'}"
    )
    linhas.append("")
    linhas.append("## Estrutura dos grupos de 2025")
    linhas.append("")
    linhas.append(
        f"- Linhas avaliadas: {total_linhas_2025}"
    )
    linhas.append(
        f"- Grupos de bloco/contrato: {total_grupos}"
    )
    linhas.append(
        f"- Valores distintos em Personalizar: "
        f"{total_personalizar_distintos}"
    )
    linhas.append(
        f"- Personalizar constante no grupo: "
        f"{grupos_personalizar_constante} "
        f"({taxa(grupos_personalizar_constante, total_grupos)})"
    )
    linhas.append(
        f"- Personalizar entre os concessionários: "
        f"{grupos_personalizar_no_conjunto} "
        f"({taxa(grupos_personalizar_no_conjunto, total_grupos)})"
    )
    linhas.append(
        f"- Personalizar com maior participação: "
        f"{grupos_personalizar_maior_percentual} "
        f"({taxa(grupos_personalizar_maior_percentual, total_grupos)})"
    )
    linhas.append(
        f"- Personalizar fora dos concessionários: "
        f"{grupos_personalizar_fora_conjunto}"
    )
    linhas.append(
        f"- Personalizar variável dentro do grupo: "
        f"{grupos_personalizar_variavel}"
    )
    linhas.append(
        f"- Grupos sem percentual válido: "
        f"{grupos_sem_percentual_valido}"
    )
    linhas.append(
        f"- Linhas em que Personalizar = Concessionário: "
        f"{total_igual_concessionario}"
    )
    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "O diagnóstico não renomeia automaticamente a coluna."
    )
    linhas.append(
        "Constância por bloco e presença entre os concessionários "
        "são evidências compatíveis com operador ou concessionário líder."
    )
    linhas.append(
        "A comparação histórica do cabeçalho deve ser usada junto "
        "com a estrutura dos grupos antes da decisão final."
    )
    linhas.append(
        "Nenhum arquivo bruto ou tratado foi alterado."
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
            f"arquivos={len(arquivos_quadro)} | "
            f"linhas_2025={total_linhas_2025} | "
            f"grupos={total_grupos} | "
            f"personalizar_distintos="
            f"{total_personalizar_distintos} | "
            f"constante={grupos_personalizar_constante} | "
            f"entre_concessionarios="
            f"{grupos_personalizar_no_conjunto} | "
            f"maior_percentual="
            f"{grupos_personalizar_maior_percentual} | "
            f"fora_conjunto="
            f"{grupos_personalizar_fora_conjunto} | "
            f"variavel={grupos_personalizar_variavel} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico semantico concluido."
    )
    print(
        f"[OK] Arquivos Quadro 2.1: "
        f"{len(arquivos_quadro)}"
    )
    print(
        f"[OK] Linhas 2025: "
        f"{total_linhas_2025}"
    )
    print(
        f"[OK] Grupos 2025: "
        f"{total_grupos}"
    )
    print(
        f"[OK] Personalizar distintos: "
        f"{total_personalizar_distintos}"
    )
    print(
        f"[OK] Grupos com Personalizar constante: "
        f"{grupos_personalizar_constante}"
    )
    print(
        f"[OK] Grupos com Personalizar entre concessionarios: "
        f"{grupos_personalizar_no_conjunto}"
    )
    print(
        f"[OK] Grupos com Personalizar maior percentual: "
        f"{grupos_personalizar_maior_percentual}"
    )
    print(
        f"[OK] Grupos com Personalizar fora do conjunto: "
        f"{grupos_personalizar_fora_conjunto}"
    )
    print(
        f"[OK] Grupos com Personalizar variavel: "
        f"{grupos_personalizar_variavel}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Linhagem: "
        f"{ARQ_LINHAGEM_HEADER}"
    )
    print(
        f"[OK] Grupos: "
        f"{ARQ_GRUPOS}"
    )
    print(
        f"[OK] Excecoes: "
        f"{ARQ_EXCECOES}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
