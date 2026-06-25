from __future__ import annotations

import csv
import json
import os
import re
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

ARQ_ESTRUTURA = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_series_estrutura_efetiva.csv"
)

ARQ_OPERACIONAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_operacional.csv"
)

ARQ_COMPARACAO = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_cabecalhos_referencia.csv"
)

ARQ_VARIANTES = (
    CATALOGO_DIR
    / "anp_anuario_variantes_cabecalho_por_posicao.csv"
)

ARQ_PRIORIDADES = (
    CATALOGO_DIR
    / "anp_anuario_series_prioridade_mapeamento.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_variantes_cabecalho.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02d_a_variantes_cabecalho.log"
)


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    return "" if valor is None else str(valor).strip()


def inteiro(valor: str | None) -> int:
    texto = limpar(valor)

    if texto.isdigit():
        return int(texto)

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
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


def carregar_lista_json(
    valor: str,
) -> list[str]:
    try:
        resultado = json.loads(valor)

        if isinstance(resultado, list):
            return [
                limpar(item)
                for item in resultado
            ]

    except Exception:
        pass

    return []


def chave_natural(
    valor: str,
) -> tuple:
    partes = re.split(
        r"(\d+)",
        limpar(valor).casefold(),
    )

    resultado = []

    for parte in partes:
        if parte.isdigit():
            resultado.append(
                (0, int(parte))
            )
        else:
            resultado.append(
                (1, parte)
            )

    return tuple(resultado)


def indice_jaccard(
    nomes_a: list[str],
    nomes_b: list[str],
) -> float:
    conjunto_a = {
        nome
        for nome in nomes_a
        if nome
    }

    conjunto_b = {
        nome
        for nome in nomes_b
        if nome
    }

    uniao = conjunto_a | conjunto_b

    if not uniao:
        return 1.0

    return len(
        conjunto_a & conjunto_b
    ) / len(uniao)


def classificar_comparacao(
    atual: list[str],
    referencia: list[str],
) -> str:
    if atual == referencia:
        return "identico_referencia"

    if (
        len(atual) == len(referencia)
        and Counter(atual)
        == Counter(referencia)
    ):
        return "mesmos_nomes_ordem_diferente"

    if len(atual) == len(referencia):
        return "mesma_largura_nomes_diferentes"

    return "largura_diferente"


