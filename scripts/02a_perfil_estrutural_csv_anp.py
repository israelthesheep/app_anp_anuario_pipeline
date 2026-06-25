from __future__ import annotations

import codecs
import csv
import hashlib
import io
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

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_final.csv"
)

ARQ_PERFIL = (
    CATALOGO_DIR
    / "anp_anuario_perfil_estrutural_csv.csv"
)

ARQ_PROBLEMAS = (
    CATALOGO_DIR
    / "anp_anuario_problemas_estruturais_csv.csv"
)

ARQ_ESQUEMAS = (
    CATALOGO_DIR
    / "anp_anuario_esquemas_csv.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_inspecao_csv.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02a_perfil_estrutural_csv.log"
)

TAMANHO_AMOSTRA_BYTES = 128 * 1024
MAX_LINHAS_AMOSTRA = 100
MAX_LINHAS_CABECALHO = 30

DELIMITADORES = [
    ";",
    ",",
    "\t",
    "|",
]

csv.field_size_limit(100 * 1024 * 1024)


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    if valor is None:
        return ""

    valor = str(valor).replace("\xa0", " ")
    valor = re.sub(r"\s+", " ", valor)

    return valor.strip()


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
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


def normalizar_nome_coluna(
    valor: str,
) -> str:
    valor = limpar(valor).casefold()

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
        r"[^a-z0-9]+",
        "_",
        valor,
    )

    valor = re.sub(
        r"_+",
        "_",
        valor,
    ).strip("_")

    return valor


def detectar_encoding(
    amostra: bytes,
) -> tuple[str, str]:
    if amostra.startswith(
        codecs.BOM_UTF8
    ):
        return "utf-8-sig", "utf8_bom"

    if amostra.startswith(
        codecs.BOM_UTF16_LE
    ):
        return "utf-16", "utf16_le_bom"

    if amostra.startswith(
        codecs.BOM_UTF16_BE
    ):
        return "utf-16", "utf16_be_bom"

    trecho = amostra[:4096]

    if trecho:
        nulos_pares = sum(
            1
            for indice, byte in enumerate(
                trecho
            )
            if byte == 0 and indice % 2 == 0
        )

        nulos_impares = sum(
            1
            for indice, byte in enumerate(
                trecho
            )
            if byte == 0 and indice % 2 == 1
        )

        if nulos_impares > len(trecho) * 0.20:
            return "utf-16-le", "utf16_le_sem_bom"

        if nulos_pares > len(trecho) * 0.20:
            return "utf-16-be", "utf16_be_sem_bom"

    try:
        amostra.decode("utf-8")
        return "utf-8", "sem_bom"
    except UnicodeDecodeError:
        pass

    try:
        amostra.decode("cp1252")
        return "cp1252", "sem_bom"
    except UnicodeDecodeError:
        return "latin-1", "fallback_latin1"


def detectar_quebra_linha(
    amostra: bytes,
) -> str:
    qtd_crlf = amostra.count(b"\r\n")
    qtd_lf = (
        amostra.count(b"\n")
        - qtd_crlf
    )
    qtd_cr = (
        amostra.count(b"\r")
        - qtd_crlf
    )

    contagens = {
        "crlf": qtd_crlf,
        "lf": qtd_lf,
        "cr": qtd_cr,
    }

    tipo, quantidade = max(
        contagens.items(),
        key=lambda item: item[1],
    )

    if quantidade == 0:
        return "nao_identificada"

    return tipo


def linha_vazia(
    row: list[str],
) -> bool:
    return not row or all(
        limpar(valor) == ""
        for valor in row
    )


def carregar_linhas_amostra(
    texto: str,
    delimitador: str,
) -> list[list[str]]:
    reader = csv.reader(
        io.StringIO(texto),
        delimiter=delimitador,
    )

    linhas: list[list[str]] = []

    try:
        for row in reader:
            linhas.append(row)

            if len(linhas) >= MAX_LINHAS_AMOSTRA:
                break
    except csv.Error:
        pass

    return linhas


