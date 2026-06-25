from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CURADO_V2_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_curado_secao_01_v2"
)

PUBLICADO_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_publicado_secao_01"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"
DOCS_DIR = DATASET_DIR / "docs"

DOC_PUBLICACAO_DIR = (
    DOCS_DIR
    / "publicacao"
    / "secao_01"
)

DOC_DECISOES_DIR = (
    DOCS_DIR
    / "decisoes"
    / "secao_01"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_MANIFEST_V2 = (
    CATALOGO_DIR
    / "anp_anuario_manifest_curado_secao_01_v2.csv"
)

ARQ_QA_V2 = (
    CATALOGO_DIR
    / "anp_anuario_qa_materializacao_semantica_secao_01_v2.md"
)

ARQ_HISTORICO_V2 = (
    CATALOGO_DIR
    / "anp_anuario_historico_identidade_final_secao_01_v2.csv"
)

ARQ_MASTER_V2 = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_edicao_mais_recente_secao_01_v2.csv"
)

ARQ_MAPA_REIDENTIFICACAO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_reidentificacao_subregional_secao_01.csv"
)

ARQ_MANIFEST_PUBLICADO = (
    CATALOGO_DIR
    / "anp_anuario_manifest_publicado_secao_01.csv"
)

ARQ_REGISTRO_PROMOCAO = (
    CATALOGO_DIR
    / "anp_anuario_registro_promocao_secao_01.json"
)

ARQ_QA_PROMOCAO = (
    CATALOGO_DIR
    / "anp_anuario_qa_promocao_controlada_secao_01.md"
)

ARQ_DOC_PUBLICA = (
    DOC_PUBLICACAO_DIR
    / "README.md"
)

ARQ_DOC_DECISOES = (
    DOC_DECISOES_DIR
    / "indice_decisoes_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02g_c_b_promocao_controlada_secao_01.log"
)

VERSAO_SNAPSHOT = "secao-01-v0.1.0"
TIPO_RELEASE = "snapshot_oficial_parcial"

csv.field_size_limit(
    100 * 1024 * 1024
)


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def timestamp_arquivo() -> str:
    return datetime.now(
        timezone.utc
    ).strftime(
        "%Y%m%dT%H%M%SZ"
    )


def limpar(
    valor: str | None,
) -> str:
    if valor is None:
        return ""

    return str(valor).strip()


def inteiro(
    valor: str | None,
) -> int:
    texto = limpar(valor)

    try:
        return int(texto)

    except Exception:
        return 0


