from __future__ import annotations

import csv
import hashlib
import json
import os
import re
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

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_secao_01_aprovado.csv"
)

ARQ_DICIONARIO = (
    CATALOGO_DIR
    / "anp_anuario_dicionario_semantico_secao_01.csv"
)

ARQ_ESTRUTURA = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_OPERACIONAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_operacional.csv"
)

ARQ_MANIFEST_TRATAMENTO = (
    CATALOGO_DIR
    / "anp_anuario_manifest_tratamento_piloto_secao_01.csv"
)

ARQ_INVENTARIO_SAIDAS = (
    CATALOGO_DIR
    / "anp_anuario_inventario_tratado_piloto_secao_01.csv"
)

ARQ_REJEICOES = (
    CATALOGO_DIR
    / "anp_anuario_rejeicoes_tratamento_piloto_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_tratamento_piloto_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02e_a_tratamento_piloto_secao_01.log"
)

NOMES_SAIDA = {
    "Tabela 1.1": (
        "anp_secao_01_tabela_1_1_"
        "reservas_provadas_petroleo.csv"
    ),
    "Tabela 1.2": (
        "anp_secao_01_tabela_1_2_"
        "producao_petroleo.csv"
    ),
    "Tabela 1.3": (
        "anp_secao_01_tabela_1_3_"
        "consumo_petroleo.csv"
    ),
    "Tabela 1.4": (
        "anp_secao_01_tabela_1_4_"
        "capacidade_refino.csv"
    ),
    "Tabela 1.5": (
        "anp_secao_01_tabela_1_5_"
        "preco_medio_spot_petroleo.csv"
    ),
    "Tabela 1.6": (
        "anp_secao_01_tabela_1_6_"
        "reservas_provadas_gas_natural.csv"
    ),
    "Tabela 1.7": (
        "anp_secao_01_tabela_1_7_"
        "producao_gas_natural.csv"
    ),
    "Tabela 1.8": (
        "anp_secao_01_tabela_1_8_"
        "consumo_gas_natural.csv"
    ),
}

MARCADORES_AUSENCIA = {
    "",
    "-",
    "--",
    "---",
    "...",
    "..",
    ".",
    "n.d.",
    "n.d",
    "nd",
    "n/a",
    "na",
    "s/d",
    "sd",
    "não disponível",
    "nao disponivel",
    "não informado",
    "nao informado",
}