def avaliar_delimitador(
    texto: str,
    delimitador: str,
) -> tuple[float, list[list[str]]]:
    linhas = carregar_linhas_amostra(
        texto,
        delimitador,
    )

    linhas_validas = [
        row
        for row in linhas
        if not linha_vazia(row)
    ]

    if not linhas_validas:
        return -1.0, linhas

    larguras = [
        len(row)
        for row in linhas_validas
    ]

    larguras_multicoluna = [
        largura
        for largura in larguras
        if largura > 1
    ]

    if not larguras_multicoluna:
        return -1.0, linhas

    largura_modal, frequencia_modal = (
        Counter(
            larguras_multicoluna
        ).most_common(1)[0]
    )

    quantidade_multicoluna = len(
        larguras_multicoluna
    )

    quantidade_uma_coluna = sum(
        1
        for largura in larguras
        if largura == 1
    )

    consistencia = (
        frequencia_modal
        / quantidade_multicoluna
    )

    pontuacao = (
        quantidade_multicoluna * 3
        + frequencia_modal * 5
        + consistencia * 100
        + min(largura_modal, 50)
        - quantidade_uma_coluna
    )

    return pontuacao, linhas


def detectar_delimitador(
    texto: str,
) -> tuple[str, list[list[str]], float]:
    melhor_delimitador = ""
    melhores_linhas: list[list[str]] = []
    melhor_pontuacao = -1.0

    for delimitador in DELIMITADORES:
        pontuacao, linhas = (
            avaliar_delimitador(
                texto,
                delimitador,
            )
        )

        if pontuacao > melhor_pontuacao:
            melhor_pontuacao = pontuacao
            melhor_delimitador = delimitador
            melhores_linhas = linhas

    if melhor_pontuacao < 0:
        return "", [], melhor_pontuacao

    return (
        melhor_delimitador,
        melhores_linhas,
        melhor_pontuacao,
    )


def celula_tem_letra(
    valor: str,
) -> bool:
    return bool(
        re.search(
            r"[A-Za-zÀ-ÿ]",
            limpar(valor),
        )
    )


def detectar_cabecalho(
    linhas: list[list[str]],
) -> tuple[int, float]:
    candidatos: list[
        tuple[float, int]
    ] = []

    limite = min(
        len(linhas),
        MAX_LINHAS_CABECALHO,
    )

    for indice in range(limite):
        row = linhas[indice]

        if linha_vazia(row):
            continue

        largura = len(row)

        if largura < 2:
            continue

        valores = [
            limpar(valor)
            for valor in row
        ]

        nao_vazios = [
            valor
            for valor in valores
            if valor
        ]

        if not nao_vazios:
            continue

        proporcao_preenchida = (
            len(nao_vazios)
            / largura
        )

        proporcao_textual = (
            sum(
                1
                for valor in nao_vazios
                if celula_tem_letra(valor)
            )
            / len(nao_vazios)
        )

        nomes_normalizados = [
            normalizar_nome_coluna(
                valor
            )
            for valor in nao_vazios
        ]

        proporcao_unicidade = (
            len(set(nomes_normalizados))
            / len(nomes_normalizados)
        )

        proximas = [
            proxima
            for proxima in linhas[
                indice + 1 : indice + 6
            ]
            if not linha_vazia(proxima)
        ]

        if proximas:
            proporcao_largura_igual = (
                sum(
                    1
                    for proxima in proximas
                    if len(proxima) == largura
                )
                / len(proximas)
            )
        else:
            proporcao_largura_igual = 0.0

        proporcao_numerica = (
            sum(
                1
                for valor in nao_vazios
                if re.fullmatch(
                    r"[-+]?\d+(?:[.,]\d+)?",
                    valor,
                )
            )
            / len(nao_vazios)
        )

        pontuacao = (
            proporcao_preenchida * 25
            + proporcao_textual * 30
            + proporcao_unicidade * 20
            + proporcao_largura_igual * 25
            - proporcao_numerica * 20
        )

        candidatos.append(
            (
                pontuacao,
                indice + 1,
            )
        )

    if not candidatos:
        for indice, row in enumerate(
            linhas,
            start=1,
        ):
            if not linha_vazia(row):
                return indice, 0.0

        return 0, 0.0

    pontuacao, linha = max(
        candidatos,
        key=lambda item: (
            item[0],
            -item[1],
        ),
    )

    return linha, round(pontuacao, 2)


def nivel_confianca(
    pontuacao: float,
) -> str:
    if pontuacao >= 75:
        return "alta"

    if pontuacao >= 50:
        return "media"

    return "baixa"


