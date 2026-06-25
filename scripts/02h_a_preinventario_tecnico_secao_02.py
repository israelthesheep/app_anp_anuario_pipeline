from __future__ import annotations

import csv
import hashlib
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

RAW_DIR = (
    DATASET_DIR
    / "00_original_anp"
)

CATALOGO_DIR = (
    DATASET_DIR
    / "catalogo"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = (
    APP_DIR
    / "logs"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_arquivos_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_series_secao_02.csv"
)

ARQ_AMOSTRA_HEADERS = (
    CATALOGO_DIR
    / "anp_anuario_amostra_cabecalhos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_preinventario_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_a_preinventario_secao_02.log"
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

    return int(texto) if texto.isdigit() else 0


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
        conteudo.encode("utf-8")
    )

    temporario.replace(
        caminho
    )


def caminho_eh_secao_02(
    caminho: Path,
) -> bool:
    relativo = caminho.relative_to(
        RAW_DIR
    )

    texto = normalizar(
        relativo.as_posix()
    )

    padroes = (
        "secao_02",
        "secao_2_",
        "tabela_2_",
        "tabela_2.",
    )

    return any(
        padrao in texto
        for padrao in padroes
    )


def extrair_ano(
    caminho: Path,
) -> str:
    relativo = caminho.relative_to(
        RAW_DIR
    )

    for parte in relativo.parts:
        match = re.fullmatch(
            r"(20\d{2})",
            parte,
        )

        if match:
            return match.group(1)

    match = re.search(
        r"(20(?:18|19|20|21|22|23|24|25))",
        relativo.as_posix(),
    )

    return (
        match.group(1)
        if match
        else ""
    )


def extrair_codigo_tabela(
    caminho: Path,
) -> str:
    texto = normalizar(
        caminho.stem
    )

    padroes = [
        r"(?:^|_)tabela_2_(\d+)(?:_|$)",
        r"(?:^|_)tab_2_(\d+)(?:_|$)",
        r"(?:^|_)2_(\d+)(?:_|$)",
    ]

    for padrao in padroes:
        match = re.search(
            padrao,
            texto,
        )

        if match:
            numero = int(
                match.group(1)
            )

            return f"Tabela 2.{numero}"

    return "Tabela 2.x não identificada"


def detectar_encoding(
    caminho: Path,
) -> str:
    inicio = caminho.read_bytes()[:4]

    if inicio.startswith(
        b"\xff\xfe"
    ) or inicio.startswith(
        b"\xfe\xff"
    ):
        return "utf-16"

    if inicio.startswith(
        b"\xef\xbb\xbf"
    ):
        return "utf-8-sig"

    tentativas = [
        "utf-8-sig",
        "utf-8",
        "cp1252",
        "latin-1",
    ]

    for encoding in tentativas:
        try:
            with caminho.open(
                "r",
                encoding=encoding,
                newline="",
            ) as arquivo:
                arquivo.read(
                    8192
                )

            return encoding

        except UnicodeDecodeError:
            continue

    return "indeterminado"


def detectar_delimitador(
    linha: str,
) -> str:
    candidatos = {
        ";": linha.count(";"),
        ",": linha.count(","),
        "\t": linha.count("\t"),
        "|": linha.count("|"),
    }

    delimitador, quantidade = max(
        candidatos.items(),
        key=lambda item: item[1],
    )

    if quantidade == 0:
        return ";"

    return delimitador


def assinatura_header(
    header: list[str],
) -> str:
    texto = json.dumps(
        [
            limpar(valor)
            for valor in header
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        texto.encode("utf-8")
    ).hexdigest()[:24]


def inspecionar_csv(
    caminho: Path,
) -> dict[str, object]:
    encoding = detectar_encoding(
        caminho
    )

    if encoding == "indeterminado":
        return {
            "encoding": encoding,
            "delimitador": "",
            "qtd_colunas": 0,
            "qtd_linhas_dados": 0,
            "header": [],
            "assinatura_header": "",
            "status_leitura": (
                "erro_encoding_indeterminado"
            ),
            "mensagem_erro": "",
        }

    try:
        with caminho.open(
            "r",
            encoding=encoding,
            newline="",
        ) as arquivo:
            primeira_linha = ""

            while True:
                linha = arquivo.readline()

                if linha == "":
                    break

                if limpar(linha):
                    primeira_linha = linha
                    break

        delimitador = detectar_delimitador(
            primeira_linha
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

            header = []

            for row in reader:
                if any(
                    limpar(valor)
                    for valor in row
                ):
                    header = [
                        limpar(valor)
                        for valor in row
                    ]
                    break

            qtd_linhas_dados = 0

            for row in reader:
                if any(
                    limpar(valor)
                    for valor in row
                ):
                    qtd_linhas_dados += 1

        return {
            "encoding": encoding,
            "delimitador": (
                "\\t"
                if delimitador == "\t"
                else delimitador
            ),
            "qtd_colunas": len(header),
            "qtd_linhas_dados": (
                qtd_linhas_dados
            ),
            "header": header,
            "assinatura_header": (
                assinatura_header(
                    header
                )
                if header
                else ""
            ),
            "status_leitura": (
                "ok"
                if header
                else "alerta_header_vazio"
            ),
            "mensagem_erro": "",
        }

    except Exception as exc:
        return {
            "encoding": encoding,
            "delimitador": "",
            "qtd_colunas": 0,
            "qtd_linhas_dados": 0,
            "header": [],
            "assinatura_header": "",
            "status_leitura": (
                "erro_leitura_csv"
            ),
            "mensagem_erro": (
                f"{type(exc).__name__}: "
                f"{exc}"
            ),
        }


def classificar_deriva(
    qtd_csv: int,
    assinaturas: set[str],
    larguras: set[int],
) -> str:
    if qtd_csv == 0:
        return "sem_csv"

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

    if len(
        assinaturas_validas
    ) == 1:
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


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not RAW_DIR.exists():
        print(
            f"[ERRO] Camada bruta ausente: "
            f"{RAW_DIR}"
        )
        return

    todos_arquivos = sorted(
        caminho
        for caminho in RAW_DIR.rglob("*")
        if caminho.is_file()
    )

    arquivos_secao_02 = [
        caminho
        for caminho in todos_arquivos
        if caminho_eh_secao_02(
            caminho
        )
    ]

    inventario = []
    erros = []

    total = len(
        arquivos_secao_02
    )

    for indice, caminho in enumerate(
        arquivos_secao_02,
        start=1,
    ):
        relativo = caminho.relative_to(
            DATASET_DIR
        ).as_posix()

        extensao = (
            caminho.suffix
            .lower()
            .lstrip(".")
        )

        ano = extrair_ano(
            caminho
        )

        codigo = extrair_codigo_tabela(
            caminho
        )

        dados_csv: dict[str, object] = {
            "encoding": "",
            "delimitador": "",
            "qtd_colunas": 0,
            "qtd_linhas_dados": 0,
            "header": [],
            "assinatura_header": "",
            "status_leitura": (
                "nao_aplicavel"
            ),
            "mensagem_erro": "",
        }

        if extensao == "csv":
            dados_csv = inspecionar_csv(
                caminho
            )

        status_leitura = str(
            dados_csv[
                "status_leitura"
            ]
        )

        if status_leitura.startswith(
            "erro"
        ):
            erros.append(
                f"{relativo}:"
                f"{status_leitura}:"
                f"{dados_csv['mensagem_erro']}"
            )

        inventario.append({
            "ano_anuario": ano,
            "codigo_recurso": codigo,
            "arquivo_relativo": relativo,
            "nome_arquivo": caminho.name,
            "extensao": extensao,
            "tamanho_bytes": str(
                caminho.stat().st_size
            ),
            "encoding": str(
                dados_csv["encoding"]
            ),
            "delimitador": str(
                dados_csv[
                    "delimitador"
                ]
            ),
            "qtd_colunas": str(
                dados_csv[
                    "qtd_colunas"
                ]
            ),
            "qtd_linhas_dados": str(
                dados_csv[
                    "qtd_linhas_dados"
                ]
            ),
            "header_json": json.dumps(
                dados_csv["header"],
                ensure_ascii=False,
            ),
            "assinatura_header": str(
                dados_csv[
                    "assinatura_header"
                ]
            ),
            "status_leitura": (
                status_leitura
            ),
            "mensagem_erro": str(
                dados_csv[
                    "mensagem_erro"
                ]
            ),
        })

        if (
            indice % 25 == 0
            or indice == total
        ):
            print(
                f"[PROGRESSO] "
                f"{indice}/{total}"
            )

    inventario.sort(
        key=lambda row: (
            inteiro(
                row["ano_anuario"]
            ),
            row["codigo_recurso"],
            row["nome_arquivo"],
        )
    )

    grupos: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in inventario:
        grupos[
            row["codigo_recurso"]
        ].append(row)

    resumo = []
    amostras_headers = []

    for codigo, registros in sorted(
        grupos.items(),
        key=lambda item: (
            item[0]
            == "Tabela 2.x não identificada",
            item[0],
        ),
    ):
        csvs = [
            row
            for row in registros
            if row["extensao"] == "csv"
        ]

        anos = sorted(
            {
                row["ano_anuario"]
                for row in registros
                if row["ano_anuario"]
            },
            key=inteiro,
        )

        extensoes = Counter(
            row["extensao"]
            for row in registros
        )

        assinaturas = {
            row["assinatura_header"]
            for row in csvs
            if row[
                "assinatura_header"
            ]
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

        erros_serie = sum(
            1
            for row in registros
            if row[
                "status_leitura"
            ].startswith("erro")
        )

        alertas_serie = sum(
            1
            for row in registros
            if row[
                "status_leitura"
            ].startswith("alerta")
        )

        classificacao = (
            classificar_deriva(
                len(csvs),
                assinaturas,
                larguras,
            )
        )

        resumo.append({
            "codigo_recurso": codigo,
            "qtd_arquivos_total": str(
                len(registros)
            ),
            "qtd_csv": str(
                extensoes["csv"]
            ),
            "qtd_pdf": str(
                extensoes["pdf"]
            ),
            "qtd_zip": str(
                extensoes["zip"]
            ),
            "qtd_outros": str(
                len(registros)
                - extensoes["csv"]
                - extensoes["pdf"]
                - extensoes["zip"]
            ),
            "qtd_anos": str(
                len(anos)
            ),
            "anos": "|".join(
                anos
            ),
            "primeiro_ano": (
                anos[0]
                if anos
                else ""
            ),
            "ultimo_ano": (
                anos[-1]
                if anos
                else ""
            ),
            "qtd_assinaturas_header": str(
                len(assinaturas)
            ),
            "qtd_larguras_colunas": str(
                len(larguras)
            ),
            "larguras_colunas": (
                "|".join(
                    str(valor)
                    for valor in sorted(
                        larguras
                    )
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
            "qtd_alertas_leitura": str(
                alertas_serie
            ),
            "qtd_erros_leitura": str(
                erros_serie
            ),
        })

        vistos = set()

        for row in sorted(
            csvs,
            key=lambda item: (
                inteiro(
                    item[
                        "ano_anuario"
                    ]
                ),
                item["nome_arquivo"],
            ),
        ):
            assinatura = row[
                "assinatura_header"
            ]

            if not assinatura:
                continue

            if assinatura in vistos:
                continue

            vistos.add(
                assinatura
            )

            amostras_headers.append({
                "codigo_recurso": codigo,
                "ano_anuario_amostra": (
                    row["ano_anuario"]
                ),
                "nome_arquivo_amostra": (
                    row["nome_arquivo"]
                ),
                "qtd_colunas": (
                    row["qtd_colunas"]
                ),
                "assinatura_header": (
                    assinatura
                ),
                "header_json": (
                    row["header_json"]
                ),
            })

    campos_inventario = [
        "ano_anuario",
        "codigo_recurso",
        "arquivo_relativo",
        "nome_arquivo",
        "extensao",
        "tamanho_bytes",
        "encoding",
        "delimitador",
        "qtd_colunas",
        "qtd_linhas_dados",
        "header_json",
        "assinatura_header",
        "status_leitura",
        "mensagem_erro",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_arquivos_total",
        "qtd_csv",
        "qtd_pdf",
        "qtd_zip",
        "qtd_outros",
        "qtd_anos",
        "anos",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_assinaturas_header",
        "qtd_larguras_colunas",
        "larguras_colunas",
        "encodings_json",
        "delimitadores_json",
        "total_linhas_dados_estimadas",
        "classificacao_deriva",
        "qtd_alertas_leitura",
        "qtd_erros_leitura",
    ]

    campos_amostras = [
        "codigo_recurso",
        "ano_anuario_amostra",
        "nome_arquivo_amostra",
        "qtd_colunas",
        "assinatura_header",
        "header_json",
    ]

    escrever_csv_atomico(
        ARQ_INVENTARIO,
        inventario,
        campos_inventario,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        campos_resumo,
    )

    escrever_csv_atomico(
        ARQ_AMOSTRA_HEADERS,
        amostras_headers,
        campos_amostras,
    )

    total_csv = sum(
        1
        for row in inventario
        if row["extensao"] == "csv"
    )

    total_pdf = sum(
        1
        for row in inventario
        if row["extensao"] == "pdf"
    )

    anos_globais = sorted(
        {
            row["ano_anuario"]
            for row in inventario
            if row["ano_anuario"]
        },
        key=inteiro,
    )

    classificacoes = Counter(
        row["classificacao_deriva"]
        for row in resumo
    )

    tabelas_identificadas = [
        row
        for row in resumo
        if row["codigo_recurso"]
        != "Tabela 2.x não identificada"
    ]

    nao_identificados = sum(
        1
        for row in inventario
        if row["codigo_recurso"]
        == "Tabela 2.x não identificada"
    )

    criterios = {
        "camada_bruta_encontrada": (
            RAW_DIR.exists()
        ),
        "arquivos_secao_02_encontrados": (
            len(inventario) > 0
        ),
        "csvs_secao_02_encontrados": (
            total_csv > 0
        ),
        "ao_menos_uma_tabela_identificada": (
            len(tabelas_identificadas)
            > 0
        ),
        "nenhum_erro_leitura": (
            len(erros) == 0
        ),
    }

    if all(
        criterios.values()
    ):
        status = (
            "APROVADO_PARA_PLANEJAMENTO_SEMANTICO_SECAO_02"
        )
    else:
        status = (
            "REVISAR_PREINVENTARIO_SECAO_02"
        )

    linhas = []
    linhas.append(
        "# Pré-inventário Técnico — Seção 2"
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
        f"- Arquivos da Seção 2: "
        f"{len(inventario)}"
    )
    linhas.append(
        f"- Arquivos CSV: {total_csv}"
    )
    linhas.append(
        f"- Arquivos PDF: {total_pdf}"
    )
    linhas.append(
        f"- Séries/tabelas no resumo: "
        f"{len(resumo)}"
    )
    linhas.append(
        f"- Tabelas identificadas: "
        f"{len(tabelas_identificadas)}"
    )
    linhas.append(
        f"- Arquivos sem tabela identificada: "
        f"{nao_identificados}"
    )
    linhas.append(
        f"- Anos encontrados: "
        f"{'|'.join(anos_globais)}"
    )
    linhas.append(
        f"- Erros de leitura: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Classificação estrutural"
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
        "## Resumo das séries"
    )
    linhas.append("")

    for row in resumo:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"CSV: {row['qtd_csv']} | "
            f"anos: {row['anos'] or 'não identificado'} | "
            f"larguras: "
            f"{row['larguras_colunas'] or 'não aplicável'} | "
            f"assinaturas: "
            f"{row['qtd_assinaturas_header']} | "
            f"classificação: "
            f"{row['classificacao_deriva']} | "
            f"erros: {row['qtd_erros_leitura']}"
        )

    linhas.append("")
    linhas.append(
        "## Próxima decisão"
    )
    linhas.append("")
    linhas.append(
        "O pré-inventário ainda não define nomes canônicos, "
        "identidades estatísticas nem regras de consolidação."
    )
    linhas.append(
        "Os cabeçalhos e as derivas encontradas deverão ser "
        "analisados antes da criação da camada tratada da "
        "Seção 2."
    )
    linhas.append(
        "As regras da Seção 1 não serão aplicadas "
        "automaticamente."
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

        for erro in erros[:100]:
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
            f"arquivos={len(inventario)} | "
            f"csv={total_csv} | "
            f"pdf={total_pdf} | "
            f"series={len(resumo)} | "
            f"tabelas_identificadas="
            f"{len(tabelas_identificadas)} | "
            f"nao_identificados={nao_identificados} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Pre-inventario da Secao 2 concluido."
    )
    print(
        f"[OK] Arquivos encontrados: "
        f"{len(inventario)}"
    )
    print(
        f"[OK] CSVs encontrados: {total_csv}"
    )
    print(
        f"[OK] PDFs encontrados: {total_pdf}"
    )
    print(
        f"[OK] Series no resumo: "
        f"{len(resumo)}"
    )
    print(
        f"[OK] Tabelas identificadas: "
        f"{len(tabelas_identificadas)}"
    )
    print(
        f"[OK] Arquivos sem tabela: "
        f"{nao_identificados}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Inventario: "
        f"{ARQ_INVENTARIO}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(
        f"[OK] Amostra de headers: "
        f"{ARQ_AMOSTRA_HEADERS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
