from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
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

CATALOGO_DIR = (
    DATASET_DIR
    / "catalogo"
)

PILOTOS_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
)

V01_DIR = (
    PILOTOS_DIR
    / "piloto_secao_02_v0.1.0"
)

V02_DIR = (
    PILOTOS_DIR
    / "piloto_secao_02_v0.2.0"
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

LOG_DIR = (
    APP_DIR
    / "logs"
)

ARQ_RESUMO_J = (
    CATALOGO_DIR
    / "anp_anuario_resumo_materializacao_piloto_v0_2_0_secao_02.csv"
)

ARQ_COMPARACAO_ESTRUTURAL = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_estrutural_v01_v02_pilotos_secao_02.csv"
)

ARQ_COMPARACAO_CAMPOS = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_campos_v01_v02_pilotos_secao_02.csv"
)

ARQ_VALIDACAO_ALIASES = (
    CATALOGO_DIR
    / "anp_anuario_validacao_aplicacao_aliases_v02_pilotos_secao_02.csv"
)

ARQ_AUDITORIA_PERCENTUAIS = (
    CATALOGO_DIR
    / "anp_anuario_auditoria_somas_percentuais_serie_002_secao_02.csv"
)

ARQ_REVISOES_002 = (
    CATALOGO_DIR
    / "anp_anuario_revisoes_reais_serie_002_v02_secao_02.csv"
)

ARQ_COMPARACAO_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_series_v01_v02_pilotos_secao_02.csv"
)

ARQ_RESUMO_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_resumo_validacao_final_piloto_v02_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_validacao_final_piloto_v02_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_k_validacao_final_piloto_v02_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_k_validacao_final_piloto_v02_secao_02.log"
)

STATUS_J_ESPERADO = (
    "APROVADO_MATERIALIZACAO_PILOTO_V0_2_0_"
    "PARA_VALIDACAO_FINAL_SECAO_02"
)

STATUS_APROVADO = (
    "APROVADO_VALIDACAO_COMPARATIVA_V0_1_0_V0_2_0_"
    "PARA_CURADORIA_FINAL_DO_PILOTO_SECAO_02"
)

STATUS_REPROVADO = (
    "REPROVADO_VALIDACAO_COMPARATIVA_"
    "V0_1_0_V0_2_0_SECAO_02"
)

SERIE_086 = "serie_semantica_secao_02_086"
SERIE_099 = "serie_semantica_secao_02_099"
SERIE_090 = "serie_semantica_secao_02_090"
SERIE_002 = "serie_semantica_secao_02_002"

SERIES = [
    SERIE_086,
    SERIE_099,
    SERIE_090,
    SERIE_002,
]

ESPERADO_SERIES = {
    SERIE_086: {
        "historico": 1580,
        "corrente_v01": 523,
        "corrente_v02": 523,
        "chaves_v01": 523,
        "chaves_v02": 523,
        "republicacoes_v02": 168,
        "revisoes_v02": 275,
    },
    SERIE_099: {
        "historico": 400,
        "corrente_v01": 184,
        "corrente_v02": 130,
        "chaves_v01": 184,
        "chaves_v02": 130,
        "republicacoes_v02": 86,
        "revisoes_v02": 24,
    },
    SERIE_090: {
        "historico": 210,
        "corrente_v01": 176,
        "corrente_v02": 161,
        "chaves_v01": 176,
        "chaves_v02": 161,
        "republicacoes_v02": 3,
        "revisoes_v02": 16,
    },
    SERIE_002: {
        "historico": 658,
        "corrente_v01": 286,
        "corrente_v02": 241,
        "chaves_v01": 286,
        "chaves_v02": 241,
        "republicacoes_v02": 141,
        "revisoes_v02": 20,
    },
}

ARTEFATOS = {
    "observacoes": {
        "historico": "observacoes_versionadas_piloto.csv",
        "corrente": "observacoes_correntes_piloto.csv",
        "localizador": [
            "id_serie_semantica",
            "arquivo_relativo",
            "linha_origem",
            "medida_codigo",
        ],
        "somente_v01": {
            "fl_unidade_identificada",
        },
        "somente_v02": {
            "versao_materializacao",
            "versao_politica_normalizacao",
            "dimensao_1_valor_canonico",
            "dimensao_1_id_alias_aplicado",
            "dimensao_2_valor_canonico",
            "dimensao_2_id_alias_aplicado",
            "status_unidade",
        },
        "diferencas_esperadas": {
            "versao_modelo_transformacao": 1980,
            "chave_negocio_hash": 140,
            "chave_versao_hash": 140,
            "dimensao_1_valor_normalizado": 140,
            "fl_versao_corrente": 54,
        },
    },
    "snapshots": {
        "historico": "snapshots_versionados_piloto.csv",
        "corrente": "snapshots_correntes_piloto.csv",
        "localizador": [
            "id_serie_semantica",
            "arquivo_relativo",
            "linha_origem",
            "medida_codigo",
        ],
        "somente_v01": {
            "fl_unidade_identificada",
        },
        "somente_v02": {
            "versao_materializacao",
            "versao_politica_normalizacao",
            "origem_canonica",
            "origem_id_alias_aplicado",
            "refinaria_uf_canonica",
            "refinaria_uf_id_alias_aplicado",
            "status_unidade",
        },
        "diferencas_esperadas": {
            "versao_modelo_transformacao": 210,
            "chave_negocio_hash": 17,
            "chave_versao_hash": 17,
            "origem_normalizada": 17,
            "fl_versao_corrente": 15,
        },
    },
    "cadastros": {
        "historico": "cadastros_versionados_piloto.csv",
        "corrente": "cadastros_correntes_piloto.csv",
        "localizador": [
            "id_serie_semantica",
            "arquivo_relativo",
            "linha_origem",
        ],
        "somente_v01": {
            "alias_empresa_normalizado",
        },
        "somente_v02": {
            "versao_materializacao",
            "versao_politica_normalizacao",
            "campo_canonico",
            "campo_id_alias_aplicado",
            "estado_canonico",
            "estado_id_alias_aplicado",
            "empresa_participante_canonica",
            "empresa_id_alias_aplicado",
            "alias_empresa_coluna_normalizado",
            "percentual_participacao_numerico_origem",
            "regime_escala_origem",
            "fator_conversao_ponto_percentual",
            "unidade_medida_origem_interpretada",
            "id_regra_percentual",
        },
        "diferencas_esperadas": {
            "versao_modelo_transformacao": 658,
            "chave_negocio_hash": 229,
            "chave_versao_hash": 229,
            "campo_normalizado": 228,
            "empresa_participante_normalizada": 1,
            "percentual_participacao_numerico": 370,
            "unidade_medida": 658,
            "fl_versao_corrente": 45,
        },
    },
}

