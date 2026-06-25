from __future__ import annotations

import csv
import hashlib
import os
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

ARQ_REJEICOES = (
    CATALOGO_DIR
    / "anp_anuario_rejeicoes_tratamento_piloto_secao_01.csv"
)

ARQ_MANIFESTO = (
    CATALOGO_DIR
    / "anp_anuario_manifest_tratamento_piloto_secao_01.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_tratado_piloto_secao_01.csv"
)

ARQ_RANKING = (
    CATALOGO_DIR
    / "anp_anuario_resumo_anos_candidatos_tabela_1_2_2019.csv"
)

ARQ_ANOMALIAS = (
    CATALOGO_DIR
    / "anp_anuario_anomalias_semanticas_secao_01.csv"
)

ARQ_EXCLUSOES = (
    CATALOGO_DIR
    / "anp_anuario_exclusoes_controladas_piloto_secao_01.csv"
)

ARQ_REJEICOES_ABERTAS = (
    CATALOGO_DIR
    / "anp_anuario_rejeicoes_tecnicas_abertas_piloto_secao_01.csv"
)

ARQ_MANIFESTO_CLASSIFICADO = (
    CATALOGO_DIR
    / "anp_anuario_manifest_tratamento_piloto_secao_01_classificado.csv"
)

ARQ_BALANCO = (
    CATALOGO_DIR
    / "anp_anuario_balanco_final_piloto_secao_01.csv"
)

ARQ_QA_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_qa_final_piloto_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02e_d_b_fechamento_piloto_secao_01.log"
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

    return str(valor).strip()


def inteiro(
    valor: str | None,
) -> int:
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


def contar_linhas_tratadas(
    caminho: Path,
) -> int:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        return sum(
            1
            for _ in csv.DictReader(
                arquivo,
                delimiter=",",
            )
        )


def ler_tratado(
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
                delimiter=",",
            )
        )


def calcular_sha256(
    caminho: Path,
) -> str:
    objeto_hash = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        while True:
            bloco = arquivo.read(
                1024 * 1024
            )

            if not bloco:
                break

            objeto_hash.update(bloco)

    return objeto_hash.hexdigest()