def ler_csv(
    caminho: Path,
    delimiter: str,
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
            delimiter=delimiter,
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
    delimiter: str = ";",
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
            delimiter=delimiter,
            extrasaction="ignore",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


def escrever_texto_atomico(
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
        newline="\\n",
    ) as arquivo:
        arquivo.write(conteudo)

    temporario.replace(caminho)


def escrever_json_atomico(
    caminho: Path,
    conteudo: dict,
) -> None:
    escrever_texto_atomico(
        caminho,
        json.dumps(
            conteudo,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )


def hash_arquivo(
    caminho: Path,
) -> str:
    sha = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        while True:
            bloco = arquivo.read(
                1024 * 1024
            )

            if not bloco:
                break

            sha.update(bloco)

    return sha.hexdigest()


def contar_linhas_csv(
    caminho: Path,
) -> tuple[int, list[str]]:
    registros, campos = ler_csv(
        caminho,
        ",",
    )

    return len(registros), campos


def codigo_por_arquivo(
    caminho: Path,
) -> str:
    match = re.search(
        r"tabela_(\d+)_(\d+)\.csv$",
        caminho.name,
        flags=re.IGNORECASE,
    )

    if not match:
        return caminho.stem

    return (
        f"Tabela {match.group(1)}."
        f"{match.group(2)}"
    )


def obter_backup_disponivel(
    caminho: Path,
) -> Path:
    base_backup = caminho.with_name(
        caminho.name
        + "_backup_"
        + timestamp_arquivo()
    )

    candidato = base_backup
    contador = 1

    while candidato.exists():
        candidato = caminho.with_name(
            base_backup.name
            + f"_{contador:02d}"
        )
        contador += 1

    return candidato


def obter_stale_disponivel(
    caminho: Path,
) -> Path:
    base_stale = caminho.with_name(
        caminho.name
        + "_stale_"
        + timestamp_arquivo()
    )

    candidato = base_stale
    contador = 1

    while candidato.exists():
        candidato = caminho.with_name(
            base_stale.name
            + f"_{contador:02d}"
        )
        contador += 1

    return candidato


def hashes_publicados_iguais(
    diretorio: Path,
    manifest_origem: list[
        dict[str, str]
    ],
) -> bool:
    if not diretorio.exists():
        return False

    for row in manifest_origem:
        origem_relativa = limpar(
            row.get("arquivo_saida")
        )

        nome = Path(
            origem_relativa
        ).name

        publicado = diretorio / nome

        if not publicado.exists():
            return False

        hash_esperado = limpar(
            row.get("sha256")
        )

        if (
            hash_arquivo(publicado)
            != hash_esperado
        ):
            return False

    return True


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOC_PUBLICACAO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOC_DECISOES_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        CURADO_V2_DIR,
        ARQ_MANIFEST_V2,
        ARQ_QA_V2,
        ARQ_HISTORICO_V2,
        ARQ_MASTER_V2,
        ARQ_MAPA_REIDENTIFICACAO,
    ]

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    erros = []

    if ausentes:
        for caminho in ausentes:
            erros.append(
                f"entrada_ausente:{caminho}"
            )

    if erros:
        for erro in erros:
            print(f"[ERRO] {erro}")

        return

    manifest_v2, _ = ler_csv(
        ARQ_MANIFEST_V2,
        ";",
    )

    if len(manifest_v2) != 8:
        erros.append(
            "manifest_v2_quantidade_arquivos_"
            f"esperada_8_observada_"
            f"{len(manifest_v2)}"
        )

    validacoes_origem = []
    total_linhas_origem = 0
    arquivos_origem = []

    ids_globais = set()
    duplicidades_ids = []
    contagem_tipos = Counter()
    contagem_subregional_serie = Counter()
    subregionais_invalidos = []

    for row in manifest_v2:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        arquivo_relativo = limpar(
            row.get("arquivo_saida")
        )

        caminho = (
            DATASET_DIR
            / arquivo_relativo
        )

        arquivos_origem.append(
            caminho
        )

        if not caminho.exists():
            erros.append(
                f"arquivo_v2_ausente:{caminho}"
            )
            continue

        hash_calculado = hash_arquivo(
            caminho
        )

        hash_manifest = limpar(
            row.get("sha256")
        )

        linhas, campos = contar_linhas_csv(
            caminho
        )

        linhas_manifest = inteiro(
            row.get("qtd_linhas")
        )

        total_linhas_origem += linhas

        if hash_calculado != hash_manifest:
            erros.append(
                "hash_origem_divergente:"
                f"{codigo}:{caminho.name}"
            )

        if linhas != linhas_manifest:
            erros.append(
                "linhas_origem_divergentes:"
                f"{codigo}:"
                f"manifest={linhas_manifest}:"
                f"real={linhas}"
            )

        registros, _ = ler_csv(
            caminho,
            ",",
        )

        ids_arquivo = set()

        for numero_linha, registro in enumerate(
            registros,
            start=2,
        ):
            id_identidade = limpar(
                registro.get(
                    "id_identidade_observacao"
                )
            )

            tipo = limpar(
                registro.get(
                    "tipo_identidade"
                )
            )

            contagem_tipos[tipo] += 1

            if not id_identidade:
                erros.append(
                    "id_vazio:"
                    f"{codigo}:{numero_linha}"
                )
                continue

            if id_identidade in ids_arquivo:
                duplicidades_ids.append({
                    "escopo": "arquivo",
                    "codigo_recurso": codigo,
                    "arquivo": caminho.name,
                    "numero_linha": str(
                        numero_linha
                    ),
                    "id_identidade": (
                        id_identidade
                    ),
                })

            ids_arquivo.add(
                id_identidade
            )

            chave_global = (
                codigo,
                id_identidade,
            )

            if chave_global in ids_globais:
                duplicidades_ids.append({
                    "escopo": "global_serie_id",
                    "codigo_recurso": codigo,
                    "arquivo": caminho.name,
                    "numero_linha": str(
                        numero_linha
                    ),
                    "id_identidade": (
                        id_identidade
                    ),
                })

            ids_globais.add(
                chave_global
            )

            if (
                tipo
                == "agregado_subregional_ano"
            ):
                contagem_subregional_serie[
                    codigo
                ] += 1

                pais = limpar(
                    registro.get("pais")
                )

                subregiao = limpar(
                    registro.get(
                        "subregiao_geografica"
                    )
                )

                nivel = limpar(
                    registro.get(
                        "nivel_observacao"
                    )
                )

                if (
                    pais
                    or not subregiao
                    or nivel
                    != "agregado_subregional"
                ):
                    subregionais_invalidos.append({
                        "codigo_recurso": codigo,
                        "arquivo": caminho.name,
                        "numero_linha": str(
                            numero_linha
                        ),
                        "pais": pais,
                        "subregiao": subregiao,
                        "nivel": nivel,
                        "id_identidade": (
                            id_identidade
                        ),
                    })

        validacoes_origem.append({
            "codigo_recurso": codigo,
            "arquivo_origem_v2": str(
                caminho.relative_to(
                    DATASET_DIR
                )
            ).replace("\\", "/"),
            "qtd_linhas_manifest_v2": str(
                linhas_manifest
            ),
            "qtd_linhas_validada": str(
                linhas
            ),
            "qtd_colunas_validada": str(
                len(campos)
            ),
            "sha256_manifest_v2": (
                hash_manifest
            ),
            "sha256_validado_v2": (
                hash_calculado
            ),
            "fl_hash_origem_ok": (
                "1"
                if hash_calculado
                == hash_manifest
                else "0"
            ),
            "fl_linhas_origem_ok": (
                "1"
                if linhas
                == linhas_manifest
                else "0"
            ),
        })

    if duplicidades_ids:
        erros.append(
            "ids_duplicados_v2:"
            f"{len(duplicidades_ids)}"
        )

    if subregionais_invalidos:
        erros.append(
            "subregionais_invalidos_v2:"
            f"{len(subregionais_invalidos)}"
        )

    criterios_pre_promocao = {
        "oito_arquivos_manifest_v2": (
            len(manifest_v2) == 8
        ),
        "oito_arquivos_fisicos_v2": (
            len(
                [
                    caminho
                    for caminho
                    in arquivos_origem
                    if caminho.exists()
                ]
            )
            == 8
        ),
        "8520_linhas_v2": (
            total_linhas_origem == 8520
        ),
        "8520_ids_unicos": (
            len(ids_globais) == 8520
        ),
        "124_agregados_subregionais": (
            contagem_tipos[
                "agregado_subregional_ano"
            ]
            == 124
        ),
        "tabela_1_3_com_62_subregionais": (
            contagem_subregional_serie[
                "Tabela 1.3"
            ]
            == 62
        ),
        "tabela_1_8_com_62_subregionais": (
            contagem_subregional_serie[
                "Tabela 1.8"
            ]
            == 62
        ),
        "zero_subregionais_invalidos": (
            len(subregionais_invalidos)
            == 0
        ),
        "zero_ids_duplicados": (
            len(duplicidades_ids)
            == 0
        ),
        "nenhum_erro_pre_promocao": (
            len(erros) == 0
        ),
    }

    if not all(
        criterios_pre_promocao.values()
    ):
        status = (
            "PROMOCAO_NAO_EXECUTADA_"
            "POR_FALHA_NA_PREVALIDACAO"
        )

        linhas_qa = [
            "# Promoção Controlada — Seção 1",
            "",
            f"Data da execução UTC: {agora_utc()}",
            "",
            f"Status: **{status}**",
            "",
            "## Critérios de pré-validação",
            "",
        ]

        for criterio, aprovado in (
            criterios_pre_promocao.items()
        ):
            linhas_qa.append(
                f"- {criterio}: "
                f"{'OK' if aprovado else 'REVISAR'}"
            )

        if erros:
            linhas_qa.extend([
                "",
                "## Erros",
                "",
            ])

            for erro in erros:
                linhas_qa.append(
                    f"- {erro}"
                )

        linhas_qa.append("")

        escrever_texto_atomico(
            ARQ_QA_PROMOCAO,
            "\n".join(linhas_qa),
        )

        print(
            "[ATENCAO] A promocao nao foi executada."
        )
        print(
            "[ATENCAO] Consulte o QA:"
        )
        print(ARQ_QA_PROMOCAO)
        return

    publicacao_ja_identica = (
        hashes_publicados_iguais(
            PUBLICADO_DIR,
            manifest_v2,
        )
    )

    backup_criado = ""
    modo_promocao = ""

    if publicacao_ja_identica:
        modo_promocao = (
            "publicacao_existente_com_"
            "mesmos_hashes"
        )

        print(
            "[INFO] A pasta publicada ja possui "
            "os mesmos arquivos e hashes."
        )

    else:
        temp_dir = PUBLICADO_DIR.with_name(
            PUBLICADO_DIR.name
            + "_tmp_promocao"
        )

        if temp_dir.exists():
            stale = obter_stale_disponivel(
                temp_dir
            )

            temp_dir.rename(
                stale
            )

            print(
                "[INFO] Temporario anterior "
                f"preservado em: {stale}"
            )

        temp_dir.mkdir(
            parents=True,
            exist_ok=False,
        )

        for caminho_origem in arquivos_origem:
            destino = (
                temp_dir
                / caminho_origem.name
            )

            shutil.copy2(
                caminho_origem,
                destino,
            )

            if (
                hash_arquivo(destino)
                != hash_arquivo(
                    caminho_origem
                )
            ):
                erros.append(
                    "hash_copia_temporaria_"
                    f"divergente:{destino.name}"
                )

        if erros:
            modo_promocao = (
                "promocao_interrompida_"
                "apos_copia_temporaria"
            )

        else:
            if PUBLICADO_DIR.exists():
                backup = (
                    obter_backup_disponivel(
                        PUBLICADO_DIR
                    )
                )

                PUBLICADO_DIR.rename(
                    backup
                )

                backup_criado = str(
                    backup
                )

                print(
                    "[INFO] Publicacao anterior "
                    f"preservada em: {backup}"
                )

            temp_dir.rename(
                PUBLICADO_DIR
            )

            modo_promocao = (
                "nova_promocao_realizada"
            )

    manifest_publicado = []
    total_linhas_publicadas = 0
    arquivos_publicados_ok = 0

    for origem_row in manifest_v2:
        codigo = limpar(
            origem_row.get(
                "codigo_recurso"
            )
        )

        origem_relativa = limpar(
            origem_row.get(
                "arquivo_saida"
            )
        )

        nome_arquivo = Path(
            origem_relativa
        ).name

        origem = (
            DATASET_DIR
            / origem_relativa
        )

        publicado = (
            PUBLICADO_DIR
            / nome_arquivo
        )

        hash_origem = hash_arquivo(
            origem
        )

        hash_publicado = (
            hash_arquivo(publicado)
            if publicado.exists()
            else ""
        )

        linhas_publicadas = 0
        campos_publicados = []

        if publicado.exists():
            (
                linhas_publicadas,
                campos_publicados,
            ) = contar_linhas_csv(
                publicado
            )

        hash_ok = (
            hash_origem
            == hash_publicado
            == limpar(
                origem_row.get("sha256")
            )
        )

        linhas_ok = (
            linhas_publicadas
            == inteiro(
                origem_row.get(
                    "qtd_linhas"
                )
            )
        )

        if hash_ok and linhas_ok:
            arquivos_publicados_ok += 1

        total_linhas_publicadas += (
            linhas_publicadas
        )

        manifest_publicado.append({
            "versao_snapshot": (
                VERSAO_SNAPSHOT
            ),
            "tipo_release": (
                TIPO_RELEASE
            ),
            "codigo_recurso": codigo,
            "arquivo_origem_v2": (
                origem_relativa
            ),
            "arquivo_publicado": str(
                publicado.relative_to(
                    DATASET_DIR
                )
            ).replace("\\", "/"),
            "qtd_linhas": str(
                linhas_publicadas
            ),
            "qtd_colunas": str(
                len(campos_publicados)
            ),
            "colunas_json": (
                json.dumps(
                    campos_publicados,
                    ensure_ascii=False,
                )
            ),
            "sha256_origem_v2": (
                hash_origem
            ),
            "sha256_publicado": (
                hash_publicado
            ),
            "fl_hash_reconciliado": (
                "1" if hash_ok else "0"
            ),
            "fl_linhas_reconciliadas": (
                "1" if linhas_ok else "0"
            ),
            "status": (
                "publicado_snapshot_"
                "oficial_parcial"
                if hash_ok and linhas_ok
                else "revisar_publicacao"
            ),
        })

    campos_manifest_publicado = [
        "versao_snapshot",
        "tipo_release",
        "codigo_recurso",
        "arquivo_origem_v2",
        "arquivo_publicado",
        "qtd_linhas",
        "qtd_colunas",
        "colunas_json",
        "sha256_origem_v2",
        "sha256_publicado",
        "fl_hash_reconciliado",
        "fl_linhas_reconciliadas",
        "status",
    ]

    escrever_csv_atomico(
        ARQ_MANIFEST_PUBLICADO,
        manifest_publicado,
        campos_manifest_publicado,
        ";",
    )

    manifesto_na_pasta = (
        PUBLICADO_DIR
        / "manifest_secao_01.csv"
    )

    escrever_csv_atomico(
        manifesto_na_pasta,
        manifest_publicado,
        campos_manifest_publicado,
        ";",
    )

    checksums = []

    for row in manifest_publicado:
        checksums.append(
            f"{row['sha256_publicado']}  "
            f"{Path(row['arquivo_publicado']).name}"
        )

    escrever_texto_atomico(
        PUBLICADO_DIR
        / "SHA256SUMS.txt",
        "\n".join(checksums) + "\n",
    )

    registro_promocao = {
        "versao_snapshot": VERSAO_SNAPSHOT,
        "tipo_release": TIPO_RELEASE,
        "status_escopo": (
            "secao_01_concluida_"
            "aguardando_consolidacao_global"
        ),
        "data_promocao_utc": agora_utc(),
        "modo_promocao": modo_promocao,
        "diretorio_origem_v2": str(
            CURADO_V2_DIR
        ),
        "diretorio_publicado": str(
            PUBLICADO_DIR
        ),
        "backup_publicacao_anterior": (
            backup_criado
        ),
        "qtd_arquivos_dados": len(
            manifest_publicado
        ),
        "qtd_linhas_dados": (
            total_linhas_publicadas
        ),
        "qtd_identidades": 8520,
        "qtd_agregados_subregionais": 124,
        "qtd_linhas_historicas": 38299,
        "politica_consumo": {
            "kaggle": (
                "usar futura release consolidada"
            ),
            "postgresql": (
                "usar futura release consolidada"
            ),
            "aplicativo": (
                "usar futura release consolidada"
            ),
            "analises": (
                "usar futura release consolidada"
            ),
            "snapshot_secao_01": (
                "fonte oficial parcial validada"
            ),
        },
        "fontes_tecnicas": {
            "manifest_v2": str(
                ARQ_MANIFEST_V2
            ),
            "qa_v2": str(
                ARQ_QA_V2
            ),
            "historico_v2": str(
                ARQ_HISTORICO_V2
            ),
            "master_v2": str(
                ARQ_MASTER_V2
            ),
            "mapa_reidentificacao": str(
                ARQ_MAPA_REIDENTIFICACAO
            ),
        },
    }

    escrever_json_atomico(
        ARQ_REGISTRO_PROMOCAO,
        registro_promocao,
    )

    escrever_json_atomico(
        PUBLICADO_DIR
        / "VERSION.json",
        registro_promocao,
    )

    tabelas_documentacao = [
        (
            "Tabela 1.1",
            "Reservas provadas de petróleo",
            "bilhões de barris",
        ),
        (
            "Tabela 1.2",
            "Produção de petróleo",
            "mil barris por dia",
        ),
        (
            "Tabela 1.3",
            "Consumo de petróleo",
            "mil barris por dia",
        ),
        (
            "Tabela 1.4",
            "Capacidade de refino",
            "mil barris por dia",
        ),
        (
            "Tabela 1.5",
            "Preço médio spot de petróleo",
            "US$ por barril",
        ),
        (
            "Tabela 1.6",
            "Reservas provadas de gás natural",
            "trilhões de metros cúbicos",
        ),
        (
            "Tabela 1.7",
            "Produção de gás natural",
            "bilhões de metros cúbicos",
        ),
        (
            "Tabela 1.8",
            "Consumo de gás natural",
            "bilhões de metros cúbicos",
        ),
    ]

    linhas_doc = []
    linhas_doc.append(
        "# ANP — Seção 1: Panorama Internacional"
    )
    linhas_doc.append("")
    linhas_doc.append(
        f"Versão do snapshot: `{VERSAO_SNAPSHOT}`"
    )
    linhas_doc.append("")
    linhas_doc.append(
        "Este diretório contém o snapshot oficial parcial "
        "da Seção 1 do Anuário Estatístico da ANP."
    )
    linhas_doc.append("")
    linhas_doc.append(
        "A release consolidada do projeto será gerada "
        "somente após o tratamento das demais seções."
    )
    linhas_doc.append("")
    linhas_doc.append("## Conteúdo")
    linhas_doc.append("")

    for codigo, descricao, unidade in (
        tabelas_documentacao
    ):
        quantidade = next(
            (
                row["qtd_linhas"]
                for row
                in manifest_publicado
                if row[
                    "codigo_recurso"
                ]
                == codigo
            ),
            "0",
        )

        linhas_doc.append(
            f"- **{codigo}** — {descricao}; "
            f"unidade: {unidade}; "
            f"linhas: {quantidade}."
        )

    linhas_doc.append("")
    linhas_doc.append("## Regra de consolidação")
    linhas_doc.append("")
    linhas_doc.append(
        "Para cada identidade estatística foi selecionada "
        "a edição oficial mais recente disponível."
    )
    linhas_doc.append(
        "As edições anteriores permanecem preservadas no "
        "catálogo histórico técnico."
    )
    linhas_doc.append("")
    linhas_doc.append("## Identidade estatística")
    linhas_doc.append("")
    linhas_doc.append(
        "- País específico: série, país e ano da observação."
    )
    linhas_doc.append(
        "- Agregado regional: série, região agregada e ano."
    )
    linhas_doc.append(
        "- Agregado sub-regional: série, sub-região e ano."
    )
    linhas_doc.append(
        "- Tipo de petróleo: série, tipo de petróleo e ano."
    )
    linhas_doc.append(
        "- Outros agregados: dimensões contextuais e ano."
    )
    linhas_doc.append("")
    linhas_doc.append(
        "Bloco e região são atributos classificatórios da "
        "edição para observações de países."
    )
    linhas_doc.append("")
    linhas_doc.append("## Qualidade e rastreabilidade")
    linhas_doc.append("")
    linhas_doc.append(
        "- 8.520 identidades consolidadas."
    )
    linhas_doc.append(
        "- 38.299 ocorrências históricas preservadas."
    )
    linhas_doc.append(
        "- 124 identidades sub-regionais corrigidas."
    )
    linhas_doc.append(
        "- 0 colisões após a correção semântica."
    )
    linhas_doc.append(
        "- Todos os arquivos possuem SHA-256 no manifesto."
    )
    linhas_doc.append("")
    linhas_doc.append("## Uso")
    linhas_doc.append("")
    linhas_doc.append(
        "Este snapshot é a referência oficial parcial da "
        "Seção 1."
    )
    linhas_doc.append(
        "Kaggle, PostgreSQL, aplicativo e análises utilizarão "
        "a futura release consolidada de todas as seções."
    )
    linhas_doc.append("")
    linhas_doc.append("## Fonte")
    linhas_doc.append("")
    linhas_doc.append(
        "Agência Nacional do Petróleo, Gás Natural e "
        "Biocombustíveis — ANP."
    )
    linhas_doc.append("")

    conteudo_doc_publica = "\n".join(
        linhas_doc
    )

    escrever_texto_atomico(
        ARQ_DOC_PUBLICA,
        conteudo_doc_publica,
    )

    escrever_texto_atomico(
        PUBLICADO_DIR
        / "README.md",
        conteudo_doc_publica,
    )

    linhas_decisoes = [
        "# Índice de Decisões — Seção 1",
        "",
        "Este documento registra as principais descobertas "
        "que fundamentaram a versão oficial da Seção 1.",
        "",
        "## Decisões principais",
        "",
        "1. A edição oficial mais recente disponível prevalece "
        "para cada identidade estatística.",
        "2. Edições anteriores permanecem preservadas para "
        "auditoria e análise de revisões.",
        "3. Bloco e região não integram a identidade de países; "
        "são atributos classificatórios da edição.",
        "4. Agregados regionais possuem identidade própria.",
        "5. África Central, África Ocidental, África Oriental "
        "e América Central são agregados sub-regionais, "
        "não países.",
        "6. Belarus, Guiana e o agregado Oriente Médio foram "
        "tratados como mudanças reais de cobertura.",
        "7. O cabeçalho anômalo da Tabela 1.7 de 2019 foi "
        "preservado na origem e corrigido semanticamente "
        "na camada tratada.",
        "",
        "## Evidências técnicas preservadas",
        "",
        "- `anp_anuario_qa_reprocessamento_historico_harmonizado_secao_01.md`",
        "- `anp_anuario_qa_magnitude_harmonizada_janela_temporal_secao_01.md`",
        "- `anp_anuario_qa_chave_identidade_observacao_secao_01.md`",
        "- `anp_anuario_qa_identidade_refinada_agregados_secao_01.md`",
        "- `anp_anuario_qa_curadoria_final_secao_01.md`",
        "- `anp_anuario_qa_auditoria_nivel_observacao_secao_01.md`",
        "- `anp_anuario_qa_materializacao_semantica_secao_01_v2.md`",
        "- `anp_anuario_mapa_reidentificacao_subregional_secao_01.csv`",
        "",
        "## Relação com a documentação pública",
        "",
        "A documentação pública descreve o dado final.",
        "Este índice preserva as descobertas e decisões que "
        "explicam por que o dado final possui essa estrutura.",
        "",
    ]

    escrever_texto_atomico(
        ARQ_DOC_DECISOES,
        "\n".join(linhas_decisoes),
    )

    criterios_pos_promocao = {
        "oito_arquivos_publicados": (
            len(manifest_publicado) == 8
        ),
        "oito_arquivos_reconciliados": (
            arquivos_publicados_ok == 8
        ),
        "8520_linhas_publicadas": (
            total_linhas_publicadas
            == 8520
        ),
        "manifest_publicado_gerado": (
            ARQ_MANIFEST_PUBLICADO.exists()
        ),
        "version_json_gerado": (
            (
                PUBLICADO_DIR
                / "VERSION.json"
            ).exists()
        ),
        "checksums_gerados": (
            (
                PUBLICADO_DIR
                / "SHA256SUMS.txt"
            ).exists()
        ),
        "documentacao_publica_gerada": (
            ARQ_DOC_PUBLICA.exists()
        ),
        "indice_decisoes_gerado": (
            ARQ_DOC_DECISOES.exists()
        ),
        "registro_promocao_gerado": (
            ARQ_REGISTRO_PROMOCAO.exists()
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_SNAPSHOT_OFICIAL_PARCIAL_SECAO_01"
        if all(
            criterios_pos_promocao.values()
        )
        else "REVISAR_PROMOCAO_SECAO_01"
    )

    linhas_qa = []
    linhas_qa.append(
        "# Promoção Controlada — Seção 1"
    )
    linhas_qa.append("")
    linhas_qa.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas_qa.append("")
    linhas_qa.append(
        f"Status: **{status}**"
    )
    linhas_qa.append("")
    linhas_qa.append("## Resultado")
    linhas_qa.append("")
    linhas_qa.append(
        f"- Versão: `{VERSAO_SNAPSHOT}`"
    )
    linhas_qa.append(
        f"- Tipo: `{TIPO_RELEASE}`"
    )
    linhas_qa.append(
        f"- Modo de promoção: "
        f"`{modo_promocao}`"
    )
    linhas_qa.append(
        f"- Arquivos publicados: "
        f"{len(manifest_publicado)}"
    )
    linhas_qa.append(
        f"- Arquivos reconciliados: "
        f"{arquivos_publicados_ok}"
    )
    linhas_qa.append(
        f"- Linhas publicadas: "
        f"{total_linhas_publicadas}"
    )
    linhas_qa.append(
        f"- Backup anterior: "
        f"`{backup_criado or 'não necessário'}`"
    )
    linhas_qa.append("")
    linhas_qa.append(
        "## Relação com a release consolidada"
    )
    linhas_qa.append("")
    linhas_qa.append(
        "Este snapshot encerra oficialmente a Seção 1, "
        "mas ainda não representa a release final completa "
        "do Anuário."
    )
    linhas_qa.append(
        "Aplicativo, PostgreSQL, Kaggle e análises serão "
        "ligados à release consolidada após o tratamento "
        "das demais seções."
    )
    linhas_qa.append("")
    linhas_qa.append("## Critérios")
    linhas_qa.append("")

    for criterio, aprovado in (
        criterios_pos_promocao.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros",
            "",
        ])

        for erro in erros:
            linhas_qa.append(
                f"- {erro}"
            )

    linhas_qa.append("")

    escrever_texto_atomico(
        ARQ_QA_PROMOCAO,
        "\n".join(linhas_qa),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"versao={VERSAO_SNAPSHOT} | "
            f"modo={modo_promocao} | "
            f"arquivos={len(manifest_publicado)} | "
            f"arquivos_ok={arquivos_publicados_ok} | "
            f"linhas={total_linhas_publicadas} | "
            f"backup={backup_criado or 'nao'} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Promocao controlada concluida."
    )
    print(
        f"[OK] Versao: {VERSAO_SNAPSHOT}"
    )
    print(
        f"[OK] Modo: {modo_promocao}"
    )
    print(
        f"[OK] Arquivos publicados: "
        f"{len(manifest_publicado)}"
    )
    print(
        f"[OK] Arquivos reconciliados: "
        f"{arquivos_publicados_ok}"
    )
    print(
        f"[OK] Linhas publicadas: "
        f"{total_linhas_publicadas}"
    )
    print(
        f"[OK] Backup anterior: "
        f"{backup_criado or 'nao necessario'}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Diretorio publicado: "
        f"{PUBLICADO_DIR}"
    )
    print(
        f"[OK] Manifest publicado: "
        f"{ARQ_MANIFEST_PUBLICADO}"
    )
    print(
        f"[OK] Registro de promocao: "
        f"{ARQ_REGISTRO_PROMOCAO}"
    )
    print(
        f"[OK] Documentacao publica: "
        f"{ARQ_DOC_PUBLICA}"
    )
    print(
        f"[OK] Indice de decisoes: "
        f"{ARQ_DOC_DECISOES}"
    )
    print(
        f"[OK] QA: {ARQ_QA_PROMOCAO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