ALIAS_TARGETS = [
    {
        "tipo": "observacoes",
        "alvo": "dimensao_1",
        "campo_original": "dimensao_1_valor_original",
        "campo_canonico": "dimensao_1_valor_canonico",
        "campo_id": "dimensao_1_id_alias_aplicado",
        "esperado": 140,
    },
    {
        "tipo": "observacoes",
        "alvo": "dimensao_2",
        "campo_original": "dimensao_2_valor_original",
        "campo_canonico": "dimensao_2_valor_canonico",
        "campo_id": "dimensao_2_id_alias_aplicado",
        "esperado": 0,
    },
    {
        "tipo": "snapshots",
        "alvo": "origem",
        "campo_original": "origem_original",
        "campo_canonico": "origem_canonica",
        "campo_id": "origem_id_alias_aplicado",
        "esperado": 17,
    },
    {
        "tipo": "snapshots",
        "alvo": "refinaria_uf",
        "campo_original": "refinaria_uf_original",
        "campo_canonico": "refinaria_uf_canonica",
        "campo_id": "refinaria_uf_id_alias_aplicado",
        "esperado": 0,
    },
    {
        "tipo": "cadastros",
        "alvo": "campo",
        "campo_original": "campo_original",
        "campo_canonico": "campo_canonico",
        "campo_id": "campo_id_alias_aplicado",
        "esperado": 228,
    },
    {
        "tipo": "cadastros",
        "alvo": "estado",
        "campo_original": "estado_original",
        "campo_canonico": "estado_canonico",
        "campo_id": "estado_id_alias_aplicado",
        "esperado": 0,
    },
    {
        "tipo": "cadastros",
        "alvo": "empresa",
        "campo_original": "empresa_participante_original",
        "campo_canonico": "empresa_participante_canonica",
        "campo_id": "empresa_id_alias_aplicado",
        "esperado": 467,
    },
]

csv.field_size_limit(
    100 * 1024 * 1024
)


def agora_utc() -> str:
    return (
        datetime.now(
            timezone.utc
        )
        .replace(
            microsecond=0
        )
        .isoformat()
    )


def limpar(
    valor: Any,
) -> str:
    if valor is None:
        return ""

    return (
        str(valor)
        .replace(
            "\xa0",
            " ",
        )
        .strip()
    )