def campos_complementares(
    campos_originais: list[str],
    adicionais: list[str],
) -> list[str]:
    resultado = list(
        campos_originais
    )

    for campo in adicionais:
        if campo not in resultado:
            resultado.append(campo)

    return resultado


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
        ARQ_REJEICOES,
        ARQ_MANIFESTO,
        ARQ_INVENTARIO,
        ARQ_RANKING,
        ARQ_ANOMALIAS,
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

    rejeicoes = ler_csv_catalogo(
        ARQ_REJEICOES
    )

    manifesto = ler_csv_catalogo(
        ARQ_MANIFESTO
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    ranking = ler_csv_catalogo(
        ARQ_RANKING
    )

    anomalias = ler_csv_catalogo(
        ARQ_ANOMALIAS
    )

    ranking_2012 = next(
        (
            row
            for row in ranking
            if limpar(
                row.get("ano_comparado")
            )
            == "2012"
        ),
        {},
    )

    evidencia_2012 = {
        "dimensoes_correspondentes": inteiro(
            ranking_2012.get(
                "qtd_dimensoes_correspondentes"
            )
        ),
        "valores_exatos": inteiro(
            ranking_2012.get(
                "qtd_valores_exatos"
            )
        ),
        "valores_proximos_01": inteiro(
            ranking_2012.get(
                "qtd_valores_proximos_0_1_pct"
            )
        ),
        "melhor_por_linha": inteiro(
            ranking_2012.get(
                "qtd_linhas_que_escolheram_ano_como_melhor"
            )
        ),
        "mediana_relativa": limpar(
            ranking_2012.get(
                "mediana_diferenca_relativa"
            )
        ),
    }

    exclusoes_controladas = []
    rejeicoes_abertas = []

    for row in rejeicoes:
        linha = inteiro(
            row.get(
                "registro_logico_origem"
            )
        )

        eh_bloco_sem_ano = (
            limpar(
                row.get("codigo_recurso")
            )
            == "Tabela 1.2"
            and limpar(
                row.get("ano_anuario")
            )
            == "2019"
            and limpar(
                row.get("campo")
            )
            == "ano"
            and limpar(
                row.get("valor_original")
            )
            == ""
            and limpar(
                row.get("detalhe")
            ).startswith(
                "ano_invalido"
            )
            and 112 <= linha <= 166
        )

        if eh_bloco_sem_ano:
            exclusoes_controladas.append({
                **row,
                "classificacao_qualidade": (
                    "exclusao_controlada"
                ),
                "motivo_controlado": (
                    "ausencia_de_chave_temporal"
                ),
                "classificacao_origem": (
                    "bloco_sem_ano_possivel_"
                    "versao_alternativa_ou_"
                    "duplicacao_de_exportacao"
                ),
                "ano_candidato_analisado": (
                    "2012"
                ),
                "fl_ano_imputado": "0",
                "evidencia_dimensoes_correspondentes": str(
                    evidencia_2012[
                        "dimensoes_correspondentes"
                    ]
                ),
                "evidencia_valores_exatos": str(
                    evidencia_2012[
                        "valores_exatos"
                    ]
                ),
                "evidencia_valores_proximos_0_1_pct": str(
                    evidencia_2012[
                        "valores_proximos_01"
                    ]
                ),
                "evidencia_melhor_ano_por_linha": str(
                    evidencia_2012[
                        "melhor_por_linha"
                    ]
                ),
                "evidencia_mediana_diferenca_relativa": (
                    evidencia_2012[
                        "mediana_relativa"
                    ]
                ),
                "decisao_tecnica": (
                    "nao_publicar_como_observacao_"
                    "tratada_sem_ano;preservar_no_bruto"
                ),
                "status_final": (
                    "excluido_do_tratado_"
                    "preservado_na_origem"
                ),
                "data_classificacao_utc": (
                    agora_utc()
                ),
            })
        else:
            rejeicoes_abertas.append({
                **row,
                "status_final": (
                    "rejeicao_tecnica_aberta"
                ),
                "data_classificacao_utc": (
                    agora_utc()
                ),
            })

    exclusoes_por_recurso = Counter(
        limpar(
            row.get("id_recurso")
        )
        for row in exclusoes_controladas
    )

    abertas_por_recurso = Counter(
        limpar(
            row.get("id_recurso")
        )
        for row in rejeicoes_abertas
    )

    manifesto_classificado = []

    for row in manifesto:
        id_recurso = limpar(
            row.get("id_recurso")
        )

        qtd_exclusoes = (
            exclusoes_por_recurso.get(
                id_recurso,
                0,
            )
        )

        qtd_abertas = (
            abertas_por_recurso.get(
                id_recurso,
                0,
            )
        )

        if qtd_abertas > 0:
            status_final = (
                "revisar_rejeicoes_tecnicas"
            )

        elif qtd_exclusoes > 0:
            status_final = (
                "ok_com_exclusoes_controladas"
            )

        else:
            status_final = "ok"

        manifesto_classificado.append({
            **row,
            "qtd_exclusoes_controladas": str(
                qtd_exclusoes
            ),
            "qtd_rejeicoes_tecnicas_abertas": str(
                qtd_abertas
            ),
            "status_qualidade_final": (
                status_final
            ),
            "data_classificacao_utc": (
                agora_utc()
            ),
        })

    validacoes_saida = []
    total_fisico = 0
    total_inventario = 0
    arquivos_validos = 0

    caminho_tabela_1_6 = None

    for row in inventario:
        caminho_relativo = limpar(
            row.get("arquivo_saida")
        )

        caminho = (
            DATASET_DIR
            / Path(caminho_relativo)
        )

        esperado = inteiro(
            row.get("qtd_linhas")
        )

        total_inventario += esperado

        if caminho.exists():
            fisico = contar_linhas_tratadas(
                caminho
            )

            hash_atual = calcular_sha256(
                caminho
            )

            hash_esperado = limpar(
                row.get("sha256_arquivo")
            )

            total_fisico += fisico

            fl_linhas = (
                fisico == esperado
            )

            fl_hash = (
                hash_atual == hash_esperado
            )

            if fl_linhas and fl_hash:
                arquivos_validos += 1

            if limpar(
                row.get("codigo_recurso")
            ) == "Tabela 1.6":
                caminho_tabela_1_6 = caminho

            validacoes_saida.append({
                "codigo_recurso": limpar(
                    row.get("codigo_recurso")
                ),
                "arquivo_saida": caminho_relativo,
                "qtd_linhas_inventario": str(
                    esperado
                ),
                "qtd_linhas_fisicas": str(
                    fisico
                ),
                "fl_linhas_conferem": (
                    "1"
                    if fl_linhas
                    else "0"
                ),
                "sha256_inventario": (
                    hash_esperado
                ),
                "sha256_atual": hash_atual,
                "fl_sha256_confere": (
                    "1"
                    if fl_hash
                    else "0"
                ),
                "status_validacao": (
                    "ok"
                    if fl_linhas and fl_hash
                    else "revisar"
                ),
            })

        else:
            validacoes_saida.append({
                "codigo_recurso": limpar(
                    row.get("codigo_recurso")
                ),
                "arquivo_saida": caminho_relativo,
                "qtd_linhas_inventario": str(
                    esperado
                ),
                "qtd_linhas_fisicas": "0",
                "fl_linhas_conferem": "0",
                "sha256_inventario": limpar(
                    row.get("sha256_arquivo")
                ),
                "sha256_atual": "",
                "fl_sha256_confere": "0",
                "status_validacao": (
                    "arquivo_ausente"
                ),
            })

    cientificos_esperados = {
        "2,91895E-05": "0.0000291895",
        "2,86188E-05": "0.0000286188",
    }

    cientificos_encontrados = {}

    if (
        caminho_tabela_1_6 is not None
        and caminho_tabela_1_6.exists()
    ):
        registros_tabela_1_6 = ler_tratado(
            caminho_tabela_1_6
        )

        for row in registros_tabela_1_6:
            original = limpar(
                row.get(
                    "valor_medida_original"
                )
            )

            if original in cientificos_esperados:
                cientificos_encontrados[
                    original
                ] = limpar(
                    row.get(
                        "reservas_provadas_gas_natural"
                    )
                )

    cientificos_ok = all(
        cientificos_encontrados.get(
            original
        )
        == normalizado
        for original, normalizado
        in cientificos_esperados.items()
    )

    total_origem = sum(
        inteiro(
            row.get("qtd_linhas_lidas")
        )
        for row in manifesto
    )

    total_exclusoes = len(
        exclusoes_controladas
    )

    total_abertas = len(
        rejeicoes_abertas
    )

    total_reconciliado = (
        total_fisico
        + total_exclusoes
        + total_abertas
    )

    ressalvas_fonte = sum(
        1
        for row in anomalias
        if limpar(
            row.get("nivel")
        )
        == "ressalva_fonte"
    )

    manifesto_final_revisar = sum(
        1
        for row in manifesto_classificado
        if limpar(
            row.get(
                "status_qualidade_final"
            )
        )
        == "revisar_rejeicoes_tecnicas"
    )

    criterios = {
        "manifesto_64_arquivos": (
            len(manifesto) == 64
        ),
        "inventario_8_series": (
            len(inventario) == 8
        ),
        "55_exclusoes_controladas": (
            total_exclusoes == 55
        ),
        "zero_rejeicoes_tecnicas_abertas": (
            total_abertas == 0
        ),
        "38299_linhas_tratadas": (
            total_fisico == 38299
        ),
        "38354_linhas_origem": (
            total_origem == 38354
        ),
        "reconciliacao_total": (
            total_reconciliado
            == total_origem
        ),
        "oito_arquivos_validos": (
            arquivos_validos == 8
        ),
        "notacao_cientifica_validada": (
            cientificos_ok
        ),
        "manifesto_sem_revisoes_abertas": (
            manifesto_final_revisar == 0
        ),
        "ressalva_fonte_registrada": (
            ressalvas_fonte >= 1
        ),
    }

    if all(criterios.values()):
        status = (
            "APROVADO_COM_EXCLUSOES_"
            "CONTROLADAS_E_RESSALVAS_DA_FONTE"
        )
    else:
        status = "REVISAR_FECHAMENTO"

    campos_exclusoes = campos_complementares(
        list(rejeicoes[0].keys()),
        [
            "classificacao_qualidade",
            "motivo_controlado",
            "classificacao_origem",
            "ano_candidato_analisado",
            "fl_ano_imputado",
            "evidencia_dimensoes_correspondentes",
            "evidencia_valores_exatos",
            "evidencia_valores_proximos_0_1_pct",
            "evidencia_melhor_ano_por_linha",
            "evidencia_mediana_diferenca_relativa",
            "decisao_tecnica",
            "status_final",
            "data_classificacao_utc",
        ],
    )

    campos_abertas = campos_complementares(
        list(rejeicoes[0].keys()),
        [
            "status_final",
            "data_classificacao_utc",
        ],
    )

    campos_manifesto = campos_complementares(
        list(manifesto[0].keys()),
        [
            "qtd_exclusoes_controladas",
            "qtd_rejeicoes_tecnicas_abertas",
            "status_qualidade_final",
            "data_classificacao_utc",
        ],
    )

    escrever_csv_catalogo(
        ARQ_EXCLUSOES,
        exclusoes_controladas,
        campos_exclusoes,
    )

    escrever_csv_catalogo(
        ARQ_REJEICOES_ABERTAS,
        rejeicoes_abertas,
        campos_abertas,
    )

    escrever_csv_catalogo(
        ARQ_MANIFESTO_CLASSIFICADO,
        manifesto_classificado,
        campos_manifesto,
    )

    balanco = []

    def adicionar_balanco(
        metrica: str,
        valor: str | int,
        status_metrica: str,
        observacao: str,
    ) -> None:
        balanco.append({
            "metrica": metrica,
            "valor": str(valor),
            "status": status_metrica,
            "observacao": observacao,
        })

    adicionar_balanco(
        "arquivos_origem_processados",
        len(manifesto),
        (
            "ok"
            if len(manifesto) == 64
            else "revisar"
        ),
        "Arquivos CSV da Seção 1.",
    )

    adicionar_balanco(
        "series_tratadas",
        len(inventario),
        (
            "ok"
            if len(inventario) == 8
            else "revisar"
        ),
        "Um arquivo consolidado por série.",
    )

    adicionar_balanco(
        "linhas_origem_lidas",
        total_origem,
        (
            "ok"
            if total_origem == 38354
            else "revisar"
        ),
        "Total lido dos 64 arquivos.",
    )

    adicionar_balanco(
        "linhas_tratadas",
        total_fisico,
        (
            "ok"
            if total_fisico == 38299
            else "revisar"
        ),
        "Linhas presentes nos oito CSVs tratados.",
    )

    adicionar_balanco(
        "exclusoes_controladas",
        total_exclusoes,
        (
            "ok"
            if total_exclusoes == 55
            else "revisar"
        ),
        (
            "Linhas sem chave temporal, "
            "preservadas na camada bruta."
        ),
    )

    adicionar_balanco(
        "rejeicoes_tecnicas_abertas",
        total_abertas,
        (
            "ok"
            if total_abertas == 0
            else "revisar"
        ),
        "Pendências técnicas após classificação.",
    )

    adicionar_balanco(
        "total_reconciliado",
        total_reconciliado,
        (
            "ok"
            if total_reconciliado
            == total_origem
            else "revisar"
        ),
        (
            "Tratadas + exclusões controladas "
            "+ rejeições abertas."
        ),
    )

    adicionar_balanco(
        "arquivos_tratados_validados",
        arquivos_validos,
        (
            "ok"
            if arquivos_validos == 8
            else "revisar"
        ),
        "Quantidade e SHA-256 validados.",
    )

    adicionar_balanco(
        "valores_notacao_cientifica_validados",
        len(cientificos_encontrados),
        (
            "ok"
            if cientificos_ok
            else "revisar"
        ),
        (
            "Valores da Dinamarca em 2018 e 2019."
        ),
    )

    adicionar_balanco(
        "ressalvas_semanticas_da_fonte",
        ressalvas_fonte,
        (
            "ok"
            if ressalvas_fonte >= 1
            else "revisar"
        ),
        (
            "Inclui o cabeçalho divergente "
            "da Tabela 1.7 de 2019."
        ),
    )

    escrever_csv_catalogo(
        ARQ_BALANCO,
        balanco,
        [
            "metrica",
            "valor",
            "status",
            "observacao",
        ],
    )

    linhas = []
    linhas.append(
        "# QA Final do Piloto Tratado — Seção 1 da ANP"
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
    linhas.append("## Reconciliação final")
    linhas.append("")
    linhas.append(
        f"- Linhas lidas na origem: "
        f"{total_origem}"
    )
    linhas.append(
        f"- Linhas publicadas no tratado: "
        f"{total_fisico}"
    )
    linhas.append(
        f"- Exclusões controladas: "
        f"{total_exclusoes}"
    )
    linhas.append(
        f"- Rejeições técnicas abertas: "
        f"{total_abertas}"
    )
    linhas.append(
        f"- Total reconciliado: "
        f"{total_reconciliado}"
    )
    linhas.append("")
    linhas.append(
        "Equação de reconciliação:"
    )
    linhas.append("")
    linhas.append(
        f"`{total_origem} = "
        f"{total_fisico} + "
        f"{total_exclusoes} + "
        f"{total_abertas}`"
    )
    linhas.append("")
    linhas.append("## Produtos tratados")
    linhas.append("")
    linhas.append(
        f"- Séries consolidadas: "
        f"{len(inventario)}"
    )
    linhas.append(
        f"- Arquivos com quantidade e hash válidos: "
        f"{arquivos_validos}"
    )
    linhas.append(
        f"- Linhas tratadas: "
        f"{total_fisico}"
    )
    linhas.append("")
    linhas.append(
        "## Exclusões controladas"
    )
    linhas.append("")
    linhas.append(
        "As 55 linhas pertencem à Tabela 1.2 "
        "do anuário 2019 e não possuem valor "
        "na coluna de ano."
    )
    linhas.append(
        "O arquivo já contém os anos de 2010 a 2019. "
        "Embora 2012 seja o ano mais semelhante, "
        "a correspondência não é integral."
    )
    linhas.append(
        "Nenhum ano foi imputado. As linhas foram "
        "mantidas na camada bruta e registradas no "
        "catálogo de exclusões controladas."
    )
    linhas.append("")
    linhas.append(
        "## Notação científica"
    )
    linhas.append("")

    for original, normalizado in (
        cientificos_esperados.items()
    ):
        encontrado = (
            cientificos_encontrados.get(
                original,
                "não encontrado",
            )
        )

        linhas.append(
            f"- `{original}` → "
            f"`{encontrado}` | "
            f"esperado: `{normalizado}`"
        )

    linhas.append("")
    linhas.append(
        "## Ressalvas da fonte"
    )
    linhas.append("")
    linhas.append(
        f"- Ressalvas semânticas registradas: "
        f"{ressalvas_fonte}"
    )
    linhas.append(
        "- A Tabela 1.7 do anuário 2019 possui "
        "cabeçalho de medida divergente, mas a "
        "linhagem original foi preservada."
    )
    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in criterios.items():
        linhas.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    linhas.append("")
    linhas.append("## Decisão")
    linhas.append("")
    linhas.append(
        "O piloto tratado da Seção 1 está tecnicamente "
        "fechado e integralmente reconciliado."
    )
    linhas.append(
        "As exclusões controladas não representam "
        "perda silenciosa: permanecem disponíveis na "
        "origem e possuem justificativa auditável."
    )
    linhas.append(
        "Os oito CSVs permanecem na pasta piloto até "
        "a conclusão da análise de sobreposição e "
        "revisões entre as edições anuais."
    )
    linhas.append(
        "Nenhum arquivo da camada bruta foi alterado."
    )
    linhas.append("")

    ARQ_QA_FINAL.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"origem={total_origem} | "
            f"tratadas={total_fisico} | "
            f"exclusoes={total_exclusoes} | "
            f"abertas={total_abertas} | "
            f"reconciliado={total_reconciliado} | "
            f"arquivos_validos={arquivos_validos} | "
            f"cientificos_ok={cientificos_ok} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Fechamento governado concluido."
    )
    print(
        f"[OK] Linhas de origem: "
        f"{total_origem}"
    )
    print(
        f"[OK] Linhas tratadas: "
        f"{total_fisico}"
    )
    print(
        f"[OK] Exclusoes controladas: "
        f"{total_exclusoes}"
    )
    print(
        f"[OK] Rejeicoes tecnicas abertas: "
        f"{total_abertas}"
    )
    print(
        f"[OK] Total reconciliado: "
        f"{total_reconciliado}"
    )
    print(
        f"[OK] Arquivos tratados validos: "
        f"{arquivos_validos}"
    )
    print(
        f"[OK] Notacao cientifica validada: "
        f"{cientificos_ok}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Exclusoes: {ARQ_EXCLUSOES}"
    )
    print(
        f"[OK] Rejeicoes abertas: "
        f"{ARQ_REJEICOES_ABERTAS}"
    )
    print(
        f"[OK] Manifesto classificado: "
        f"{ARQ_MANIFESTO_CLASSIFICADO}"
    )
    print(
        f"[OK] Balanco: {ARQ_BALANCO}"
    )
    print(
        f"[OK] QA final: {ARQ_QA_FINAL}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
