from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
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

LOG_DIR = APP_DIR / "logs"

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_COMPARACAO = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_linha_personalizar_concessionario_quadro_2_1_2025.csv"
)

ARQ_MARCADORES = (
    CATALOGO_DIR
    / "anp_anuario_marcadores_nota_concessionario_quadro_2_1_2025.csv"
)

ARQ_DIVERGENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_divergencias_personalizar_concessionario_quadro_2_1_2025.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_equivalencia_personalizar_concessionario_quadro_2_1_2025.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_equivalencia_personalizar_concessionario_quadro_2_1_2025.md"
)

ARQ_DECISAO = (
    DOCS_DIR
    / "coluna_personalizar_quadro_2_1.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_c_c_equivalencia_personalizar_concessionario.log"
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


def limpar(
    valor: str | None,
) -> str:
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


def sem_acentos(
    valor: str,
) -> str:
    texto = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(
            caractere
        )
    )


def normalizar_comparacao(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    texto = unicodedata.normalize(
        "NFKC",
        texto,
    )

    texto = sem_acentos(
        texto
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    texto = re.sub(
        r"\s+",
        " ",
        texto,
    )

    return texto.strip()


def extrair_marcador_final(
    valor: str | None,
) -> tuple[str, str]:
    texto_original = limpar(valor)

    if texto_original == "":
        return "", ""

    padrao = re.compile(
        r"""
        ^(?P<base>.*?)
        (?P<marcador>
            (?:
                \s*
                (?:
                    [¹²³⁴⁵⁶⁷⁸⁹⁰]+
                    |
                    \d{1,2}
                    |
                    \(\d{1,2}\)
                    |
                    \[\d{1,2}\]
                    |
                    [*†‡§]+
                )
            )+
        )$
        """,
        flags=re.VERBOSE,
    )

    match = padrao.match(
        texto_original
    )

    if not match:
        return texto_original, ""

    base = limpar(
        match.group("base")
    )

    marcador = limpar(
        match.group("marcador")
    )

    if base == "":
        return texto_original, ""

    return base, marcador


def ler_catalogo(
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


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


def ler_fonte(
    caminho: Path,
    encoding: str,
    delimitador: str,
) -> tuple[
    list[str],
    list[list[str]],
]:
    with caminho.open(
        "r",
        encoding=encoding,
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=delimitador,
        )

        header = []
        registros = []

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

            registros.append([
                limpar(valor)
                for valor in row
            ])

    return header, registros


def localizar_indice(
    header: list[str],
    aliases: set[str],
) -> int | None:
    normalizados = [
        normalizar_comparacao(
            valor
        ).replace(" ", "_")
        for valor in header
    ]

    for indice, nome in enumerate(
        normalizados
    ):
        if nome in aliases:
            return indice

    return None


def valor_posicao(
    row: list[str],
    indice: int,
) -> str:
    if indice >= len(row):
        return ""

    return limpar(row[indice])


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


def taxa(
    numerador: int,
    denominador: int,
) -> str:
    if denominador == 0:
        return "0.000000"

    return f"{numerador / denominador:.6f}"


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not ARQ_INVENTARIO.exists():
        print(
            f"[ERRO] Entrada ausente: "
            f"{ARQ_INVENTARIO}"
        )
        return

    inventario = ler_catalogo(
        ARQ_INVENTARIO
    )

    row_fonte = next(
        (
            row
            for row in inventario
            if (
                limpar(
                    row.get(
                        "codigo_recurso_refinado"
                    )
                )
                == "Quadro 2.1"
                and limpar(
                    row.get("ano_anuario")
                )
                == "2025"
                and limpar(
                    row.get("extensao")
                )
                == "csv"
            )
        ),
        None,
    )

    erros = []

    if row_fonte is None:
        print(
            "[ERRO] Quadro 2.1 / 2025 não encontrado."
        )
        return

    caminho_fonte = (
        DATASET_DIR
        / limpar(
            row_fonte.get(
                "arquivo_relativo"
            )
        )
    )

    if not caminho_fonte.exists():
        print(
            f"[ERRO] Arquivo ausente: "
            f"{caminho_fonte}"
        )
        return

    try:
        header, registros = ler_fonte(
            caminho_fonte,
            limpar(
                row_fonte.get("encoding")
            )
            or "utf-8-sig",
            delimitador_real(
                row_fonte.get(
                    "delimitador"
                )
            ),
        )

    except Exception as exc:
        print(
            "[ERRO] Falha na leitura: "
            f"{type(exc).__name__}: {exc}"
        )
        return

    aliases = {
        "bacia": {
            "bacia_sedimentar",
            "bacias_sedimentares",
            "bacia",
        },
        "localizacao": {
            "localizacao",
            "terra_mar",
        },
        "contrato": {
            "contrato",
            "contratos",
        },
        "bloco": {
            "bloco",
            "blocos",
        },
        "rodada": {
            "rodada",
            "rodadas",
        },
        "concessionario": {
            "concessionario",
            "concessionarios",
            "contratados",
            "convessionarios",
        },
        "percentual": {
            "percentual",
            "participacao",
        },
        "personalizar": {
            "personalizar",
        },
    }

    indices = {
        chave: localizar_indice(
            header,
            valores,
        )
        for chave, valores
        in aliases.items()
    }

    obrigatorios = [
        "bacia",
        "localizacao",
        "contrato",
        "bloco",
        "rodada",
        "concessionario",
        "percentual",
        "personalizar",
    ]

    faltantes = [
        chave
        for chave in obrigatorios
        if indices[chave] is None
    ]

    if faltantes:
        print(
            "[ERRO] Colunas ausentes: "
            + "|".join(faltantes)
        )
        return

    idx = {
        chave: int(valor)
        for chave, valor
        in indices.items()
        if valor is not None
    }

    comparacoes = []
    divergencias = []
    marcadores = Counter()
    exemplos_marcadores: dict[
        str,
        set[str],
    ] = {}

    contagem_classes = Counter()

    for numero_linha, row in enumerate(
        registros,
        start=2,
    ):
        concessionario = valor_posicao(
            row,
            idx["concessionario"],
        )

        personalizar = valor_posicao(
            row,
            idx["personalizar"],
        )

        (
            concessionario_sem_marcador,
            marcador_concessionario,
        ) = extrair_marcador_final(
            concessionario
        )

        (
            personalizar_sem_marcador,
            marcador_personalizar,
        ) = extrair_marcador_final(
            personalizar
        )

        concessionario_norm = (
            normalizar_comparacao(
                concessionario
            )
        )

        personalizar_norm = (
            normalizar_comparacao(
                personalizar
            )
        )

        concessionario_sem_marcador_norm = (
            normalizar_comparacao(
                concessionario_sem_marcador
            )
        )

        personalizar_sem_marcador_norm = (
            normalizar_comparacao(
                personalizar_sem_marcador
            )
        )

        if concessionario == personalizar:
            classificacao = (
                "igualdade_exata"
            )

        elif (
            concessionario_norm
            == personalizar_norm
        ):
            classificacao = (
                "igualdade_apos_normalizacao_basica"
            )

        elif (
            concessionario_sem_marcador_norm
            == personalizar_norm
            and marcador_concessionario
        ):
            classificacao = (
                "igualdade_apos_remover_"
                "marcador_concessionario"
            )

        elif (
            concessionario_norm
            == personalizar_sem_marcador_norm
            and marcador_personalizar
        ):
            classificacao = (
                "igualdade_apos_remover_"
                "marcador_personalizar"
            )

        elif (
            concessionario_sem_marcador_norm
            == personalizar_sem_marcador_norm
            and (
                marcador_concessionario
                or marcador_personalizar
            )
        ):
            classificacao = (
                "igualdade_apos_remover_"
                "marcadores_ambos"
            )

        else:
            classificacao = (
                "divergencia_semantica"
            )

        equivalentes = (
            classificacao
            != "divergencia_semantica"
        )

        contagem_classes[
            classificacao
        ] += 1

        if marcador_concessionario:
            marcadores[
                marcador_concessionario
            ] += 1

            exemplos_marcadores.setdefault(
                marcador_concessionario,
                set(),
            ).add(
                concessionario
            )

        if marcador_personalizar:
            marcadores[
                marcador_personalizar
            ] += 1

            exemplos_marcadores.setdefault(
                marcador_personalizar,
                set(),
            ).add(
                personalizar
            )

        registro_saida = {
            "numero_linha_fonte": str(
                numero_linha
            ),
            "bacia_sedimentar": valor_posicao(
                row,
                idx["bacia"],
            ),
            "localizacao": valor_posicao(
                row,
                idx["localizacao"],
            ),
            "contrato": valor_posicao(
                row,
                idx["contrato"],
            ),
            "bloco": valor_posicao(
                row,
                idx["bloco"],
            ),
            "rodada": valor_posicao(
                row,
                idx["rodada"],
            ),
            "percentual": valor_posicao(
                row,
                idx["percentual"],
            ),
            "concessionario_original": (
                concessionario
            ),
            "personalizar_original": (
                personalizar
            ),
            "concessionario_sem_marcador": (
                concessionario_sem_marcador
            ),
            "personalizar_sem_marcador": (
                personalizar_sem_marcador
            ),
            "marcador_concessionario": (
                marcador_concessionario
            ),
            "marcador_personalizar": (
                marcador_personalizar
            ),
            "concessionario_normalizado": (
                concessionario_sem_marcador_norm
            ),
            "personalizar_normalizado": (
                personalizar_sem_marcador_norm
            ),
            "classificacao_comparacao": (
                classificacao
            ),
            "fl_equivalente_semanticamente": (
                "1" if equivalentes else "0"
            ),
        }

        comparacoes.append(
            registro_saida
        )

        if not equivalentes:
            divergencias.append(
                registro_saida
            )

    total = len(comparacoes)

    equivalentes = sum(
        1
        for row in comparacoes
        if row[
            "fl_equivalente_semanticamente"
        ]
        == "1"
    )

    exatas = contagem_classes[
        "igualdade_exata"
    ]

    por_marcador = sum(
        quantidade
        for classe, quantidade
        in contagem_classes.items()
        if "remover_marcador" in classe
        or "remover_marcadores" in classe
    )

    marcadores_saida = []

    for marcador, quantidade in (
        marcadores.most_common()
    ):
        marcadores_saida.append({
            "marcador": marcador,
            "quantidade": str(
                quantidade
            ),
            "exemplos_json": json.dumps(
                sorted(
                    exemplos_marcadores.get(
                        marcador,
                        set(),
                    )
                )[:20],
                ensure_ascii=False,
            ),
        })

    resumo = [{
        "qtd_linhas_avaliadas": str(
            total
        ),
        "qtd_igualdade_exata": str(
            exatas
        ),
        "qtd_igualdade_normalizacao_basica": str(
            contagem_classes[
                "igualdade_apos_normalizacao_basica"
            ]
        ),
        "qtd_igualdade_apos_marcadores": str(
            por_marcador
        ),
        "qtd_equivalentes_semanticamente": str(
            equivalentes
        ),
        "taxa_equivalencia_semantica": taxa(
            equivalentes,
            total,
        ),
        "qtd_divergencias": str(
            len(divergencias)
        ),
        "qtd_marcadores_distintos": str(
            len(marcadores)
        ),
        "classificacoes_json": json.dumps(
            dict(
                sorted(
                    contagem_classes.items()
                )
            ),
            ensure_ascii=False,
        ),
    }]

    campos_comparacao = [
        "numero_linha_fonte",
        "bacia_sedimentar",
        "localizacao",
        "contrato",
        "bloco",
        "rodada",
        "percentual",
        "concessionario_original",
        "personalizar_original",
        "concessionario_sem_marcador",
        "personalizar_sem_marcador",
        "marcador_concessionario",
        "marcador_personalizar",
        "concessionario_normalizado",
        "personalizar_normalizado",
        "classificacao_comparacao",
        "fl_equivalente_semanticamente",
    ]

    campos_marcadores = [
        "marcador",
        "quantidade",
        "exemplos_json",
    ]

    campos_resumo = [
        "qtd_linhas_avaliadas",
        "qtd_igualdade_exata",
        "qtd_igualdade_normalizacao_basica",
        "qtd_igualdade_apos_marcadores",
        "qtd_equivalentes_semanticamente",
        "taxa_equivalencia_semantica",
        "qtd_divergencias",
        "qtd_marcadores_distintos",
        "classificacoes_json",
    ]

    escrever_csv_atomico(
        ARQ_COMPARACAO,
        comparacoes,
        campos_comparacao,
    )

    escrever_csv_atomico(
        ARQ_MARCADORES,
        marcadores_saida,
        campos_marcadores,
    )

    escrever_csv_atomico(
        ARQ_DIVERGENCIAS,
        divergencias,
        campos_comparacao,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        campos_resumo,
    )

    criterios = {
        "569_linhas_avaliadas": (
            total == 569
        ),
        "todos_equivalentes_semanticamente": (
            equivalentes == 569
        ),
        "zero_divergencias": (
            len(divergencias) == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    if all(
        criterios.values()
    ):
        status = (
            "APROVADO_PERSONALIZAR_COMO_"
            "DUPLICATA_TECNICA_CONCESSIONARIO"
        )

        decisao = (
            "excluir_personalizar_do_schema_"
            "tratado_e_limpar_marcadores_"
            "de_concessionario"
        )

    else:
        status = (
            "REVISAR_EQUIVALENCIA_"
            "PERSONALIZAR_CONCESSIONARIO"
        )

        decisao = (
            "preservar_personalizar_"
            "ate_revisao_das_divergencias"
        )

    linhas = []
    linhas.append(
        "# Equivalência entre Personalizar e Concessionário"
    )
    linhas.append("")
    linhas.append(
        f"Data UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Resultado")
    linhas.append("")
    linhas.append(
        f"- Linhas avaliadas: {total}"
    )
    linhas.append(
        f"- Igualdades exatas: {exatas}"
    )
    linhas.append(
        f"- Igualdades após remover marcadores: "
        f"{por_marcador}"
    )
    linhas.append(
        f"- Equivalentes semanticamente: "
        f"{equivalentes}"
    )
    linhas.append(
        f"- Divergências: "
        f"{len(divergencias)}"
    )
    linhas.append(
        f"- Taxa de equivalência: "
        f"{taxa(equivalentes, total)}"
    )
    linhas.append("")
    linhas.append("## Decisão candidata")
    linhas.append("")
    linhas.append(
        f"`{decisao}`"
    )
    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "Marcadores numéricos e sobrescritos ao final "
        "dos nomes foram tratados apenas como notas de fonte."
    )
    linhas.append(
        "Os valores originais permanecem preservados."
    )
    linhas.append(
        "Caso todas as linhas sejam equivalentes, "
        "`Personalizar` não representa uma nova variável "
        "de negócio."
    )
    linhas.append(
        "Na camada tratada, o campo canônico deverá ser "
        "`concessionario`, com remoção controlada apenas "
        "dos marcadores finais de nota."
    )
    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas) + "\n",
    )

    linhas_decisao = [
        "# Coluna Personalizar — Quadro 2.1 / 2025",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Contexto",
        "",
        "A edição de 2025 acrescentou a coluna "
        "`Personalizar`, ausente entre 2018 e 2024.",
        "",
        "## Diagnóstico",
        "",
        f"- Linhas avaliadas: {total}.",
        f"- Linhas semanticamente equivalentes ao "
        f"concessionário: {equivalentes}.",
        f"- Divergências: {len(divergencias)}.",
        "",
        "## Decisão",
        "",
    ]

    if len(divergencias) == 0:
        linhas_decisao.extend([
            "`Personalizar` foi classificada como uma "
            "duplicata técnica/de apresentação da coluna "
            "`CONCESSIONÁRIO`.",
            "",
            "Na camada tratada:",
            "",
            "- utilizar o campo canônico `concessionario`;",
            "- remover apenas marcadores finais de nota;",
            "- preservar o valor original na linhagem;",
            "- não publicar `Personalizar` como variável "
            "independente.",
        ])

    else:
        linhas_decisao.extend([
            "A equivalência não foi integralmente confirmada.",
            "",
            "`Personalizar` deverá permanecer preservada "
            "até a revisão das divergências.",
        ])

    linhas_decisao.append("")

    escrever_texto_lf(
        ARQ_DECISAO,
        "\n".join(linhas_decisao),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"linhas={total} | "
            f"exatas={exatas} | "
            f"por_marcador={por_marcador} | "
            f"equivalentes={equivalentes} | "
            f"divergencias={len(divergencias)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Comparacao concluida."
    )
    print(
        f"[OK] Linhas avaliadas: {total}"
    )
    print(
        f"[OK] Igualdades exatas: {exatas}"
    )
    print(
        f"[OK] Igualdades apos marcadores: "
        f"{por_marcador}"
    )
    print(
        f"[OK] Equivalentes semanticamente: "
        f"{equivalentes}"
    )
    print(
        f"[OK] Divergencias: "
        f"{len(divergencias)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Comparacao: "
        f"{ARQ_COMPARACAO}"
    )
    print(
        f"[OK] Marcadores: "
        f"{ARQ_MARCADORES}"
    )
    print(
        f"[OK] Divergencias: "
        f"{ARQ_DIVERGENCIAS}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(
        f"[OK] Decisao: {ARQ_DECISAO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
