from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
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

ARQ_RESUMO_K = (
    CATALOGO_DIR
    / "anp_anuario_resumo_validacao_final_piloto_v02_secao_02.csv"
)

ARQ_QA_K = (
    CATALOGO_DIR
    / "anp_anuario_qa_validacao_final_piloto_v02_secao_02.md"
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

ARQ_RELATORIO_K = (
    OUTPUT_DIR
    / "02h_f_k_validacao_final_piloto_v02_secao_02.txt"
)

ARQ_DECISAO = (
    CATALOGO_DIR
    / "anp_anuario_decisao_curadoria_final_piloto_v02_secao_02.csv"
)

ARQ_MANIFESTO = (
    CATALOGO_DIR
    / "anp_anuario_manifesto_curadoria_final_piloto_v02_secao_02.csv"
)

ARQ_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_dossie_curadoria_final_piloto_v02_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_l_curadoria_final_piloto_v02_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_l_curadoria_final_piloto_v02_secao_02.log"
)

STATUS_K_ESPERADO = (
    "APROVADO_VALIDACAO_COMPARATIVA_V0_1_0_V0_2_0_"
    "PARA_CURADORIA_FINAL_DO_PILOTO_SECAO_02"
)

STATUS_APROVADO = (
    "APROVADO_CURADORIA_FINAL_PILOTO_V0_2_0_SECAO_02"
)

STATUS_REPROVADO = (
    "REPROVADO_CURADORIA_FINAL_PILOTO_V0_2_0_SECAO_02"
)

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

    return str(
        valor
    ).strip()


