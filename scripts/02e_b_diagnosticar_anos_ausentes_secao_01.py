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

ARQ_REJEICOES = (
    CATALOGO_DIR
    / "anp_anuario_rejeicoes_tratamento_piloto_secao_01.csv"
)

ARQ_ESTRUTURA = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_secao_01_aprovado.csv"
)

ARQ_DIAGNOSTICO = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_anos_ausentes_secao_01.csv"
)

ARQ_GRUPOS = (
    CATALOGO_DIR
    / "anp_anuario_grupos_anos_ausentes_secao_01.csv"
)

ARQ_CONTEXTO = (
    CATALOGO_DIR
    / "anp_anuario_contexto_anos_ausentes_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_diagnostico_anos_ausentes_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02e_b_diagnostico_anos_ausentes_secao_01.log"
)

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

    return re.sub(
        r"\s+",
        " ",
        str(valor).replace("\xa0", " "),
    ).strip()


def inteiro(valor: str | None) -> int:
    texto = limpar(valor)

    return int(texto) if texto.isdigit() else 0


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


def linha_vazia(
    row: list[str],
) -> bool:
    return not row or all(
        limpar(valor) == ""
        for valor in row
    )


def ano_valido(
    valor: str,
) -> str:
    texto = limpar(valor)

    if not re.fullmatch(r"\d{4}", texto):
        return ""

    numero = int(texto)

    if not 1900 <= numero <= 2100:
        return ""

    return texto


def agrupar_consecutivos(
    numeros: list[int],
) -> list[list[int]]:
    if not numeros:
        return []

    numeros = sorted(set(numeros))
    grupos = [[numeros[0]]]

    for numero in numeros[1:]:
        if numero == grupos[-1][-1] + 1:
            grupos[-1].append(numero)
        else:
            grupos.append([numero])

    return grupos


def buscar_ano_valido(
    linhas: dict[int, list[str]],
    posicao_ano: int,
    inicio: int,
    passo: int,
) -> tuple[int, str]:
    numero = inicio

    while numero in linhas:
        row = linhas[numero]

        valor = (
            row[posicao_ano - 1]
            if posicao_ano <= len(row)
            else ""
        )

        ano = ano_valido(valor)

        if ano:
            return numero, ano

        numero += passo

    return 0, ""


def mapear_linha(
    row: list[str],
    posicoes: dict[str, int],
) -> dict[str, str]:
    resultado = {}

    for canonica, posicao in sorted(
        posicoes.items(),
        key=lambda item: item[1],
    ):
        resultado[canonica] = (
            limpar(row[posicao - 1])
            if posicao <= len(row)
            else ""
        )

    return resultado


