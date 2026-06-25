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
from typing import Any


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

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

LOG_DIR = APP_DIR / "logs"

ARQ_RESUMO_CURADORIA = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_dirigida_pilotos_secao_02.csv"
)

ARQ_DOSSIE_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_colunas_pilotos_secao_02.csv"
)

ARQ_TESTES_CHAVES = (
    CATALOGO_DIR
    / "anp_anuario_testes_chaves_pilotos_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_NAO_MAPEADAS = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_colunas_nao_mapeadas_pilotos_secao_02.csv"
)

ARQ_DECISOES = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_finais_curadoria_pilotos_secao_02.csv"
)

ARQ_VALIDACAO_002 = (
    CATALOGO_DIR
    / "anp_anuario_validacao_chave_refinada_serie_002_secao_02.csv"
)

ARQ_REVISOES_002 = (
    CATALOGO_DIR
    / "anp_anuario_revisoes_recalculadas_serie_002_secao_02.csv"
)

ARQ_VALIDACAO_099 = (
    CATALOGO_DIR
    / "anp_anuario_validacao_unidades_serie_099_secao_02.csv"
)

ARQ_ESPECIFICACOES_FINAIS = (
    CATALOGO_DIR
    / "anp_anuario_especificacoes_finais_pilotos_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_aprovacao_especificacoes_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_aprovacao_especificacoes_pilotos_secao_02.md"
)

ARQ_DECISAO_MD = (
    DOCS_DIR
    / "especificacoes_finais_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_e_validacao_especificacoes_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_e_validacao_especificacoes_pilotos_secao_02.log"
)

STATUS_CURADORIA_ESPERADO = (
    "APROVADO_DIAGNOSTICO_DE_CURADORIA_DOS_"
    "PILOTOS_PARA_DECISAO_HUMANA_SECAO_02"
)

SERIE_086 = "serie_semantica_secao_02_086"
SERIE_099 = "serie_semantica_secao_02_099"
SERIE_090 = "serie_semantica_secao_02_090"
SERIE_002 = "serie_semantica_secao_02_002"

SERIES_PILOTO = {
    SERIE_086,
    SERIE_099,
    SERIE_090,
    SERIE_002,
}

ALIASES_EMPRESA = {
    "concessionario",
    "concessionarios",
    "contratados",
}

ALIASES_BACIA = {
    "bacia_sedimentar",
    "bacias_sedimentares",
    "baciasedimentar",
}

ALIASES_LOCALIZACAO = {
    "terra_mar",
    "localizaca",
    "localizacao",
}

ALIASES_UNIDADE = {
    "unidade_medida",
}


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


def sem_acentos(
    valor: str,
) -> str:
    normalizado = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in normalizado
        if not unicodedata.combining(
            caractere
        )
    )