def inteiro(
    valor: Any,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


def booleano_falso(
    valor: Any,
) -> bool:
    return limpar(
        valor
    ).lower() in {
        "false",
        "0",
        "nao",
        "não",
    }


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


def contar_linhas(
    caminho: Path,
) -> int:
    try:
        with caminho.open(
            "r",
            encoding="utf-8-sig",
            errors="replace",
        ) as arquivo:
            return sum(
                1
                for _ in arquivo
            )

    except Exception:
        return 0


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

        hash_esperado, nome = partes

        caminho = (
            diretorio
            / nome
        )

        if not caminho.exists():
            invalidos += 1
            continue

        if (
            hash_arquivo(
                caminho
            )
            != hash_esperado
        ):
            invalidos += 1

    return (
        len(linhas),
        invalidos,
    )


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
        ARQ_RESUMO_K,
        ARQ_QA_K,
        ARQ_COMPARACAO_ESTRUTURAL,
        ARQ_COMPARACAO_CAMPOS,
        ARQ_VALIDACAO_ALIASES,
        ARQ_AUDITORIA_PERCENTUAIS,
        ARQ_REVISOES_002,
        ARQ_COMPARACAO_SERIES,
        ARQ_RELATORIO_K,
        V01_DIR / "SHA256SUMS.txt",
        V02_DIR / "SHA256SUMS.txt",
    ]

    arquivos_piloto_v01 = [
        V01_DIR
        / "observacoes_versionadas_piloto.csv",
        V01_DIR
        / "observacoes_correntes_piloto.csv",
        V01_DIR
        / "snapshots_versionados_piloto.csv",
        V01_DIR
        / "snapshots_correntes_piloto.csv",
        V01_DIR
        / "cadastros_versionados_piloto.csv",
        V01_DIR
        / "cadastros_correntes_piloto.csv",
    ]

    arquivos_piloto_v02 = [
        V02_DIR
        / "observacoes_versionadas_piloto.csv",
        V02_DIR
        / "observacoes_correntes_piloto.csv",
        V02_DIR
        / "snapshots_versionados_piloto.csv",
        V02_DIR
        / "snapshots_correntes_piloto.csv",
        V02_DIR
        / "cadastros_versionados_piloto.csv",
        V02_DIR
        / "cadastros_correntes_piloto.csv",
        V02_DIR
        / "aliases_aplicados_snapshot.csv",
        V02_DIR
        / "regras_percentuais_snapshot.csv",
    ]

    entradas.extend(
        arquivos_piloto_v01
    )

    entradas.extend(
        arquivos_piloto_v02
    )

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

    _, resumo_rows = ler_csv(
        ARQ_RESUMO_K
    )

    if len(resumo_rows) != 1:
        erros.append(
            "resumo_k_quantidade_linhas:"
            + str(
                len(resumo_rows)
            )
        )

        resumo = {}

    else:
        resumo = resumo_rows[0]

    checks_resumo = {
        "status": (
            limpar(
                resumo.get(
                    "status"
                )
            ),
            STATUS_K_ESPERADO,
        ),
        "qtd_historicos_v01": (
            inteiro(
                resumo.get(
                    "qtd_historicos_v01"
                )
            ),
            2848,
        ),
        "qtd_historicos_v02": (
            inteiro(
                resumo.get(
                    "qtd_historicos_v02"
                )
            ),
            2848,
        ),
        "qtd_correntes_v01": (
            inteiro(
                resumo.get(
                    "qtd_correntes_v01"
                )
            ),
            1169,
        ),
        "qtd_correntes_v02": (
            inteiro(
                resumo.get(
                    "qtd_correntes_v02"
                )
            ),
            1055,
        ),
        "qtd_hashes_invalidos_v01": (
            inteiro(
                resumo.get(
                    "qtd_hashes_invalidos_v01"
                )
            ),
            0,
        ),
        "qtd_hashes_invalidos_v02": (
            inteiro(
                resumo.get(
                    "qtd_hashes_invalidos_v02"
                )
            ),
            0,
        ),
        "qtd_localizadores_ausentes": (
            inteiro(
                resumo.get(
                    "qtd_localizadores_ausentes"
                )
            ),
            0,
        ),
        "qtd_localizadores_excedentes": (
            inteiro(
                resumo.get(
                    "qtd_localizadores_excedentes"
                )
            ),
            0,
        ),
        "qtd_localizadores_duplicados": (
            inteiro(
                resumo.get(
                    "qtd_localizadores_duplicados"
                )
            ),
            0,
        ),
        "qtd_diferencas_autorizadas_validadas": (
            inteiro(
                resumo.get(
                    "qtd_diferencas_autorizadas_validadas"
                )
            ),
            5148,
        ),
        "qtd_diferencas_nao_previstas": (
            inteiro(
                resumo.get(
                    "qtd_diferencas_nao_previstas"
                )
            ),
            0,
        ),
        "qtd_duplicidades_chave_versao": (
            inteiro(
                resumo.get(
                    "qtd_duplicidades_chave_versao"
                )
            ),
            0,
        ),
        "qtd_duplicidades_negocio_edicao": (
            inteiro(
                resumo.get(
                    "qtd_duplicidades_negocio_edicao"
                )
            ),
            0,
        ),
        "qtd_duplicidades_correntes": (
            inteiro(
                resumo.get(
                    "qtd_duplicidades_correntes"
                )
            ),
            0,
        ),
        "qtd_correntes_divergentes_historico": (
            inteiro(
                resumo.get(
                    "qtd_correntes_divergentes_historico"
                )
            ),
            0,
        ),
        "qtd_aliases": (
            inteiro(
                resumo.get(
                    "qtd_aliases"
                )
            ),
            175,
        ),
        "qtd_aplicacoes_alias_componentes": (
            inteiro(
                resumo.get(
                    "qtd_aplicacoes_alias_componentes"
                )
            ),
            852,
        ),
        "qtd_registros_distintos_com_alias": (
            inteiro(
                resumo.get(
                    "qtd_registros_distintos_com_alias"
                )
            ),
            676,
        ),
        "qtd_aliases_contagem_divergente": (
            inteiro(
                resumo.get(
                    "qtd_aliases_contagem_divergente"
                )
            ),
            0,
        ),
        "qtd_regras_percentuais": (
            inteiro(
                resumo.get(
                    "qtd_regras_percentuais"
                )
            ),
            8,
        ),
        "qtd_conversoes_percentuais_invalidas": (
            inteiro(
                resumo.get(
                    "qtd_conversoes_percentuais_invalidas"
                )
            ),
            0,
        ),
        "qtd_grupos_percentuais": (
            inteiro(
                resumo.get(
                    "qtd_grupos_percentuais"
                )
            ),
            469,
        ),
        "qtd_grupos_percentuais_exatos": (
            inteiro(
                resumo.get(
                    "qtd_grupos_percentuais_exatos"
                )
            ),
            466,
        ),
        "qtd_grupos_percentuais_arredondamento": (
            inteiro(
                resumo.get(
                    "qtd_grupos_percentuais_arredondamento"
                )
            ),
            3,
        ),
        "qtd_grupos_percentuais_divergentes": (
            inteiro(
                resumo.get(
                    "qtd_grupos_percentuais_divergentes"
                )
            ),
            0,
        ),
        "qtd_revisoes_reais_serie_002": (
            inteiro(
                resumo.get(
                    "qtd_revisoes_reais_serie_002"
                )
            ),
            20,
        ),
        "qtd_erros": (
            inteiro(
                resumo.get(
                    "qtd_erros"
                )
            ),
            0,
        ),
    }

    for nome, (
        encontrado,
        esperado,
    ) in checks_resumo.items():
        if encontrado != esperado:
            erros.append(
                "resumo_k_divergente:"
                + nome
                + ":encontrado="
                + str(
                    encontrado
                )
                + ":esperado="
                + str(
                    esperado
                )
            )

    if not booleano_falso(
        resumo.get(
            "v01_alterada_durante_validacao"
        )
    ):
        erros.append(
            "v01_alterada_durante_validacao"
        )

    if not booleano_falso(
        resumo.get(
            "v02_alterada_durante_validacao"
        )
    ):
        erros.append(
            "v02_alterada_durante_validacao"
        )

    _, estrutural = ler_csv(
        ARQ_COMPARACAO_ESTRUTURAL
    )

    if len(estrutural) != 3:
        erros.append(
            "comparacao_estrutural_linhas:"
            + str(
                len(estrutural)
            )
        )

    estruturais_invalidas = sum(
        1
        for row in estrutural
        if limpar(
            row.get(
                "status"
            )
        )
        != "VALIDADO"
    )

    if estruturais_invalidas:
        erros.append(
            "comparacoes_estruturais_invalidas:"
            + str(
                estruturais_invalidas
            )
        )

    _, campos = ler_csv(
        ARQ_COMPARACAO_CAMPOS
    )

    if len(campos) != 18:
        erros.append(
            "comparacao_campos_linhas:"
            + str(
                len(campos)
            )
        )

    campos_invalidos = sum(
        1
        for row in campos
        if limpar(
            row.get(
                "status"
            )
        )
        != "ALTERACAO_AUTORIZADA_VALIDADA"
    )

    total_diferencas_campos = sum(
        inteiro(
            row.get(
                "qtd_diferencas_encontrada"
            )
        )
        for row in campos
    )

    if campos_invalidos:
        erros.append(
            "comparacoes_campos_invalidas:"
            + str(
                campos_invalidos
            )
        )

    if total_diferencas_campos != 5148:
        erros.append(
            "total_diferencas_campos:"
            + str(
                total_diferencas_campos
            )
        )

    _, aliases = ler_csv(
        ARQ_VALIDACAO_ALIASES
    )

    if len(aliases) != 852:
        erros.append(
            "validacao_aliases_linhas:"
            + str(
                len(aliases)
            )
        )

    aliases_invalidos = sum(
        1
        for row in aliases
        if limpar(
            row.get(
                "status"
            )
        )
        != "VALIDADO"
    )

    if aliases_invalidos:
        erros.append(
            "aplicacoes_alias_invalidas:"
            + str(
                aliases_invalidos
            )
        )

    _, percentuais = ler_csv(
        ARQ_AUDITORIA_PERCENTUAIS
    )

    if len(percentuais) != 469:
        erros.append(
            "auditoria_percentuais_linhas:"
            + str(
                len(percentuais)
            )
        )

    status_percentuais = {
        "EXATO_100": 0,
        "ARREDONDAMENTO_ATE_1_PP": 0,
        "DIVERGENTE_MAIOR_1_PP": 0,
    }

    for row in percentuais:
        status = limpar(
            row.get(
                "status"
            )
        )

        if status not in status_percentuais:
            erros.append(
                "status_percentual_desconhecido:"
                + status
            )

        else:
            status_percentuais[
                status
            ] += 1

    if (
        status_percentuais[
            "EXATO_100"
        ]
        != 466
    ):
        erros.append(
            "grupos_percentuais_exatos:"
            + str(
                status_percentuais[
                    "EXATO_100"
                ]
            )
        )

    if (
        status_percentuais[
            "ARREDONDAMENTO_ATE_1_PP"
        ]
        != 3
    ):
        erros.append(
            "grupos_percentuais_arredondamento:"
            + str(
                status_percentuais[
                    "ARREDONDAMENTO_ATE_1_PP"
                ]
            )
        )

    if (
        status_percentuais[
            "DIVERGENTE_MAIOR_1_PP"
        ]
        != 0
    ):
        erros.append(
            "grupos_percentuais_divergentes:"
            + str(
                status_percentuais[
                    "DIVERGENTE_MAIOR_1_PP"
                ]
            )
        )

    _, revisoes = ler_csv(
        ARQ_REVISOES_002
    )

    if len(revisoes) != 20:
        erros.append(
            "revisoes_reais_002:"
            + str(
                len(revisoes)
            )
        )

    _, series = ler_csv(
        ARQ_COMPARACAO_SERIES
    )

    if len(series) != 4:
        erros.append(
            "comparacao_series_linhas:"
            + str(
                len(series)
            )
        )

    series_invalidas = sum(
        1
        for row in series
        if limpar(
            row.get(
                "status"
            )
        )
        != "VALIDADO"
    )

    if series_invalidas:
        erros.append(
            "series_invalidas:"
            + str(
                series_invalidas
            )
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

    if qtd_hashes_v01 != 8:
        erros.append(
            "qtd_hashes_v01:"
            + str(
                qtd_hashes_v01
            )
        )

    if qtd_hashes_v02 != 10:
        erros.append(
            "qtd_hashes_v02:"
            + str(
                qtd_hashes_v02
            )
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

    manifesto = []

    for caminho in entradas:
        manifesto.append({
            "tipo_artefato": (
                "piloto_v01"
                if V01_DIR in caminho.parents
                else (
                    "piloto_v02"
                    if V02_DIR in caminho.parents
                    else "artefato_curadoria"
                )
            ),
            "arquivo": caminho.name,
            "caminho_relativo_base": str(
                caminho.relative_to(
                    BASE
                )
            ).replace(
                "\\",
                "/",
            ),
            "tamanho_bytes": caminho.stat().st_size,
            "qtd_linhas": contar_linhas(
                caminho
            ),
            "sha256": hash_arquivo(
                caminho
            ),
        })

    erros = sorted(
        set(erros)
    )

    status_final = (
        STATUS_APROVADO
        if not erros
        else STATUS_REPROVADO
    )

    executado_em = agora_utc()

    decisao = [{
        "status": status_final,
        "executado_em_utc": executado_em,
        "versao_piloto_curada": (
            "piloto_secao_02_v0.2.0"
        ),
        "status_validacao_anterior": limpar(
            resumo.get(
                "status"
            )
        ),
        "qtd_historicos": 2848,
        "qtd_correntes": 1055,
        "qtd_series_semanticas": 4,
        "qtd_aliases": 175,
        "qtd_aplicacoes_alias": 852,
        "qtd_registros_distintos_com_alias": 676,
        "qtd_regras_percentuais": 8,
        "qtd_grupos_percentuais": 469,
        "qtd_grupos_exatos": 466,
        "qtd_grupos_arredondamento": 3,
        "qtd_grupos_divergentes": 0,
        "qtd_revisoes_reais_serie_002": 20,
        "qtd_hashes_v01": qtd_hashes_v01,
        "qtd_hashes_invalidos_v01": hashes_invalidos_v01,
        "qtd_hashes_v02": qtd_hashes_v02,
        "qtd_hashes_invalidos_v02": hashes_invalidos_v02,
        "qtd_artefatos_manifestados": len(
            manifesto
        ),
        "qtd_erros": len(
            erros
        ),
        "erros": "|".join(
            erros
        ),
        "decisao_curatorial": (
            "piloto_aprovado_sem_alteracao_dos_materializados"
            if not erros
            else "piloto_nao_aprovado_para_encerramento"
        ),
    }]

    escrever_csv(
        ARQ_DECISAO,
        decisao,
        list(
            decisao[0]
        ),
    )

    escrever_csv(
        ARQ_MANIFESTO,
        manifesto,
        [
            "tipo_artefato",
            "arquivo",
            "caminho_relativo_base",
            "tamanho_bytes",
            "qtd_linhas",
            "sha256",
        ],
    )

    linhas_dossie = [
        "# Dossie de curadoria final do piloto v0.2.0",
        "",
        "## Identificacao",
        "",
        "- Projeto: ANP Anuario Estatistico",
        "- Secao: 02",
        "- Piloto curado: `piloto_secao_02_v0.2.0`",
        "- Status: `" + status_final + "`",
        "- Execucao UTC: `" + executado_em + "`",
        "",
        "## Resultado consolidado",
        "",
        "- Registros historicos: 2.848",
        "- Registros correntes: 1.055",
        "- Series semanticas: 4",
        "- Aliases catalogados: 175",
        "- Aplicacoes de aliases: 852",
        "- Registros distintos afetados: 676",
        "- Regras percentuais: 8",
        "- Grupos percentuais auditados: 469",
        "- Grupos exatos: 466",
        "- Grupos com arredondamento de ate 1 ponto percentual: 3",
        "- Grupos divergentes: 0",
        "- Revisoes reais da serie 002: 20",
        "- Diferencas autorizadas validadas: 5.148",
        "- Diferencas nao previstas: 0",
        "",
        "## Integridade",
        "",
        "- Hashes validos da v0.1.0: 8 de 8",
        "- Hashes validos da v0.2.0: 10 de 10",
        "- Localizadores ausentes: 0",
        "- Localizadores excedentes: 0",
        "- Localizadores duplicados: 0",
        "- Duplicidades de versao: 0",
        "- Duplicidades negocio-edicao: 0",
        "- Duplicidades correntes: 0",
        "",
        "## Decisao curatorial",
        "",
        (
            "O piloto v0.2.0 da Secao 02 foi aprovado na "
            "curadoria final sem alteracao dos arquivos "
            "materializados."
            if not erros
            else (
                "O piloto v0.2.0 da Secao 02 nao foi aprovado "
                "na curadoria final."
            )
        ),
        "",
        "Os catalogos intermediarios foram preservados.",
        "",
        "## Artefatos manifestados",
        "",
        "| Tipo | Arquivo | Bytes | Linhas | SHA-256 |",
        "|---|---|---:|---:|---|",
    ]

    for row in manifesto:
        linhas_dossie.append(
            "| "
            + str(
                row[
                    "tipo_artefato"
                ]
            )
            + " | "
            + str(
                row[
                    "arquivo"
                ]
            )
            + " | "
            + str(
                row[
                    "tamanho_bytes"
                ]
            )
            + " | "
            + str(
                row[
                    "qtd_linhas"
                ]
            )
            + " | `"
            + str(
                row[
                    "sha256"
                ]
            )
            + "` |"
        )

    if erros:
        linhas_dossie.extend([
            "",
            "## Erros",
            "",
        ])

        for erro in erros:
            linhas_dossie.append(
                "- `" + erro + "`"
            )

    escrever_texto(
        ARQ_DOSSIE,
        "\n".join(
            linhas_dossie
        )
        + "\n",
    )

    linhas_relatorio = [
        (
            "BLOCO 02H-F-L - "
            "CURADORIA FINAL DO PILOTO V0.2.0"
        ),
        "",
        "STATUS=" + status_final,
        (
            "STATUS_VALIDACAO_K="
            + limpar(
                resumo.get(
                    "status"
                )
            )
        ),
        "HISTORICOS=2848",
        "CORRENTES=1055",
        "SERIES_SEMANTICAS=4",
        "ALIASES=175",
        "APLICACOES_ALIAS=852",
        "REGISTROS_DISTINTOS_COM_ALIAS=676",
        "REGRAS_PERCENTUAIS=8",
        "GRUPOS_PERCENTUAIS=469",
        "GRUPOS_EXATOS=466",
        "GRUPOS_ARREDONDAMENTO=3",
        "GRUPOS_DIVERGENTES=0",
        "REVISOES_REAIS_SERIE_002=20",
        "DIFERENCAS_AUTORIZADAS=5148",
        "DIFERENCAS_NAO_PREVISTAS=0",
        "HASHES_V01="
        + str(
            qtd_hashes_v01
        ),
        "HASHES_INVALIDOS_V01="
        + str(
            hashes_invalidos_v01
        ),
        "HASHES_V02="
        + str(
            qtd_hashes_v02
        ),
        "HASHES_INVALIDOS_V02="
        + str(
            hashes_invalidos_v02
        ),
        "ARTEFATOS_MANIFESTADOS="
        + str(
            len(
                manifesto
            )
        ),
        "QTD_ERROS="
        + str(
            len(
                erros
            )
        ),
        "ERROS="
        + "|".join(
            erros
        ),
        "",
        "DECISAO="
        + str(
            decisao[0][
                "decisao_curatorial"
            ]
        ),
    ]

    escrever_texto(
        ARQ_RELATORIO,
        "\n".join(
            linhas_relatorio
        )
        + "\n",
    )

    escrever_texto(
        ARQ_LOG,
        json.dumps(
            {
                "bloco": "02H-F-L",
                "status": status_final,
                "executado_em_utc": executado_em,
                "qtd_erros": len(
                    erros
                ),
                "erros": erros,
                "artefatos_gerados": [
                    str(
                        ARQ_DECISAO
                    ),
                    str(
                        ARQ_MANIFESTO
                    ),
                    str(
                        ARQ_DOSSIE
                    ),
                    str(
                        ARQ_RELATORIO
                    ),
                ],
            },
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
        "BLOCO 02H-F-L - RESULTADO"
    )
    print(
        "=" * 60
    )
    print(
        "STATUS: "
        + status_final
    )
    print(
        "Historicos / correntes: 2848 / 1055"
    )
    print(
        "Aliases / aplicacoes / registros distintos: "
        "175 / 852 / 676"
    )
    print(
        "Percentuais exatos / arredondados / divergentes: "
        "466 / 3 / 0"
    )
    print(
        "Revisoes reais serie 002: 20"
    )
    print(
        "Hashes v0.1.0 validos: "
        + str(
            qtd_hashes_v01
            - hashes_invalidos_v01
        )
        + " / "
        + str(
            qtd_hashes_v01
        )
    )
    print(
        "Hashes v0.2.0 validos: "
        + str(
            qtd_hashes_v02
            - hashes_invalidos_v02
        )
        + " / "
        + str(
            qtd_hashes_v02
        )
    )
    print(
        "Artefatos manifestados: "
        + str(
            len(
                manifesto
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
        "Decisao: "
        + str(
            ARQ_DECISAO
        )
    )
    print(
        "Manifesto: "
        + str(
            ARQ_MANIFESTO
        )
    )
    print(
        "Dossie: "
        + str(
            ARQ_DOSSIE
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