def inteiro(
    valor: Any,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


def decimal_ou_none(
    valor: Any,
) -> Decimal | None:
    texto = limpar(
        valor
    )

    if not texto:
        return None

    texto = texto.replace(
        ",",
        ".",
    )

    try:
        return Decimal(
            texto
        )

    except InvalidOperation:
        return None


def numero_texto(
    valor: Decimal,
) -> str:
    return format(
        valor.normalize(),
        "f",
    )


def ler_csv(
    caminho: Path,
) -> tuple[
    list[str],
    list[dict[str, str]],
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

        campos = list(
            reader.fieldnames
            or []
        )

        registros = list(
            reader
        )

    return campos, registros


def escrever_csv(
    caminho: Path,
    registros: list[dict[str, Any]],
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


def escrever_texto(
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

    with temporario.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            conteudo
        )

    temporario.replace(
        caminho
    )


def hash_arquivo(
    caminho: Path,
) -> str:
    digest = hashlib.sha256()

    with caminho.open(
        "rb"
    ) as arquivo:
        for bloco in iter(
            lambda: arquivo.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(
                bloco
            )

    return digest.hexdigest()


def hashes_diretorio(
    diretorio: Path,
) -> dict[str, str]:
    return {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho
        in diretorio.iterdir()
        if caminho.is_file()
    }


def validar_sha256(
    diretorio: Path,
) -> tuple[int, int]:
    arquivo_hashes = (
        diretorio
        / "SHA256SUMS.txt"
    )

    linhas = [
        linha.strip()
        for linha
        in arquivo_hashes.read_text(
            encoding="utf-8"
        ).splitlines()
        if linha.strip()
    ]

    invalidos = 0

    for linha in linhas:
        partes = linha.split(
            "  ",
            1,
        )

        if len(partes) != 2:
            invalidos += 1
            continue

        esperado, nome = partes

        caminho = (
            diretorio
            / nome
        )

        if not caminho.exists():
            invalidos += 1
            continue

        encontrado = hash_arquivo(
            caminho
        )

        if encontrado != esperado:
            invalidos += 1

    return len(linhas), invalidos


def chave_localizadora(
    row: dict[str, str],
    campos: list[str],
) -> tuple[str, ...]:
    return tuple(
        limpar(
            row.get(campo)
        )
        for campo in campos
    )


def indexar(
    rows: list[dict[str, str]],
    campos: list[str],
) -> tuple[
    dict[
        tuple[str, ...],
        dict[str, str],
    ],
    int,
]:
    indice: dict[
        tuple[str, ...],
        dict[str, str],
    ] = {}

    duplicados = 0

    for row in rows:
        chave = chave_localizadora(
            row,
            campos,
        )

        if chave in indice:
            duplicados += 1
        else:
            indice[chave] = row

    return indice, duplicados


def resumo_versionamento(
    registros: list[dict[str, str]],
) -> dict[str, dict[str, int]]:
    resultado: dict[
        str,
        dict[str, int],
    ] = {}

    for serie in SERIES:
        grupos: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        for row in registros:
            if (
                limpar(
                    row.get(
                        "id_serie_semantica"
                    )
                )
                != serie
            ):
                continue

            grupos[
                limpar(
                    row.get(
                        "chave_negocio_hash"
                    )
                )
            ].append(row)

        multiplas = 0
        republicacoes = 0
        revisoes = 0

        for grupo in grupos.values():
            anos = {
                limpar(
                    row.get(
                        "ano_edicao"
                    )
                )
                for row in grupo
            }

            if len(anos) <= 1:
                continue

            multiplas += 1

            if serie == SERIE_002:
                payloads = {
                    "||".join([
                        limpar(
                            row.get(
                                "bacia_sedimentar_normalizada"
                            )
                        ),
                        limpar(
                            row.get(
                                "localizacao_terra_mar_normalizada"
                            )
                        ),
                        limpar(
                            row.get(
                                "percentual_participacao_numerico"
                            )
                        ),
                    ])
                    for row in grupo
                }

            else:
                payloads = {
                    "||".join([
                        limpar(
                            row.get(
                                "valor_numerico"
                            )
                        ),
                        limpar(
                            row.get(
                                "unidade_medida_canonica"
                            )
                        ),
                    ])
                    for row in grupo
                }

            if len(payloads) == 1:
                republicacoes += 1
            else:
                revisoes += 1

        resultado[serie] = {
            "chaves": len(grupos),
            "multiplas": multiplas,
            "republicacoes": republicacoes,
            "revisoes": revisoes,
        }

    return resultado


def main() -> int:
    CATALOGO_DIR.mkdir(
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
        ARQ_RESUMO_J,
        V01_DIR / "SHA256SUMS.txt",
        V02_DIR / "SHA256SUMS.txt",
        V02_DIR / "aliases_aplicados_snapshot.csv",
        V02_DIR / "regras_percentuais_snapshot.csv",
    ]

    for config in ARTEFATOS.values():
        entradas.extend([
            V01_DIR / config["historico"],
            V01_DIR / config["corrente"],
            V02_DIR / config["historico"],
            V02_DIR / config["corrente"],
        ])

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    if ausentes:
        print(
            "ERRO: entradas ausentes"
        )

        for caminho in ausentes:
            print(
                str(caminho)
            )

        return 2

    erros: list[str] = []

    hashes_v01_antes = hashes_diretorio(
        V01_DIR
    )

    hashes_v02_antes = hashes_diretorio(
        V02_DIR
    )

    (
        qtd_hashes_v01,
        hashes_invalidos_v01,
    ) = validar_sha256(
        V01_DIR
    )

    (
        qtd_hashes_v02,
        hashes_invalidos_v02,
    ) = validar_sha256(
        V02_DIR
    )

    _, resumo_j = ler_csv(
        ARQ_RESUMO_J
    )

    status_j = (
        limpar(
            resumo_j[0].get(
                "status"
            )
        )
        if resumo_j
        else ""
    )

    if status_j != STATUS_J_ESPERADO:
        erros.append(
            "status_bloco_j_divergente:"
            + status_j
        )

    if hashes_invalidos_v01:
        erros.append(
            "hashes_invalidos_v01:"
            + str(
                hashes_invalidos_v01
            )
        )

    if hashes_invalidos_v02:
        erros.append(
            "hashes_invalidos_v02:"
            + str(
                hashes_invalidos_v02
            )
        )

    dados: dict[
        str,
        dict[str, Any],
    ] = {}

    comparacao_estrutural: list[
        dict[str, Any]
    ] = []

    comparacao_campos: list[
        dict[str, Any]
    ] = []

    total_diferencas_autorizadas = 0
    total_diferencas_nao_previstas = 0
    total_localizadores_ausentes = 0
    total_localizadores_excedentes = 0
    total_localizadores_duplicados = 0

    for tipo, config in ARTEFATOS.items():
        (
            campos_v01,
            historico_v01,
        ) = ler_csv(
            V01_DIR
            / config["historico"]
        )

        (
            campos_v02,
            historico_v02,
        ) = ler_csv(
            V02_DIR
            / config["historico"]
        )

        (
            _,
            corrente_v01,
        ) = ler_csv(
            V01_DIR
            / config["corrente"]
        )

        (
            _,
            corrente_v02,
        ) = ler_csv(
            V02_DIR
            / config["corrente"]
        )

        dados[tipo] = {
            "campos_v01": campos_v01,
            "campos_v02": campos_v02,
            "historico_v01": historico_v01,
            "historico_v02": historico_v02,
            "corrente_v01": corrente_v01,
            "corrente_v02": corrente_v02,
        }

        (
            indice_v01,
            duplicados_v01,
        ) = indexar(
            historico_v01,
            config["localizador"],
        )

        (
            indice_v02,
            duplicados_v02,
        ) = indexar(
            historico_v02,
            config["localizador"],
        )

        set_campos_v01 = set(
            campos_v01
        )

        set_campos_v02 = set(
            campos_v02
        )

        somente_v01 = (
            set_campos_v01
            - set_campos_v02
        )

        somente_v02 = (
            set_campos_v02
            - set_campos_v01
        )

        localizadores_v01 = set(
            indice_v01
        )

        localizadores_v02 = set(
            indice_v02
        )

        ausentes_v02 = (
            localizadores_v01
            - localizadores_v02
        )

        excedentes_v02 = (
            localizadores_v02
            - localizadores_v01
        )

        total_localizadores_ausentes += len(
            ausentes_v02
        )

        total_localizadores_excedentes += len(
            excedentes_v02
        )

        total_localizadores_duplicados += (
            duplicados_v01
            + duplicados_v02
        )

        estrutura_valida = (
            somente_v01
            == config["somente_v01"]
            and somente_v02
            == config["somente_v02"]
        )

        if not estrutura_valida:
            erros.append(
                "evolucao_estrutural_divergente:"
                + tipo
            )

        if ausentes_v02:
            erros.append(
                "localizadores_ausentes:"
                + tipo
                + ":"
                + str(
                    len(ausentes_v02)
                )
            )

        if excedentes_v02:
            erros.append(
                "localizadores_excedentes:"
                + tipo
                + ":"
                + str(
                    len(excedentes_v02)
                )
            )

        if duplicados_v01:
            erros.append(
                "localizadores_duplicados_v01:"
                + tipo
                + ":"
                + str(
                    duplicados_v01
                )
            )

        if duplicados_v02:
            erros.append(
                "localizadores_duplicados_v02:"
                + tipo
                + ":"
                + str(
                    duplicados_v02
                )
            )

        diferencas = Counter()
        exemplos: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        campos_comuns = (
            set_campos_v01
            & set_campos_v02
        )

        for localizador in sorted(
            localizadores_v01
            & localizadores_v02
        ):
            row_v01 = indice_v01[
                localizador
            ]

            row_v02 = indice_v02[
                localizador
            ]

            for campo in campos_comuns:
                valor_v01 = limpar(
                    row_v01.get(
                        campo
                    )
                )

                valor_v02 = limpar(
                    row_v02.get(
                        campo
                    )
                )

                if valor_v01 == valor_v02:
                    continue

                diferencas[campo] += 1

                if len(
                    exemplos[campo]
                ) < 3:
                    exemplos[campo].append({
                        "localizador": "||".join(
                            localizador
                        ),
                        "valor_v01": valor_v01,
                        "valor_v02": valor_v02,
                    })

        campos_a_validar = (
            set(diferencas)
            | set(
                config[
                    "diferencas_esperadas"
                ]
            )
        )

        for campo in sorted(
            campos_a_validar
        ):
            encontrado = diferencas.get(
                campo,
                0,
            )

            esperado = config[
                "diferencas_esperadas"
            ].get(
                campo
            )

            validado = (
                esperado is not None
                and encontrado
                == esperado
            )

            if validado:
                total_diferencas_autorizadas += (
                    encontrado
                )

            else:
                total_diferencas_nao_previstas += 1

                erros.append(
                    "diferenca_campo_divergente:"
                    + tipo
                    + ":"
                    + campo
                    + ":encontrado="
                    + str(
                        encontrado
                    )
                    + ":esperado="
                    + str(
                        esperado
                    )
                )

            comparacao_campos.append({
                "tipo_artefato": tipo,
                "campo": campo,
                "qtd_diferencas_encontrada": encontrado,
                "qtd_diferencas_esperada": (
                    ""
                    if esperado is None
                    else esperado
                ),
                "status": (
                    "ALTERACAO_AUTORIZADA_VALIDADA"
                    if validado
                    else "DIVERGENTE"
                ),
                "exemplos_json": json.dumps(
                    exemplos.get(
                        campo,
                        [],
                    ),
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            })

        comparacao_estrutural.append({
            "tipo_artefato": tipo,
            "qtd_historico_v01": len(
                historico_v01
            ),
            "qtd_historico_v02": len(
                historico_v02
            ),
            "qtd_corrente_v01": len(
                corrente_v01
            ),
            "qtd_corrente_v02": len(
                corrente_v02
            ),
            "qtd_colunas_v01": len(
                campos_v01
            ),
            "qtd_colunas_v02": len(
                campos_v02
            ),
            "colunas_somente_v01": "|".join(
                sorted(
                    somente_v01
                )
            ),
            "colunas_somente_v02": "|".join(
                sorted(
                    somente_v02
                )
            ),
            "qtd_localizadores_ausentes_v02": len(
                ausentes_v02
            ),
            "qtd_localizadores_excedentes_v02": len(
                excedentes_v02
            ),
            "qtd_duplicados_localizador_v01": (
                duplicados_v01
            ),
            "qtd_duplicados_localizador_v02": (
                duplicados_v02
            ),
            "status": (
                "VALIDADO"
                if (
                    estrutura_valida
                    and not ausentes_v02
                    and not excedentes_v02
                    and duplicados_v01 == 0
                    and duplicados_v02 == 0
                )
                else "DIVERGENTE"
            ),
        })

    duplicidades_versao = 0
    duplicidades_negocio_edicao = 0
    duplicidades_correntes = 0
    correntes_divergentes_historico = 0
    flags_correntes_invalidas = 0

    for tipo in ARTEFATOS:
        historico = dados[
            tipo
        ][
            "historico_v02"
        ]

        corrente = dados[
            tipo
        ][
            "corrente_v02"
        ]

        contagem_versao = Counter(
            limpar(
                row.get(
                    "chave_versao_hash"
                )
            )
            for row in historico
        )

        duplicidades_versao += sum(
            quantidade - 1
            for quantidade
            in contagem_versao.values()
            if quantidade > 1
        )

        contagem_negocio_edicao = Counter(
            (
                limpar(
                    row.get(
                        "chave_negocio_hash"
                    )
                ),
                limpar(
                    row.get(
                        "ano_edicao"
                    )
                ),
            )
            for row in historico
        )

        duplicidades_negocio_edicao += sum(
            quantidade - 1
            for quantidade
            in contagem_negocio_edicao.values()
            if quantidade > 1
        )

        contagem_correntes = Counter(
            limpar(
                row.get(
                    "chave_negocio_hash"
                )
            )
            for row in corrente
        )

        duplicidades_correntes += sum(
            quantidade - 1
            for quantidade
            in contagem_correntes.values()
            if quantidade > 1
        )

        flags_correntes_invalidas += sum(
            1
            for row in corrente
            if limpar(
                row.get(
                    "fl_versao_corrente"
                )
            )
            != "1"
        )

        versoes_correntes_historico = {
            limpar(
                row.get(
                    "chave_versao_hash"
                )
            )
            for row in historico
            if limpar(
                row.get(
                    "fl_versao_corrente"
                )
            )
            == "1"
        }

        versoes_arquivo_corrente = {
            limpar(
                row.get(
                    "chave_versao_hash"
                )
            )
            for row in corrente
        }

        correntes_divergentes_historico += len(
            versoes_correntes_historico
            ^ versoes_arquivo_corrente
        )

    validacoes_integridade = {
        "duplicidades_chave_versao": (
            duplicidades_versao
        ),
        "duplicidades_negocio_edicao": (
            duplicidades_negocio_edicao
        ),
        "duplicidades_correntes": (
            duplicidades_correntes
        ),
        "correntes_divergentes_historico": (
            correntes_divergentes_historico
        ),
        "flags_correntes_invalidas": (
            flags_correntes_invalidas
        ),
    }

    for nome, valor in (
        validacoes_integridade.items()
    ):
        if valor:
            erros.append(
                nome
                + ":"
                + str(valor)
            )

    _, aliases = ler_csv(
        V02_DIR
        / "aliases_aplicados_snapshot.csv"
    )

    alias_por_id = {
        limpar(
            row.get(
                "id_alias"
            )
        ): row
        for row in aliases
    }

    ids_alias_duplicados = (
        len(aliases)
        - len(alias_por_id)
    )

    ocorrencias_declaradas = {
        id_alias: inteiro(
            row.get(
                "qtd_ocorrencias"
            )
        )
        for id_alias, row
        in alias_por_id.items()
    }

    aplicacoes_por_id = Counter()

    registros_afetados: set[
        tuple[str, ...]
    ] = set()

    validacao_aliases: list[
        dict[str, Any]
    ] = []

    aplicacoes_alias_invalidas = 0

    for target in ALIAS_TARGETS:
        tipo = target["tipo"]
        alvo = target["alvo"]

        campo_original = target[
            "campo_original"
        ]

        campo_canonico = target[
            "campo_canonico"
        ]

        campo_id = target[
            "campo_id"
        ]

        esperado_target = target[
            "esperado"
        ]

        historico = dados[
            tipo
        ][
            "historico_v02"
        ]

        localizador = ARTEFATOS[
            tipo
        ][
            "localizador"
        ]

        qtd_target = 0

        for row in historico:
            id_alias = limpar(
                row.get(
                    campo_id
                )
            )

            if not id_alias:
                continue

            qtd_target += 1
            aplicacoes_por_id[id_alias] += 1

            chave_registro = (
                tipo,
                *chave_localizadora(
                    row,
                    localizador,
                ),
            )

            registros_afetados.add(
                chave_registro
            )

            alias_catalogo = alias_por_id.get(
                id_alias
            )

            motivos: list[str] = []

            if alias_catalogo is None:
                motivos.append(
                    "id_alias_inexistente"
                )

            else:
                if (
                    limpar(
                        row.get(
                            "id_serie_semantica"
                        )
                    )
                    != limpar(
                        alias_catalogo.get(
                            "id_serie_semantica"
                        )
                    )
                ):
                    motivos.append(
                        "serie_divergente"
                    )

                if (
                    limpar(
                        row.get(
                            campo_original
                        )
                    )
                    != limpar(
                        alias_catalogo.get(
                            "valor_original_exato"
                        )
                    )
                ):
                    motivos.append(
                        "valor_original_divergente"
                    )

                if (
                    limpar(
                        row.get(
                            campo_canonico
                        )
                    )
                    != limpar(
                        alias_catalogo.get(
                            "valor_canonico_aprovado"
                        )
                    )
                ):
                    motivos.append(
                        "valor_canonico_divergente"
                    )

            if motivos:
                aplicacoes_alias_invalidas += 1

            validacao_aliases.append({
                "tipo_artefato": tipo,
                "alvo_materializado": alvo,
                "localizador": "||".join(
                    chave_localizadora(
                        row,
                        localizador,
                    )
                ),
                "id_alias": id_alias,
                "valor_original_materializado": limpar(
                    row.get(
                        campo_original
                    )
                ),
                "valor_canonico_materializado": limpar(
                    row.get(
                        campo_canonico
                    )
                ),
                "status": (
                    "VALIDADO"
                    if not motivos
                    else "INVALIDO"
                ),
                "motivos": "|".join(
                    motivos
                ),
            })

        if qtd_target != esperado_target:
            erros.append(
                "aplicacoes_alias_target:"
                + tipo
                + "."
                + alvo
                + ":encontrado="
                + str(
                    qtd_target
                )
                + ":esperado="
                + str(
                    esperado_target
                )
            )

    total_aplicacoes_alias = sum(
        aplicacoes_por_id.values()
    )

    total_registros_com_alias = len(
        registros_afetados
    )

    aliases_contagem_divergente = sum(
        1
        for id_alias, declarado
        in ocorrencias_declaradas.items()
        if aplicacoes_por_id.get(
            id_alias,
            0,
        )
        != declarado
    )

    ids_aplicados_inexistentes = len(
        set(
            aplicacoes_por_id
        )
        - set(
            alias_por_id
        )
    )

    aliases_nao_aprovados = sum(
        1
        for row in aliases
        if limpar(
            row.get(
                "decisao_final"
            )
        )
        != "aprovado"
    )

    tipos_alias_invalidos = sum(
        1
        for row in aliases
        if limpar(
            row.get(
                "tipo_aplicacao"
            )
        )
        != "whitelist_correspondencia_exata"
    )

    checks_aliases = {
        "qtd_aliases": (
            len(aliases),
            175,
        ),
        "ids_alias_duplicados": (
            ids_alias_duplicados,
            0,
        ),
        "ocorrencias_alias_declaradas": (
            sum(
                ocorrencias_declaradas.values()
            ),
            852,
        ),
        "aplicacoes_alias_componentes": (
            total_aplicacoes_alias,
            852,
        ),
        "registros_distintos_com_alias": (
            total_registros_com_alias,
            676,
        ),
        "aliases_contagem_divergente": (
            aliases_contagem_divergente,
            0,
        ),
        "ids_alias_aplicados_inexistentes": (
            ids_aplicados_inexistentes,
            0,
        ),
        "aplicacoes_alias_invalidas": (
            aplicacoes_alias_invalidas,
            0,
        ),
        "aliases_nao_aprovados": (
            aliases_nao_aprovados,
            0,
        ),
        "tipos_alias_invalidos": (
            tipos_alias_invalidos,
            0,
        ),
    }

    for nome, (
        encontrado,
        esperado,
    ) in checks_aliases.items():
        if encontrado != esperado:
            erros.append(
                nome
                + ":encontrado="
                + str(
                    encontrado
                )
                + ":esperado="
                + str(
                    esperado
                )
            )

    _, regras = ler_csv(
        V02_DIR
        / "regras_percentuais_snapshot.csv"
    )

    regra_por_ano = {
        limpar(
            row.get(
                "ano_edicao"
            )
        ): row
        for row in regras
    }

    cadastros = dados[
        "cadastros"
    ][
        "historico_v02"
    ]

    conversoes_invalidas = 0

    ids_regra_por_ano: dict[
        str,
        set[str],
    ] = defaultdict(set)

    for row in cadastros:
        ano = limpar(
            row.get(
                "ano_edicao"
            )
        )

        regra = regra_por_ano.get(
            ano
        )

        motivos: list[str] = []

        if regra is None:
            motivos.append(
                "regra_ano_ausente"
            )

        else:
            pares = [
                (
                    "regime_escala_origem",
                    "regime_origem",
                ),
                (
                    "fator_conversao_ponto_percentual",
                    "fator_para_ponto_percentual",
                ),
                (
                    "unidade_medida_origem_interpretada",
                    "unidade_origem_interpretada",
                ),
                (
                    "unidade_medida",
                    "unidade_canonica",
                ),
            ]

            for (
                campo_materializado,
                campo_regra,
            ) in pares:
                if (
                    limpar(
                        row.get(
                            campo_materializado
                        )
                    )
                    != limpar(
                        regra.get(
                            campo_regra
                        )
                    )
                ):
                    motivos.append(
                        campo_materializado
                        + "_divergente"
                    )

            valor_origem = decimal_ou_none(
                row.get(
                    "percentual_participacao_numerico_origem"
                )
            )

            fator = decimal_ou_none(
                row.get(
                    "fator_conversao_ponto_percentual"
                )
            )

            valor_destino = decimal_ou_none(
                row.get(
                    "percentual_participacao_numerico"
                )
            )

            if (
                valor_origem is None
                or fator is None
                or valor_destino is None
                or valor_origem * fator
                != valor_destino
            ):
                motivos.append(
                    "formula_divergente"
                )

        id_regra = limpar(
            row.get(
                "id_regra_percentual"
            )
        )

        if not id_regra:
            motivos.append(
                "id_regra_ausente"
            )

        ids_regra_por_ano[
            ano
        ].add(
            id_regra
        )

        if motivos:
            conversoes_invalidas += 1

    ids_regra_ano_invalidos = sum(
        1
        for ids in (
            ids_regra_por_ano.values()
        )
        if len(
            ids - {""}
        )
        != 1
    )

    regras_invalidas = sum(
        1
        for row in regras
        if (
            limpar(
                row.get(
                    "decisao_final"
                )
            )
            != "aprovado"
            or limpar(
                row.get(
                    "unidade_canonica"
                )
            )
            != "ponto_percentual"
            or limpar(
                row.get(
                    "formula_aprovada"
                )
            )
            != "valor_origem * fator"
        )
    )

    if len(regras) != 8:
        erros.append(
            "qtd_regras_percentuais:"
            + str(
                len(regras)
            )
        )

    if len(regra_por_ano) != 8:
        erros.append(
            "qtd_anos_regras_percentuais:"
            + str(
                len(regra_por_ano)
            )
        )

    if conversoes_invalidas:
        erros.append(
            "conversoes_percentuais_invalidas:"
            + str(
                conversoes_invalidas
            )
        )

    if ids_regra_ano_invalidos:
        erros.append(
            "ids_regra_por_ano_invalidos:"
            + str(
                ids_regra_ano_invalidos
            )
        )

    if regras_invalidas:
        erros.append(
            "regras_percentuais_invalidas:"
            + str(
                regras_invalidas
            )
        )

    campos_grupo = [
        "ano_edicao",
        "campo_normalizado",
        "estado_normalizado",
        "bacia_sedimentar_normalizada",
        "localizacao_terra_mar_normalizada",
    ]

    grupos_percentuais: dict[
        tuple[str, ...],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in cadastros:
        grupos_percentuais[
            chave_localizadora(
                row,
                campos_grupo,
            )
        ].append(row)

    auditoria_percentuais: list[
        dict[str, Any]
    ] = []

    grupos_exatos = 0
    grupos_arredondamento = 0
    grupos_divergentes = 0

    for chave_grupo, grupo in sorted(
        grupos_percentuais.items()
    ):
        valores = [
            decimal_ou_none(
                row.get(
                    "percentual_participacao_numerico"
                )
            )
            for row in grupo
        ]

        valores_validos = [
            valor
            for valor in valores
            if valor is not None
        ]

        soma = sum(
            valores_validos,
            Decimal("0"),
        )

        desvio = abs(
            soma
            - Decimal("100")
        )

        if (
            valores_validos
            and desvio
            <= Decimal("0.01")
        ):
            status_soma = "EXATO_100"
            grupos_exatos += 1

        elif (
            valores_validos
            and desvio
            <= Decimal("1")
        ):
            status_soma = (
                "ARREDONDAMENTO_ATE_1_PP"
            )
            grupos_arredondamento += 1

        else:
            status_soma = (
                "DIVERGENTE_MAIOR_1_PP"
            )
            grupos_divergentes += 1

        registro = {
            campo: valor
            for campo, valor
            in zip(
                campos_grupo,
                chave_grupo,
            )
        }

        registro.update({
            "qtd_registros": len(
                grupo
            ),
            "soma_percentual": numero_texto(
                soma
            ),
            "desvio_absoluto_de_100": numero_texto(
                desvio
            ),
            "status": status_soma,
        })

        auditoria_percentuais.append(
            registro
        )

    checks_grupos = {
        "qtd_grupos_percentuais": (
            len(
                grupos_percentuais
            ),
            469,
        ),
        "qtd_grupos_exatos": (
            grupos_exatos,
            466,
        ),
        "qtd_grupos_arredondamento": (
            grupos_arredondamento,
            3,
        ),
        "qtd_grupos_divergentes": (
            grupos_divergentes,
            0,
        ),
    }

    for nome, (
        encontrado,
        esperado,
    ) in checks_grupos.items():
        if encontrado != esperado:
            erros.append(
                nome
                + ":encontrado="
                + str(
                    encontrado
                )
                + ":esperado="
                + str(
                    esperado
                )
            )

    historicos_v01: list[
        dict[str, str]
    ] = []

    historicos_v02: list[
        dict[str, str]
    ] = []

    correntes_v01: list[
        dict[str, str]
    ] = []

    correntes_v02: list[
        dict[str, str]
    ] = []

    for tipo in ARTEFATOS:
        historicos_v01.extend(
            dados[
                tipo
            ][
                "historico_v01"
            ]
        )

        historicos_v02.extend(
            dados[
                tipo
            ][
                "historico_v02"
            ]
        )

        correntes_v01.extend(
            dados[
                tipo
            ][
                "corrente_v01"
            ]
        )

        correntes_v02.extend(
            dados[
                tipo
            ][
                "corrente_v02"
            ]
        )

    resumo_v01 = resumo_versionamento(
        historicos_v01
    )

    resumo_v02 = resumo_versionamento(
        historicos_v02
    )

    comparacao_series: list[
        dict[str, Any]
    ] = []

    for serie in SERIES:
        esperado = ESPERADO_SERIES[
            serie
        ]

        qtd_historico_v01 = sum(
            1
            for row in historicos_v01
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            == serie
        )

        qtd_historico_v02 = sum(
            1
            for row in historicos_v02
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            == serie
        )

        qtd_corrente_v01 = sum(
            1
            for row in correntes_v01
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            == serie
        )

        qtd_corrente_v02 = sum(
            1
            for row in correntes_v02
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            == serie
        )

        checks_serie = {
            "historico_v01": (
                qtd_historico_v01,
                esperado["historico"],
            ),
            "historico_v02": (
                qtd_historico_v02,
                esperado["historico"],
            ),
            "corrente_v01": (
                qtd_corrente_v01,
                esperado["corrente_v01"],
            ),
            "corrente_v02": (
                qtd_corrente_v02,
                esperado["corrente_v02"],
            ),
            "chaves_v01": (
                resumo_v01[
                    serie
                ][
                    "chaves"
                ],
                esperado["chaves_v01"],
            ),
            "chaves_v02": (
                resumo_v02[
                    serie
                ][
                    "chaves"
                ],
                esperado["chaves_v02"],
            ),
            "republicacoes_v02": (
                resumo_v02[
                    serie
                ][
                    "republicacoes"
                ],
                esperado["republicacoes_v02"],
            ),
            "revisoes_v02": (
                resumo_v02[
                    serie
                ][
                    "revisoes"
                ],
                esperado["revisoes_v02"],
            ),
        }

        falhas: list[str] = []

        for nome, (
            encontrado,
            valor_esperado,
        ) in checks_serie.items():
            if encontrado != valor_esperado:
                falhas.append(
                    nome
                    + ":"
                    + str(
                        encontrado
                    )
                    + "!="
                    + str(
                        valor_esperado
                    )
                )

        if falhas:
            erros.append(
                "serie_divergente:"
                + serie
                + ":"
                + "|".join(
                    falhas
                )
            )

        comparacao_series.append({
            "id_serie_semantica": serie,
            "qtd_historico_v01": (
                qtd_historico_v01
            ),
            "qtd_historico_v02": (
                qtd_historico_v02
            ),
            "qtd_corrente_v01": (
                qtd_corrente_v01
            ),
            "qtd_corrente_v02": (
                qtd_corrente_v02
            ),
            "reducao_corrente": (
                qtd_corrente_v01
                - qtd_corrente_v02
            ),
            "qtd_chaves_v01": resumo_v01[
                serie
            ][
                "chaves"
            ],
            "qtd_chaves_v02": resumo_v02[
                serie
            ][
                "chaves"
            ],
            "qtd_republicacoes_v02": resumo_v02[
                serie
            ][
                "republicacoes"
            ],
            "qtd_revisoes_v02": resumo_v02[
                serie
            ][
                "revisoes"
            ],
            "status": (
                "VALIDADO"
                if not falhas
                else "DIVERGENTE"
            ),
            "falhas": "|".join(
                falhas
            ),
        })

    grupos_002: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in cadastros:
        grupos_002[
            limpar(
                row.get(
                    "chave_negocio_hash"
                )
            )
        ].append(row)

    revisoes_reais_002: list[
        dict[str, Any]
    ] = []

    for chave_negocio, grupo in sorted(
        grupos_002.items()
    ):
        anos = {
            limpar(
                row.get(
                    "ano_edicao"
                )
            )
            for row in grupo
        }

        if len(anos) <= 1:
            continue

        payloads = {
            "||".join([
                limpar(
                    row.get(
                        "bacia_sedimentar_normalizada"
                    )
                ),
                limpar(
                    row.get(
                        "localizacao_terra_mar_normalizada"
                    )
                ),
                limpar(
                    row.get(
                        "percentual_participacao_numerico"
                    )
                ),
            ])
            for row in grupo
        }

        if len(payloads) <= 1:
            continue

        grupo_ordenado = sorted(
            grupo,
            key=lambda row: (
                inteiro(
                    row.get(
                        "ano_edicao"
                    )
                ),
                inteiro(
                    row.get(
                        "linha_origem"
                    )
                ),
            ),
        )

        referencia = grupo_ordenado[
            -1
        ]

        historico_payload = [
            {
                "ano_edicao": limpar(
                    row.get(
                        "ano_edicao"
                    )
                ),
                "bacia": limpar(
                    row.get(
                        "bacia_sedimentar_normalizada"
                    )
                ),
                "localizacao": limpar(
                    row.get(
                        "localizacao_terra_mar_normalizada"
                    )
                ),
                "percentual": limpar(
                    row.get(
                        "percentual_participacao_numerico"
                    )
                ),
                "arquivo_relativo": limpar(
                    row.get(
                        "arquivo_relativo"
                    )
                ),
                "linha_origem": limpar(
                    row.get(
                        "linha_origem"
                    )
                ),
            }
            for row in grupo_ordenado
        ]

        revisoes_reais_002.append({
            "chave_negocio_hash": (
                chave_negocio
            ),
            "campo_normalizado": limpar(
                referencia.get(
                    "campo_normalizado"
                )
            ),
            "estado_normalizado": limpar(
                referencia.get(
                    "estado_normalizado"
                )
            ),
            "empresa_participante_normalizada": limpar(
                referencia.get(
                    "empresa_participante_normalizada"
                )
            ),
            "qtd_edicoes": len(
                anos
            ),
            "anos_edicao": "|".join(
                sorted(
                    anos
                )
            ),
            "qtd_payloads_distintos": len(
                payloads
            ),
            "historico_payload_json": json.dumps(
                historico_payload,
                ensure_ascii=False,
                sort_keys=True,
            ),
        })

    if len(
        revisoes_reais_002
    ) != 20:
        erros.append(
            "revisoes_reais_serie_002:"
            + str(
                len(
                    revisoes_reais_002
                )
            )
        )

    hashes_v01_depois = hashes_diretorio(
        V01_DIR
    )

    hashes_v02_depois = hashes_diretorio(
        V02_DIR
    )

    v01_alterada = (
        hashes_v01_antes
        != hashes_v01_depois
    )

    v02_alterada = (
        hashes_v02_antes
        != hashes_v02_depois
    )

    if v01_alterada:
        erros.append(
            "diretorio_v01_alterado"
        )

    if v02_alterada:
        erros.append(
            "diretorio_v02_alterado"
        )

    erros = sorted(
        set(erros)
    )

    status_final = (
        STATUS_APROVADO
        if not erros
        else STATUS_REPROVADO
    )

    escrever_csv(
        ARQ_COMPARACAO_ESTRUTURAL,
        comparacao_estrutural,
        [
            "tipo_artefato",
            "qtd_historico_v01",
            "qtd_historico_v02",
            "qtd_corrente_v01",
            "qtd_corrente_v02",
            "qtd_colunas_v01",
            "qtd_colunas_v02",
            "colunas_somente_v01",
            "colunas_somente_v02",
            "qtd_localizadores_ausentes_v02",
            "qtd_localizadores_excedentes_v02",
            "qtd_duplicados_localizador_v01",
            "qtd_duplicados_localizador_v02",
            "status",
        ],
    )

    escrever_csv(
        ARQ_COMPARACAO_CAMPOS,
        comparacao_campos,
        [
            "tipo_artefato",
            "campo",
            "qtd_diferencas_encontrada",
            "qtd_diferencas_esperada",
            "status",
            "exemplos_json",
        ],
    )

    escrever_csv(
        ARQ_VALIDACAO_ALIASES,
        validacao_aliases,
        [
            "tipo_artefato",
            "alvo_materializado",
            "localizador",
            "id_alias",
            "valor_original_materializado",
            "valor_canonico_materializado",
            "status",
            "motivos",
        ],
    )

    escrever_csv(
        ARQ_AUDITORIA_PERCENTUAIS,
        auditoria_percentuais,
        [
            "ano_edicao",
            "campo_normalizado",
            "estado_normalizado",
            "bacia_sedimentar_normalizada",
            "localizacao_terra_mar_normalizada",
            "qtd_registros",
            "soma_percentual",
            "desvio_absoluto_de_100",
            "status",
        ],
    )

    escrever_csv(
        ARQ_REVISOES_002,
        revisoes_reais_002,
        [
            "chave_negocio_hash",
            "campo_normalizado",
            "estado_normalizado",
            "empresa_participante_normalizada",
            "qtd_edicoes",
            "anos_edicao",
            "qtd_payloads_distintos",
            "historico_payload_json",
        ],
    )

    escrever_csv(
        ARQ_COMPARACAO_SERIES,
        comparacao_series,
        [
            "id_serie_semantica",
            "qtd_historico_v01",
            "qtd_historico_v02",
            "qtd_corrente_v01",
            "qtd_corrente_v02",
            "reducao_corrente",
            "qtd_chaves_v01",
            "qtd_chaves_v02",
            "qtd_republicacoes_v02",
            "qtd_revisoes_v02",
            "status",
            "falhas",
        ],
    )

    resumo_final = [{
        "status": status_final,
        "executado_em_utc": agora_utc(),
        "status_bloco_j": status_j,
        "qtd_historicos_v01": len(
            historicos_v01
        ),
        "qtd_historicos_v02": len(
            historicos_v02
        ),
        "qtd_correntes_v01": len(
            correntes_v01
        ),
        "qtd_correntes_v02": len(
            correntes_v02
        ),
        "qtd_hashes_v01": qtd_hashes_v01,
        "qtd_hashes_invalidos_v01": (
            hashes_invalidos_v01
        ),
        "qtd_hashes_v02": qtd_hashes_v02,
        "qtd_hashes_invalidos_v02": (
            hashes_invalidos_v02
        ),
        "qtd_localizadores_ausentes": (
            total_localizadores_ausentes
        ),
        "qtd_localizadores_excedentes": (
            total_localizadores_excedentes
        ),
        "qtd_localizadores_duplicados": (
            total_localizadores_duplicados
        ),
        "qtd_diferencas_autorizadas_validadas": (
            total_diferencas_autorizadas
        ),
        "qtd_diferencas_nao_previstas": (
            total_diferencas_nao_previstas
        ),
        "qtd_duplicidades_chave_versao": (
            duplicidades_versao
        ),
        "qtd_duplicidades_negocio_edicao": (
            duplicidades_negocio_edicao
        ),
        "qtd_duplicidades_correntes": (
            duplicidades_correntes
        ),
        "qtd_correntes_divergentes_historico": (
            correntes_divergentes_historico
        ),
        "qtd_aliases": len(
            aliases
        ),
        "qtd_aplicacoes_alias_componentes": (
            total_aplicacoes_alias
        ),
        "qtd_registros_distintos_com_alias": (
            total_registros_com_alias
        ),
        "qtd_aliases_contagem_divergente": (
            aliases_contagem_divergente
        ),
        "qtd_regras_percentuais": len(
            regras
        ),
        "qtd_conversoes_percentuais_invalidas": (
            conversoes_invalidas
        ),
        "qtd_grupos_percentuais": len(
            grupos_percentuais
        ),
        "qtd_grupos_percentuais_exatos": (
            grupos_exatos
        ),
        "qtd_grupos_percentuais_arredondamento": (
            grupos_arredondamento
        ),
        "qtd_grupos_percentuais_divergentes": (
            grupos_divergentes
        ),
        "qtd_revisoes_reais_serie_002": len(
            revisoes_reais_002
        ),
        "v01_alterada_durante_validacao": str(
            v01_alterada
        ).lower(),
        "v02_alterada_durante_validacao": str(
            v02_alterada
        ).lower(),
        "qtd_erros": len(
            erros
        ),
        "erros": "|".join(
            erros
        ),
    }]

    escrever_csv(
        ARQ_RESUMO_FINAL,
        resumo_final,
        list(
            resumo_final[0]
        ),
    )

    linhas_qa = [
        "# QA - Validacao comparativa final do piloto v0.2.0",
        "",
        "- Status: `" + status_final + "`",
        "- Historicos v0.1.0: "
        + str(
            len(
                historicos_v01
            )
        ),
        "- Historicos v0.2.0: "
        + str(
            len(
                historicos_v02
            )
        ),
        "- Correntes v0.1.0: "
        + str(
            len(
                correntes_v01
            )
        ),
        "- Correntes v0.2.0: "
        + str(
            len(
                correntes_v02
            )
        ),
        "- Aliases: "
        + str(
            len(
                aliases
            )
        ),
        "- Aplicacoes de aliases: "
        + str(
            total_aplicacoes_alias
        ),
        "- Registros distintos com aliases: "
        + str(
            total_registros_com_alias
        ),
        "- Regras percentuais: "
        + str(
            len(
                regras
            )
        ),
        "- Conversoes percentuais invalidas: "
        + str(
            conversoes_invalidas
        ),
        "- Grupos percentuais exatos: "
        + str(
            grupos_exatos
        ),
        "- Grupos com arredondamento ate 1 pp: "
        + str(
            grupos_arredondamento
        ),
        "- Grupos percentuais divergentes: "
        + str(
            grupos_divergentes
        ),
        "- Revisoes reais da serie 002: "
        + str(
            len(
                revisoes_reais_002
            )
        ),
        "- Erros: "
        + str(
            len(
                erros
            )
        ),
        "",
        "## Resultado por serie",
        "",
        (
            "| Serie | Historico | Corrente | "
            "Republicacoes | Revisoes | Status |"
        ),
        "|---|---:|---:|---:|---:|---|",
    ]

    for row in comparacao_series:
        linhas_qa.append(
            "| "
            + str(
                row[
                    "id_serie_semantica"
                ]
            )
            + " | "
            + str(
                row[
                    "qtd_historico_v02"
                ]
            )
            + " | "
            + str(
                row[
                    "qtd_corrente_v02"
                ]
            )
            + " | "
            + str(
                row[
                    "qtd_republicacoes_v02"
                ]
            )
            + " | "
            + str(
                row[
                    "qtd_revisoes_v02"
                ]
            )
            + " | "
            + str(
                row[
                    "status"
                ]
            )
            + " |"
        )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros",
            "",
        ])

        for erro in erros:
            linhas_qa.append(
                "- `" + erro + "`"
            )

    escrever_texto(
        ARQ_QA,
        "\n".join(
            linhas_qa
        )
        + "\n",
    )

    linhas_relatorio = [
        (
            "BLOCO 02H-F-K - "
            "VALIDACAO COMPARATIVA FINAL CORRIGIDA"
        ),
        "",
        "STATUS=" + status_final,
        (
            "STATUS_BLOCO_J="
            + status_j
        ),
        (
            "HISTORICOS_V01="
            + str(
                len(
                    historicos_v01
                )
            )
        ),
        (
            "HISTORICOS_V02="
            + str(
                len(
                    historicos_v02
                )
            )
        ),
        (
            "CORRENTES_V01="
            + str(
                len(
                    correntes_v01
                )
            )
        ),
        (
            "CORRENTES_V02="
            + str(
                len(
                    correntes_v02
                )
            )
        ),
        (
            "ALIASES="
            + str(
                len(
                    aliases
                )
            )
        ),
        (
            "APLICACOES_ALIAS_COMPONENTES="
            + str(
                total_aplicacoes_alias
            )
        ),
        (
            "REGISTROS_DISTINTOS_COM_ALIAS="
            + str(
                total_registros_com_alias
            )
        ),
        (
            "REGRAS_PERCENTUAIS="
            + str(
                len(
                    regras
                )
            )
        ),
        (
            "CONVERSOES_PERCENTUAIS_INVALIDAS="
            + str(
                conversoes_invalidas
            )
        ),
        (
            "GRUPOS_PERCENTUAIS_EXATOS="
            + str(
                grupos_exatos
            )
        ),
        (
            "GRUPOS_PERCENTUAIS_ARREDONDAMENTO="
            + str(
                grupos_arredondamento
            )
        ),
        (
            "GRUPOS_PERCENTUAIS_DIVERGENTES="
            + str(
                grupos_divergentes
            )
        ),
        (
            "REVISOES_REAIS_SERIE_002="
            + str(
                len(
                    revisoes_reais_002
                )
            )
        ),
        (
            "QTD_ERROS="
            + str(
                len(
                    erros
                )
            )
        ),
        "ERROS=" + "|".join(
            erros
        ),
    ]

    escrever_texto(
        ARQ_RELATORIO,
        "\n".join(
            linhas_relatorio
        )
        + "\n",
    )

    log_payload = {
        "bloco": "02H-F-K",
        "status": status_final,
        "executado_em_utc": resumo_final[
            0
        ][
            "executado_em_utc"
        ],
        "qtd_erros": len(
            erros
        ),
        "erros": erros,
    }

    escrever_texto(
        ARQ_LOG,
        json.dumps(
            log_payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )

    print(
        "=" * 60
    )
    print(
        "BLOCO 02H-F-K - RESULTADO CORRIGIDO"
    )
    print(
        "=" * 60
    )
    print(
        "STATUS: "
        + status_final
    )
    print(
        "Historicos v0.1.0 / v0.2.0: "
        + str(
            len(
                historicos_v01
            )
        )
        + " / "
        + str(
            len(
                historicos_v02
            )
        )
    )
    print(
        "Correntes v0.1.0 / v0.2.0: "
        + str(
            len(
                correntes_v01
            )
        )
        + " / "
        + str(
            len(
                correntes_v02
            )
        )
    )
    print(
        "Aliases / aplicacoes / registros distintos: "
        + str(
            len(
                aliases
            )
        )
        + " / "
        + str(
            total_aplicacoes_alias
        )
        + " / "
        + str(
            total_registros_com_alias
        )
    )
    print(
        "Percentuais exatos / arredondados / divergentes: "
        + str(
            grupos_exatos
        )
        + " / "
        + str(
            grupos_arredondamento
        )
        + " / "
        + str(
            grupos_divergentes
        )
    )
    print(
        "Revisoes reais serie 002: "
        + str(
            len(
                revisoes_reais_002
            )
        )
    )
    print(
        "Erros: "
        + str(
            len(
                erros
            )
        )
    )

    for erro in erros:
        print(
            "[ERRO] "
            + erro
        )

    print(
        "Resumo: "
        + str(
            ARQ_RESUMO_FINAL
        )
    )
    print(
        "QA: "
        + str(
            ARQ_QA
        )
    )
    print(
        "Relatorio: "
        + str(
            ARQ_RELATORIO
        )
    )

    return (
        0
        if not erros
        else 1
    )


if __name__ == "__main__":
    sys.exit(
        main()
    )
