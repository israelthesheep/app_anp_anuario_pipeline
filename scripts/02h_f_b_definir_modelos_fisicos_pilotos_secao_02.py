from __future__ import annotations

import csv
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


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

ARQ_RESUMO_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_inventario_fisico_secao_02.csv"
)

ARQ_PLANEJAMENTO = (
    CATALOGO_DIR
    / "anp_anuario_planejamento_materializacao_series_secao_02.csv"
)

ARQ_INVENTARIO_FISICO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_mapa_colunas_fisicas_candidatas_secao_02.csv"
)

ARQ_FAMILIAS = (
    CATALOGO_DIR
    / "anp_anuario_familias_fisicas_candidatas_secao_02.csv"
)

ARQ_MODELOS = (
    CATALOGO_DIR
    / "anp_anuario_modelos_fisicos_canonicos_secao_02.csv"
)

ARQ_MAPA_SERIES_MODELOS = (
    CATALOGO_DIR
    / "anp_anuario_mapa_series_modelos_fisicos_secao_02.csv"
)

ARQ_REGRAS_IDENTIDADE = (
    CATALOGO_DIR
    / "anp_anuario_regras_identidade_versionamento_secao_02.csv"
)

ARQ_PILOTOS = (
    CATALOGO_DIR
    / "anp_anuario_selecao_pilotos_materializacao_secao_02.csv"
)

ARQ_BACKLOG_ALTA = (
    CATALOGO_DIR
    / "anp_anuario_backlog_adaptadores_alta_complexidade_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_modelagem_fisica_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_modelagem_fisica_secao_02.md"
)

ARQ_DECISAO = (
    DOCS_DIR
    / "modelos_fisicos_e_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_b_modelos_fisicos_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_b_modelos_fisicos_pilotos_secao_02.log"
)

STATUS_INVENTARIO_ESPERADO = (
    "APROVADO_INVENTARIO_FISICO_ORIENTADO_PELAS_"
    "SERIES_PARA_MODELAGEM_DA_MATERIALIZACAO_SECAO_02"
)

MAPA_MODELOS = {
    "modelo_longo_por_serie": (
        "observacao_longa_versionada"
    ),
    "modelo_tabular_com_ano_edicao": (
        "snapshot_tabular_versionado"
    ),
    "modelo_cadastral_versionado": (
        "cadastro_versionado"
    ),
    "modelo_especifico_por_serie": (
        "adaptador_especifico"
    ),
}

PILOTOS_DEFINIDOS = [
    {
        "id_serie_semantica": (
            "serie_semantica_secao_02_086"
        ),
        "tipo_piloto": (
            "observacao_longa_medida_unica"
        ),
        "ordem_execucao": "1",
        "objetivo": (
            "Validar ano de observacao, ano de edicao, "
            "revisoes historicas e medida numerica unica."
        ),
    },
    {
        "id_serie_semantica": (
            "serie_semantica_secao_02_099"
        ),
        "tipo_piloto": (
            "observacao_longa_multiplas_medidas"
        ),
        "ordem_execucao": "2",
        "objetivo": (
            "Validar despivotamento de multiplas medidas "
            "para medida_codigo e valor."
        ),
    },
    {
        "id_serie_semantica": (
            "serie_semantica_secao_02_090"
        ),
        "tipo_piloto": (
            "snapshot_tabular_por_edicao"
        ),
        "ordem_execucao": "3",
        "objetivo": (
            "Validar snapshots anuais sem ano de observacao "
            "explicito no arquivo."
        ),
    },
    {
        "id_serie_semantica": (
            "serie_semantica_secao_02_002"
        ),
        "tipo_piloto": (
            "cadastro_versionado"
        ),
        "ordem_execucao": "4",
        "objetivo": (
            "Validar identidade cadastral, alteracoes entre "
            "edicoes e derivacao do estado corrente."
        ),
    },
]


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

    return " ".join(
        str(valor)
        .replace("\xa0", " ")
        .split()
    )


def inteiro(
    valor: str | None,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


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
        writer.writerows(
            registros
        )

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
        conteudo.encode(
            "utf-8"
        )
    )

    temporario.replace(
        caminho
    )


def itens_pipe(
    valor: str | None,
) -> list[str]:
    return [
        limpar(item)
        for item in limpar(valor).split("|")
        if limpar(item)
    ]