def normalizar_texto(
    valor: str | None,
) -> str:
    texto = sem_acentos(
        limpar(valor)
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    return re.sub(
        r"\s+",
        " ",
        texto,
    ).strip()


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    if re.search(
        r"[A-Za-zÀ-ÿ]",
        texto,
    ):
        return None

    texto = (
        texto.replace("%", "")
        .replace("R$", "")
        .replace("US$", "")
        .replace("USD", "")
        .replace(" ", "")
    )

    if "," in texto and "." in texto:
        texto = (
            texto.replace(".", "")
            .replace(",", ".")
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


def normalizar_valor(
    valor: str | None,
) -> str:
    numero = decimal_ou_none(valor)

    if numero is not None:
        return format(
            numero.normalize(),
            "f",
        )

    return normalizar_texto(valor)


def normalizar_empresa_chave(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    texto = re.sub(
        r"(?:\s*[¹1])+$",
        "",
        texto,
    ).strip()

    return normalizar_texto(texto)


def hash_texto(
    valor: str,
) -> str:
    return hashlib.sha256(
        valor.encode("utf-8")
    ).hexdigest()


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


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


def ler_fonte(
    row_inventario: dict[str, str],
) -> tuple[list[str], list[list[str]]]:
    caminho = (
        DATASET_DIR
        / limpar(
            row_inventario.get(
                "arquivo_relativo"
            )
        )
    )

    encoding = (
        limpar(
            row_inventario.get(
                "encoding"
            )
        )
        or "utf-8-sig"
    )

    delimitador = delimitador_real(
        row_inventario.get(
            "delimitador"
        )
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

        header: list[str] = []
        rows: list[list[str]] = []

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

            rows.append([
                limpar(valor)
                for valor in row
            ])

    return header, rows


def valor_indice(
    row: list[str],
    indice: int,
) -> str:
    if indice < 0 or indice >= len(row):
        return ""

    return limpar(row[indice])


def duplicidades_contador(
    contador: Counter[str],
) -> tuple[int, int]:
    grupos = sum(
        1
        for quantidade in contador.values()
        if quantidade > 1
    )

    registros = sum(
        quantidade
        for quantidade in contador.values()
        if quantidade > 1
    )

    return grupos, registros


def posicao_canonica(
    metadados: list[dict[str, str]],
    nome_canonico: str,
) -> int | None:
    candidatos = [
        inteiro(
            row.get(
                "posicao_coluna"
            )
        )
        - 1
        for row in metadados
        if limpar(
            row.get(
                "nome_canonico_candidato"
            )
        )
        == nome_canonico
    ]

    if len(candidatos) != 1:
        return None

    return candidatos[0]


def posicao_alias(
    metadados: list[dict[str, str]],
    aliases: set[str],
) -> tuple[int | None, str]:
    candidatos = [
        (
            inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
            - 1,
            limpar(
                row.get(
                    "nome_coluna_normalizado"
                )
            ),
        )
        for row in metadados
        if limpar(
            row.get(
                "nome_coluna_normalizado"
            )
        )
        in aliases
    ]

    if len(candidatos) != 1:
        return None, ""

    return candidatos[0]


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_RESUMO_CURADORIA,
        ARQ_DOSSIE_COLUNAS,
        ARQ_TESTES_CHAVES,
        ARQ_INVENTARIO,
        ARQ_NAO_MAPEADAS,
    ]

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    if ausentes:
        for caminho in ausentes:
            print(
                f"[ERRO] Entrada ausente: {caminho}"
            )

        return

    resumo_curadoria = ler_csv(
        ARQ_RESUMO_CURADORIA
    )

    dossie_colunas = ler_csv(
        ARQ_DOSSIE_COLUNAS
    )

    testes_chaves = ler_csv(
        ARQ_TESTES_CHAVES
    )

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    nao_mapeadas = ler_csv(
        ARQ_NAO_MAPEADAS
    )

    erros: list[str] = []

    status_curadoria = (
        limpar(
            resumo_curadoria[0].get(
                "status"
            )
        )
        if resumo_curadoria
        else ""
    )

    if (
        status_curadoria
        != STATUS_CURADORIA_ESPERADO
    ):
        erros.append(
            "curadoria_dirigida_nao_aprovada:"
            + status_curadoria
        )

    edicoes_piloto = [
        row
        for row in inventario
        if limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        in SERIES_PILOTO
    ]

    colunas_por_edicao: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dossie_colunas:
        chave = (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get(
                    "ano_edicao"
                )
            ),
        )

        colunas_por_edicao[
            chave
        ].append(row)

    for rows in colunas_por_edicao.values():
        rows.sort(
            key=lambda row: inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
        )

    # ---------------------------------------------------------------
    # Confirmação das séries 086 e 090
    # ---------------------------------------------------------------

    duplicidades_anteriores = Counter()

    for row in testes_chaves:
        serie = limpar(
            row.get(
                "id_serie_semantica"
            )
        )

        duplicidades_anteriores[
            serie
        ] += inteiro(
            row.get(
                "qtd_grupos_duplicados"
            )
        )

    # ---------------------------------------------------------------
    # Série 002 — nova chave
    # ---------------------------------------------------------------

    validacao_002 = []
    versoes_002: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    marcadores_empresa_removidos = 0
    edicoes_002 = 0

    for edicao in sorted(
        [
            row
            for row in edicoes_piloto
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            == SERIE_002
        ],
        key=lambda row: inteiro(
            row.get(
                "ano_anuario"
            )
        ),
    ):
        codigo = limpar(
            edicao.get(
                "codigo_recurso_refinado"
            )
        )

        ano = limpar(
            edicao.get(
                "ano_anuario"
            )
        )

        chave_edicao = (
            SERIE_002,
            codigo,
            ano,
        )

        metadados = (
            colunas_por_edicao.get(
                chave_edicao,
                [],
            )
        )

        if not metadados:
            erros.append(
                "metadados_colunas_002_ausentes:"
                f"{codigo}:{ano}"
            )

            continue

        try:
            _, rows = ler_fonte(edicao)

        except Exception as exc:
            erros.append(
                "erro_leitura_002:"
                f"{codigo}:{ano}:"
                f"{type(exc).__name__}:{exc}"
            )

            continue

        pos_campo = posicao_canonica(
            metadados,
            "campo",
        )

        pos_estado = posicao_canonica(
            metadados,
            "estado",
        )

        pos_percentual = posicao_canonica(
            metadados,
            "percentual_participacao",
        )

        (
            pos_empresa,
            alias_empresa,
        ) = posicao_alias(
            metadados,
            ALIASES_EMPRESA,
        )

        (
            pos_bacia,
            alias_bacia,
        ) = posicao_alias(
            metadados,
            ALIASES_BACIA,
        )

        (
            pos_localizacao,
            alias_localizacao,
        ) = posicao_alias(
            metadados,
            ALIASES_LOCALIZACAO,
        )

        obrigatorias = {
            "campo": pos_campo,
            "estado": pos_estado,
            "empresa_participante": (
                pos_empresa
            ),
            "bacia_sedimentar": pos_bacia,
            "localizacao_terra_mar": (
                pos_localizacao
            ),
            "percentual_participacao": (
                pos_percentual
            ),
        }

        faltantes = [
            nome
            for nome, posicao
            in obrigatorias.items()
            if posicao is None
        ]

        if faltantes:
            erros.append(
                "campos_002_ausentes:"
                f"{codigo}:{ano}:"
                + "|".join(faltantes)
            )

            continue

        edicoes_002 += 1

        payloads_por_chave: dict[
            str,
            set[str],
        ] = defaultdict(set)

        contador_chaves = Counter()
        componentes_vazios = 0

        for numero_linha, row in enumerate(
            rows,
            start=2,
        ):
            empresa_original = valor_indice(
                row,
                pos_empresa,
            )

            empresa_sem_marcador = re.sub(
                r"(?:\s*[¹1])+$",
                "",
                empresa_original,
            ).strip()

            if (
                limpar(empresa_original)
                != limpar(empresa_sem_marcador)
            ):
                marcadores_empresa_removidos += 1

            chave_componentes = [
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_campo,
                    )
                ),
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_estado,
                    )
                ),
                normalizar_empresa_chave(
                    empresa_original
                ),
            ]

            if any(
                not componente
                for componente
                in chave_componentes
            ):
                componentes_vazios += 1

            chave_texto = "||".join(
                chave_componentes
            )

            chave_hash = hash_texto(
                chave_texto
            )

            payload_componentes = [
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_bacia,
                    )
                ),
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_localizacao,
                    )
                ),
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_percentual,
                    )
                ),
            ]

            payload_texto = "||".join(
                payload_componentes
            )

            contador_chaves[
                chave_hash
            ] += 1

            payloads_por_chave[
                chave_hash
            ].add(
                payload_texto
            )

            versoes_002[
                chave_hash
            ].append({
                "ano_edicao": ano,
                "codigo": codigo,
                "linha": str(
                    numero_linha
                ),
                "payload": payload_texto,
            })

        grupos_repetidos = sum(
            1
            for quantidade
            in contador_chaves.values()
            if quantidade > 1
        )

        grupos_exatos = sum(
            1
            for chave, quantidade
            in contador_chaves.items()
            if (
                quantidade > 1
                and len(
                    payloads_por_chave[
                        chave
                    ]
                )
                == 1
            )
        )

        grupos_substantivos = sum(
            1
            for chave, quantidade
            in contador_chaves.items()
            if (
                quantidade > 1
                and len(
                    payloads_por_chave[
                        chave
                    ]
                )
                > 1
            )
        )

        validacao_002.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_edicao": ano,
            "qtd_linhas_origem": str(
                len(rows)
            ),
            "alias_empresa_origem": (
                alias_empresa
            ),
            "alias_bacia_origem": (
                alias_bacia
            ),
            "alias_localizacao_origem": (
                alias_localizacao
            ),
            "chave_testada": (
                "campo|estado|empresa_participante"
            ),
            "qtd_chaves_unicas": str(
                len(contador_chaves)
            ),
            "qtd_grupos_repetidos": str(
                grupos_repetidos
            ),
            "qtd_grupos_duplicidade_exata": str(
                grupos_exatos
            ),
            "qtd_grupos_duplicidade_substantiva": str(
                grupos_substantivos
            ),
            "qtd_componentes_chave_vazios": str(
                componentes_vazios
            ),
            "fl_chave_aprovavel": (
                "1"
                if (
                    grupos_repetidos == 0
                    and componentes_vazios == 0
                )
                else "0"
            ),
        })

    revisoes_002 = []

    chaves_multiplas_edicoes = 0
    republicacoes_iguais = 0
    chaves_revisadas = 0
    max_edicoes_por_chave = 0

    for chave_hash, versoes in (
        versoes_002.items()
    ):
        anos = sorted({
            row[
                "ano_edicao"
            ]
            for row in versoes
        })

        max_edicoes_por_chave = max(
            max_edicoes_por_chave,
            len(anos),
        )

        if len(anos) <= 1:
            continue

        chaves_multiplas_edicoes += 1

        payloads = {
            row["payload"]
            for row in versoes
        }

        if len(payloads) == 1:
            republicacoes_iguais += 1
            classificacao = (
                "republicacao_sem_alteracao"
            )
        else:
            chaves_revisadas += 1
            classificacao = (
                "revisao_cadastral"
            )

        revisoes_002.append({
            "chave_negocio_hash": (
                chave_hash
            ),
            "anos_edicao": "|".join(
                anos
            ),
            "qtd_edicoes": str(
                len(anos)
            ),
            "qtd_payloads_distintos": str(
                len(payloads)
            ),
            "classificacao": (
                classificacao
            ),
        })

    # ---------------------------------------------------------------
    # Série 099 — unidade por observação
    # ---------------------------------------------------------------

    validacao_099 = []
    unidades_por_medida: dict[
        str,
        Counter[str],
    ] = defaultdict(Counter)

    edicoes_099 = 0
    observacoes_099 = 0
    unidades_vazias_099 = 0
    duplicidades_sem_unidade_099 = 0
    duplicidades_com_unidade_099 = 0

    for edicao in sorted(
        [
            row
            for row in edicoes_piloto
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            == SERIE_099
        ],
        key=lambda row: inteiro(
            row.get(
                "ano_anuario"
            )
        ),
    ):
        codigo = limpar(
            edicao.get(
                "codigo_recurso_refinado"
            )
        )

        ano_edicao = limpar(
            edicao.get(
                "ano_anuario"
            )
        )

        chave_edicao = (
            SERIE_099,
            codigo,
            ano_edicao,
        )

        metadados = (
            colunas_por_edicao.get(
                chave_edicao,
                [],
            )
        )

        try:
            _, rows = ler_fonte(edicao)

        except Exception as exc:
            erros.append(
                "erro_leitura_099:"
                f"{codigo}:{ano_edicao}:"
                f"{type(exc).__name__}:{exc}"
            )

            continue

        pos_produto = posicao_canonica(
            metadados,
            "produto_obtido",
        )

        pos_tipo = posicao_canonica(
            metadados,
            "tipo_produto_obtido",
        )

        pos_ano = posicao_canonica(
            metadados,
            "ano_observacao",
        )

        pos_quantidade = posicao_canonica(
            metadados,
            "quantidade_obtida",
        )

        pos_xisto = posicao_canonica(
            metadados,
            "xisto_bruto_processado",
        )

        (
            pos_unidade,
            alias_unidade,
        ) = posicao_alias(
            metadados,
            ALIASES_UNIDADE,
        )

        obrigatorias = {
            "produto_obtido": pos_produto,
            "tipo_produto_obtido": pos_tipo,
            "ano_observacao": pos_ano,
            "quantidade_obtida": (
                pos_quantidade
            ),
            "xisto_bruto_processado": (
                pos_xisto
            ),
            "unidade_medida": pos_unidade,
        }

        faltantes = [
            nome
            for nome, posicao
            in obrigatorias.items()
            if posicao is None
        ]

        if faltantes:
            erros.append(
                "campos_099_ausentes:"
                f"{codigo}:{ano_edicao}:"
                + "|".join(faltantes)
            )

            continue

        edicoes_099 += 1

        contador_sem_unidade = Counter()
        contador_com_unidade = Counter()
        unidades_vazias_edicao = 0
        observacoes_edicao = 0

        for row in rows:
            dimensoes = [
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_produto,
                    )
                ),
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_tipo,
                    )
                ),
                normalizar_valor(
                    valor_indice(
                        row,
                        pos_ano,
                    )
                ),
            ]

            unidade = normalizar_valor(
                valor_indice(
                    row,
                    pos_unidade,
                )
            )

            for medida, posicao in [
                (
                    "quantidade_obtida",
                    pos_quantidade,
                ),
                (
                    "xisto_bruto_processado",
                    pos_xisto,
                ),
            ]:
                valor = valor_indice(
                    row,
                    posicao,
                )

                if not valor:
                    continue

                observacoes_edicao += 1

                if not unidade:
                    unidades_vazias_edicao += 1

                unidades_por_medida[
                    medida
                ][unidade] += 1

                chave_sem_unidade = (
                    "||".join(
                        dimensoes
                        + [medida]
                    )
                )

                chave_com_unidade = (
                    "||".join(
                        dimensoes
                        + [
                            medida,
                            unidade,
                        ]
                    )
                )

                contador_sem_unidade[
                    hash_texto(
                        chave_sem_unidade
                    )
                ] += 1

                contador_com_unidade[
                    hash_texto(
                        chave_com_unidade
                    )
                ] += 1

        (
            grupos_sem_unidade,
            _,
        ) = duplicidades_contador(
            contador_sem_unidade
        )

        (
            grupos_com_unidade,
            _,
        ) = duplicidades_contador(
            contador_com_unidade
        )

        observacoes_099 += (
            observacoes_edicao
        )

        unidades_vazias_099 += (
            unidades_vazias_edicao
        )

        duplicidades_sem_unidade_099 += (
            grupos_sem_unidade
        )

        duplicidades_com_unidade_099 += (
            grupos_com_unidade
        )

        validacao_099.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_edicao": ano_edicao,
            "alias_unidade_origem": (
                alias_unidade
            ),
            "qtd_linhas_origem": str(
                len(rows)
            ),
            "qtd_observacoes_logicas": str(
                observacoes_edicao
            ),
            "qtd_unidades_vazias": str(
                unidades_vazias_edicao
            ),
            "qtd_grupos_duplicados_sem_unidade_na_chave": str(
                grupos_sem_unidade
            ),
            "qtd_grupos_duplicados_com_unidade_na_chave": str(
                grupos_com_unidade
            ),
            "papel_recomendado_unidade": (
                "atributo_da_observacao"
            ),
        })

    for medida, unidades in sorted(
        unidades_por_medida.items()
    ):
        validacao_099.append({
            "codigo_recurso_refinado": (
                "CONSOLIDADO"
            ),
            "ano_edicao": "",
            "alias_unidade_origem": (
                "unidade_medida"
            ),
            "qtd_linhas_origem": "",
            "qtd_observacoes_logicas": str(
                sum(unidades.values())
            ),
            "qtd_unidades_vazias": str(
                unidades.get("", 0)
            ),
            "qtd_grupos_duplicados_sem_unidade_na_chave": "",
            "qtd_grupos_duplicados_com_unidade_na_chave": "",
            "papel_recomendado_unidade": (
                medida
                + ":"
                + json.dumps(
                    dict(
                        sorted(
                            unidades.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
        })

    if duplicidades_sem_unidade_099 == 0:
        chave_099 = (
            "produto_obtido|tipo_produto_obtido|"
            "ano_observacao|medida_codigo"
        )

        regra_unidade_099 = (
            "unidade_medida_como_atributo_da_observacao"
        )

    elif duplicidades_com_unidade_099 == 0:
        chave_099 = (
            "produto_obtido|tipo_produto_obtido|"
            "ano_observacao|medida_codigo|unidade_medida"
        )

        regra_unidade_099 = (
            "unidade_medida_integrante_da_chave"
        )

    else:
        chave_099 = (
            "CHAVE_NAO_APROVADA"
        )

        regra_unidade_099 = (
            "requer_nova_investigacao"
        )

    # ---------------------------------------------------------------
    # Decisões finais
    # ---------------------------------------------------------------

    decisoes = [
        {
            "id_serie_semantica": SERIE_086,
            "tipo_decisao": "chave_negocio",
            "origem_ou_alias": (
                "campo|ano_observacao|medida_codigo"
            ),
            "destino_canonico": (
                "campo|ano_observacao|medida_codigo"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Quatro edicoes sem duplicidades internas."
            ),
        },
        {
            "id_serie_semantica": SERIE_086,
            "tipo_decisao": "medida",
            "origem_ou_alias": (
                "obrigacao_investimentos_pd_i"
            ),
            "destino_canonico": (
                "obrigacao_investimentos_pdi"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Padronizacao nominal sem alterar o conceito."
            ),
        },
        {
            "id_serie_semantica": SERIE_099,
            "tipo_decisao": "coluna",
            "origem_ou_alias": (
                "UNIDADE DE MEDIDA"
            ),
            "destino_canonico": (
                "unidade_medida"
            ),
            "decisao_final": (
                "aprovar_como_atributo_de_observacao"
            ),
            "justificativa": (
                "A unidade acompanha os valores produzidos "
                "pelo despivotamento das medidas."
            ),
        },
        {
            "id_serie_semantica": SERIE_099,
            "tipo_decisao": "chave_negocio",
            "origem_ou_alias": (
                "chave_candidata_anterior"
            ),
            "destino_canonico": (
                chave_099
            ),
            "decisao_final": (
                "aprovar"
                if chave_099
                != "CHAVE_NAO_APROVADA"
                else "revisar"
            ),
            "justificativa": (
                regra_unidade_099
            ),
        },
        {
            "id_serie_semantica": SERIE_090,
            "tipo_decisao": "chave_negocio",
            "origem_ou_alias": (
                "origem|refinaria_uf|medida_codigo"
            ),
            "destino_canonico": (
                "origem|refinaria_uf|medida_codigo"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Quatro edicoes sem duplicidades internas."
            ),
        },
        {
            "id_serie_semantica": SERIE_002,
            "tipo_decisao": "alias_dimensao",
            "origem_ou_alias": (
                "BACIAS SEDIMENTARES|"
                "BaciaSedimentar|"
                "BACIA SEDIMENTAR"
            ),
            "destino_canonico": (
                "bacia_sedimentar"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Variacoes editoriais do mesmo conceito."
            ),
        },
        {
            "id_serie_semantica": SERIE_002,
            "tipo_decisao": "alias_dimensao",
            "origem_ou_alias": (
                "CONCESSIONÁRIOS|"
                "CONCESSIONÁRIO|"
                "CONTRATADOS"
            ),
            "destino_canonico": (
                "empresa_participante"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Nome neutro para a entidade participante; "
                "o papel original sera preservado na linhagem."
            ),
        },
        {
            "id_serie_semantica": SERIE_002,
            "tipo_decisao": "campo_linhagem",
            "origem_ou_alias": (
                "nome_original_da_coluna_da_empresa"
            ),
            "destino_canonico": (
                "papel_empresa_fonte"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Preserva a terminologia concessionario "
                "ou contratado publicada em cada edicao."
            ),
        },
        {
            "id_serie_semantica": SERIE_002,
            "tipo_decisao": "alias_dimensao",
            "origem_ou_alias": (
                "TERRA/MAR|LOCALIZAÇÃ|LOCALIZAÇÃO"
            ),
            "destino_canonico": (
                "localizacao_terra_mar"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "Variacoes editoriais da classificacao "
                "Terra ou Mar."
            ),
        },
        {
            "id_serie_semantica": SERIE_002,
            "tipo_decisao": "chave_negocio",
            "origem_ou_alias": (
                "campo|estado"
            ),
            "destino_canonico": (
                "campo|estado|empresa_participante"
            ),
            "decisao_final": (
                "aprovar"
                if all(
                    row[
                        "fl_chave_aprovavel"
                    ]
                    == "1"
                    for row in validacao_002
                )
                and len(validacao_002) == 8
                else "revisar"
            ),
            "justificativa": (
                "A empresa participante resolve os 110 "
                "agrupamentos substantivos da chave anterior."
            ),
        },
        {
            "id_serie_semantica": SERIE_002,
            "tipo_decisao": "normalizacao_identidade",
            "origem_ou_alias": (
                "marcador_terminal_1_ou_¹"
            ),
            "destino_canonico": (
                "remover_apenas_na_chave_normalizada"
            ),
            "decisao_final": "aprovar",
            "justificativa": (
                "O valor original permanece preservado; "
                "somente marcadores finais de nota deixam "
                "de participar da identidade."
            ),
        },
    ]

    for row in decisoes:
        row[
            "status_decisao"
        ] = (
            "decisao_final_registrada"
        )

    # ---------------------------------------------------------------
    # Especificações finais
    # ---------------------------------------------------------------

    chave_002_aprovada = (
        len(validacao_002) == 8
        and all(
            row[
                "fl_chave_aprovavel"
            ]
            == "1"
            for row in validacao_002
        )
    )

    chave_099_aprovada = (
        chave_099
        != "CHAVE_NAO_APROVADA"
        and unidades_vazias_099 == 0
    )

    especificacoes_finais = [
        {
            "ordem_execucao": "1",
            "id_serie_semantica": SERIE_086,
            "id_modelo_fisico": (
                "observacao_longa_versionada"
            ),
            "dimensoes_finais": "campo",
            "campo_tempo": "ano_observacao",
            "medidas_finais": (
                "obrigacao_investimentos_pdi"
            ),
            "campo_unidade": (
                "unidade_medida_quando_disponivel"
            ),
            "chave_negocio_final": (
                "campo|ano_observacao|medida_codigo"
            ),
            "regra_versionamento": (
                "maior_ano_edicao_por_chave_negocio"
            ),
            "status_especificacao": (
                "aprovada_para_materializacao_piloto"
                if duplicidades_anteriores[
                    SERIE_086
                ]
                == 0
                else "revisar"
            ),
        },
        {
            "ordem_execucao": "2",
            "id_serie_semantica": SERIE_099,
            "id_modelo_fisico": (
                "observacao_longa_versionada"
            ),
            "dimensoes_finais": (
                "produto_obtido|tipo_produto_obtido"
            ),
            "campo_tempo": "ano_observacao",
            "medidas_finais": (
                "quantidade_obtida|"
                "xisto_bruto_processado"
            ),
            "campo_unidade": (
                "unidade_medida"
            ),
            "chave_negocio_final": (
                chave_099
            ),
            "regra_versionamento": (
                "maior_ano_edicao_por_chave_negocio"
            ),
            "status_especificacao": (
                "aprovada_para_materializacao_piloto"
                if chave_099_aprovada
                else "revisar"
            ),
        },
        {
            "ordem_execucao": "3",
            "id_serie_semantica": SERIE_090,
            "id_modelo_fisico": (
                "snapshot_tabular_versionado"
            ),
            "dimensoes_finais": (
                "origem|refinaria_uf"
            ),
            "campo_tempo": "",
            "medidas_finais": (
                "volume_carga_processada"
            ),
            "campo_unidade": (
                "unidade_medida_quando_disponivel"
            ),
            "chave_negocio_final": (
                "origem|refinaria_uf|medida_codigo"
            ),
            "regra_versionamento": (
                "maior_ano_edicao_por_chave_negocio"
            ),
            "status_especificacao": (
                "aprovada_para_materializacao_piloto"
                if duplicidades_anteriores[
                    SERIE_090
                ]
                == 0
                else "revisar"
            ),
        },
        {
            "ordem_execucao": "4",
            "id_serie_semantica": SERIE_002,
            "id_modelo_fisico": (
                "cadastro_versionado"
            ),
            "dimensoes_finais": (
                "campo|estado|empresa_participante|"
                "bacia_sedimentar|localizacao_terra_mar"
            ),
            "campo_tempo": "",
            "medidas_finais": (
                "percentual_participacao"
            ),
            "campo_unidade": "percentual",
            "chave_negocio_final": (
                "campo|estado|empresa_participante"
            ),
            "regra_versionamento": (
                "maior_ano_edicao_por_chave_negocio"
            ),
            "status_especificacao": (
                "aprovada_para_materializacao_piloto"
                if chave_002_aprovada
                else "revisar"
            ),
        },
    ]

    # ---------------------------------------------------------------
    # Escrita
    # ---------------------------------------------------------------

    campos_decisoes = [
        "id_serie_semantica",
        "tipo_decisao",
        "origem_ou_alias",
        "destino_canonico",
        "decisao_final",
        "justificativa",
        "status_decisao",
    ]

    campos_validacao_002 = [
        "codigo_recurso_refinado",
        "ano_edicao",
        "qtd_linhas_origem",
        "alias_empresa_origem",
        "alias_bacia_origem",
        "alias_localizacao_origem",
        "chave_testada",
        "qtd_chaves_unicas",
        "qtd_grupos_repetidos",
        "qtd_grupos_duplicidade_exata",
        "qtd_grupos_duplicidade_substantiva",
        "qtd_componentes_chave_vazios",
        "fl_chave_aprovavel",
    ]

    campos_revisoes_002 = [
        "chave_negocio_hash",
        "anos_edicao",
        "qtd_edicoes",
        "qtd_payloads_distintos",
        "classificacao",
    ]

    campos_validacao_099 = [
        "codigo_recurso_refinado",
        "ano_edicao",
        "alias_unidade_origem",
        "qtd_linhas_origem",
        "qtd_observacoes_logicas",
        "qtd_unidades_vazias",
        "qtd_grupos_duplicados_sem_unidade_na_chave",
        "qtd_grupos_duplicados_com_unidade_na_chave",
        "papel_recomendado_unidade",
    ]

    campos_especificacoes = [
        "ordem_execucao",
        "id_serie_semantica",
        "id_modelo_fisico",
        "dimensoes_finais",
        "campo_tempo",
        "medidas_finais",
        "campo_unidade",
        "chave_negocio_final",
        "regra_versionamento",
        "status_especificacao",
    ]

    escrever_csv_atomico(
        ARQ_DECISOES,
        decisoes,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_VALIDACAO_002,
        validacao_002,
        campos_validacao_002,
    )

    escrever_csv_atomico(
        ARQ_REVISOES_002,
        revisoes_002,
        campos_revisoes_002,
    )

    escrever_csv_atomico(
        ARQ_VALIDACAO_099,
        validacao_099,
        campos_validacao_099,
    )

    escrever_csv_atomico(
        ARQ_ESPECIFICACOES_FINAIS,
        especificacoes_finais,
        campos_especificacoes,
    )

    # ---------------------------------------------------------------
    # QA
    # ---------------------------------------------------------------

    total_grupos_002 = sum(
        inteiro(
            row[
                "qtd_grupos_repetidos"
            ]
        )
        for row in validacao_002
    )

    total_substantivos_002 = sum(
        inteiro(
            row[
                "qtd_grupos_duplicidade_substantiva"
            ]
        )
        for row in validacao_002
    )

    total_exatos_002 = sum(
        inteiro(
            row[
                "qtd_grupos_duplicidade_exata"
            ]
        )
        for row in validacao_002
    )

    qtd_especificacoes_aprovadas = sum(
        1
        for row in especificacoes_finais
        if row[
            "status_especificacao"
        ]
        == "aprovada_para_materializacao_piloto"
    )

    criterios = {
        "curadoria_dirigida_aprovada": (
            status_curadoria
            == STATUS_CURADORIA_ESPERADO
        ),
        "20_edicoes_piloto_disponiveis": (
            len(edicoes_piloto) == 20
        ),
        "series_086_e_090_sem_duplicidades": (
            duplicidades_anteriores[
                SERIE_086
            ]
            == 0
            and duplicidades_anteriores[
                SERIE_090
            ]
            == 0
        ),
        "8_edicoes_002_validadas": (
            edicoes_002 == 8
            and len(validacao_002) == 8
        ),
        "nova_chave_002_sem_repeticoes": (
            total_grupos_002 == 0
        ),
        "nova_chave_002_sem_duplicidades_substantivas": (
            total_substantivos_002 == 0
        ),
        "nova_chave_002_sem_duplicidades_exatas": (
            total_exatos_002 == 0
        ),
        "nova_chave_002_sem_componentes_vazios": (
            all(
                inteiro(
                    row[
                        "qtd_componentes_chave_vazios"
                    ]
                )
                == 0
                for row in validacao_002
            )
        ),
        "4_edicoes_099_validadas": (
            edicoes_099 == 4
        ),
        "unidades_099_sem_vazios": (
            unidades_vazias_099 == 0
        ),
        "chave_099_aprovada": (
            chave_099_aprovada
        ),
        "4_especificacoes_aprovadas": (
            qtd_especificacoes_aprovadas
            == 4
        ),
        "nenhum_csv_transformado": True,
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_ESPECIFICACOES_DOS_PILOTOS_"
        "PARA_MATERIALIZACAO_CONTROLADA_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_ESPECIFICACOES_DOS_PILOTOS_SECAO_02"
    )

    resumo = [{
        "qtd_decisoes_registradas": str(
            len(decisoes)
        ),
        "qtd_especificacoes_finais": str(
            len(especificacoes_finais)
        ),
        "qtd_especificacoes_aprovadas": str(
            qtd_especificacoes_aprovadas
        ),
        "qtd_edicoes_002_validadas": str(
            edicoes_002
        ),
        "qtd_grupos_repetidos_nova_chave_002": str(
            total_grupos_002
        ),
        "qtd_duplicidades_substantivas_nova_chave_002": str(
            total_substantivos_002
        ),
        "qtd_duplicidades_exatas_nova_chave_002": str(
            total_exatos_002
        ),
        "qtd_marcadores_empresa_removidos_na_chave": str(
            marcadores_empresa_removidos
        ),
        "qtd_chaves_002_multiplas_edicoes": str(
            chaves_multiplas_edicoes
        ),
        "qtd_republicacoes_002_sem_alteracao": str(
            republicacoes_iguais
        ),
        "qtd_revisoes_cadastrais_002": str(
            chaves_revisadas
        ),
        "qtd_edicoes_099_validadas": str(
            edicoes_099
        ),
        "qtd_observacoes_099": str(
            observacoes_099
        ),
        "qtd_unidades_099_vazias": str(
            unidades_vazias_099
        ),
        "chave_final_099": (
            chave_099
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

    linhas_qa = [
        "# Aprovação das Especificações dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Série 002",
        "",
        (
            "- Chave testada: "
            "`campo|estado|empresa_participante`"
        ),
        (
            f"- Edições validadas: "
            f"{edicoes_002}/8"
        ),
        (
            f"- Grupos repetidos após refinamento: "
            f"{total_grupos_002}"
        ),
        (
            f"- Duplicidades substantivas: "
            f"{total_substantivos_002}"
        ),
        (
            f"- Duplicidades exatas: "
            f"{total_exatos_002}"
        ),
        (
            f"- Marcadores de nota removidos somente "
            f"da chave: {marcadores_empresa_removidos}"
        ),
        (
            f"- Chaves presentes em múltiplas edições: "
            f"{chaves_multiplas_edicoes}"
        ),
        (
            f"- Republicações sem alteração: "
            f"{republicacoes_iguais}"
        ),
        (
            f"- Revisões cadastrais: "
            f"{chaves_revisadas}"
        ),
        "",
        "## Série 099",
        "",
        (
            f"- Edições validadas: "
            f"{edicoes_099}/4"
        ),
        (
            f"- Observações lógicas: "
            f"{observacoes_099}"
        ),
        (
            f"- Unidades vazias: "
            f"{unidades_vazias_099}"
        ),
        (
            f"- Duplicidades sem unidade na chave: "
            f"{duplicidades_sem_unidade_099}"
        ),
        (
            f"- Duplicidades com unidade na chave: "
            f"{duplicidades_com_unidade_099}"
        ),
        (
            f"- Chave final: `{chave_099}`"
        ),
        (
            f"- Regra da unidade: "
            f"{regra_unidade_099}"
        ),
        "",
        "## Especificações",
        "",
    ]

    for row in especificacoes_finais:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Modelo: "
                f"{row['id_modelo_fisico']}"
            ),
            (
                f"- Dimensões: "
                f"{row['dimensoes_finais']}"
            ),
            (
                f"- Medidas: "
                f"{row['medidas_finais']}"
            ),
            (
                f"- Chave: "
                f"{row['chave_negocio_final']}"
            ),
            (
                f"- Status: "
                f"{row['status_especificacao']}"
            ),
            "",
        ])

    linhas_qa.extend([
        "## Critérios",
        "",
    ])

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros técnicos",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:200]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas_qa),
    )

    linhas_decisao = [
        "# Especificações Finais dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Decisões",
        "",
        (
            "- A série 002 passa a utilizar "
            "`campo|estado|empresa_participante`."
        ),
        (
            "- Concessionário, concessionários e contratados "
            "são harmonizados como `empresa_participante`."
        ),
        (
            "- O papel publicado pela fonte permanece em "
            "`papel_empresa_fonte`."
        ),
        (
            "- Bacia sedimentar e localização Terra/Mar "
            "permanecem como dimensões descritivas."
        ),
        (
            "- Marcadores terminais de nota são removidos "
            "somente da chave normalizada."
        ),
        (
            "- A unidade da série 099 acompanha cada observação."
        ),
        (
            "- Todas as versões publicadas serão preservadas."
        ),
        (
            "- A versão corrente será derivada pela maior "
            "`ano_edicao` de cada chave de negócio."
        ),
        "",
    ]

    escrever_texto_lf(
        ARQ_DECISAO_MD,
        "\n".join(linhas_decisao),
    )

    relatorio = [
        "BLOCO 02H-F-E — VALIDAÇÃO DAS ESPECIFICAÇÕES DOS PILOTOS",
        "=" * 108,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Decisões registradas: {len(decisoes)}",
        (
            f"Especificações aprovadas: "
            f"{qtd_especificacoes_aprovadas}/4"
        ),
        f"Erros: {len(erros)}",
        "",
        "SÉRIE 002 — NOVA CHAVE",
        "=" * 108,
    ]

    for row in validacao_002:
        relatorio.append(
            " | ".join([
                (
                    row[
                        "codigo_recurso_refinado"
                    ]
                    + "/"
                    + row[
                        "ano_edicao"
                    ]
                ),
                (
                    "linhas="
                    + row[
                        "qtd_linhas_origem"
                    ]
                ),
                (
                    "chaves="
                    + row[
                        "qtd_chaves_unicas"
                    ]
                ),
                (
                    "repetidos="
                    + row[
                        "qtd_grupos_repetidos"
                    ]
                ),
                (
                    "exatos="
                    + row[
                        "qtd_grupos_duplicidade_exata"
                    ]
                ),
                (
                    "substantivos="
                    + row[
                        "qtd_grupos_duplicidade_substantiva"
                    ]
                ),
                (
                    "vazios="
                    + row[
                        "qtd_componentes_chave_vazios"
                    ]
                ),
                (
                    "aprovavel="
                    + row[
                        "fl_chave_aprovavel"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "SÉRIE 099 — UNIDADES",
        "=" * 108,
    ])

    for row in validacao_099:
        relatorio.append(
            " | ".join([
                row[
                    "codigo_recurso_refinado"
                ],
                row[
                    "ano_edicao"
                ],
                (
                    "observacoes="
                    + row[
                        "qtd_observacoes_logicas"
                    ]
                ),
                (
                    "unidades_vazias="
                    + row[
                        "qtd_unidades_vazias"
                    ]
                ),
                row[
                    "papel_recomendado_unidade"
                ],
            ])
        )

    relatorio.extend([
        "",
        "ESPECIFICAÇÕES FINAIS",
        "=" * 108,
    ])

    for row in especificacoes_finais:
        relatorio.extend([
            "",
            (
                f"{row['ordem_execucao']} | "
                f"{row['id_serie_semantica']}"
            ),
            (
                f"  modelo="
                f"{row['id_modelo_fisico']}"
            ),
            (
                f"  dimensões="
                f"{row['dimensoes_finais']}"
            ),
            (
                f"  medidas="
                f"{row['medidas_finais']}"
            ),
            (
                f"  unidade="
                f"{row['campo_unidade']}"
            ),
            (
                f"  chave="
                f"{row['chave_negocio_final']}"
            ),
            (
                f"  status="
                f"{row['status_especificacao']}"
            ),
        ])

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 108,
        ])

        relatorio.extend(erros)

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(relatorio)
        + "\n",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"decisoes={len(decisoes)} | "
            f"especificacoes="
            f"{qtd_especificacoes_aprovadas}/4 | "
            f"edicoes002={edicoes_002} | "
            f"repetidos002={total_grupos_002} | "
            f"revisoes002={chaves_revisadas} | "
            f"edicoes099={edicoes_099} | "
            f"unidades_vazias099={unidades_vazias_099} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Validacao das especificacoes processada."
    )
    print(
        f"[OK] Decisoes: {len(decisoes)}"
    )
    print(
        f"[OK] Especificacoes aprovadas: "
        f"{qtd_especificacoes_aprovadas}/4"
    )
    print(
        f"[OK] Edicoes 002: {edicoes_002}/8"
    )
    print(
        f"[OK] Repeticoes nova chave 002: "
        f"{total_grupos_002}"
    )
    print(
        f"[OK] Revisoes recalculadas 002: "
        f"{chaves_revisadas}"
    )
    print(
        f"[OK] Edicoes 099: {edicoes_099}/4"
    )
    print(
        f"[OK] Unidades vazias 099: "
        f"{unidades_vazias_099}"
    )
    print(
        f"[OK] Chave final 099: "
        f"{chave_099}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Decisoes: {ARQ_DECISOES}"
    )
    print(
        f"[OK] Especificacoes: "
        f"{ARQ_ESPECIFICACOES_FINAIS}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