def inferir_candidato(
    ano_anterior: str,
    ano_posterior: str,
    anos_faltantes: list[int],
    tamanho_grupo: int,
    tamanho_modal: int,
) -> tuple[str, str, str]:
    anterior = inteiro(ano_anterior)
    posterior = inteiro(ano_posterior)

    if (
        anterior > 0
        and posterior > 0
        and anterior == posterior
    ):
        return (
            str(anterior),
            "mesmo_ano_nos_dois_lados",
            "alta",
        )

    if (
        anterior > 0
        and posterior > 0
        and posterior == anterior + 2
    ):
        confianca = (
            "alta"
            if tamanho_modal > 0
            and tamanho_grupo == tamanho_modal
            else "media"
        )

        return (
            str(anterior + 1),
            "lacuna_exata_entre_anos_vizinhos",
            confianca,
        )

    if (
        len(anos_faltantes) == 1
        and tamanho_modal > 0
        and tamanho_grupo == tamanho_modal
    ):
        return (
            str(anos_faltantes[0]),
            "unico_ano_ausente_com_bloco_modal",
            "media",
        )

    return "", "sem_inferencia_segura", "nenhuma"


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
        ARQ_ESTRUTURA,
        ARQ_MAPA,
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

    rejeicoes = ler_csv(
        ARQ_REJEICOES
    )

    estrutura = ler_csv(
        ARQ_ESTRUTURA
    )

    mapa = ler_csv(
        ARQ_MAPA
    )

    rejeicoes_ano = [
        row
        for row in rejeicoes
        if (
            limpar(row.get("campo")) == "ano"
            and limpar(
                row.get("tipo_rejeicao")
            )
            == "erro_conversao"
            and limpar(
                row.get("valor_original")
            )
            == ""
        )
    ]

    estrutura_por_id = {
        limpar(row.get("id_recurso")): row
        for row in estrutura
        if limpar(row.get("id_recurso"))
    }

    mapa_por_id: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in mapa:
        mapa_por_id[
            limpar(row.get("id_recurso"))
        ].append(row)

    rejeicoes_por_id: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in rejeicoes_ano:
        rejeicoes_por_id[
            limpar(row.get("id_recurso"))
        ].append(row)

    diagnosticos = []
    grupos_saida = []
    contexto_saida = []

    for id_recurso, rejeicoes_arquivo in (
        rejeicoes_por_id.items()
    ):
        estrutura_row = estrutura_por_id.get(
            id_recurso,
            {},
        )

        caminho_relativo = limpar(
            estrutura_row.get(
                "caminho_relativo"
            )
        )

        caminho = (
            DATASET_DIR
            / Path(caminho_relativo)
        )

        encoding = limpar(
            estrutura_row.get(
                "encoding_detectado"
            )
        )

        mapa_arquivo = mapa_por_id.get(
            id_recurso,
            [],
        )

        posicoes = {
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            ): inteiro(
                row.get("posicao_origem")
            )
            for row in mapa_arquivo
        }

        posicao_ano = posicoes.get(
            "ano",
            0,
        )

        if (
            not caminho.exists()
            or posicao_ano == 0
        ):
            print(
                f"[ERRO] Configuracao incompleta: "
                f"{id_recurso}"
            )
            continue

        linhas: dict[int, list[str]] = {}

        with caminho.open(
            "r",
            encoding=encoding,
            errors="strict",
            newline="",
        ) as arquivo:
            reader = csv.reader(
                arquivo,
                delimiter=";",
            )

            for numero_linha, row in enumerate(
                reader,
                start=1,
            ):
                if numero_linha == 1:
                    continue

                if linha_vazia(row):
                    continue

                linhas[numero_linha] = row

        contagem_anos = Counter()

        for row in linhas.values():
            valor_ano = (
                row[posicao_ano - 1]
                if posicao_ano <= len(row)
                else ""
            )

            ano = ano_valido(
                valor_ano
            )

            if ano:
                contagem_anos[ano] += 1

        anos_validos = sorted(
            inteiro(ano)
            for ano in contagem_anos
        )

        anos_faltantes = []

        if anos_validos:
            anos_faltantes = [
                ano
                for ano in range(
                    min(anos_validos),
                    max(anos_validos) + 1,
                )
                if str(ano)
                not in contagem_anos
            ]

        tamanho_modal = (
            Counter(
                contagem_anos.values()
            ).most_common(1)[0][0]
            if contagem_anos
            else 0
        )

        numeros_rejeitados = [
            inteiro(
                row.get(
                    "registro_logico_origem"
                )
            )
            for row in rejeicoes_arquivo
        ]

        grupos = agrupar_consecutivos(
            numeros_rejeitados
        )

        grupo_por_linha = {}

        for indice_grupo, grupo in enumerate(
            grupos,
            start=1,
        ):
            inicio = grupo[0]
            fim = grupo[-1]

            (
                linha_anterior,
                ano_anterior,
            ) = buscar_ano_valido(
                linhas,
                posicao_ano,
                inicio - 1,
                -1,
            )

            (
                linha_posterior,
                ano_posterior,
            ) = buscar_ano_valido(
                linhas,
                posicao_ano,
                fim + 1,
                1,
            )

            (
                ano_candidato,
                metodo_inferencia,
                confianca,
            ) = inferir_candidato(
                ano_anterior,
                ano_posterior,
                anos_faltantes,
                len(grupo),
                tamanho_modal,
            )

            id_grupo = (
                f"{id_recurso}_g"
                f"{indice_grupo:02d}"
            )

            for numero in grupo:
                grupo_por_linha[numero] = {
                    "id_grupo": id_grupo,
                    "ano_candidato": (
                        ano_candidato
                    ),
                    "metodo_inferencia": (
                        metodo_inferencia
                    ),
                    "confianca": confianca,
                }

            primeira_linha = linhas.get(
                inicio,
                [],
            )

            ultima_linha = linhas.get(
                fim,
                [],
            )

            grupos_saida.append({
                "id_grupo": id_grupo,
                "id_recurso": id_recurso,
                "codigo_recurso": limpar(
                    rejeicoes_arquivo[0].get(
                        "codigo_recurso"
                    )
                ),
                "ano_anuario": limpar(
                    rejeicoes_arquivo[0].get(
                        "ano_anuario"
                    )
                ),
                "arquivo_origem": (
                    caminho_relativo
                ),
                "linha_inicial": str(inicio),
                "linha_final": str(fim),
                "qtd_linhas_grupo": str(
                    len(grupo)
                ),
                "linha_anterior_valida": str(
                    linha_anterior
                ),
                "ano_anterior_valido": (
                    ano_anterior
                ),
                "linha_posterior_valida": str(
                    linha_posterior
                ),
                "ano_posterior_valido": (
                    ano_posterior
                ),
                "anos_validos_arquivo": "|".join(
                    str(ano)
                    for ano in anos_validos
                ),
                "anos_internos_faltantes": (
                    "|".join(
                        str(ano)
                        for ano in anos_faltantes
                    )
                ),
                "contagem_por_ano_json": (
                    json.dumps(
                        dict(
                            sorted(
                                contagem_anos.items()
                            )
                        ),
                        ensure_ascii=False,
                    )
                ),
                "tamanho_modal_bloco": str(
                    tamanho_modal
                ),
                "ano_candidato": ano_candidato,
                "metodo_inferencia": (
                    metodo_inferencia
                ),
                "confianca_inferencia": (
                    confianca
                ),
                "primeira_linha_mapeada_json": (
                    json.dumps(
                        mapear_linha(
                            primeira_linha,
                            posicoes,
                        ),
                        ensure_ascii=False,
                    )
                ),
                "ultima_linha_mapeada_json": (
                    json.dumps(
                        mapear_linha(
                            ultima_linha,
                            posicoes,
                        ),
                        ensure_ascii=False,
                    )
                ),
                "decisao_aplicada": (
                    "nenhuma_correcao_aplicada"
                ),
            })

            numeros_contexto = set()

            for numero in range(
                max(2, inicio - 3),
                inicio,
            ):
                numeros_contexto.add(
                    numero
                )

            numeros_contexto.update(
                grupo[:3]
            )

            numeros_contexto.update(
                grupo[-3:]
            )

            for numero in range(
                fim + 1,
                fim + 4,
            ):
                if numero in linhas:
                    numeros_contexto.add(
                        numero
                    )

            for numero in sorted(
                numeros_contexto
            ):
                row = linhas.get(
                    numero,
                    [],
                )

                if numero < inicio:
                    posicao_contexto = "antes"
                elif numero > fim:
                    posicao_contexto = "depois"
                else:
                    posicao_contexto = (
                        "rejeitada"
                    )

                ano_raw = (
                    row[posicao_ano - 1]
                    if (
                        row
                        and posicao_ano
                        <= len(row)
                    )
                    else ""
                )

                contexto_saida.append({
                    "id_grupo": id_grupo,
                    "id_recurso": id_recurso,
                    "numero_linha": str(
                        numero
                    ),
                    "posicao_contexto": (
                        posicao_contexto
                    ),
                    "ano_raw": limpar(
                        ano_raw
                    ),
                    "linha_mapeada_json": (
                        json.dumps(
                            mapear_linha(
                                row,
                                posicoes,
                            ),
                            ensure_ascii=False,
                        )
                    ),
                    "linha_original_json": (
                        json.dumps(
                            row,
                            ensure_ascii=False,
                        )
                    ),
                })

        rejeicao_por_numero = {
            inteiro(
                row.get(
                    "registro_logico_origem"
                )
            ): row
            for row in rejeicoes_arquivo
        }

        for numero in sorted(
            rejeicao_por_numero
        ):
            row_rejeicao = (
                rejeicao_por_numero[
                    numero
                ]
            )

            raw_row = linhas.get(
                numero,
                [],
            )

            (
                linha_anterior,
                ano_anterior,
            ) = buscar_ano_valido(
                linhas,
                posicao_ano,
                numero - 1,
                -1,
            )

            (
                linha_posterior,
                ano_posterior,
            ) = buscar_ano_valido(
                linhas,
                posicao_ano,
                numero + 1,
                1,
            )

            info_grupo = (
                grupo_por_linha.get(
                    numero,
                    {},
                )
            )

            diagnosticos.append({
                "id_recurso": id_recurso,
                "codigo_recurso": limpar(
                    row_rejeicao.get(
                        "codigo_recurso"
                    )
                ),
                "ano_anuario": limpar(
                    row_rejeicao.get(
                        "ano_anuario"
                    )
                ),
                "arquivo_origem": (
                    caminho_relativo
                ),
                "registro_logico_origem": str(
                    numero
                ),
                "id_grupo": limpar(
                    info_grupo.get(
                        "id_grupo"
                    )
                ),
                "ano_original": "",
                "linha_anterior_valida": str(
                    linha_anterior
                ),
                "ano_anterior_valido": (
                    ano_anterior
                ),
                "linha_posterior_valida": str(
                    linha_posterior
                ),
                "ano_posterior_valido": (
                    ano_posterior
                ),
                "ano_candidato_grupo": limpar(
                    info_grupo.get(
                        "ano_candidato"
                    )
                ),
                "metodo_inferencia": limpar(
                    info_grupo.get(
                        "metodo_inferencia"
                    )
                ),
                "confianca_inferencia": limpar(
                    info_grupo.get(
                        "confianca"
                    )
                ),
                "linha_mapeada_json": (
                    json.dumps(
                        mapear_linha(
                            raw_row,
                            posicoes,
                        ),
                        ensure_ascii=False,
                    )
                ),
                "linha_original_json": (
                    json.dumps(
                        raw_row,
                        ensure_ascii=False,
                    )
                ),
                "status_diagnostico": (
                    "aguardar_decisao"
                ),
            })

    campos_diagnostico = [
        "id_recurso",
        "codigo_recurso",
        "ano_anuario",
        "arquivo_origem",
        "registro_logico_origem",
        "id_grupo",
        "ano_original",
        "linha_anterior_valida",
        "ano_anterior_valido",
        "linha_posterior_valida",
        "ano_posterior_valido",
        "ano_candidato_grupo",
        "metodo_inferencia",
        "confianca_inferencia",
        "linha_mapeada_json",
        "linha_original_json",
        "status_diagnostico",
    ]

    campos_grupos = [
        "id_grupo",
        "id_recurso",
        "codigo_recurso",
        "ano_anuario",
        "arquivo_origem",
        "linha_inicial",
        "linha_final",
        "qtd_linhas_grupo",
        "linha_anterior_valida",
        "ano_anterior_valido",
        "linha_posterior_valida",
        "ano_posterior_valido",
        "anos_validos_arquivo",
        "anos_internos_faltantes",
        "contagem_por_ano_json",
        "tamanho_modal_bloco",
        "ano_candidato",
        "metodo_inferencia",
        "confianca_inferencia",
        "primeira_linha_mapeada_json",
        "ultima_linha_mapeada_json",
        "decisao_aplicada",
    ]

    campos_contexto = [
        "id_grupo",
        "id_recurso",
        "numero_linha",
        "posicao_contexto",
        "ano_raw",
        "linha_mapeada_json",
        "linha_original_json",
    ]

    escrever_csv_atomico(
        ARQ_DIAGNOSTICO,
        diagnosticos,
        campos_diagnostico,
    )

    escrever_csv_atomico(
        ARQ_GRUPOS,
        grupos_saida,
        campos_grupos,
    )

    escrever_csv_atomico(
        ARQ_CONTEXTO,
        contexto_saida,
        campos_contexto,
    )

    por_arquivo = Counter(
        (
            row["codigo_recurso"],
            row["ano_anuario"],
        )
        for row in diagnosticos
    )

    por_confianca = Counter(
        row["confianca_inferencia"]
        for row in grupos_saida
    )

    status = (
        "APROVADO_DIAGNOSTICO"
        if (
            len(diagnosticos)
            == len(rejeicoes_ano)
            and len(diagnosticos) > 0
            and len(grupos_saida) > 0
        )
        else "REVISAR_DIAGNOSTICO"
    )

    linhas = []
    linhas.append(
        "# Diagnóstico dos Anos Ausentes — Seção 1"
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
        f"- Rejeições totais recebidas: "
        f"{len(rejeicoes)}"
    )
    linhas.append(
        f"- Rejeições por ano vazio: "
        f"{len(rejeicoes_ano)}"
    )
    linhas.append(
        f"- Linhas diagnosticadas: "
        f"{len(diagnosticos)}"
    )
    linhas.append(
        f"- Arquivos afetados: "
        f"{len(rejeicoes_por_id)}"
    )
    linhas.append(
        f"- Grupos consecutivos encontrados: "
        f"{len(grupos_saida)}"
    )
    linhas.append("")
    linhas.append("## Rejeições por arquivo")
    linhas.append("")

    for (
        codigo,
        ano_anuario,
    ), quantidade in sorted(
        por_arquivo.items()
    ):
        linhas.append(
            f"- {codigo} | anuário "
            f"{ano_anuario}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Grupos consecutivos"
    )
    linhas.append("")

    for grupo in grupos_saida:
        linhas.append(
            f"- {grupo['id_grupo']} | "
            f"{grupo['codigo_recurso']} | "
            f"linhas {grupo['linha_inicial']}–"
            f"{grupo['linha_final']} | "
            f"{grupo['qtd_linhas_grupo']} registros | "
            f"anterior={grupo['ano_anterior_valido']} | "
            f"posterior={grupo['ano_posterior_valido']} | "
            f"candidato={grupo['ano_candidato'] or 'nenhum'} | "
            f"confiança={grupo['confianca_inferencia']}"
        )

    linhas.append("")
    linhas.append(
        "## Confiança das sugestões"
    )
    linhas.append("")

    for confianca, quantidade in sorted(
        por_confianca.items()
    ):
        linhas.append(
            f"- {confianca}: {quantidade}"
        )

    linhas.append("")
    linhas.append("## Regra")
    linhas.append("")
    linhas.append(
        "O ano candidato é apenas uma hipótese "
        "diagnóstica."
    )
    linhas.append(
        "Nenhum valor foi preenchido e nenhum arquivo "
        "bruto ou tratado foi alterado."
    )
    linhas.append(
        "A correção somente será aprovada após a "
        "análise dos grupos e do contexto das linhas."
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
            f"rejeicoes={len(rejeicoes)} | "
            f"anos_vazios={len(rejeicoes_ano)} | "
            f"diagnosticadas={len(diagnosticos)} | "
            f"arquivos={len(rejeicoes_por_id)} | "
            f"grupos={len(grupos_saida)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Diagnostico concluido."
    )
    print(
        f"[OK] Rejeicoes por ano vazio: "
        f"{len(rejeicoes_ano)}"
    )
    print(
        f"[OK] Linhas diagnosticadas: "
        f"{len(diagnosticos)}"
    )
    print(
        f"[OK] Arquivos afetados: "
        f"{len(rejeicoes_por_id)}"
    )
    print(
        f"[OK] Grupos consecutivos: "
        f"{len(grupos_saida)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Diagnostico: "
        f"{ARQ_DIAGNOSTICO}"
    )
    print(
        f"[OK] Grupos: {ARQ_GRUPOS}"
    )
    print(
        f"[OK] Contexto: {ARQ_CONTEXTO}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
