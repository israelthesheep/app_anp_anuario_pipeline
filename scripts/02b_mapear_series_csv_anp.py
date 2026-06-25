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

ARQ_PERFIL = (
    CATALOGO_DIR
    / "anp_anuario_perfil_estrutural_csv.csv"
)

ARQ_OPERACIONAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_operacional.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_series_semanticas_csv.csv"
)

ARQ_VARIACOES = (
    CATALOGO_DIR
    / "anp_anuario_variacoes_esquema_series.csv"
)

ARQ_REVISAO = (
    CATALOGO_DIR
    / "anp_anuario_series_revisao_prioritaria.csv"
)

ARQ_DIAGNOSTICO = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_tabela_1_6_2020.md"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_series_csv.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02b_series_semanticas_csv.log"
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


def chave_ordenacao_codigo(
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


def carregar_json_lista(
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


def chave_serie(
    secao: str,
    codigo: str,
) -> str:
    return (
        f"secao_{limpar(secao).zfill(2)}"
        f"__{limpar(codigo).casefold().replace(' ', '_')}"
    )


def classificacao_serie(
    grupo: list[dict[str, str]],
) -> tuple[str, int, str]:
    resultados = {
        row["resultado_inspecao"]
        for row in grupo
    }

    colunas_vazias = sum(
        inteiro(
            row[
                "qtd_colunas_vazias_cabecalho"
            ]
        )
        for row in grupo
    )

    colunas_duplicadas = sum(
        inteiro(
            row[
                "qtd_colunas_duplicadas_cabecalho"
            ]
        )
        for row in grupo
    )

    esquemas = {
        row["assinatura_esquema_sha256"]
        for row in grupo
        if row[
            "assinatura_esquema_sha256"
        ]
    }

    larguras = {
        inteiro(
            row["qtd_colunas_cabecalho"]
        )
        for row in grupo
    }

    if "erro" in resultados:
        return (
            "revisar_erro_estrutural",
            1,
            "Existe arquivo com erro estrutural.",
        )

    if (
        "alerta" in resultados
        or colunas_vazias > 0
        or colunas_duplicadas > 0
    ):
        return (
            "revisar_alerta_qualidade",
            1,
            (
                "A série contém alerta, coluna sem nome "
                "ou coluna duplicada."
            ),
        )

    if len(grupo) == 1:
        return (
            "arquivo_unico",
            4,
            "A tabela aparece em somente um anuário.",
        )

    if len(esquemas) == 1:
        return (
            "serie_estavel",
            4,
            "Todos os anos possuem o mesmo cabeçalho.",
        )

    if len(larguras) == 1:
        return (
            "deriva_cabecalho_mesma_largura",
            3,
            (
                "O número de colunas é estável, "
                "mas os nomes ou a ordem mudaram."
            ),
        )

    return (
        "deriva_estrutural_colunas",
        2,
        (
            "A quantidade de colunas mudou "
            "entre os anos."
        ),
    )


def construir_caminho_metadado(
    row: dict[str, str],
) -> str:
    pasta = limpar(
        row.get(
            "pasta_relativa_destino_final"
        )
    )

    nome = limpar(
        row.get(
            "nome_arquivo_padronizado_fisico"
        )
    )

    if not pasta or not nome:
        return ""

    return str(
        Path(pasta) / nome
    ).replace("\\", "/")


def gerar_diagnostico_tabela_1_6(
    perfis: list[dict[str, str]],
    operacional: list[dict[str, str]],
    catalogo_por_id: dict[str, dict[str, str]],
) -> None:
    candidatos = [
        row
        for row in perfis
        if (
            row["ano_anuario"] == "2020"
            and row["secao_numero"] == "1"
            and row["codigo_recurso"]
            == "Tabela 1.6"
        )
    ]

    linhas = []
    linhas.append(
        "# Diagnóstico — Tabela 1.6 de 2020"
    )
    linhas.append("")
    linhas.append(
        f"Data da análise UTC: {agora_utc()}"
    )
    linhas.append("")

    if not candidatos:
        linhas.append(
            "O arquivo não foi localizado no perfil estrutural."
        )

        ARQ_DIAGNOSTICO.write_text(
            "\n".join(linhas),
            encoding="utf-8",
        )
        return

    alvo = candidatos[0]
    relativo = Path(
        alvo["caminho_relativo"]
    )
    caminho = DATASET_DIR / relativo

    encoding = alvo["encoding_detectado"]

    cabecalho_original = carregar_json_lista(
        alvo["cabecalho_original_json"]
    )

    cabecalho_normalizado = carregar_json_lista(
        alvo["cabecalho_normalizado_json"]
    )

    amostra_linhas = []

    try:
        with caminho.open(
            "r",
            encoding=encoding,
            newline="",
        ) as arquivo:
            reader = csv.reader(
                arquivo,
                delimiter=";",
            )

            for indice, row in enumerate(
                reader,
                start=1,
            ):
                amostra_linhas.append(row)

                if indice >= 10:
                    break

    except Exception as exc:
        amostra_linhas = [
            [
                "ERRO",
                f"{type(exc).__name__}: {exc}",
            ]
        ]

    linhas.append("## Arquivo")
    linhas.append("")
    linhas.append(
        f"- Caminho: `{alvo['caminho_relativo']}`"
    )
    linhas.append(
        f"- Encoding: `{encoding}`"
    )
    linhas.append(
        f"- Colunas detectadas: "
        f"{alvo['qtd_colunas_cabecalho']}"
    )
    linhas.append(
        f"- Colunas sem nome: "
        f"{alvo['qtd_colunas_vazias_cabecalho']}"
    )
    linhas.append(
        f"- Linhas de dados: "
        f"{alvo['qtd_linhas_dados_estimada']}"
    )
    linhas.append("")
    linhas.append("## Cabeçalho por posição")
    linhas.append("")

    total_colunas = max(
        len(cabecalho_original),
        len(cabecalho_normalizado),
    )

    for indice in range(total_colunas):
        original = (
            cabecalho_original[indice]
            if indice < len(
                cabecalho_original
            )
            else ""
        )

        normalizado = (
            cabecalho_normalizado[indice]
            if indice < len(
                cabecalho_normalizado
            )
            else ""
        )

        linhas.append(
            f"- Coluna {indice + 1}: "
            f"original=`{original}` | "
            f"normalizada=`{normalizado}`"
        )

    linhas.append("")
    linhas.append(
        "## Primeiras linhas como listas"
    )
    linhas.append("")
    linhas.append("```text")

    for indice, row in enumerate(
        amostra_linhas,
        start=1,
    ):
        linhas.append(
            f"L{indice}: "
            + json.dumps(
                row,
                ensure_ascii=False,
            )
        )

    linhas.append("```")
    linhas.append("")
    linhas.append(
        "## Comparação da Tabela 1.6 entre anos"
    )
    linhas.append("")

    comparacao = [
        row
        for row in perfis
        if (
            row["secao_numero"] == "1"
            and row["codigo_recurso"]
            == "Tabela 1.6"
        )
    ]

    comparacao.sort(
        key=lambda row: row["ano_anuario"]
    )

    for row in comparacao:
        linhas.append(
            f"### {row['ano_anuario']}"
        )
        linhas.append("")
        linhas.append(
            f"- Colunas: "
            f"{row['qtd_colunas_cabecalho']}"
        )
        linhas.append(
            f"- Colunas sem nome: "
            f"{row['qtd_colunas_vazias_cabecalho']}"
        )
        linhas.append(
            f"- Esquema: "
            f"`{row['assinatura_esquema_sha256']}`"
        )
        linhas.append(
            f"- Cabeçalho: "
            f"`{row['cabecalho_original_json']}`"
        )
        linhas.append("")

    metadados = [
        row
        for row in operacional
        if (
            limpar(
                row.get("ano_anuario")
            )
            == "2020"
            and limpar(
                row.get("secao_numero_curado")
            )
            == "1"
            and limpar(
                row.get("codigo_recurso_curado")
            )
            == "Tabela 1.6"
            and limpar(
                row.get("tipo_recurso_final")
            )
            == "metadados"
        )
    ]

    linhas.append(
        "## Metadado correspondente"
    )
    linhas.append("")

    if metadados:
        for row in metadados:
            caminho_metadado = (
                construir_caminho_metadado(
                    row
                )
            )

            linhas.append(
                f"- Arquivo: `{caminho_metadado}`"
            )
            linhas.append(
                f"- URL: {limpar(row.get('url_recurso'))}"
            )
    else:
        linhas.append(
            "- Metadado correspondente não localizado."
        )

    linhas.append("")
    linhas.append("## Decisão pendente")
    linhas.append("")
    linhas.append(
        "Os nomes das quatro colunas vazias não devem "
        "ser inventados automaticamente."
    )
    linhas.append(
        "A decisão será tomada após comparar os outros "
        "anos e consultar o PDF de metadados."
    )
    linhas.append("")

    ARQ_DIAGNOSTICO.write_text(
        "\n".join(linhas),
        encoding="utf-8",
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

    if not ARQ_PERFIL.exists():
        print(
            "[ERRO] Perfil estrutural não encontrado."
        )
        return

    if not ARQ_OPERACIONAL.exists():
        print(
            "[ERRO] Catálogo operacional não encontrado."
        )
        return

    perfis = ler_csv(ARQ_PERFIL)
    operacional = ler_csv(ARQ_OPERACIONAL)

    catalogo_por_id = {
        limpar(row.get("id_recurso")): row
        for row in operacional
        if limpar(row.get("id_recurso"))
    }

    grupos: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    variacoes = []

    for perfil in perfis:
        id_recurso = limpar(
            perfil.get("id_recurso")
        )

        catalogo = catalogo_por_id.get(
            id_recurso,
            {},
        )

        perfil_enriquecido = {
            **perfil,
            "secao_nome": limpar(
                catalogo.get(
                    "secao_nome_curado"
                )
            ),
            "titulo_recurso": limpar(
                catalogo.get(
                    "titulo_recurso_contexto"
                )
            ),
        }

        chave = (
            perfil_enriquecido[
                "secao_numero"
            ],
            perfil_enriquecido[
                "codigo_recurso"
            ],
        )

        grupos[chave].append(
            perfil_enriquecido
        )

    series = []

    for (
        secao_numero,
        codigo_recurso,
    ), grupo in grupos.items():
        grupo.sort(
            key=lambda row: (
                row["ano_anuario"],
                row["id_recurso"],
            )
        )

        esquemas = sorted({
            row["assinatura_esquema_sha256"]
            for row in grupo
            if row[
                "assinatura_esquema_sha256"
            ]
        })

        larguras = sorted({
            inteiro(
                row["qtd_colunas_cabecalho"]
            )
            for row in grupo
        })

        anos = sorted({
            row["ano_anuario"]
            for row in grupo
        })

        encodings = sorted({
            row["encoding_detectado"]
            for row in grupo
        })

        (
            classificacao,
            prioridade,
            motivo,
        ) = classificacao_serie(grupo)

        titulos = [
            row["titulo_recurso"]
            for row in grupo
            if row["titulo_recurso"]
        ]

        secao_nomes = [
            row["secao_nome"]
            for row in grupo
            if row["secao_nome"]
        ]

        serie_id = chave_serie(
            secao_numero,
            codigo_recurso,
        )

        series.append({
            "id_serie": serie_id,
            "secao_numero": secao_numero,
            "secao_nome": (
                secao_nomes[-1]
                if secao_nomes
                else ""
            ),
            "codigo_recurso": codigo_recurso,
            "titulo_referencia": (
                titulos[-1]
                if titulos
                else ""
            ),
            "qtd_arquivos": str(len(grupo)),
            "anos_disponiveis": "|".join(
                anos
            ),
            "ano_inicial": (
                anos[0] if anos else ""
            ),
            "ano_final": (
                anos[-1] if anos else ""
            ),
            "qtd_esquemas_distintos": str(
                len(esquemas)
            ),
            "qtd_larguras_distintas": str(
                len(larguras)
            ),
            "min_colunas": str(
                min(larguras)
                if larguras
                else 0
            ),
            "max_colunas": str(
                max(larguras)
                if larguras
                else 0
            ),
            "encodings": "|".join(
                encodings
            ),
            "qtd_arquivos_ok": str(
                sum(
                    1
                    for row in grupo
                    if row[
                        "resultado_inspecao"
                    ]
                    == "ok"
                )
            ),
            "qtd_arquivos_alerta": str(
                sum(
                    1
                    for row in grupo
                    if row[
                        "resultado_inspecao"
                    ]
                    == "alerta"
                )
            ),
            "qtd_arquivos_erro": str(
                sum(
                    1
                    for row in grupo
                    if row[
                        "resultado_inspecao"
                    ]
                    == "erro"
                )
            ),
            "classificacao_serie": (
                classificacao
            ),
            "prioridade_revisao": str(
                prioridade
            ),
            "motivo_classificacao": motivo,
        })

        for row in grupo:
            variacoes.append({
                "id_serie": serie_id,
                "secao_numero": (
                    secao_numero
                ),
                "codigo_recurso": (
                    codigo_recurso
                ),
                "ano_anuario": (
                    row["ano_anuario"]
                ),
                "id_recurso": (
                    row["id_recurso"]
                ),
                "qtd_colunas": (
                    row[
                        "qtd_colunas_cabecalho"
                    ]
                ),
                "assinatura_esquema_sha256": (
                    row[
                        "assinatura_esquema_sha256"
                    ]
                ),
                "encoding_detectado": (
                    row["encoding_detectado"]
                ),
                "resultado_inspecao": (
                    row[
                        "resultado_inspecao"
                    ]
                ),
                "qtd_colunas_vazias": (
                    row[
                        "qtd_colunas_vazias_cabecalho"
                    ]
                ),
                "qtd_colunas_duplicadas": (
                    row[
                        "qtd_colunas_duplicadas_cabecalho"
                    ]
                ),
                "cabecalho_original_json": (
                    row[
                        "cabecalho_original_json"
                    ]
                ),
                "cabecalho_normalizado_json": (
                    row[
                        "cabecalho_normalizado_json"
                    ]
                ),
                "caminho_relativo": (
                    row["caminho_relativo"]
                ),
            })

    series.sort(
        key=lambda row: (
            inteiro(
                row["prioridade_revisao"]
            ),
            inteiro(
                row["secao_numero"]
            ),
            chave_ordenacao_codigo(
                row["codigo_recurso"]
            ),
        )
    )

    variacoes.sort(
        key=lambda row: (
            inteiro(
                row["secao_numero"]
            ),
            chave_ordenacao_codigo(
                row["codigo_recurso"]
            ),
            row["ano_anuario"],
        )
    )

    revisao = [
        row
        for row in series
        if inteiro(
            row["prioridade_revisao"]
        )
        <= 3
    ]

    campos_series = [
        "id_serie",
        "secao_numero",
        "secao_nome",
        "codigo_recurso",
        "titulo_referencia",
        "qtd_arquivos",
        "anos_disponiveis",
        "ano_inicial",
        "ano_final",
        "qtd_esquemas_distintos",
        "qtd_larguras_distintas",
        "min_colunas",
        "max_colunas",
        "encodings",
        "qtd_arquivos_ok",
        "qtd_arquivos_alerta",
        "qtd_arquivos_erro",
        "classificacao_serie",
        "prioridade_revisao",
        "motivo_classificacao",
    ]

    campos_variacoes = [
        "id_serie",
        "secao_numero",
        "codigo_recurso",
        "ano_anuario",
        "id_recurso",
        "qtd_colunas",
        "assinatura_esquema_sha256",
        "encoding_detectado",
        "resultado_inspecao",
        "qtd_colunas_vazias",
        "qtd_colunas_duplicadas",
        "cabecalho_original_json",
        "cabecalho_normalizado_json",
        "caminho_relativo",
    ]

    escrever_csv_atomico(
        ARQ_SERIES,
        series,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_VARIACOES,
        variacoes,
        campos_variacoes,
    )

    escrever_csv_atomico(
        ARQ_REVISAO,
        revisao,
        campos_series,
    )

    gerar_diagnostico_tabela_1_6(
        perfis,
        operacional,
        catalogo_por_id,
    )

    por_classificacao = Counter(
        row["classificacao_serie"]
        for row in series
    )

    total_arquivos_series = sum(
        inteiro(
            row["qtd_arquivos"]
        )
        for row in series
    )

    status = (
        "APROVADO_PARA_PLANEJAMENTO"
        if (
            len(perfis) == 988
            and total_arquivos_series == 988
            and not any(
                row[
                    "classificacao_serie"
                ]
                == "revisar_erro_estrutural"
                for row in series
            )
        )
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# Séries Semânticas dos CSVs — ANP"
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
        f"- CSVs recebidos do perfil: "
        f"{len(perfis)}"
    )
    linhas.append(
        f"- CSVs reconciliados nas séries: "
        f"{total_arquivos_series}"
    )
    linhas.append(
        f"- Séries semânticas identificadas: "
        f"{len(series)}"
    )
    linhas.append(
        f"- Séries para revisão prioritária: "
        f"{len(revisao)}"
    )
    linhas.append("")
    linhas.append("## Classificação das séries")
    linhas.append("")

    for classificacao, qtd in sorted(
        por_classificacao.items()
    ):
        linhas.append(
            f"- {classificacao}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Séries com maior quantidade de arquivos"
    )
    linhas.append("")

    maiores = sorted(
        series,
        key=lambda row: (
            -inteiro(row["qtd_arquivos"]),
            inteiro(row["secao_numero"]),
            chave_ordenacao_codigo(
                row["codigo_recurso"]
            ),
        ),
    )

    for row in maiores[:25]:
        linhas.append(
            f"- Seção {row['secao_numero']} | "
            f"{row['codigo_recurso']} | "
            f"{row['qtd_arquivos']} arquivos | "
            f"{row['qtd_esquemas_distintos']} esquemas | "
            f"{row['classificacao_serie']}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "A assinatura exata do cabeçalho continua "
        "preservada por arquivo."
    )
    linhas.append(
        "O agrupamento semântico utiliza seção e código "
        "da tabela para comparar a mesma publicação "
        "ao longo dos anos."
    )
    linhas.append(
        "Mudanças de cabeçalho não são tratadas "
        "automaticamente como erro; elas serão avaliadas "
        "antes da definição dos modelos tratados."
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
            f"series={len(series)} | "
            f"revisao={len(revisao)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Mapeamento de series concluido."
    )
    print(
        f"[OK] CSVs reconciliados: "
        f"{total_arquivos_series}"
    )
    print(
        f"[OK] Series identificadas: "
        f"{len(series)}"
    )
    print(
        f"[OK] Series para revisao: "
        f"{len(revisao)}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] Series: {ARQ_SERIES}")
    print(f"[OK] Variacoes: {ARQ_VARIACOES}")
    print(f"[OK] Revisao: {ARQ_REVISAO}")
    print(
        f"[OK] Diagnostico 1.6: "
        f"{ARQ_DIAGNOSTICO}"
    )
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