CAMPOS_TECNICOS = [
    "unidade_medida",
    "qualificador_medida",
    "valor_medida_original",
    "ano_anuario",
    "id_recurso",
    "arquivo_origem",
    "registro_logico_origem",
    "id_registro",
    "cabecalho_medida_origem",
    "status_semantico_origem",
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


def escrever_csv_catalogo(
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


def escrever_csv_tratado(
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
            delimiter=",",
            quoting=csv.QUOTE_MINIMAL,
            extrasaction="ignore",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


def calcular_sha256(
    caminho: Path,
) -> str:
    hash_obj = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        while True:
            bloco = arquivo.read(
                1024 * 1024
            )

            if not bloco:
                break

            hash_obj.update(bloco)

    return hash_obj.hexdigest()


def linha_vazia(
    row: list[str],
) -> bool:
    return not row or all(
        limpar(valor) == ""
        for valor in row
    )


def eh_marcador_ausencia(
    valor: str,
) -> bool:
    return (
        limpar(valor).casefold()
        in MARCADORES_AUSENCIA
    )


def formatar_decimal(
    valor: Decimal,
) -> str:
    texto = format(
        valor,
        "f",
    )

    if "." in texto:
        texto = texto.rstrip(
            "0"
        ).rstrip(".")

    if texto in {
        "-0",
        "+0",
    }:
        texto = "0"

    return texto


def normalizar_numero(
    valor_original: str,
) -> tuple[
    str,
    str,
    str,
    str,
]:
    texto_original = limpar(
        valor_original
    )

    if eh_marcador_ausencia(
        texto_original
    ):
        return (
            "",
            "",
            "ausente",
            "",
        )

    texto = texto_original
    qualificador = ""

    achado_qualificador = re.match(
        r"^(<=|>=|<|>)\s*",
        texto,
    )

    if achado_qualificador:
        qualificador = (
            achado_qualificador.group(1)
        )

        texto = texto[
            achado_qualificador.end():
        ]

    texto = texto.strip()

    negativo_parenteses = (
        texto.startswith("(")
        and texto.endswith(")")
    )

    if negativo_parenteses:
        texto = texto[1:-1]

    texto = (
        texto
        .replace("R$", "")
        .replace("US$", "")
        .replace("USD", "")
        .replace("%", "")
        .replace(" ", "")
        .replace("\u202f", "")
    )

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(
                ".",
                "",
            )

            texto = texto.replace(
                ",",
                ".",
            )
        else:
            texto = texto.replace(
                ",",
                "",
            )

    elif "," in texto:
        partes = texto.split(",")

        if len(partes) == 2:
            texto = (
                partes[0]
                + "."
                + partes[1]
            )
        else:
            texto = (
                "".join(partes[:-1])
                + "."
                + partes[-1]
            )

    elif texto.count(".") > 1:
        partes = texto.split(".")

        if all(
            len(parte) == 3
            for parte in partes[1:]
        ):
            texto = "".join(partes)
        else:
            texto = (
                "".join(partes[:-1])
                + "."
                + partes[-1]
            )

    if negativo_parenteses:
        texto = "-" + texto

    if not re.fullmatch(
        r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?",
        texto,
    ):
        return (
            "",
            qualificador,
            "erro",
            (
                "formato_numerico_nao_reconhecido:"
                f"{texto_original}"
            ),
        )

    try:
        valor = Decimal(texto)

    except InvalidOperation:
        return (
            "",
            qualificador,
            "erro",
            (
                "decimal_invalido:"
                f"{texto_original}"
            ),
        )

    return (
        formatar_decimal(valor),
        qualificador,
        "ok",
        "",
    )


def normalizar_ano(
    valor_original: str,
) -> tuple[str, str]:
    texto = limpar(
        valor_original
    )

    if not re.fullmatch(
        r"\d{4}",
        texto,
    ):
        return (
            "",
            f"ano_invalido:{texto}",
        )

    ano = int(texto)

    if not 1900 <= ano <= 2100:
        return (
            "",
            f"ano_fora_intervalo:{texto}",
        )

    return str(ano), ""


def id_registro(
    id_recurso: str,
    registro_logico: int,
) -> str:
    base = (
        f"{id_recurso}|"
        f"{registro_logico}"
    )

    return hashlib.sha256(
        base.encode("utf-8")
    ).hexdigest()[:24]


def chave_codigo(
    valor: str,
) -> tuple[int, int]:
    achado = re.search(
        r"(\d+)\.(\d+)",
        limpar(valor),
    )

    if not achado:
        return 999, 999

    return (
        int(achado.group(1)),
        int(achado.group(2)),
    )


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    PILOTO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(f"[INFO] BASE: {BASE}")
    print(f"[INFO] Saída piloto: {PILOTO_DIR}")

    entradas = [
        ARQ_MAPA,
        ARQ_DICIONARIO,
        ARQ_ESTRUTURA,
        ARQ_OPERACIONAL,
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

    mapa = ler_csv_catalogo(
        ARQ_MAPA
    )

    dicionario = ler_csv_catalogo(
        ARQ_DICIONARIO
    )

    estrutura = ler_csv_catalogo(
        ARQ_ESTRUTURA
    )

    operacional = ler_csv_catalogo(
        ARQ_OPERACIONAL
    )

    estrutura_secao_1 = [
        row
        for row in estrutura
        if limpar(
            row.get("secao_numero")
        )
        == "1"
    ]

    estrutura_secao_1.sort(
        key=lambda row: (
            chave_codigo(
                row.get(
                    "codigo_recurso",
                    "",
                )
            ),
            inteiro(
                row.get(
                    "ano_anuario"
                )
            ),
        )
    )

    mapa_por_recurso: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in mapa:
        mapa_por_recurso[
            limpar(row.get("id_recurso"))
        ].append(row)

    dicionario_por_codigo: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dicionario:
        dicionario_por_codigo[
            limpar(
                row.get("codigo_recurso")
            )
        ].append(row)

    for grupo in dicionario_por_codigo.values():
        grupo.sort(
            key=lambda row: inteiro(
                row.get("ordem_canonica")
            )
        )

    operacional_por_id = {
        limpar(row.get("id_recurso")): row
        for row in operacional
        if limpar(row.get("id_recurso"))
    }

    problemas_configuracao = []

    if len(mapa) != 280:
        problemas_configuracao.append(
            (
                "mapa_quantidade_invalida:"
                f"{len(mapa)}"
            )
        )

    if len(dicionario) != 35:
        problemas_configuracao.append(
            (
                "dicionario_quantidade_invalida:"
                f"{len(dicionario)}"
            )
        )

    if len(estrutura_secao_1) != 64:
        problemas_configuracao.append(
            (
                "arquivos_secao_1_quantidade_invalida:"
                f"{len(estrutura_secao_1)}"
            )
        )

    codigos_esperados = set(
        NOMES_SAIDA
    )

    if set(
        dicionario_por_codigo
    ) != codigos_esperados:
        problemas_configuracao.append(
            "series_dicionario_divergentes"
        )

    linhas_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    manifest_tratamento = []
    rejeicoes = []

    total_linhas_lidas = 0
    total_linhas_saida = 0
    total_linhas_vazias = 0
    total_medidas_ausentes = 0
    total_qualificadores = 0
    total_linhas_ressalva = 0

    if not problemas_configuracao:
        for indice_arquivo, estrutura_row in enumerate(
            estrutura_secao_1,
            start=1,
        ):
            id_recurso_atual = limpar(
                estrutura_row.get(
                    "id_recurso"
                )
            )

            codigo = limpar(
                estrutura_row.get(
                    "codigo_recurso"
                )
            )

            ano_anuario = limpar(
                estrutura_row.get(
                    "ano_anuario"
                )
            )

            caminho_relativo = limpar(
                estrutura_row.get(
                    "caminho_relativo"
                )
            )

            caminho_origem = (
                DATASET_DIR
                / Path(caminho_relativo)
            )

            encoding = limpar(
                estrutura_row.get(
                    "encoding_detectado"
                )
            )

            linhas_esperadas = inteiro(
                estrutura_row.get(
                    "qtd_linhas_dados_lidas"
                )
            )

            mapa_arquivo = (
                mapa_por_recurso.get(
                    id_recurso_atual,
                    [],
                )
            )

            esquema = (
                dicionario_por_codigo.get(
                    codigo,
                    [],
                )
            )

            nomes_canonicos = [
                limpar(
                    row.get("nome_canonico")
                )
                for row in esquema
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

            unidades = [
                limpar(
                    row.get(
                        "unidade_padronizada"
                    )
                )
                for row in esquema
                if limpar(
                    row.get("papel_canonico")
                )
                == "medida"
            ]

            erros_config_arquivo = []

            if not caminho_origem.exists():
                erros_config_arquivo.append(
                    "arquivo_origem_ausente"
                )

            if not mapa_arquivo:
                erros_config_arquivo.append(
                    "mapa_recurso_ausente"
                )

            if not esquema:
                erros_config_arquivo.append(
                    "dicionario_serie_ausente"
                )

            if len(medidas) != 1:
                erros_config_arquivo.append(
                    "medida_canonica_invalida"
                )

            mapeadas = [
                limpar(
                    row.get(
                        "nome_canonico_candidato"
                    )
                )
                for row in mapa_arquivo
            ]

            if (
                mapeadas
                and Counter(mapeadas)
                != Counter(nomes_canonicos)
            ):
                erros_config_arquivo.append(
                    "mapa_nao_corresponde_dicionario"
                )

            if erros_config_arquivo:
                rejeicoes.append({
                    "id_recurso": (
                        id_recurso_atual
                    ),
                    "codigo_recurso": codigo,
                    "ano_anuario": ano_anuario,
                    "arquivo_origem": (
                        caminho_relativo
                    ),
                    "registro_logico_origem": "",
                    "tipo_rejeicao": (
                        "erro_configuracao_arquivo"
                    ),
                    "campo": "",
                    "valor_original": "",
                    "detalhe": "|".join(
                        erros_config_arquivo
                    ),
                    "registro_original_json": "",
                })
                continue

            medida_canonica = medidas[0]
            unidade_medida = (
                unidades[0]
                if unidades
                else ""
            )

            posicao_por_canonica = {
                limpar(
                    row.get(
                        "nome_canonico_candidato"
                    )
                ): inteiro(
                    row.get("posicao_origem")
                )
                for row in mapa_arquivo
            }

            linha_medida_mapa = next(
                row
                for row in mapa_arquivo
                if limpar(
                    row.get(
                        "nome_canonico_candidato"
                    )
                )
                == medida_canonica
            )

            cabecalho_medida_origem = limpar(
                linha_medida_mapa.get(
                    "nome_origem_original"
                )
            )

            status_semantico = limpar(
                linha_medida_mapa.get(
                    "status_aprovacao_semantica"
                )
            )

            arquivo_reordenado = any(
                limpar(
                    row.get(
                        "fl_ordem_origem_diferente_canonica"
                    )
                )
                == "1"
                for row in mapa_arquivo
            )

            linhas_lidas_arquivo = 0
            linhas_vazias_arquivo = 0
            linhas_saida_arquivo = 0
            rejeicoes_arquivo = 0
            medidas_ausentes_arquivo = 0
            qualificadores_arquivo = 0

            try:
                with caminho_origem.open(
                    "r",
                    encoding=encoding,
                    errors="strict",
                    newline="",
                ) as arquivo:
                    reader = csv.reader(
                        arquivo,
                        delimiter=";",
                    )

                    next(reader, None)

                    for registro_logico, raw_row in enumerate(
                        reader,
                        start=2,
                    ):
                        if linha_vazia(raw_row):
                            linhas_vazias_arquivo += 1
                            continue

                        linhas_lidas_arquivo += 1

                        valores_canonicos = {}
                        erros_linha = []

                        for nome_canonico in nomes_canonicos:
                            posicao = (
                                posicao_por_canonica[
                                    nome_canonico
                                ]
                            )

                            valor_original = (
                                raw_row[posicao - 1]
                                if posicao <= len(raw_row)
                                else ""
                            )

                            if nome_canonico == "ano":
                                (
                                    ano_normalizado,
                                    erro_ano,
                                ) = normalizar_ano(
                                    valor_original
                                )

                                if erro_ano:
                                    erros_linha.append({
                                        "campo": (
                                            nome_canonico
                                        ),
                                        "valor": (
                                            valor_original
                                        ),
                                        "detalhe": erro_ano,
                                    })
                                else:
                                    valores_canonicos[
                                        nome_canonico
                                    ] = ano_normalizado

                            elif (
                                nome_canonico
                                == medida_canonica
                            ):
                                (
                                    valor_normalizado,
                                    qualificador,
                                    resultado_numero,
                                    detalhe_numero,
                                ) = normalizar_numero(
                                    valor_original
                                )

                                if (
                                    resultado_numero
                                    == "erro"
                                ):
                                    erros_linha.append({
                                        "campo": (
                                            nome_canonico
                                        ),
                                        "valor": (
                                            valor_original
                                        ),
                                        "detalhe": (
                                            detalhe_numero
                                        ),
                                    })
                                else:
                                    valores_canonicos[
                                        nome_canonico
                                    ] = valor_normalizado

                                    valores_canonicos[
                                        "_qualificador"
                                    ] = qualificador

                                    valores_canonicos[
                                        "_valor_original"
                                    ] = limpar(
                                        valor_original
                                    )

                                    if (
                                        resultado_numero
                                        == "ausente"
                                    ):
                                        medidas_ausentes_arquivo += 1

                                    if qualificador:
                                        qualificadores_arquivo += 1

                            else:
                                valores_canonicos[
                                    nome_canonico
                                ] = limpar(
                                    valor_original
                                )

                        if erros_linha:
                            rejeicoes_arquivo += 1

                            for erro in erros_linha:
                                rejeicoes.append({
                                    "id_recurso": (
                                        id_recurso_atual
                                    ),
                                    "codigo_recurso": (
                                        codigo
                                    ),
                                    "ano_anuario": (
                                        ano_anuario
                                    ),
                                    "arquivo_origem": (
                                        caminho_relativo
                                    ),
                                    "registro_logico_origem": str(
                                        registro_logico
                                    ),
                                    "tipo_rejeicao": (
                                        "erro_conversao"
                                    ),
                                    "campo": (
                                        erro["campo"]
                                    ),
                                    "valor_original": (
                                        limpar(
                                            erro["valor"]
                                        )
                                    ),
                                    "detalhe": (
                                        erro["detalhe"]
                                    ),
                                    "registro_original_json": (
                                        json.dumps(
                                            raw_row,
                                            ensure_ascii=False,
                                        )
                                    ),
                                })

                            continue

                        registro_saida = {
                            nome: valores_canonicos.get(
                                nome,
                                "",
                            )
                            for nome in nomes_canonicos
                        }

                        registro_saida.update({
                            "unidade_medida": (
                                unidade_medida
                            ),
                            "qualificador_medida": (
                                valores_canonicos.get(
                                    "_qualificador",
                                    "",
                                )
                            ),
                            "valor_medida_original": (
                                valores_canonicos.get(
                                    "_valor_original",
                                    "",
                                )
                            ),
                            "ano_anuario": (
                                ano_anuario
                            ),
                            "id_recurso": (
                                id_recurso_atual
                            ),
                            "arquivo_origem": (
                                caminho_relativo
                            ),
                            "registro_logico_origem": str(
                                registro_logico
                            ),
                            "id_registro": id_registro(
                                id_recurso_atual,
                                registro_logico,
                            ),
                            "cabecalho_medida_origem": (
                                cabecalho_medida_origem
                            ),
                            "status_semantico_origem": (
                                status_semantico
                            ),
                        })

                        linhas_por_serie[
                            codigo
                        ].append(
                            registro_saida
                        )

                        linhas_saida_arquivo += 1

                        if (
                            status_semantico
                            == "aprovado_com_ressalva_fonte"
                        ):
                            total_linhas_ressalva += 1

            except Exception as exc:
                rejeicoes_arquivo += 1

                rejeicoes.append({
                    "id_recurso": (
                        id_recurso_atual
                    ),
                    "codigo_recurso": codigo,
                    "ano_anuario": (
                        ano_anuario
                    ),
                    "arquivo_origem": (
                        caminho_relativo
                    ),
                    "registro_logico_origem": "",
                    "tipo_rejeicao": (
                        "erro_leitura_arquivo"
                    ),
                    "campo": "",
                    "valor_original": "",
                    "detalhe": (
                        f"{type(exc).__name__}: "
                        f"{exc}"
                    ),
                    "registro_original_json": "",
                })

            status_tratamento = "ok"

            if rejeicoes_arquivo > 0:
                status_tratamento = (
                    "revisar_rejeicoes"
                )

            elif (
                linhas_esperadas
                != linhas_lidas_arquivo
            ):
                status_tratamento = (
                    "revisar_contagem_linhas"
                )

            catalogo_row = (
                operacional_por_id.get(
                    id_recurso_atual,
                    {},
                )
            )

            arquivo_saida = (
                NOMES_SAIDA.get(
                    codigo,
                    "",
                )
            )

            manifest_tratamento.append({
                "id_recurso": id_recurso_atual,
                "codigo_recurso": codigo,
                "ano_anuario": ano_anuario,
                "arquivo_origem": (
                    caminho_relativo
                ),
                "url_origem": limpar(
                    catalogo_row.get(
                        "url_recurso"
                    )
                ),
                "encoding_origem": encoding,
                "qtd_linhas_esperadas": str(
                    linhas_esperadas
                ),
                "qtd_linhas_lidas": str(
                    linhas_lidas_arquivo
                ),
                "qtd_linhas_vazias_ignoradas": str(
                    linhas_vazias_arquivo
                ),
                "qtd_linhas_saida": str(
                    linhas_saida_arquivo
                ),
                "qtd_rejeicoes": str(
                    rejeicoes_arquivo
                ),
                "qtd_medidas_ausentes": str(
                    medidas_ausentes_arquivo
                ),
                "qtd_qualificadores": str(
                    qualificadores_arquivo
                ),
                "fl_reordenado": (
                    "1"
                    if arquivo_reordenado
                    else "0"
                ),
                "status_semantico_origem": (
                    status_semantico
                ),
                "arquivo_saida": (
                    arquivo_saida
                ),
                "status_tratamento": (
                    status_tratamento
                ),
            })

            total_linhas_lidas += (
                linhas_lidas_arquivo
            )

            total_linhas_saida += (
                linhas_saida_arquivo
            )

            total_linhas_vazias += (
                linhas_vazias_arquivo
            )

            total_medidas_ausentes += (
                medidas_ausentes_arquivo
            )

            total_qualificadores += (
                qualificadores_arquivo
            )

            if (
                indice_arquivo == 1
                or indice_arquivo % 8 == 0
                or status_tratamento != "ok"
            ):
                print(
                    f"[PROGRESSO] "
                    f"{indice_arquivo}/"
                    f"{len(estrutura_secao_1)} | "
                    f"{codigo} | "
                    f"anuario={ano_anuario} | "
                    f"lidas={linhas_lidas_arquivo} | "
                    f"saida={linhas_saida_arquivo} | "
                    f"rejeicoes={rejeicoes_arquivo} | "
                    f"status={status_tratamento}"
                )

    inventario_saidas = []

    for codigo in sorted(
        NOMES_SAIDA,
        key=chave_codigo,
    ):
        esquema = (
            dicionario_por_codigo.get(
                codigo,
                [],
            )
        )

        nomes_canonicos = [
            limpar(
                row.get("nome_canonico")
            )
            for row in esquema
        ]

        medida_canonica = next(
            (
                limpar(
                    row.get(
                        "nome_canonico"
                    )
                )
                for row in esquema
                if limpar(
                    row.get(
                        "papel_canonico"
                    )
                )
                == "medida"
            ),
            "",
        )

        titulo_serie = (
            limpar(
                esquema[0].get(
                    "titulo_serie"
                )
            )
            if esquema
            else ""
        )

        registros = linhas_por_serie.get(
            codigo,
            [],
        )

        campos_saida = (
            nomes_canonicos
            + CAMPOS_TECNICOS
        )

        caminho_saida = (
            PILOTO_DIR
            / NOMES_SAIDA[codigo]
        )

        escrever_csv_tratado(
            caminho_saida,
            registros,
            campos_saida,
        )

        anos_observacao = [
            inteiro(
                row.get("ano")
            )
            for row in registros
            if inteiro(
                row.get("ano")
            )
            > 0
        ]

        edicoes = sorted({
            limpar(
                row.get("ano_anuario")
            )
            for row in registros
            if limpar(
                row.get("ano_anuario")
            )
        })

        medidas_ausentes = sum(
            1
            for row in registros
            if limpar(
                row.get(
                    medida_canonica
                )
            )
            == ""
        )

        qualificadores = sum(
            1
            for row in registros
            if limpar(
                row.get(
                    "qualificador_medida"
                )
            )
        )

        inventario_saidas.append({
            "codigo_recurso": codigo,
            "titulo_serie": titulo_serie,
            "arquivo_saida": str(
                caminho_saida.relative_to(
                    DATASET_DIR
                )
            ).replace("\\", "/"),
            "qtd_linhas": str(
                len(registros)
            ),
            "qtd_colunas": str(
                len(campos_saida)
            ),
            "ano_observacao_min": str(
                min(anos_observacao)
                if anos_observacao
                else ""
            ),
            "ano_observacao_max": str(
                max(anos_observacao)
                if anos_observacao
                else ""
            ),
            "qtd_edicoes_anuario": str(
                len(edicoes)
            ),
            "edicoes_anuario": "|".join(
                edicoes
            ),
            "qtd_medidas_ausentes": str(
                medidas_ausentes
            ),
            "qtd_qualificadores": str(
                qualificadores
            ),
            "bytes_arquivo": str(
                caminho_saida.stat().st_size
            ),
            "sha256_arquivo": (
                calcular_sha256(
                    caminho_saida
                )
            ),
            "encoding": "utf-8-sig",
            "delimitador": "virgula",
            "status_saida": (
                "ok"
                if registros
                else "revisar_sem_linhas"
            ),
        })

    campos_manifest = [
        "id_recurso",
        "codigo_recurso",
        "ano_anuario",
        "arquivo_origem",
        "url_origem",
        "encoding_origem",
        "qtd_linhas_esperadas",
        "qtd_linhas_lidas",
        "qtd_linhas_vazias_ignoradas",
        "qtd_linhas_saida",
        "qtd_rejeicoes",
        "qtd_medidas_ausentes",
        "qtd_qualificadores",
        "fl_reordenado",
        "status_semantico_origem",
        "arquivo_saida",
        "status_tratamento",
    ]

    campos_inventario = [
        "codigo_recurso",
        "titulo_serie",
        "arquivo_saida",
        "qtd_linhas",
        "qtd_colunas",
        "ano_observacao_min",
        "ano_observacao_max",
        "qtd_edicoes_anuario",
        "edicoes_anuario",
        "qtd_medidas_ausentes",
        "qtd_qualificadores",
        "bytes_arquivo",
        "sha256_arquivo",
        "encoding",
        "delimitador",
        "status_saida",
    ]

    campos_rejeicoes = [
        "id_recurso",
        "codigo_recurso",
        "ano_anuario",
        "arquivo_origem",
        "registro_logico_origem",
        "tipo_rejeicao",
        "campo",
        "valor_original",
        "detalhe",
        "registro_original_json",
    ]

    escrever_csv_catalogo(
        ARQ_MANIFEST_TRATAMENTO,
        manifest_tratamento,
        campos_manifest,
    )

    escrever_csv_catalogo(
        ARQ_INVENTARIO_SAIDAS,
        inventario_saidas,
        campos_inventario,
    )

    escrever_csv_catalogo(
        ARQ_REJEICOES,
        rejeicoes,
        campos_rejeicoes,
    )

    arquivos_status_revisar = sum(
        1
        for row in manifest_tratamento
        if row["status_tratamento"]
        != "ok"
    )

    saidas_status_revisar = sum(
        1
        for row in inventario_saidas
        if row["status_saida"]
        != "ok"
    )

    arquivos_reordenados = sum(
        1
        for row in manifest_tratamento
        if row["fl_reordenado"]
        == "1"
    )

    arquivos_com_ressalva = sum(
        1
        for row in manifest_tratamento
        if row[
            "status_semantico_origem"
        ]
        == "aprovado_com_ressalva_fonte"
    )

    contagem_rejeicoes = Counter(
        row["tipo_rejeicao"]
        for row in rejeicoes
    )

    total_inventario = sum(
        inteiro(row["qtd_linhas"])
        for row in inventario_saidas
    )

    if problemas_configuracao:
        status = "REVISAR_CONFIGURACAO"

    elif (
        len(manifest_tratamento) == 64
        and len(inventario_saidas) == 8
        and total_linhas_lidas
        == total_linhas_saida
        and total_inventario
        == total_linhas_saida
        and len(rejeicoes) == 0
        and arquivos_status_revisar == 0
        and saidas_status_revisar == 0
    ):
        status = (
            "APROVADO_PILOTO_TRATADO"
        )

    else:
        status = "REVISAR"

    linhas = []
    linhas.append(
        "# Tratamento Piloto — Seção 1 da ANP"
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
        f"- Arquivos de origem esperados: 64"
    )
    linhas.append(
        f"- Arquivos processados: "
        f"{len(manifest_tratamento)}"
    )
    linhas.append(
        f"- Séries tratadas geradas: "
        f"{len(inventario_saidas)}"
    )
    linhas.append(
        f"- Linhas de origem lidas: "
        f"{total_linhas_lidas}"
    )
    linhas.append(
        f"- Linhas tratadas geradas: "
        f"{total_linhas_saida}"
    )
    linhas.append(
        f"- Linhas vazias ignoradas: "
        f"{total_linhas_vazias}"
    )
    linhas.append(
        f"- Rejeições: {len(rejeicoes)}"
    )
    linhas.append(
        f"- Medidas ausentes preservadas: "
        f"{total_medidas_ausentes}"
    )
    linhas.append(
        f"- Valores com qualificador: "
        f"{total_qualificadores}"
    )
    linhas.append(
        f"- Arquivos de origem reordenados: "
        f"{arquivos_reordenados}"
    )
    linhas.append(
        f"- Arquivos com ressalva da fonte: "
        f"{arquivos_com_ressalva}"
    )
    linhas.append(
        f"- Linhas associadas à ressalva da fonte: "
        f"{total_linhas_ressalva}"
    )
    linhas.append("")
    linhas.append("## Arquivos gerados")
    linhas.append("")

    for row in inventario_saidas:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"{row['qtd_linhas']} linhas | "
            f"{row['ano_observacao_min']}–"
            f"{row['ano_observacao_max']} | "
            f"`{row['arquivo_saida']}`"
        )

    linhas.append("")
    linhas.append("## Rejeições por tipo")
    linhas.append("")

    if contagem_rejeicoes:
        for tipo, quantidade in sorted(
            contagem_rejeicoes.items()
        ):
            linhas.append(
                f"- {tipo}: {quantidade}"
            )
    else:
        linhas.append(
            "- Nenhuma rejeição."
        )

    linhas.append("")
    linhas.append("## Decisões de modelagem")
    linhas.append("")
    linhas.append(
        "Cada série foi consolidada em um único "
        "arquivo tratado."
    )
    linhas.append(
        "Todas as edições anuais foram preservadas. "
        "Não houve deduplicação entre anuários."
    )
    linhas.append(
        "O campo `ano` representa o ano da observação, "
        "enquanto `ano_anuario` identifica a edição "
        "oficial utilizada como fonte."
    )
    linhas.append(
        "Os valores numéricos foram convertidos para "
        "representação decimal com ponto, mantendo o "
        "valor original em `valor_medida_original`."
    )
    linhas.append(
        "A posição física da coluna não foi utilizada "
        "como regra semântica."
    )
    linhas.append(
        "A ressalva da Tabela 1.7 de 2019 permanece "
        "registrada por linha em "
        "`status_semantico_origem` e "
        "`cabecalho_medida_origem`."
    )
    linhas.append(
        "Nenhum arquivo da camada bruta foi alterado."
    )
    linhas.append("")

    if problemas_configuracao:
        linhas.append(
            "## Problemas de configuração"
        )
        linhas.append("")

        for problema in problemas_configuracao:
            linhas.append(
                f"- {problema}"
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
            f"arquivos={len(manifest_tratamento)} | "
            f"series={len(inventario_saidas)} | "
            f"lidas={total_linhas_lidas} | "
            f"saida={total_linhas_saida} | "
            f"rejeicoes={len(rejeicoes)} | "
            f"reordenados={arquivos_reordenados} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Tratamento piloto concluido."
    )
    print(
        f"[OK] Arquivos processados: "
        f"{len(manifest_tratamento)}"
    )
    print(
        f"[OK] Series geradas: "
        f"{len(inventario_saidas)}"
    )
    print(
        f"[OK] Linhas lidas: "
        f"{total_linhas_lidas}"
    )
    print(
        f"[OK] Linhas tratadas: "
        f"{total_linhas_saida}"
    )
    print(
        f"[OK] Rejeicoes: "
        f"{len(rejeicoes)}"
    )
    print(
        f"[OK] Arquivos reordenados: "
        f"{arquivos_reordenados}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Diretorio piloto: "
        f"{PILOTO_DIR}"
    )
    print(
        f"[OK] Manifesto: "
        f"{ARQ_MANIFEST_TRATAMENTO}"
    )
    print(
        f"[OK] Inventario: "
        f"{ARQ_INVENTARIO_SAIDAS}"
    )
    print(
        f"[OK] Rejeicoes: "
        f"{ARQ_REJEICOES}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