def classificar_prioridade(
    classificacao_estrutura: str,
    comparacoes: list[str],
) -> tuple[int, str]:
    if (
        "mesmos_nomes_ordem_diferente"
        in comparacoes
    ):
        return (
            1,
            "revisar_possivel_reordenacao",
        )

    if (
        classificacao_estrutura
        == "deriva_estrutural_real"
    ):
        return (
            1,
            "revisar_deriva_estrutural",
        )

    if (
        classificacao_estrutura
        == "deriva_nominal_mesma_largura"
    ):
        return (
            2,
            "revisar_mapeamento_posicional",
        )

    if (
        classificacao_estrutura
        == "serie_estavel_exata"
    ):
        return (
            4,
            "mapeamento_exato",
        )

    return (
        3,
        "revisar_classificacao",
    )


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

    entradas = [
        ARQ_ESTRUTURA,
        ARQ_SERIES,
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
                f"[ERRO] Entrada ausente: {caminho}"
            )
        return

    estruturas = ler_csv(
        ARQ_ESTRUTURA
    )

    series = ler_csv(
        ARQ_SERIES
    )

    operacional = ler_csv(
        ARQ_OPERACIONAL
    )

    serie_por_id = {
        limpar(row.get("id_serie")): row
        for row in series
    }

    catalogo_por_id = {
        limpar(row.get("id_recurso")): row
        for row in operacional
        if limpar(row.get("id_recurso"))
    }

    grupos: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in estruturas:
        grupos[
            limpar(row.get("id_serie"))
        ].append(row)

    comparacoes = []
    variantes = []
    prioridades = []

    for id_serie, grupo in grupos.items():
        grupo.sort(
            key=lambda row: (
                inteiro(
                    row.get("ano_anuario")
                ),
                limpar(
                    row.get("id_recurso")
                ),
            )
        )

        referencia = max(
            grupo,
            key=lambda row: (
                inteiro(
                    row.get("ano_anuario")
                ),
                limpar(
                    row.get("id_recurso")
                ),
            ),
        )

        ano_referencia = limpar(
            referencia.get("ano_anuario")
        )

        cabecalho_ref_original = (
            carregar_lista_json(
                referencia.get(
                    "cabecalho_efetivo_original_json",
                    "",
                )
            )
        )

        cabecalho_ref_normalizado = (
            carregar_lista_json(
                referencia.get(
                    "cabecalho_efetivo_normalizado_json",
                    "",
                )
            )
        )

        comparacoes_serie = []

        for row in grupo:
            cabecalho_original = (
                carregar_lista_json(
                    row.get(
                        "cabecalho_efetivo_original_json",
                        "",
                    )
                )
            )

            cabecalho_normalizado = (
                carregar_lista_json(
                    row.get(
                        "cabecalho_efetivo_normalizado_json",
                        "",
                    )
                )
            )

            classificacao = (
                classificar_comparacao(
                    cabecalho_normalizado,
                    cabecalho_ref_normalizado,
                )
            )

            comparacoes_serie.append(
                classificacao
            )

            nomes_comuns = (
                set(cabecalho_normalizado)
                & set(
                    cabecalho_ref_normalizado
                )
            )

            catalogo = catalogo_por_id.get(
                limpar(
                    row.get("id_recurso")
                ),
                {},
            )

            comparacoes.append({
                "id_serie": id_serie,
                "secao_numero": limpar(
                    row.get("secao_numero")
                ),
                "codigo_recurso": limpar(
                    row.get("codigo_recurso")
                ),
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "ano_referencia": ano_referencia,
                "fl_arquivo_referencia": (
                    "1"
                    if row is referencia
                    else "0"
                ),
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "titulo_recurso": limpar(
                    catalogo.get(
                        "titulo_recurso_contexto"
                    )
                ),
                "qtd_colunas_atual": str(
                    len(cabecalho_normalizado)
                ),
                "qtd_colunas_referencia": str(
                    len(
                        cabecalho_ref_normalizado
                    )
                ),
                "qtd_nomes_em_comum": str(
                    len(nomes_comuns)
                ),
                "indice_jaccard_nomes": (
                    f"{indice_jaccard(
                        cabecalho_normalizado,
                        cabecalho_ref_normalizado,
                    ):.4f}"
                ),
                "classificacao_comparacao": (
                    classificacao
                ),
                "cabecalho_atual_original_json": (
                    json.dumps(
                        cabecalho_original,
                        ensure_ascii=False,
                    )
                ),
                "cabecalho_atual_normalizado_json": (
                    json.dumps(
                        cabecalho_normalizado,
                        ensure_ascii=False,
                    )
                ),
                "cabecalho_referencia_original_json": (
                    json.dumps(
                        cabecalho_ref_original,
                        ensure_ascii=False,
                    )
                ),
                "cabecalho_referencia_normalizado_json": (
                    json.dumps(
                        cabecalho_ref_normalizado,
                        ensure_ascii=False,
                    )
                ),
                "caminho_relativo": limpar(
                    row.get("caminho_relativo")
                ),
            })

        max_posicoes = max(
            len(
                carregar_lista_json(
                    row.get(
                        "cabecalho_efetivo_normalizado_json",
                        "",
                    )
                )
            )
            for row in grupo
        )

        for posicao in range(
            1,
            max_posicoes + 1,
        ):
            ocorrencias = []
            originais = []
            normalizados = []
            anos_por_variante: dict[
                str,
                list[str],
            ] = defaultdict(list)

            for row in grupo:
                cabecalho_original = (
                    carregar_lista_json(
                        row.get(
                            "cabecalho_efetivo_original_json",
                            "",
                        )
                    )
                )

                cabecalho_normalizado = (
                    carregar_lista_json(
                        row.get(
                            "cabecalho_efetivo_normalizado_json",
                            "",
                        )
                    )
                )

                nome_original = (
                    cabecalho_original[
                        posicao - 1
                    ]
                    if posicao
                    <= len(cabecalho_original)
                    else ""
                )

                nome_normalizado = (
                    cabecalho_normalizado[
                        posicao - 1
                    ]
                    if posicao
                    <= len(
                        cabecalho_normalizado
                    )
                    else ""
                )

                if nome_normalizado:
                    ocorrencias.append(
                        nome_normalizado
                    )
                    normalizados.append(
                        nome_normalizado
                    )
                    originais.append(
                        nome_original
                    )

                    anos_por_variante[
                        nome_normalizado
                    ].append(
                        limpar(
                            row.get(
                                "ano_anuario"
                            )
                        )
                    )

            nome_ref_original = (
                cabecalho_ref_original[
                    posicao - 1
                ]
                if posicao
                <= len(cabecalho_ref_original)
                else ""
            )

            nome_ref_normalizado = (
                cabecalho_ref_normalizado[
                    posicao - 1
                ]
                if posicao
                <= len(
                    cabecalho_ref_normalizado
                )
                else ""
            )

            contagem = Counter(
                ocorrencias
            )

            variante_frequente = (
                contagem.most_common(1)[0][0]
                if contagem
                else ""
            )

            if nome_ref_normalizado:
                nome_candidato = (
                    nome_ref_normalizado
                )
                origem_candidato = (
                    "cabecalho_ano_referencia"
                )
            else:
                nome_candidato = (
                    variante_frequente
                )
                origem_candidato = (
                    "variante_mais_frequente"
                )

            qtd_variantes = len(
                set(normalizados)
            )

            if qtd_variantes <= 1:
                status_posicao = (
                    "estavel_na_posicao"
                )
            else:
                status_posicao = (
                    "variacao_na_posicao_revisar"
                )

            variantes.append({
                "id_serie": id_serie,
                "secao_numero": limpar(
                    grupo[0].get(
                        "secao_numero"
                    )
                ),
                "codigo_recurso": limpar(
                    grupo[0].get(
                        "codigo_recurso"
                    )
                ),
                "ano_referencia": ano_referencia,
                "posicao_coluna": str(
                    posicao
                ),
                "nome_referencia_original": (
                    nome_ref_original
                ),
                "nome_referencia_normalizado": (
                    nome_ref_normalizado
                ),
                "nome_canonico_candidato": (
                    nome_candidato
                ),
                "origem_nome_candidato": (
                    origem_candidato
                ),
                "qtd_arquivos_com_coluna": str(
                    len(ocorrencias)
                ),
                "qtd_arquivos_serie": str(
                    len(grupo)
                ),
                "qtd_variantes_normalizadas": str(
                    qtd_variantes
                ),
                "variantes_originais_json": (
                    json.dumps(
                        sorted(
                            set(originais)
                        ),
                        ensure_ascii=False,
                    )
                ),
                "variantes_normalizadas_json": (
                    json.dumps(
                        sorted(
                            set(normalizados)
                        ),
                        ensure_ascii=False,
                    )
                ),
                "anos_por_variante_json": (
                    json.dumps(
                        {
                            nome: sorted(
                                anos
                            )
                            for nome, anos
                            in sorted(
                                anos_por_variante.items()
                            )
                        },
                        ensure_ascii=False,
                    )
                ),
                "status_posicao": (
                    status_posicao
                ),
            })

        serie_info = serie_por_id.get(
            id_serie,
            {},
        )

        classificacao_estrutura = limpar(
            serie_info.get(
                "classificacao_estrutura_efetiva"
            )
        )

        prioridade, status_mapeamento = (
            classificar_prioridade(
                classificacao_estrutura,
                comparacoes_serie,
            )
        )

        prioridades.append({
            "id_serie": id_serie,
            "secao_numero": limpar(
                grupo[0].get(
                    "secao_numero"
                )
            ),
            "codigo_recurso": limpar(
                grupo[0].get(
                    "codigo_recurso"
                )
            ),
            "qtd_arquivos": str(
                len(grupo)
            ),
            "anos_disponiveis": "|".join(
                sorted({
                    limpar(
                        row.get(
                            "ano_anuario"
                        )
                    )
                    for row in grupo
                })
            ),
            "ano_referencia": (
                ano_referencia
            ),
            "qtd_colunas_referencia": str(
                len(
                    cabecalho_ref_normalizado
                )
            ),
            "classificacao_estrutura_efetiva": (
                classificacao_estrutura
            ),
            "qtd_identicos_referencia": str(
                comparacoes_serie.count(
                    "identico_referencia"
                )
            ),
            "qtd_mesma_largura_nomes_diferentes": str(
                comparacoes_serie.count(
                    "mesma_largura_nomes_diferentes"
                )
            ),
            "qtd_mesmos_nomes_ordem_diferente": str(
                comparacoes_serie.count(
                    "mesmos_nomes_ordem_diferente"
                )
            ),
            "qtd_largura_diferente": str(
                comparacoes_serie.count(
                    "largura_diferente"
                )
            ),
            "prioridade_mapeamento": str(
                prioridade
            ),
            "status_mapeamento": (
                status_mapeamento
            ),
        })

    comparacoes.sort(
        key=lambda row: (
            inteiro(row["secao_numero"]),
            chave_natural(
                row["codigo_recurso"]
            ),
            inteiro(row["ano_anuario"]),
        )
    )

    variantes.sort(
        key=lambda row: (
            inteiro(row["secao_numero"]),
            chave_natural(
                row["codigo_recurso"]
            ),
            inteiro(row["posicao_coluna"]),
        )
    )

    prioridades.sort(
        key=lambda row: (
            inteiro(
                row["prioridade_mapeamento"]
            ),
            inteiro(row["secao_numero"]),
            chave_natural(
                row["codigo_recurso"]
            ),
        )
    )

    campos_comparacao = [
        "id_serie",
        "secao_numero",
        "codigo_recurso",
        "ano_anuario",
        "ano_referencia",
        "fl_arquivo_referencia",
        "id_recurso",
        "titulo_recurso",
        "qtd_colunas_atual",
        "qtd_colunas_referencia",
        "qtd_nomes_em_comum",
        "indice_jaccard_nomes",
        "classificacao_comparacao",
        "cabecalho_atual_original_json",
        "cabecalho_atual_normalizado_json",
        "cabecalho_referencia_original_json",
        "cabecalho_referencia_normalizado_json",
        "caminho_relativo",
    ]

    campos_variantes = [
        "id_serie",
        "secao_numero",
        "codigo_recurso",
        "ano_referencia",
        "posicao_coluna",
        "nome_referencia_original",
        "nome_referencia_normalizado",
        "nome_canonico_candidato",
        "origem_nome_candidato",
        "qtd_arquivos_com_coluna",
        "qtd_arquivos_serie",
        "qtd_variantes_normalizadas",
        "variantes_originais_json",
        "variantes_normalizadas_json",
        "anos_por_variante_json",
        "status_posicao",
    ]

    campos_prioridades = [
        "id_serie",
        "secao_numero",
        "codigo_recurso",
        "qtd_arquivos",
        "anos_disponiveis",
        "ano_referencia",
        "qtd_colunas_referencia",
        "classificacao_estrutura_efetiva",
        "qtd_identicos_referencia",
        "qtd_mesma_largura_nomes_diferentes",
        "qtd_mesmos_nomes_ordem_diferente",
        "qtd_largura_diferente",
        "prioridade_mapeamento",
        "status_mapeamento",
    ]

    escrever_csv_atomico(
        ARQ_COMPARACAO,
        comparacoes,
        campos_comparacao,
    )

    escrever_csv_atomico(
        ARQ_VARIANTES,
        variantes,
        campos_variantes,
    )

    escrever_csv_atomico(
        ARQ_PRIORIDADES,
        prioridades,
        campos_prioridades,
    )

    por_comparacao = Counter(
        row["classificacao_comparacao"]
        for row in comparacoes
    )

    por_status = Counter(
        row["status_mapeamento"]
        for row in prioridades
    )

    posicoes_variantes = sum(
        1
        for row in variantes
        if inteiro(
            row["qtd_variantes_normalizadas"]
        )
        > 1
    )

    reordenacoes = por_comparacao.get(
        "mesmos_nomes_ordem_diferente",
        0,
    )

    status = (
        "APROVADO_PARA_MAPEAMENTO"
        if (
            len(comparacoes) == 988
            and len(prioridades) == 132
        )
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# Variantes de Cabeçalho por Série — ANP"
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
        f"- Arquivos comparados: "
        f"{len(comparacoes)}"
    )
    linhas.append(
        f"- Séries analisadas: "
        f"{len(prioridades)}"
    )
    linhas.append(
        f"- Posições de coluna catalogadas: "
        f"{len(variantes)}"
    )
    linhas.append(
        f"- Posições com mais de uma variante: "
        f"{posicoes_variantes}"
    )
    linhas.append(
        f"- Arquivos com possível reordenação: "
        f"{reordenacoes}"
    )
    linhas.append("")
    linhas.append(
        "## Comparação com o ano de referência"
    )
    linhas.append("")

    for classificacao, qtd in sorted(
        por_comparacao.items()
    ):
        linhas.append(
            f"- {classificacao}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Prioridade de mapeamento"
    )
    linhas.append("")

    for classificacao, qtd in sorted(
        por_status.items()
    ):
        linhas.append(
            f"- {classificacao}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Primeiras séries prioritárias"
    )
    linhas.append("")

    for row in prioridades[:30]:
        linhas.append(
            f"- Prioridade "
            f"{row['prioridade_mapeamento']} | "
            f"Seção {row['secao_numero']} | "
            f"{row['codigo_recurso']} | "
            f"{row['status_mapeamento']} | "
            f"larguras diferentes: "
            f"{row['qtd_largura_diferente']} | "
            f"reordenações: "
            f"{row['qtd_mesmos_nomes_ordem_diferente']}"
        )

    linhas.append("")
    linhas.append("## Regra aplicada")
    linhas.append("")
    linhas.append(
        "O cabeçalho do ano mais recente foi usado "
        "somente como referência inicial."
    )
    linhas.append(
        "Os nomes canônicos gerados são candidatos "
        "e ainda não representam aprovação semântica."
    )
    linhas.append(
        "Nenhum CSV bruto ou tratado foi criado ou alterado."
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
            f"arquivos={len(comparacoes)} | "
            f"series={len(prioridades)} | "
            f"posicoes={len(variantes)} | "
            f"reordenacoes={reordenacoes} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Mapeamento de variantes concluido."
    )
    print(
        f"[OK] Arquivos comparados: "
        f"{len(comparacoes)}"
    )
    print(
        f"[OK] Series analisadas: "
        f"{len(prioridades)}"
    )
    print(
        f"[OK] Posicoes catalogadas: "
        f"{len(variantes)}"
    )
    print(
        f"[OK] Posicoes com variantes: "
        f"{posicoes_variantes}"
    )
    print(
        f"[OK] Possiveis reordenacoes: "
        f"{reordenacoes}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] Comparacao: {ARQ_COMPARACAO}")
    print(f"[OK] Variantes: {ARQ_VARIANTES}")
    print(f"[OK] Prioridades: {ARQ_PRIORIDADES}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