def delimitador_rotulo(
    delimitador: str,
) -> str:
    if delimitador == "\t":
        return "tab"

    if delimitador == ";":
        return "ponto_e_virgula"

    if delimitador == ",":
        return "virgula"

    if delimitador == "|":
        return "pipe"

    return "nao_identificado"


def registrar_problema(
    problemas: list[dict[str, str]],
    row: dict[str, str],
    nivel: str,
    tipo: str,
    detalhe: str,
) -> None:
    problemas.append({
        "id_recurso": limpar(
            row.get("id_recurso")
        ),
        "ano_anuario": limpar(
            row.get("ano_anuario")
        ),
        "secao_numero": limpar(
            row.get("secao_numero")
        ),
        "codigo_recurso": limpar(
            row.get("codigo_recurso")
        ),
        "caminho_relativo": limpar(
            row.get("caminho_relativo")
        ),
        "nivel": nivel,
        "tipo_problema": tipo,
        "detalhe": detalhe,
    })


def inspecionar_arquivo(
    row: dict[str, str],
    problemas: list[dict[str, str]],
) -> dict[str, str]:
    relativo = Path(
        limpar(
            row.get("caminho_relativo")
        )
    )

    caminho = DATASET_DIR / relativo

    perfil_base = {
        "id_recurso": limpar(
            row.get("id_recurso")
        ),
        "ano_anuario": limpar(
            row.get("ano_anuario")
        ),
        "secao_numero": limpar(
            row.get("secao_numero")
        ),
        "tipo_recurso": limpar(
            row.get("tipo_recurso")
        ),
        "codigo_recurso": limpar(
            row.get("codigo_recurso")
        ),
        "caminho_relativo": str(
            relativo
        ).replace("\\", "/"),
        "bytes_arquivo": limpar(
            row.get("bytes_arquivo")
        ),
        "sha256_arquivo": limpar(
            row.get("sha256_recalculado")
        ),
        "encoding_detectado": "",
        "bom_detectado": "",
        "quebra_linha_predominante": "",
        "delimitador_detectado": "",
        "pontuacao_delimitador": "",
        "linha_cabecalho_candidata": "",
        "confianca_cabecalho": "",
        "pontuacao_cabecalho": "",
        "qtd_colunas_cabecalho": "",
        "cabecalho_original_json": "",
        "cabecalho_normalizado_json": "",
        "assinatura_esquema_sha256": "",
        "qtd_linhas_logicas": "",
        "qtd_linhas_vazias": "",
        "qtd_linhas_dados_estimada": "",
        "qtd_linhas_irregulares": "",
        "min_colunas_dados": "",
        "max_colunas_dados": "",
        "qtd_colunas_vazias_cabecalho": "",
        "qtd_colunas_duplicadas_cabecalho": "",
        "resultado_inspecao": "",
        "detalhe_resultado": "",
        "data_inspecao_utc": agora_utc(),
    }

    problemas_arquivo: list[
        tuple[str, str, str]
    ] = []

    try:
        with caminho.open("rb") as arquivo:
            amostra_binaria = arquivo.read(
                TAMANHO_AMOSTRA_BYTES
            )

        encoding, bom = detectar_encoding(
            amostra_binaria
        )

        quebra_linha = detectar_quebra_linha(
            amostra_binaria
        )

        texto_amostra = amostra_binaria.decode(
            encoding,
            errors="replace",
        )

        (
            delimitador,
            linhas_amostra,
            pontuacao_delimitador,
        ) = detectar_delimitador(
            texto_amostra
        )

        perfil_base.update({
            "encoding_detectado": encoding,
            "bom_detectado": bom,
            "quebra_linha_predominante": (
                quebra_linha
            ),
            "delimitador_detectado": (
                delimitador_rotulo(
                    delimitador
                )
            ),
            "pontuacao_delimitador": (
                f"{pontuacao_delimitador:.2f}"
                if pontuacao_delimitador >= 0
                else ""
            ),
        })

        if not delimitador:
            problemas_arquivo.append((
                "erro",
                "delimitador_nao_identificado",
                (
                    "Nenhum delimitador produziu "
                    "estrutura multicoluna."
                ),
            ))

            raise ValueError(
                "delimitador_nao_identificado"
            )

        (
            linha_cabecalho,
            pontuacao_cabecalho,
        ) = detectar_cabecalho(
            linhas_amostra
        )

        confianca = nivel_confianca(
            pontuacao_cabecalho
        )

        perfil_base.update({
            "linha_cabecalho_candidata": str(
                linha_cabecalho
            ),
            "confianca_cabecalho": confianca,
            "pontuacao_cabecalho": (
                f"{pontuacao_cabecalho:.2f}"
            ),
        })

        if linha_cabecalho == 0:
            problemas_arquivo.append((
                "erro",
                "cabecalho_nao_identificado",
                "Nenhuma linha não vazia foi encontrada.",
            ))

        elif confianca == "baixa":
            problemas_arquivo.append((
                "alerta",
                "cabecalho_baixa_confianca",
                (
                    f"Linha candidata: "
                    f"{linha_cabecalho}; "
                    f"pontuação: "
                    f"{pontuacao_cabecalho:.2f}."
                ),
            ))

        if linha_cabecalho > 5:
            problemas_arquivo.append((
                "alerta",
                "cabecalho_tardio",
                (
                    f"Cabeçalho provável localizado "
                    f"na linha lógica "
                    f"{linha_cabecalho}."
                ),
            ))

        qtd_linhas = 0
        qtd_vazias = 0
        qtd_dados = 0
        qtd_irregulares = 0

        larguras_dados: list[int] = []
        cabecalho: list[str] = []

        with caminho.open(
            "r",
            encoding=encoding,
            errors="strict",
            newline="",
        ) as arquivo:
            reader = csv.reader(
                arquivo,
                delimiter=delimitador,
            )

            for indice, linha in enumerate(
                reader,
                start=1,
            ):
                qtd_linhas += 1

                if linha_vazia(linha):
                    qtd_vazias += 1
                    continue

                if indice == linha_cabecalho:
                    cabecalho = [
                        limpar(valor)
                        for valor in linha
                    ]
                    continue

                if indice > linha_cabecalho:
                    qtd_dados += 1
                    largura = len(linha)
                    larguras_dados.append(
                        largura
                    )

                    if (
                        cabecalho
                        and largura
                        != len(cabecalho)
                    ):
                        qtd_irregulares += 1

        cabecalho_normalizado: list[str] = []

        for indice, coluna in enumerate(
            cabecalho,
            start=1,
        ):
            coluna_norm = (
                normalizar_nome_coluna(
                    coluna
                )
            )

            if not coluna_norm:
                coluna_norm = (
                    f"coluna_sem_nome_{indice}"
                )

            cabecalho_normalizado.append(
                coluna_norm
            )

        vazias_cabecalho = sum(
            1
            for coluna in cabecalho
            if limpar(coluna) == ""
        )

        contagem_colunas = Counter(
            cabecalho_normalizado
        )

        duplicadas_cabecalho = sum(
            quantidade - 1
            for quantidade
            in contagem_colunas.values()
            if quantidade > 1
        )

        assinatura_esquema = ""

        if cabecalho_normalizado:
            assinatura_esquema = (
                hashlib.sha256(
                    "|".join(
                        cabecalho_normalizado
                    ).encode("utf-8")
                ).hexdigest()
            )

        min_colunas = (
            min(larguras_dados)
            if larguras_dados
            else 0
        )

        max_colunas = (
            max(larguras_dados)
            if larguras_dados
            else 0
        )

        perfil_base.update({
            "qtd_colunas_cabecalho": str(
                len(cabecalho)
            ),
            "cabecalho_original_json": (
                json.dumps(
                    cabecalho,
                    ensure_ascii=False,
                )
            ),
            "cabecalho_normalizado_json": (
                json.dumps(
                    cabecalho_normalizado,
                    ensure_ascii=False,
                )
            ),
            "assinatura_esquema_sha256": (
                assinatura_esquema
            ),
            "qtd_linhas_logicas": str(
                qtd_linhas
            ),
            "qtd_linhas_vazias": str(
                qtd_vazias
            ),
            "qtd_linhas_dados_estimada": str(
                qtd_dados
            ),
            "qtd_linhas_irregulares": str(
                qtd_irregulares
            ),
            "min_colunas_dados": str(
                min_colunas
            ),
            "max_colunas_dados": str(
                max_colunas
            ),
            "qtd_colunas_vazias_cabecalho": str(
                vazias_cabecalho
            ),
            "qtd_colunas_duplicadas_cabecalho": str(
                duplicadas_cabecalho
            ),
        })

        if not cabecalho:
            problemas_arquivo.append((
                "erro",
                "cabecalho_vazio",
                "O cabeçalho candidato não foi lido.",
            ))

        if qtd_dados == 0:
            problemas_arquivo.append((
                "erro",
                "arquivo_sem_linhas_de_dados",
                (
                    "Nenhuma linha de dados foi "
                    "encontrada após o cabeçalho."
                ),
            ))

        if qtd_irregulares > 0:
            problemas_arquivo.append((
                "alerta",
                "linhas_com_largura_irregular",
                (
                    f"{qtd_irregulares} linhas possuem "
                    f"quantidade de campos diferente "
                    f"das {len(cabecalho)} colunas "
                    f"do cabeçalho."
                ),
            ))

        if vazias_cabecalho > 0:
            problemas_arquivo.append((
                "alerta",
                "colunas_sem_nome",
                (
                    f"{vazias_cabecalho} colunas "
                    f"do cabeçalho estão vazias."
                ),
            ))

        if duplicadas_cabecalho > 0:
            problemas_arquivo.append((
                "alerta",
                "colunas_duplicadas",
                (
                    f"{duplicadas_cabecalho} nomes "
                    f"de coluna estão duplicados "
                    f"após normalização."
                ),
            ))

        if encoding == "latin-1":
            problemas_arquivo.append((
                "alerta",
                "encoding_fallback_latin1",
                (
                    "O arquivo exigiu fallback "
                    "para latin-1."
                ),
            ))

    except UnicodeDecodeError as exc:
        problemas_arquivo.append((
            "erro",
            "erro_decodificacao",
            f"UnicodeDecodeError: {exc}",
        ))

    except csv.Error as exc:
        problemas_arquivo.append((
            "erro",
            "erro_parser_csv",
            f"csv.Error: {exc}",
        ))

    except Exception as exc:
        if (
            str(exc)
            != "delimitador_nao_identificado"
        ):
            problemas_arquivo.append((
                "erro",
                "erro_inspecao",
                (
                    f"{type(exc).__name__}: "
                    f"{exc}"
                ),
            ))

    for nivel, tipo, detalhe in problemas_arquivo:
        registrar_problema(
            problemas,
            row,
            nivel,
            tipo,
            detalhe,
        )

    niveis = {
        nivel
        for nivel, _, _
        in problemas_arquivo
    }

    if "erro" in niveis:
        resultado = "erro"
    elif "alerta" in niveis:
        resultado = "alerta"
    else:
        resultado = "ok"

    detalhes = " | ".join(
        f"{tipo}:{detalhe}"
        for _, tipo, detalhe
        in problemas_arquivo
    )

    perfil_base.update({
        "resultado_inspecao": resultado,
        "detalhe_resultado": detalhes,
    })

    return perfil_base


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
    print(
        f"[INFO] Inventario: "
        f"{ARQ_INVENTARIO}"
    )

    if not ARQ_INVENTARIO.exists():
        print(
            "[ERRO] Inventario fisico "
            "nao encontrado."
        )
        return

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    arquivos_csv = [
        row
        for row in inventario
        if limpar(
            row.get("extensao")
        ).lower()
        == ".csv"
    ]

    print(
        f"[INFO] Arquivos no inventario: "
        f"{len(inventario)}"
    )

    print(
        f"[INFO] CSVs selecionados: "
        f"{len(arquivos_csv)}"
    )

    perfis: list[dict[str, str]] = []
    problemas: list[dict[str, str]] = []

    for indice, row in enumerate(
        arquivos_csv,
        start=1,
    ):
        perfil = inspecionar_arquivo(
            row,
            problemas,
        )

        perfis.append(perfil)

        if (
            indice == 1
            or indice % 50 == 0
            or perfil[
                "resultado_inspecao"
            ]
            == "erro"
        ):
            print(
                f"[PROGRESSO] "
                f"{indice}/{len(arquivos_csv)} | "
                f"ano={perfil['ano_anuario']} | "
                f"codigo={perfil['codigo_recurso']} | "
                f"resultado="
                f"{perfil['resultado_inspecao']}"
            )

    campos_perfil = [
        "id_recurso",
        "ano_anuario",
        "secao_numero",
        "tipo_recurso",
        "codigo_recurso",
        "caminho_relativo",
        "bytes_arquivo",
        "sha256_arquivo",
        "encoding_detectado",
        "bom_detectado",
        "quebra_linha_predominante",
        "delimitador_detectado",
        "pontuacao_delimitador",
        "linha_cabecalho_candidata",
        "confianca_cabecalho",
        "pontuacao_cabecalho",
        "qtd_colunas_cabecalho",
        "cabecalho_original_json",
        "cabecalho_normalizado_json",
        "assinatura_esquema_sha256",
        "qtd_linhas_logicas",
        "qtd_linhas_vazias",
        "qtd_linhas_dados_estimada",
        "qtd_linhas_irregulares",
        "min_colunas_dados",
        "max_colunas_dados",
        "qtd_colunas_vazias_cabecalho",
        "qtd_colunas_duplicadas_cabecalho",
        "resultado_inspecao",
        "detalhe_resultado",
        "data_inspecao_utc",
    ]

    campos_problemas = [
        "id_recurso",
        "ano_anuario",
        "secao_numero",
        "codigo_recurso",
        "caminho_relativo",
        "nivel",
        "tipo_problema",
        "detalhe",
    ]

    escrever_csv_atomico(
        ARQ_PERFIL,
        perfis,
        campos_perfil,
    )

    escrever_csv_atomico(
        ARQ_PROBLEMAS,
        problemas,
        campos_problemas,
    )

    grupos_esquema: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for perfil in perfis:
        assinatura = perfil[
            "assinatura_esquema_sha256"
        ]

        if assinatura:
            grupos_esquema[
                assinatura
            ].append(perfil)

    esquemas: list[dict[str, str]] = []

    for assinatura, grupo in sorted(
        grupos_esquema.items(),
        key=lambda item: (
            -len(item[1]),
            item[0],
        ),
    ):
        anos = sorted({
            row["ano_anuario"]
            for row in grupo
        })

        secoes = sorted({
            row["secao_numero"]
            for row in grupo
        })

        codigos = sorted({
            row["codigo_recurso"]
            for row in grupo
        })

        exemplo = grupo[0]

        esquemas.append({
            "assinatura_esquema_sha256": (
                assinatura
            ),
            "qtd_arquivos": str(
                len(grupo)
            ),
            "qtd_colunas": exemplo[
                "qtd_colunas_cabecalho"
            ],
            "anos": "|".join(anos),
            "secoes": "|".join(secoes),
            "codigos_exemplo": "|".join(
                codigos[:10]
            ),
            "encoding_exemplo": exemplo[
                "encoding_detectado"
            ],
            "delimitador_exemplo": exemplo[
                "delimitador_detectado"
            ],
            "cabecalho_normalizado_json": (
                exemplo[
                    "cabecalho_normalizado_json"
                ]
            ),
            "arquivo_exemplo": exemplo[
                "caminho_relativo"
            ],
        })

    campos_esquemas = [
        "assinatura_esquema_sha256",
        "qtd_arquivos",
        "qtd_colunas",
        "anos",
        "secoes",
        "codigos_exemplo",
        "encoding_exemplo",
        "delimitador_exemplo",
        "cabecalho_normalizado_json",
        "arquivo_exemplo",
    ]

    escrever_csv_atomico(
        ARQ_ESQUEMAS,
        esquemas,
        campos_esquemas,
    )

    por_resultado = Counter(
        row["resultado_inspecao"]
        for row in perfis
    )

    por_encoding = Counter(
        row["encoding_detectado"]
        for row in perfis
    )

    por_delimitador = Counter(
        row["delimitador_detectado"]
        for row in perfis
    )

    por_cabecalho = Counter(
        row["linha_cabecalho_candidata"]
        for row in perfis
    )

    por_confianca = Counter(
        row["confianca_cabecalho"]
        for row in perfis
    )

    por_tipo_problema = Counter(
        row["tipo_problema"]
        for row in problemas
    )

    total_linhas_dados = sum(
        int(
            row["qtd_linhas_dados_estimada"]
            or "0"
        )
        for row in perfis
    )

    arquivos_com_irregularidade = sum(
        1
        for row in perfis
        if int(
            row[
                "qtd_linhas_irregulares"
            ]
            or "0"
        )
        > 0
    )

    erros = por_resultado.get(
        "erro",
        0,
    )

    alertas = por_resultado.get(
        "alerta",
        0,
    )

    if len(perfis) != 988:
        status = "REVISAR"
    elif erros > 0:
        status = "REVISAR"
    elif alertas > 0:
        status = "APROVADO_COM_ALERTAS"
    else:
        status = "APROVADO"

    linhas = []
    linhas.append(
        "# Censo Estrutural dos CSVs — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: "
        f"{agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- CSVs esperados: 988"
    )
    linhas.append(
        f"- CSVs inspecionados: "
        f"{len(perfis)}"
    )
    linhas.append(
        f"- Arquivos OK: "
        f"{por_resultado.get('ok', 0)}"
    )
    linhas.append(
        f"- Arquivos com alerta: "
        f"{alertas}"
    )
    linhas.append(
        f"- Arquivos com erro: "
        f"{erros}"
    )
    linhas.append(
        f"- Linhas de dados estimadas: "
        f"{total_linhas_dados}"
    )
    linhas.append(
        f"- Arquivos com linhas irregulares: "
        f"{arquivos_com_irregularidade}"
    )
    linhas.append(
        f"- Assinaturas de esquema distintas: "
        f"{len(esquemas)}"
    )
    linhas.append("")
    linhas.append("## Encodings")
    linhas.append("")

    for encoding, qtd in sorted(
        por_encoding.items()
    ):
        linhas.append(
            f"- {encoding or 'não identificado'}: "
            f"{qtd}"
        )

    linhas.append("")
    linhas.append("## Delimitadores")
    linhas.append("")

    for delimitador, qtd in sorted(
        por_delimitador.items()
    ):
        linhas.append(
            f"- {delimitador or 'não identificado'}: "
            f"{qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Confiança do cabeçalho"
    )
    linhas.append("")

    for confianca, qtd in sorted(
        por_confianca.items()
    ):
        linhas.append(
            f"- {confianca or 'não identificada'}: "
            f"{qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Linhas candidatas a cabeçalho"
    )
    linhas.append("")

    for linha, qtd in sorted(
        por_cabecalho.items(),
        key=lambda item: (
            int(item[0])
            if item[0].isdigit()
            else 9999
        ),
    ):
        linhas.append(
            f"- Linha {linha or '?'}: "
            f"{qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Tipos de problema"
    )
    linhas.append("")

    if not por_tipo_problema:
        linhas.append(
            "- Nenhum problema estrutural."
        )
    else:
        for tipo, qtd in sorted(
            por_tipo_problema.items()
        ):
            linhas.append(
                f"- {tipo}: {qtd}"
            )

    linhas.append("")
    linhas.append(
        "## Maiores grupos de esquema"
    )
    linhas.append("")

    for esquema in esquemas[:20]:
        linhas.append(
            f"- {esquema['qtd_arquivos']} arquivos | "
            f"{esquema['qtd_colunas']} colunas | "
            f"anos {esquema['anos']} | "
            f"seções {esquema['secoes']}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "Esta etapa apenas descreve a estrutura "
        "dos arquivos brutos. Nenhum conteúdo foi "
        "corrigido, reescrito ou transformado."
    )
    linhas.append(
        "As assinaturas de esquema serão utilizadas "
        "para agrupar tabelas semelhantes antes da "
        "normalização para Kaggle e PostgreSQL."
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
            f"csvs={len(perfis)} | "
            f"ok={por_resultado.get('ok', 0)} | "
            f"alertas={alertas} | "
            f"erros={erros} | "
            f"esquemas={len(esquemas)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Censo estrutural concluido."
    )
    print(
        f"[OK] CSVs inspecionados: "
        f"{len(perfis)}"
    )
    print(
        f"[OK] Arquivos OK: "
        f"{por_resultado.get('ok', 0)}"
    )
    print(
        f"[OK] Arquivos com alerta: "
        f"{alertas}"
    )
    print(
        f"[OK] Arquivos com erro: "
        f"{erros}"
    )
    print(
        f"[OK] Esquemas distintos: "
        f"{len(esquemas)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(f"[OK] Perfil: {ARQ_PERFIL}")
    print(
        f"[OK] Problemas: "
        f"{ARQ_PROBLEMAS}"
    )
    print(
        f"[OK] Esquemas: "
        f"{ARQ_ESQUEMAS}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