def juntar_pipe(
    valores: list[str],
) -> str:
    vistos = set()
    saida = []

    for valor in valores:
        valor = limpar(valor)

        if not valor:
            continue

        if valor in vistos:
            continue

        vistos.add(valor)
        saida.append(valor)

    return "|".join(saida)


def chave_negocio_candidata(
    modelo: str,
    dimensoes: list[str],
) -> str:
    if not dimensoes:
        return (
            "DEFINIR_NO_MAPEAMENTO_DA_SERIE"
        )

    if modelo == (
        "observacao_longa_versionada"
    ):
        return juntar_pipe(
            dimensoes
            + [
                "ano_observacao",
                "medida_codigo",
            ]
        )

    if modelo == (
        "snapshot_tabular_versionado"
    ):
        return juntar_pipe(
            dimensoes
            + [
                "medida_codigo",
            ]
        )

    if modelo == "cadastro_versionado":
        return juntar_pipe(
            dimensoes
        )

    return (
        "DEFINIR_NO_ADAPTADOR_ESPECIFICO"
    )


def regra_corrente(
    modelo: str,
) -> str:
    if modelo == (
        "observacao_longa_versionada"
    ):
        return (
            "Para cada chave de negocio, selecionar a maior "
            "ano_edicao; preservar todas as versoes no historico."
        )

    if modelo in {
        "snapshot_tabular_versionado",
        "cadastro_versionado",
    }:
        return (
            "Para cada chave de negocio, selecionar o registro "
            "da maior ano_edicao; preservar os snapshots anteriores."
        )

    return (
        "Definir no adaptador da serie antes da materializacao."
    )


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
        ARQ_RESUMO_INVENTARIO,
        ARQ_PLANEJAMENTO,
        ARQ_INVENTARIO_FISICO,
        ARQ_COLUNAS,
        ARQ_FAMILIAS,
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

    resumo_inventario = ler_csv(
        ARQ_RESUMO_INVENTARIO
    )

    planejamento = ler_csv(
        ARQ_PLANEJAMENTO
    )

    inventario_fisico = ler_csv(
        ARQ_INVENTARIO_FISICO
    )

    colunas = ler_csv(
        ARQ_COLUNAS
    )

    familias = ler_csv(
        ARQ_FAMILIAS
    )

    erros: list[str] = []

    status_inventario = (
        limpar(
            resumo_inventario[0].get(
                "status"
            )
        )
        if resumo_inventario
        else ""
    )

    if (
        status_inventario
        != STATUS_INVENTARIO_ESPERADO
    ):
        erros.append(
            "inventario_fisico_nao_aprovado:"
            + status_inventario
        )

    modelos = [
        {
            "id_modelo_fisico": (
                "observacao_longa_versionada"
            ),
            "descricao": (
                "Observacoes em formato longo, com dimensoes, "
                "ano de observacao, medida, valor e unidade."
            ),
            "granularidade": (
                "uma versao de uma medida para uma combinacao "
                "de dimensoes e ano de observacao"
            ),
            "tabela_postgresql_candidata": (
                "secao_02.observacoes_versionadas"
            ),
            "exportacao_publica_candidata": (
                "series/<id_serie>/historico.csv e atual.csv"
            ),
            "fl_preserva_historico": "1",
            "fl_gera_versao_corrente": "1",
            "status_modelo": (
                "modelo_canonico_aprovado_para_especificacao"
            ),
        },
        {
            "id_modelo_fisico": (
                "snapshot_tabular_versionado"
            ),
            "descricao": (
                "Registros tabulares cujo tempo principal e "
                "o ano da edicao do Anuario."
            ),
            "granularidade": (
                "uma versao de um registro de negocio "
                "em uma edicao do Anuario"
            ),
            "tabela_postgresql_candidata": (
                "secao_02.snapshots_versionados"
            ),
            "exportacao_publica_candidata": (
                "series/<id_serie>/historico.csv e atual.csv"
            ),
            "fl_preserva_historico": "1",
            "fl_gera_versao_corrente": "1",
            "status_modelo": (
                "modelo_canonico_aprovado_para_especificacao"
            ),
        },
        {
            "id_modelo_fisico": (
                "cadastro_versionado"
            ),
            "descricao": (
                "Entidades cadastrais publicadas em diferentes "
                "edicoes, com acompanhamento de alteracoes."
            ),
            "granularidade": (
                "uma versao cadastral de uma entidade "
                "em uma edicao do Anuario"
            ),
            "tabela_postgresql_candidata": (
                "secao_02.cadastros_versionados"
            ),
            "exportacao_publica_candidata": (
                "series/<id_serie>/historico.csv e atual.csv"
            ),
            "fl_preserva_historico": "1",
            "fl_gera_versao_corrente": "1",
            "status_modelo": (
                "modelo_canonico_aprovado_para_especificacao"
            ),
        },
        {
            "id_modelo_fisico": (
                "adaptador_especifico"
            ),
            "descricao": (
                "Estruturas que exigem regras particulares antes "
                "de serem convertidas para uma saida publica."
            ),
            "granularidade": (
                "definida individualmente para cada serie"
            ),
            "tabela_postgresql_candidata": (
                "definir_apos_especificacao_do_adaptador"
            ),
            "exportacao_publica_candidata": (
                "definir_apos_especificacao_do_adaptador"
            ),
            "fl_preserva_historico": "1",
            "fl_gera_versao_corrente": "1",
            "status_modelo": (
                "modelo_canonico_aprovado_para_especificacao"
            ),
        },
    ]

    regras = []

    campos_linhagem = [
        (
            "id_serie_semantica",
            "Identificador da serie semantica final.",
        ),
        (
            "id_episodio_final",
            "Identificador do episodio semantico final.",
        ),
        (
            "codigo_recurso_refinado",
            "Codigo editorial publicado pela ANP.",
        ),
        (
            "ano_edicao",
            "Ano do Anuario que publicou a versao.",
        ),
        (
            "arquivo_relativo",
            "Caminho relativo do CSV de origem.",
        ),
        (
            "linha_origem",
            "Numero da linha no CSV de origem.",
        ),
        (
            "hash_linha_origem",
            "Hash da linha original antes do tratamento.",
        ),
        (
            "versao_modelo_transformacao",
            "Versao das regras de transformacao aplicadas.",
        ),
    ]

    ordem = 0

    for campo, descricao in campos_linhagem:
        ordem += 1

        regras.append({
            "id_modelo_fisico": (
                "todos_os_modelos"
            ),
            "tipo_regra": (
                "campo_linhagem_obrigatorio"
            ),
            "ordem_regra": str(ordem),
            "campo_ou_expressao": campo,
            "descricao": descricao,
            "fl_obrigatoria": "1",
            "status_regra": (
                "regra_aprovada_para_especificacao"
            ),
        })

    regras_modelos = {
        "observacao_longa_versionada": [
            (
                "chave_negocio",
                (
                    "dimensoes_canonicas + ano_observacao "
                    "+ medida_codigo"
                ),
                (
                    "Identifica a observacao independentemente "
                    "da edicao que a publicou."
                ),
            ),
            (
                "chave_versao",
                (
                    "chave_negocio_hash + ano_edicao + "
                    "id_episodio_final + hash_linha_origem"
                ),
                (
                    "Identifica uma versao publicada da observacao."
                ),
            ),
            (
                "regra_corrente",
                (
                    "maior ano_edicao por chave_negocio_hash"
                ),
                (
                    "A versao corrente e derivada sem apagar "
                    "as versoes anteriores."
                ),
            ),
            (
                "despivotamento",
                (
                    "uma linha por medida_codigo e valor"
                ),
                (
                    "Arquivos com varias medidas devem ser "
                    "convertidos para formato longo."
                ),
            ),
        ],
        "snapshot_tabular_versionado": [
            (
                "chave_negocio",
                (
                    "dimensoes_canonicas + medida_codigo"
                ),
                (
                    "Identifica o registro sem utilizar o ano "
                    "da edicao como atributo do negocio."
                ),
            ),
            (
                "chave_versao",
                (
                    "chave_negocio_hash + ano_edicao + "
                    "id_episodio_final + hash_linha_origem"
                ),
                (
                    "Identifica o snapshot publicado em cada edicao."
                ),
            ),
            (
                "regra_corrente",
                (
                    "maior ano_edicao por chave_negocio_hash"
                ),
                (
                    "O estado corrente e derivado da edicao "
                    "mais recente."
                ),
            ),
        ],
        "cadastro_versionado": [
            (
                "chave_negocio",
                (
                    "dimensoes_identificadoras_canonicas"
                ),
                (
                    "Identifica a entidade cadastral ao longo "
                    "das edicoes."
                ),
            ),
            (
                "chave_versao",
                (
                    "chave_negocio_hash + ano_edicao + "
                    "id_episodio_final + hash_linha_origem"
                ),
                (
                    "Identifica cada versao cadastral publicada."
                ),
            ),
            (
                "regra_corrente",
                (
                    "maior ano_edicao por chave_negocio_hash"
                ),
                (
                    "A situacao corrente e derivada; o historico "
                    "permanece integral."
                ),
            ),
        ],
        "adaptador_especifico": [
            (
                "chave_negocio",
                (
                    "definir_na_especificacao_individual"
                ),
                (
                    "A chave sera aprovada antes da transformacao."
                ),
            ),
            (
                "chave_versao",
                (
                    "incluir ano_edicao e linhagem da origem"
                ),
                (
                    "Mesmo adaptadores especificos devem preservar "
                    "todas as publicacoes."
                ),
            ),
        ],
    }

    for modelo, regras_do_modelo in (
        regras_modelos.items()
    ):
        for (
            tipo,
            expressao,
            descricao,
        ) in regras_do_modelo:
            ordem += 1

            regras.append({
                "id_modelo_fisico": modelo,
                "tipo_regra": tipo,
                "ordem_regra": str(ordem),
                "campo_ou_expressao": expressao,
                "descricao": descricao,
                "fl_obrigatoria": "1",
                "status_regra": (
                    "regra_aprovada_para_especificacao"
                ),
            })

    mapa_series = []

    for row in planejamento:
        serie = limpar(
            row.get(
                "id_serie_semantica"
            )
        )

        modelo_candidato = limpar(
            row.get(
                "modelo_materializacao_candidato"
            )
        )

        modelo_canonico = MAPA_MODELOS.get(
            modelo_candidato,
            "",
        )

        if not modelo_canonico:
            erros.append(
                "modelo_candidato_nao_mapeado:"
                f"{serie}:{modelo_candidato}"
            )

            modelo_canonico = (
                "adaptador_especifico"
            )

        complexidade = limpar(
            row.get(
                "complexidade_fisica"
            )
        )

        qtd_assinaturas_exatas = inteiro(
            row.get(
                "qtd_assinaturas_exatas"
            )
        )

        qtd_assinaturas_estruturais = inteiro(
            row.get(
                "qtd_assinaturas_estruturais"
            )
        )

        if complexidade == "alta":
            estrategia = (
                "adaptador_especifico_obrigatorio"
            )

        elif (
            qtd_assinaturas_exatas > 1
            or qtd_assinaturas_estruturais > 1
        ):
            estrategia = (
                "adaptador_de_familia_com_mapa_de_colunas"
            )

        else:
            estrategia = (
                "adaptador_de_familia_direto"
            )

        dimensoes = itens_pipe(
            row.get(
                "dimensoes_comuns_candidatas"
            )
        )

        chave_negocio = (
            chave_negocio_candidata(
                modelo_canonico,
                dimensoes,
            )
        )

        possui_revisoes = (
            limpar(
                row.get(
                    "fl_revisoes_potenciais"
                )
            )
            == "1"
        )

        if possui_revisoes:
            politica_revisao = (
                "preservar_todas_as_versoes_e_derivar_corrente"
            )

        elif modelo_canonico in {
            "snapshot_tabular_versionado",
            "cadastro_versionado",
        }:
            politica_revisao = (
                "preservar_todos_os_snapshots_e_derivar_corrente"
            )

        else:
            politica_revisao = (
                "preservar_historico_integral"
            )

        mapa_series.append({
            "id_serie_semantica": serie,
            "modelo_materializacao_candidato": (
                modelo_candidato
            ),
            "id_modelo_fisico_canonico": (
                modelo_canonico
            ),
            "complexidade_fisica": (
                complexidade
            ),
            "lote_recomendado": limpar(
                row.get(
                    "lote_recomendado"
                )
            ),
            "qtd_edicoes_csv": limpar(
                row.get(
                    "qtd_edicoes_csv"
                )
            ),
            "qtd_episodios": limpar(
                row.get(
                    "qtd_episodios"
                )
            ),
            "qtd_assinaturas_exatas": str(
                qtd_assinaturas_exatas
            ),
            "qtd_assinaturas_estruturais": str(
                qtd_assinaturas_estruturais
            ),
            "layouts": limpar(
                row.get("layouts")
            ),
            "codigos_editoriais": limpar(
                row.get(
                    "codigos_editoriais"
                )
            ),
            "dimensoes_comuns_candidatas": (
                juntar_pipe(dimensoes)
            ),
            "medidas_comuns_candidatas": limpar(
                row.get(
                    "medidas_comuns_candidatas"
                )
            ),
            "chave_negocio_candidata": (
                chave_negocio
            ),
            "chave_versao_obrigatoria": (
                "chave_negocio_hash|ano_edicao|"
                "id_episodio_final|hash_linha_origem"
            ),
            "politica_revisao": (
                politica_revisao
            ),
            "regra_versao_corrente": (
                regra_corrente(
                    modelo_canonico
                )
            ),
            "estrategia_transformacao": (
                estrategia
            ),
            "status_modelagem": (
                "modelo_aprovado_chaves_ainda_candidatas"
            ),
        })

    mapa_por_serie = {
        row["id_serie_semantica"]: row
        for row in mapa_series
    }

    pilotos = []

    for definicao in PILOTOS_DEFINIDOS:
        serie = definicao[
            "id_serie_semantica"
        ]

        row = mapa_por_serie.get(
            serie
        )

        if row is None:
            erros.append(
                "serie_piloto_ausente:"
                + serie
            )

            continue

        pilotos.append({
            "ordem_execucao": (
                definicao[
                    "ordem_execucao"
                ]
            ),
            "id_serie_semantica": serie,
            "tipo_piloto": (
                definicao[
                    "tipo_piloto"
                ]
            ),
            "id_modelo_fisico_canonico": (
                row[
                    "id_modelo_fisico_canonico"
                ]
            ),
            "complexidade_fisica": (
                row[
                    "complexidade_fisica"
                ]
            ),
            "qtd_edicoes_csv": (
                row[
                    "qtd_edicoes_csv"
                ]
            ),
            "qtd_episodios": (
                row["qtd_episodios"]
            ),
            "qtd_assinaturas_exatas": (
                row[
                    "qtd_assinaturas_exatas"
                ]
            ),
            "qtd_assinaturas_estruturais": (
                row[
                    "qtd_assinaturas_estruturais"
                ]
            ),
            "layouts": row["layouts"],
            "codigos_editoriais": (
                row[
                    "codigos_editoriais"
                ]
            ),
            "dimensoes_candidatas": (
                row[
                    "dimensoes_comuns_candidatas"
                ]
            ),
            "medidas_candidatas": (
                row[
                    "medidas_comuns_candidatas"
                ]
            ),
            "chave_negocio_candidata": (
                row[
                    "chave_negocio_candidata"
                ]
            ),
            "objetivo_piloto": (
                definicao["objetivo"]
            ),
            "status_piloto": (
                "selecionado_para_especificacao"
            ),
        })

    backlog_alta = []

    for row in mapa_series:
        if (
            row[
                "complexidade_fisica"
            ]
            != "alta"
        ):
            continue

        backlog_alta.append({
            "id_serie_semantica": (
                row[
                    "id_serie_semantica"
                ]
            ),
            "id_modelo_fisico_canonico": (
                row[
                    "id_modelo_fisico_canonico"
                ]
            ),
            "layouts": row["layouts"],
            "qtd_edicoes_csv": (
                row[
                    "qtd_edicoes_csv"
                ]
            ),
            "qtd_episodios": (
                row["qtd_episodios"]
            ),
            "qtd_assinaturas_exatas": (
                row[
                    "qtd_assinaturas_exatas"
                ]
            ),
            "qtd_assinaturas_estruturais": (
                row[
                    "qtd_assinaturas_estruturais"
                ]
            ),
            "codigos_editoriais": (
                row[
                    "codigos_editoriais"
                ]
            ),
            "motivo_backlog": (
                "serie_de_alta_complexidade_exige_"
                "adaptador_especifico_apos_validacao_dos_pilotos"
            ),
            "prioridade": (
                "apos_aprovacao_dos_modelos_piloto"
            ),
            "status_backlog": (
                "nao_materializar_no_primeiro_piloto"
            ),
        })

    campos_modelos = [
        "id_modelo_fisico",
        "descricao",
        "granularidade",
        "tabela_postgresql_candidata",
        "exportacao_publica_candidata",
        "fl_preserva_historico",
        "fl_gera_versao_corrente",
        "status_modelo",
    ]

    campos_mapa = [
        "id_serie_semantica",
        "modelo_materializacao_candidato",
        "id_modelo_fisico_canonico",
        "complexidade_fisica",
        "lote_recomendado",
        "qtd_edicoes_csv",
        "qtd_episodios",
        "qtd_assinaturas_exatas",
        "qtd_assinaturas_estruturais",
        "layouts",
        "codigos_editoriais",
        "dimensoes_comuns_candidatas",
        "medidas_comuns_candidatas",
        "chave_negocio_candidata",
        "chave_versao_obrigatoria",
        "politica_revisao",
        "regra_versao_corrente",
        "estrategia_transformacao",
        "status_modelagem",
    ]

    campos_regras = [
        "id_modelo_fisico",
        "tipo_regra",
        "ordem_regra",
        "campo_ou_expressao",
        "descricao",
        "fl_obrigatoria",
        "status_regra",
    ]

    campos_pilotos = [
        "ordem_execucao",
        "id_serie_semantica",
        "tipo_piloto",
        "id_modelo_fisico_canonico",
        "complexidade_fisica",
        "qtd_edicoes_csv",
        "qtd_episodios",
        "qtd_assinaturas_exatas",
        "qtd_assinaturas_estruturais",
        "layouts",
        "codigos_editoriais",
        "dimensoes_candidatas",
        "medidas_candidatas",
        "chave_negocio_candidata",
        "objetivo_piloto",
        "status_piloto",
    ]

    campos_backlog = [
        "id_serie_semantica",
        "id_modelo_fisico_canonico",
        "layouts",
        "qtd_edicoes_csv",
        "qtd_episodios",
        "qtd_assinaturas_exatas",
        "qtd_assinaturas_estruturais",
        "codigos_editoriais",
        "motivo_backlog",
        "prioridade",
        "status_backlog",
    ]

    escrever_csv_atomico(
        ARQ_MODELOS,
        modelos,
        campos_modelos,
    )

    escrever_csv_atomico(
        ARQ_MAPA_SERIES_MODELOS,
        mapa_series,
        campos_mapa,
    )

    escrever_csv_atomico(
        ARQ_REGRAS_IDENTIDADE,
        regras,
        campos_regras,
    )

    escrever_csv_atomico(
        ARQ_PILOTOS,
        pilotos,
        campos_pilotos,
    )

    escrever_csv_atomico(
        ARQ_BACKLOG_ALTA,
        backlog_alta,
        campos_backlog,
    )

    contagem_modelos_candidatos = Counter(
        limpar(
            row.get(
                "modelo_materializacao_candidato"
            )
        )
        for row in planejamento
    )

    contagem_modelos_canonicos = Counter(
        row[
            "id_modelo_fisico_canonico"
        ]
        for row in mapa_series
    )

    contagem_estrategias = Counter(
        row[
            "estrategia_transformacao"
        ]
        for row in mapa_series
    )

    contagem_complexidade = Counter(
        row[
            "complexidade_fisica"
        ]
        for row in mapa_series
    )

    modelos_candidatos_esperados = {
        "modelo_cadastral_versionado": 3,
        "modelo_especifico_por_serie": 3,
        "modelo_longo_por_serie": 93,
        "modelo_tabular_com_ano_edicao": 22,
    }

    criterios = {
        "inventario_fisico_aprovado": (
            status_inventario
            == STATUS_INVENTARIO_ESPERADO
        ),
        "512_edicoes_disponiveis": (
            len(inventario_fisico)
            == 512
        ),
        "1971_colunas_disponiveis": (
            len(colunas) == 1971
        ),
        "39_familias_disponiveis": (
            len(familias) == 39
        ),
        "121_series_mapeadas": (
            len(mapa_series) == 121
        ),
        "4_modelos_canonicos": (
            len(modelos) == 4
        ),
        "distribuicao_candidata_confirmada": (
            dict(
                sorted(
                    contagem_modelos_candidatos.items()
                )
            )
            == modelos_candidatos_esperados
        ),
        "4_series_piloto_selecionadas": (
            len(pilotos) == 4
        ),
        "7_series_no_backlog_de_alta_complexidade": (
            len(backlog_alta) == 7
        ),
        "todas_as_series_preservam_historico": (
            all(
                row[
                    "politica_revisao"
                ]
                for row in mapa_series
            )
        ),
        "nenhum_csv_transformado": True,
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_MODELOS_FISICOS_CANONICOS_E_PILOTOS_"
        "PARA_ESPECIFICACAO_DE_TRANSFORMACAO_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_MODELOS_FISICOS_E_PILOTOS_SECAO_02"
    )

    resumo = [{
        "qtd_modelos_fisicos_canonicos": str(
            len(modelos)
        ),
        "qtd_series_mapeadas": str(
            len(mapa_series)
        ),
        "qtd_regras_identidade_versionamento": str(
            len(regras)
        ),
        "qtd_series_piloto": str(
            len(pilotos)
        ),
        "qtd_series_alta_complexidade_backlog": str(
            len(backlog_alta)
        ),
        "modelos_canonicos_json": json.dumps(
            dict(
                sorted(
                    contagem_modelos_canonicos.items()
                )
            ),
            ensure_ascii=False,
        ),
        "estrategias_json": json.dumps(
            dict(
                sorted(
                    contagem_estrategias.items()
                )
            ),
            ensure_ascii=False,
        ),
        "complexidade_json": json.dumps(
            dict(
                sorted(
                    contagem_complexidade.items()
                )
            ),
            ensure_ascii=False,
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

    linhas_decisao = [
        "# Modelos Físicos e Pilotos da Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Arquitetura aprovada para especificação",
        "",
        "- Observação longa versionada.",
        "- Snapshot tabular versionado.",
        "- Cadastro versionado.",
        "- Adaptador específico.",
        "",
        "## Princípios permanentes",
        "",
        (
            "Todas as edições serão preservadas na camada "
            "histórica."
        ),
        (
            "A versão corrente será derivada pela chave de "
            "negócio e pelo ano da edição."
        ),
        (
            "Ano de observação e ano da edição não serão "
            "tratados como o mesmo conceito."
        ),
        (
            "As 39 famílias físicas representam reutilização "
            "de transformadores, não união semântica."
        ),
        (
            "Os cabeçalhos originais serão preservados na "
            "linhagem, mesmo quando o nome canônico for corrigido."
        ),
        "",
        "## Pacote piloto",
        "",
    ]

    for row in pilotos:
        linhas_decisao.append(
            (
                f"- {row['ordem_execucao']}. "
                f"`{row['id_serie_semantica']}` — "
                f"{row['tipo_piloto']}."
            )
        )

    linhas_decisao.extend([
        "",
        "## Alta complexidade",
        "",
        (
            f"As {len(backlog_alta)} séries de alta complexidade "
            "não serão materializadas no primeiro piloto."
        ),
        "",
    ])

    escrever_texto_lf(
        ARQ_DECISAO,
        "\n".join(
            linhas_decisao
        ),
    )

    linhas_qa = [
        "# Modelos Físicos Canônicos e Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Modelos físicos canônicos: "
            f"{len(modelos)}"
        ),
        (
            f"- Séries mapeadas: "
            f"{len(mapa_series)}"
        ),
        (
            f"- Regras de identidade e versionamento: "
            f"{len(regras)}"
        ),
        (
            f"- Séries piloto: "
            f"{len(pilotos)}"
        ),
        (
            f"- Séries no backlog de alta complexidade: "
            f"{len(backlog_alta)}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Modelos canônicos",
        "",
    ]

    for nome, quantidade in sorted(
        contagem_modelos_canonicos.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
        "",
        "## Estratégias de transformação",
        "",
    ])

    for nome, quantidade in sorted(
        contagem_estrategias.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
        "",
        "## Pilotos",
        "",
    ])

    for row in pilotos:
        linhas_qa.append(
            (
                f"- {row['ordem_execucao']} — "
                f"{row['id_serie_semantica']} — "
                f"{row['tipo_piloto']}"
            )
        )

    linhas_qa.extend([
        "",
        "## Interpretação",
        "",
        (
            "A modelagem define a arquitetura, mas as chaves "
            "de negócio ainda serão verificadas nos pilotos."
        ),
        (
            "Nenhum registro foi transformado ou materializado."
        ),
        (
            "As sete séries de alta complexidade permanecerão "
            "fora do primeiro lote."
        ),
        "",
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
            "## Erros",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:200]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(
            linhas_qa
        ),
    )

    relatorio = [
        "BLOCO 02H-F-B — MODELOS FÍSICOS CANÔNICOS E PILOTOS",
        "=" * 104,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Modelos canônicos: {len(modelos)}",
        f"Séries mapeadas: {len(mapa_series)}",
        f"Regras: {len(regras)}",
        f"Pilotos: {len(pilotos)}",
        f"Backlog alta complexidade: {len(backlog_alta)}",
        f"Erros: {len(erros)}",
        "",
        "DISTRIBUIÇÃO DOS MODELOS CANÔNICOS",
        "=" * 104,
    ]

    for nome, quantidade in sorted(
        contagem_modelos_canonicos.items()
    ):
        relatorio.append(
            f"{nome}: {quantidade}"
        )

    relatorio.extend([
        "",
        "ESTRATÉGIAS DE TRANSFORMAÇÃO",
        "=" * 104,
    ])

    for nome, quantidade in sorted(
        contagem_estrategias.items()
    ):
        relatorio.append(
            f"{nome}: {quantidade}"
        )

    relatorio.extend([
        "",
        "PACOTE PILOTO",
        "=" * 104,
    ])

    for row in pilotos:
        relatorio.extend([
            "",
            (
                f"{row['ordem_execucao']} | "
                f"{row['id_serie_semantica']} | "
                f"{row['tipo_piloto']}"
            ),
            (
                f"  modelo="
                f"{row['id_modelo_fisico_canonico']}"
            ),
            (
                f"  edições={row['qtd_edicoes_csv']} | "
                f"episódios={row['qtd_episodios']} | "
                f"complexidade={row['complexidade_fisica']}"
            ),
            (
                f"  dimensões="
                f"{row['dimensoes_candidatas'] or '-'}"
            ),
            (
                f"  medidas="
                f"{row['medidas_candidatas'] or '-'}"
            ),
            (
                f"  chave candidata="
                f"{row['chave_negocio_candidata']}"
            ),
            (
                f"  objetivo="
                f"{row['objetivo_piloto']}"
            ),
        ])

    relatorio.extend([
        "",
        "BACKLOG DE ALTA COMPLEXIDADE",
        "=" * 104,
    ])

    for row in backlog_alta:
        relatorio.append(
            " | ".join([
                row["id_serie_semantica"],
                row["id_modelo_fisico_canonico"],
                row["layouts"],
                (
                    "edicoes="
                    + row["qtd_edicoes_csv"]
                ),
                (
                    "assinaturas="
                    + row[
                        "qtd_assinaturas_exatas"
                    ]
                ),
            ])
        )

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 104,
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
            f"modelos={len(modelos)} | "
            f"series={len(mapa_series)} | "
            f"regras={len(regras)} | "
            f"pilotos={len(pilotos)} | "
            f"alta={len(backlog_alta)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Modelagem fisica processada."
    )
    print(
        f"[OK] Modelos canonicos: "
        f"{len(modelos)}"
    )
    print(
        f"[OK] Series mapeadas: "
        f"{len(mapa_series)}"
    )
    print(
        f"[OK] Regras: {len(regras)}"
    )
    print(
        f"[OK] Pilotos: {len(pilotos)}"
    )
    print(
        f"[OK] Backlog alta complexidade: "
        f"{len(backlog_alta)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Modelos: {ARQ_MODELOS}"
    )
    print(
        f"[OK] Mapa series-modelos: "
        f"{ARQ_MAPA_SERIES_MODELOS}"
    )
    print(
        f"[OK] Pilotos: {ARQ_PILOTOS}"
    )
    print(
        f"[OK] Backlog: {ARQ_BACKLOG_ALTA}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
