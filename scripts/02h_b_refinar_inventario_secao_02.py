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

ARQ_ENTRADA = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_arquivos_secao_02.csv"
)

ARQ_INVENTARIO_REFINADO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_RESUMO_REFINADO = (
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

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_preinventario_refinado_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_b_refinamento_inventario_secao_02.log"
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


def ler_json_lista(
    valor: str | None,
) -> list[str]:
    texto = limpar(valor)

    if texto == "":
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


def identificar_recurso(
    nome_arquivo: str,
    extensao: str,
) -> tuple[str, str, str]:
    nome_normalizado = normalizar(
        Path(nome_arquivo).stem
    )

    padroes = [
        r"(?:^|_)(tabela|quadro)_2_(\d+)(?:_|$)",
        r"(?:^|_)(tabela|quadro)_?2_?(\d+)(?:_|$)",
    ]

    for padrao in padroes:
        match = re.search(
            padrao,
            nome_normalizado,
        )

        if not match:
            continue

        tipo = match.group(1)
        numero = str(
            int(match.group(2))
        )

        nome_tipo = (
            "Tabela"
            if tipo == "tabela"
            else "Quadro"
        )

        return (
            tipo,
            numero,
            f"{nome_tipo} 2.{numero}",
        )

    if extensao == "zip":
        return (
            "arquivo_auxiliar",
            "",
            "Arquivo auxiliar ZIP",
        )

    return (
        "nao_identificado",
        "",
        "Recurso não identificado",
    )


def classificar_deriva(
    assinaturas: set[str],
    larguras: set[int],
    qtd_csv: int,
) -> str:
    assinaturas_validas = {
        valor
        for valor in assinaturas
        if valor
    }

    larguras_validas = {
        valor
        for valor in larguras
        if valor > 0
    }

    if qtd_csv == 0:
        return "sem_csv"

    if len(assinaturas_validas) == 1:
        return "estavel_exato"

    if (
        len(assinaturas_validas) > 1
        and len(larguras_validas) == 1
    ):
        return (
            "deriva_nominal_mesma_largura"
        )

    if len(larguras_validas) > 1:
        return "deriva_estrutural"

    return "revisar_assinaturas"


def delimitador_real(
    valor: str,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    if texto:
        return texto

    return ";"


def inspecionar_colunas(
    caminho: Path,
    encoding: str,
    delimitador: str,
    indices: list[int],
) -> dict[int, int]:
    resultado = {
        indice: 0
        for indice in indices
    }

    if not indices:
        return resultado

    try:
        with caminho.open(
            "r",
            encoding=encoding,
            newline="",
        ) as arquivo:
            reader = csv.reader(
                arquivo,
                delimiter=delimitador,
            )

            header_encontrado = False

            for row in reader:
                if not any(
                    limpar(valor)
                    for valor in row
                ):
                    continue

                if not header_encontrado:
                    header_encontrado = True
                    continue

                for indice in indices:
                    valor = (
                        row[indice]
                        if indice < len(row)
                        else ""
                    )

                    if limpar(valor):
                        resultado[indice] += 1

    except Exception:
        return resultado

    return resultado


def anos_intervalo(
    primeiro: str,
    ultimo: str,
) -> list[str]:
    inicio = inteiro(primeiro)
    fim = inteiro(ultimo)

    if inicio == 0 or fim == 0:
        return []

    return [
        str(ano)
        for ano in range(
            inicio,
            fim + 1,
        )
    ]


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not ARQ_ENTRADA.exists():
        print(
            f"[ERRO] Entrada ausente: "
            f"{ARQ_ENTRADA}"
        )
        return

    inventario, campos_entrada = ler_csv(
        ARQ_ENTRADA
    )

    erros: list[str] = []
    refinado = []
    anomalias = []

    total = len(inventario)

    for indice_row, row in enumerate(
        inventario,
        start=1,
    ):
        nome_arquivo = limpar(
            row.get("nome_arquivo")
        )

        extensao = limpar(
            row.get("extensao")
        ).lower()

        (
            tipo_objeto,
            numero_recurso,
            codigo_refinado,
        ) = identificar_recurso(
            nome_arquivo,
            extensao,
        )

        header = ler_json_lista(
            row.get("header_json")
        )

        header_normalizado = [
            normalizar(valor)
            for valor in header
        ]

        indices_personalizar = [
            indice
            for indice, valor
            in enumerate(
                header_normalizado
            )
            if valor == "personalizar"
        ]

        indices_sem_nome = [
            indice
            for indice, valor
            in enumerate(header)
            if limpar(valor) == ""
        ]

        contador_header = Counter(
            valor
            for valor in header_normalizado
            if valor
        )

        colunas_duplicadas = sorted(
            valor
            for valor, quantidade
            in contador_header.items()
            if quantidade > 1
        )

        caminho_relativo = limpar(
            row.get("arquivo_relativo")
        )

        caminho_fisico = (
            DATASET_DIR
            / caminho_relativo
        )

        indices_inspecao = sorted(
            set(
                indices_personalizar
                + indices_sem_nome
            )
        )

        valores_nao_vazios = {}

        if (
            extensao == "csv"
            and caminho_fisico.exists()
            and indices_inspecao
        ):
            valores_nao_vazios = (
                inspecionar_colunas(
                    caminho_fisico,
                    limpar(
                        row.get("encoding")
                    )
                    or "utf-8-sig",
                    delimitador_real(
                        limpar(
                            row.get(
                                "delimitador"
                            )
                        )
                    ),
                    indices_inspecao,
                )
            )

        for indice_coluna in (
            indices_personalizar
        ):
            qtd_nao_vazios = (
                valores_nao_vazios.get(
                    indice_coluna,
                    0,
                )
            )

            anomalias.append({
                "codigo_recurso_refinado": (
                    codigo_refinado
                ),
                "tipo_objeto": tipo_objeto,
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "arquivo_relativo": (
                    caminho_relativo
                ),
                "tipo_anomalia": (
                    "coluna_personalizar"
                ),
                "coluna_posicao": str(
                    indice_coluna + 1
                ),
                "coluna_nome": header[
                    indice_coluna
                ],
                "qtd_valores_nao_vazios": str(
                    qtd_nao_vazios
                ),
                "decisao_candidata": (
                    "remover_apenas_na_camada_tratada"
                    if qtd_nao_vazios == 0
                    else "revisar_conteudo_da_coluna"
                ),
                "detalhe": (
                    "Coluna de interface ou exportação "
                    "detectada no arquivo-fonte."
                ),
            })

        for indice_coluna in (
            indices_sem_nome
        ):
            qtd_nao_vazios = (
                valores_nao_vazios.get(
                    indice_coluna,
                    0,
                )
            )

            anomalias.append({
                "codigo_recurso_refinado": (
                    codigo_refinado
                ),
                "tipo_objeto": tipo_objeto,
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "arquivo_relativo": (
                    caminho_relativo
                ),
                "tipo_anomalia": (
                    "coluna_sem_nome"
                ),
                "coluna_posicao": str(
                    indice_coluna + 1
                ),
                "coluna_nome": "",
                "qtd_valores_nao_vazios": str(
                    qtd_nao_vazios
                ),
                "decisao_candidata": (
                    "remover_apenas_na_camada_tratada"
                    if qtd_nao_vazios == 0
                    else "revisar_semantica_da_coluna"
                ),
                "detalhe": (
                    "Cabeçalho vazio detectado."
                ),
            })

        if colunas_duplicadas:
            anomalias.append({
                "codigo_recurso_refinado": (
                    codigo_refinado
                ),
                "tipo_objeto": tipo_objeto,
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "arquivo_relativo": (
                    caminho_relativo
                ),
                "tipo_anomalia": (
                    "cabecalho_duplicado"
                ),
                "coluna_posicao": "",
                "coluna_nome": "|".join(
                    colunas_duplicadas
                ),
                "qtd_valores_nao_vazios": "",
                "decisao_candidata": (
                    "revisar_mapeamento_posicional"
                ),
                "detalhe": (
                    "Mais de uma coluna possui o mesmo "
                    "nome normalizado."
                ),
            })

        if (
            tipo_objeto
            == "nao_identificado"
        ):
            anomalias.append({
                "codigo_recurso_refinado": (
                    codigo_refinado
                ),
                "tipo_objeto": tipo_objeto,
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "arquivo_relativo": (
                    caminho_relativo
                ),
                "tipo_anomalia": (
                    "recurso_nao_identificado"
                ),
                "coluna_posicao": "",
                "coluna_nome": "",
                "qtd_valores_nao_vazios": "",
                "decisao_candidata": (
                    "classificar_manualmente"
                ),
                "detalhe": (
                    "O nome do arquivo não contém "
                    "Tabela 2.x nem Quadro 2.x."
                ),
            })

        refinado.append({
            **row,
            "tipo_objeto": tipo_objeto,
            "numero_recurso": numero_recurso,
            "codigo_recurso_refinado": (
                codigo_refinado
            ),
            "qtd_colunas_personalizar": str(
                len(indices_personalizar)
            ),
            "qtd_colunas_sem_nome": str(
                len(indices_sem_nome)
            ),
            "qtd_nomes_colunas_duplicados": str(
                len(colunas_duplicadas)
            ),
            "colunas_duplicadas": "|".join(
                colunas_duplicadas
            ),
        })

        if (
            indice_row % 100 == 0
            or indice_row == total
        ):
            print(
                f"[PROGRESSO] "
                f"{indice_row}/{total}"
            )

    grupos: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in refinado:
        grupos[
            row[
                "codigo_recurso_refinado"
            ]
        ].append(row)

    resumo = []
    cobertura = []

    duplicidades_recurso = 0

    for codigo, registros in sorted(
        grupos.items(),
        key=lambda item: (
            item[0].startswith(
                "Arquivo"
            ),
            item[0].startswith(
                "Recurso"
            ),
            item[0],
        ),
    ):
        tipos_objeto = sorted({
            row["tipo_objeto"]
            for row in registros
        })

        csvs = [
            row
            for row in registros
            if row["extensao"] == "csv"
        ]

        pdfs = [
            row
            for row in registros
            if row["extensao"] == "pdf"
        ]

        zips = [
            row
            for row in registros
            if row["extensao"] == "zip"
        ]

        anos_csv = sorted({
            row["ano_anuario"]
            for row in csvs
            if row["ano_anuario"]
        }, key=inteiro)

        anos_pdf = sorted({
            row["ano_anuario"]
            for row in pdfs
            if row["ano_anuario"]
        }, key=inteiro)

        anos_total = sorted({
            row["ano_anuario"]
            for row in registros
            if row["ano_anuario"]
        }, key=inteiro)

        assinaturas = {
            row["assinatura_header"]
            for row in csvs
            if row["assinatura_header"]
        }

        larguras = {
            inteiro(
                row["qtd_colunas"]
            )
            for row in csvs
            if inteiro(
                row["qtd_colunas"]
            ) > 0
        }

        encodings = Counter(
            row["encoding"]
            for row in csvs
            if row["encoding"]
        )

        delimitadores = Counter(
            row["delimitador"]
            for row in csvs
            if row["delimitador"]
        )

        contagem_csv_ano = Counter(
            row["ano_anuario"]
            for row in csvs
        )

        contagem_pdf_ano = Counter(
            row["ano_anuario"]
            for row in pdfs
        )

        anos_csv_duplicado = sorted(
            ano
            for ano, quantidade
            in contagem_csv_ano.items()
            if ano and quantidade > 1
        )

        anos_pdf_duplicado = sorted(
            ano
            for ano, quantidade
            in contagem_pdf_ano.items()
            if ano and quantidade > 1
        )

        if anos_csv_duplicado:
            duplicidades_recurso += len(
                anos_csv_duplicado
            )

        if anos_pdf_duplicado:
            duplicidades_recurso += len(
                anos_pdf_duplicado
            )

        anos_sem_csv = sorted(
            set(anos_pdf)
            - set(anos_csv),
            key=inteiro,
        )

        anos_sem_pdf = sorted(
            set(anos_csv)
            - set(anos_pdf),
            key=inteiro,
        )

        primeiro_ano = (
            anos_total[0]
            if anos_total
            else ""
        )

        ultimo_ano = (
            anos_total[-1]
            if anos_total
            else ""
        )

        intervalo = anos_intervalo(
            primeiro_ano,
            ultimo_ano,
        )

        anos_ausentes_intervalo = [
            ano
            for ano in intervalo
            if ano not in anos_total
        ]

        anos_ausentes_ate_2025 = [
            ano
            for ano in ANOS_GLOBAIS
            if (
                inteiro(ano)
                > inteiro(ultimo_ano)
                and ultimo_ano
            )
        ]

        classificacao = (
            classificar_deriva(
                assinaturas,
                larguras,
                len(csvs),
            )
        )

        qtd_personalizar = sum(
            inteiro(
                row[
                    "qtd_colunas_personalizar"
                ]
            )
            for row in registros
        )

        qtd_sem_nome = sum(
            inteiro(
                row[
                    "qtd_colunas_sem_nome"
                ]
            )
            for row in registros
        )

        qtd_duplicadas = sum(
            inteiro(
                row[
                    "qtd_nomes_colunas_duplicados"
                ]
            )
            for row in registros
        )

        resumo.append({
            "codigo_recurso_refinado": codigo,
            "tipo_objeto": "|".join(
                tipos_objeto
            ),
            "qtd_arquivos_total": str(
                len(registros)
            ),
            "qtd_csv": str(
                len(csvs)
            ),
            "qtd_pdf": str(
                len(pdfs)
            ),
            "qtd_zip": str(
                len(zips)
            ),
            "qtd_outros": str(
                len(registros)
                - len(csvs)
                - len(pdfs)
                - len(zips)
            ),
            "qtd_anos_total": str(
                len(anos_total)
            ),
            "anos_total": "|".join(
                anos_total
            ),
            "anos_csv": "|".join(
                anos_csv
            ),
            "anos_pdf": "|".join(
                anos_pdf
            ),
            "primeiro_ano": (
                primeiro_ano
            ),
            "ultimo_ano": ultimo_ano,
            "anos_sem_csv": "|".join(
                anos_sem_csv
            ),
            "anos_sem_pdf": "|".join(
                anos_sem_pdf
            ),
            "anos_ausentes_intervalo": (
                "|".join(
                    anos_ausentes_intervalo
                )
            ),
            "anos_ausentes_ate_2025": (
                "|".join(
                    anos_ausentes_ate_2025
                )
            ),
            "anos_csv_duplicado": (
                "|".join(
                    anos_csv_duplicado
                )
            ),
            "anos_pdf_duplicado": (
                "|".join(
                    anos_pdf_duplicado
                )
            ),
            "qtd_assinaturas_header": str(
                len(assinaturas)
            ),
            "qtd_larguras_colunas": str(
                len(larguras)
            ),
            "larguras_colunas": "|".join(
                str(valor)
                for valor in sorted(
                    larguras
                )
            ),
            "encodings_json": json.dumps(
                dict(
                    sorted(
                        encodings.items()
                    )
                ),
                ensure_ascii=False,
            ),
            "delimitadores_json": json.dumps(
                dict(
                    sorted(
                        delimitadores.items()
                    )
                ),
                ensure_ascii=False,
            ),
            "total_linhas_dados_estimadas": str(
                sum(
                    inteiro(
                        row[
                            "qtd_linhas_dados"
                        ]
                    )
                    for row in csvs
                )
            ),
            "classificacao_deriva": (
                classificacao
            ),
            "qtd_colunas_personalizar": str(
                qtd_personalizar
            ),
            "qtd_colunas_sem_nome": str(
                qtd_sem_nome
            ),
            "qtd_nomes_colunas_duplicados": str(
                qtd_duplicadas
            ),
        })

        for ano in ANOS_GLOBAIS:
            qtd_csv_ano = (
                contagem_csv_ano[ano]
            )

            qtd_pdf_ano = (
                contagem_pdf_ano[ano]
            )

            if (
                qtd_csv_ano > 0
                and qtd_pdf_ano > 0
            ):
                status_cobertura = (
                    "csv_e_pdf"
                )

            elif qtd_csv_ano > 0:
                status_cobertura = (
                    "somente_csv"
                )

            elif qtd_pdf_ano > 0:
                status_cobertura = (
                    "somente_pdf"
                )

            else:
                status_cobertura = (
                    "ausente"
                )

            cobertura.append({
                "codigo_recurso_refinado": (
                    codigo
                ),
                "tipo_objeto": "|".join(
                    tipos_objeto
                ),
                "ano_anuario": ano,
                "qtd_csv": str(
                    qtd_csv_ano
                ),
                "qtd_pdf": str(
                    qtd_pdf_ano
                ),
                "status_cobertura": (
                    status_cobertura
                ),
                "fl_csv_duplicado": (
                    "1"
                    if qtd_csv_ano > 1
                    else "0"
                ),
                "fl_pdf_duplicado": (
                    "1"
                    if qtd_pdf_ano > 1
                    else "0"
                ),
            })

    campos_refinado = [
        *campos_entrada,
        "tipo_objeto",
        "numero_recurso",
        "codigo_recurso_refinado",
        "qtd_colunas_personalizar",
        "qtd_colunas_sem_nome",
        "qtd_nomes_colunas_duplicados",
        "colunas_duplicadas",
    ]

    campos_resumo = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "qtd_arquivos_total",
        "qtd_csv",
        "qtd_pdf",
        "qtd_zip",
        "qtd_outros",
        "qtd_anos_total",
        "anos_total",
        "anos_csv",
        "anos_pdf",
        "primeiro_ano",
        "ultimo_ano",
        "anos_sem_csv",
        "anos_sem_pdf",
        "anos_ausentes_intervalo",
        "anos_ausentes_ate_2025",
        "anos_csv_duplicado",
        "anos_pdf_duplicado",
        "qtd_assinaturas_header",
        "qtd_larguras_colunas",
        "larguras_colunas",
        "encodings_json",
        "delimitadores_json",
        "total_linhas_dados_estimadas",
        "classificacao_deriva",
        "qtd_colunas_personalizar",
        "qtd_colunas_sem_nome",
        "qtd_nomes_colunas_duplicados",
    ]

    campos_cobertura = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_anuario",
        "qtd_csv",
        "qtd_pdf",
        "status_cobertura",
        "fl_csv_duplicado",
        "fl_pdf_duplicado",
    ]

    campos_anomalias = [
        "codigo_recurso_refinado",
        "tipo_objeto",
        "ano_anuario",
        "arquivo_relativo",
        "tipo_anomalia",
        "coluna_posicao",
        "coluna_nome",
        "qtd_valores_nao_vazios",
        "decisao_candidata",
        "detalhe",
    ]

    escrever_csv_atomico(
        ARQ_INVENTARIO_REFINADO,
        refinado,
        campos_refinado,
    )

    escrever_csv_atomico(
        ARQ_RESUMO_REFINADO,
        resumo,
        campos_resumo,
    )

    escrever_csv_atomico(
        ARQ_COBERTURA,
        cobertura,
        campos_cobertura,
    )

    escrever_csv_atomico(
        ARQ_ANOMALIAS,
        anomalias,
        campos_anomalias,
    )

    total_csv = sum(
        1
        for row in refinado
        if row["extensao"] == "csv"
    )

    total_pdf = sum(
        1
        for row in refinado
        if row["extensao"] == "pdf"
    )

    total_zip = sum(
        1
        for row in refinado
        if row["extensao"] == "zip"
    )

    csv_nao_identificado = sum(
        1
        for row in refinado
        if (
            row["extensao"] == "csv"
            and row["tipo_objeto"]
            == "nao_identificado"
        )
    )

    pdf_nao_identificado = sum(
        1
        for row in refinado
        if (
            row["extensao"] == "pdf"
            and row["tipo_objeto"]
            == "nao_identificado"
        )
    )

    tabelas = {
        row[
            "codigo_recurso_refinado"
        ]
        for row in refinado
        if row["tipo_objeto"] == "tabela"
    }

    quadros = {
        row[
            "codigo_recurso_refinado"
        ]
        for row in refinado
        if row["tipo_objeto"] == "quadro"
    }

    classificacoes = Counter(
        row["classificacao_deriva"]
        for row in resumo
        if row["tipo_objeto"]
        in {
            "tabela",
            "quadro",
        }
    )

    personalizar_vazias = sum(
        1
        for row in anomalias
        if (
            row["tipo_anomalia"]
            == "coluna_personalizar"
            and inteiro(
                row[
                    "qtd_valores_nao_vazios"
                ]
            )
            == 0
        )
    )

    criterios = {
        "1028_linhas_preservadas": (
            len(refinado) == 1028
        ),
        "512_csv_preservados": (
            total_csv == 512
        ),
        "515_pdf_preservados": (
            total_pdf == 515
        ),
        "um_zip_preservado": (
            total_zip == 1
        ),
        "zero_csv_nao_identificado": (
            csv_nao_identificado == 0
        ),
        "zero_pdf_nao_identificado": (
            pdf_nao_identificado == 0
        ),
        "tabela_2_1_identificada": (
            "Tabela 2.1" in tabelas
        ),
        "quadro_2_1_identificado": (
            "Quadro 2.1" in quadros
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_AGRUPAMENTO_SEMANTICO_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_REFINAMENTO_INVENTARIO_SECAO_02"
    )

    linhas = []
    linhas.append(
        "# Refinamento do Inventário — Seção 2"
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
        f"- Linhas preservadas: "
        f"{len(refinado)}"
    )
    linhas.append(
        f"- Arquivos CSV: {total_csv}"
    )
    linhas.append(
        f"- Arquivos PDF: {total_pdf}"
    )
    linhas.append(
        f"- Arquivos ZIP: {total_zip}"
    )
    linhas.append(
        f"- Tabelas distintas: "
        f"{len(tabelas)}"
    )
    linhas.append(
        f"- Quadros distintos: "
        f"{len(quadros)}"
    )
    linhas.append(
        f"- Séries refinadas no resumo: "
        f"{len(resumo)}"
    )
    linhas.append(
        f"- CSV sem identificação: "
        f"{csv_nao_identificado}"
    )
    linhas.append(
        f"- PDF sem identificação: "
        f"{pdf_nao_identificado}"
    )
    linhas.append(
        f"- Duplicidades série/ano/extensão: "
        f"{duplicidades_recurso}"
    )
    linhas.append(
        f"- Anomalias estruturais: "
        f"{len(anomalias)}"
    )
    linhas.append(
        f"- Colunas Personalizar vazias: "
        f"{personalizar_vazias}"
    )
    linhas.append("")
    linhas.append(
        "## Classificação após separar tabelas e quadros"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        classificacoes.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Separação dos primeiros recursos"
    )
    linhas.append("")

    for codigo in [
        "Quadro 2.1",
        "Tabela 2.1",
        "Quadro 2.2",
        "Tabela 2.2",
        "Quadro 2.3",
        "Tabela 2.3",
    ]:
        row = next(
            (
                item
                for item in resumo
                if item[
                    "codigo_recurso_refinado"
                ]
                == codigo
            ),
            None,
        )

        if row is None:
            linhas.append(
                f"- {codigo}: não encontrado."
            )
            continue

        linhas.append(
            f"- {codigo} | "
            f"CSV: {row['qtd_csv']} | "
            f"PDF: {row['qtd_pdf']} | "
            f"larguras: "
            f"{row['larguras_colunas'] or 'n/a'} | "
            f"assinaturas: "
            f"{row['qtd_assinaturas_header']} | "
            f"classificação: "
            f"{row['classificacao_deriva']}"
        )

    linhas.append("")
    linhas.append(
        "## Interpretação"
    )
    linhas.append("")
    linhas.append(
        "Tabelas e quadros passaram a ser tratados "
        "como séries estatísticas distintas."
    )
    linhas.append(
        "As classificações de deriva deste relatório "
        "substituem as classificações provisórias do "
        "pré-inventário 02H-A."
    )
    linhas.append(
        "Ausências de anos ainda não são classificadas "
        "automaticamente como erro; podem indicar criação, "
        "descontinuidade ou indisponibilidade da série."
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
            f"linhas={len(refinado)} | "
            f"csv={total_csv} | "
            f"pdf={total_pdf} | "
            f"zip={total_zip} | "
            f"tabelas={len(tabelas)} | "
            f"quadros={len(quadros)} | "
            f"series={len(resumo)} | "
            f"csv_nao_identificado="
            f"{csv_nao_identificado} | "
            f"pdf_nao_identificado="
            f"{pdf_nao_identificado} | "
            f"anomalias={len(anomalias)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Refinamento do inventario concluido."
    )
    print(
        f"[OK] Linhas preservadas: "
        f"{len(refinado)}"
    )
    print(
        f"[OK] CSV: {total_csv}"
    )
    print(
        f"[OK] PDF: {total_pdf}"
    )
    print(
        f"[OK] ZIP: {total_zip}"
    )
    print(
        f"[OK] Tabelas distintas: "
        f"{len(tabelas)}"
    )
    print(
        f"[OK] Quadros distintos: "
        f"{len(quadros)}"
    )
    print(
        f"[OK] Series refinadas: "
        f"{len(resumo)}"
    )
    print(
        f"[OK] CSV nao identificados: "
        f"{csv_nao_identificado}"
    )
    print(
        f"[OK] PDF nao identificados: "
        f"{pdf_nao_identificado}"
    )
    print(
        f"[OK] Anomalias: "
        f"{len(anomalias)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Inventario refinado: "
        f"{ARQ_INVENTARIO_REFINADO}"
    )
    print(
        f"[OK] Resumo refinado: "
        f"{ARQ_RESUMO_REFINADO}"
    )
    print(
        f"[OK] Cobertura: "
        f"{ARQ_COBERTURA}"
    )
    print(
        f"[OK] Anomalias: "
        f"{ARQ_ANOMALIAS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
