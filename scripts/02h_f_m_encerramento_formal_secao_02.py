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

CATALOGO_DIR = DATASET_DIR / "catalogo"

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

LOG_DIR = APP_DIR / "logs"

ARQ_DECISAO_L = (
    CATALOGO_DIR
    / "anp_anuario_decisao_curadoria_final_piloto_v02_secao_02.csv"
)

ARQ_MANIFESTO_L = (
    CATALOGO_DIR
    / "anp_anuario_manifesto_curadoria_final_piloto_v02_secao_02.csv"
)

ARQ_DOSSIE_L = (
    CATALOGO_DIR
    / "anp_anuario_dossie_curadoria_final_piloto_v02_secao_02.md"
)

ARQ_RELATORIO_L = (
    OUTPUT_DIR
    / "02h_f_l_curadoria_final_piloto_v02_secao_02.txt"
)

ARQ_LOG_L = (
    LOG_DIR
    / "bloco_02h_f_l_curadoria_final_piloto_v02_secao_02.log"
)

ARQ_ENCERRAMENTO_CSV = (
    CATALOGO_DIR
    / "anp_anuario_encerramento_formal_secao_02.csv"
)

ARQ_ENCERRAMENTO_MD = (
    CATALOGO_DIR
    / "anp_anuario_encerramento_formal_secao_02.md"
)

ARQ_RELATORIO_M = (
    OUTPUT_DIR
    / "02h_f_m_encerramento_formal_secao_02.txt"
)

ARQ_LOG_M = (
    LOG_DIR
    / "bloco_02h_f_m_encerramento_formal_secao_02.json"
)

ARQ_MARCADOR = (
    CATALOGO_DIR
    / "SECAO_02_ENCERRADA.txt"
)

STATUS_L_ESPERADO = (
    "APROVADO_CURADORIA_FINAL_PILOTO_V0_2_0_SECAO_02"
)

STATUS_APROVADO = (
    "APROVADO_ENCERRAMENTO_FORMAL_SECAO_02_PILOTO_V0_2_0"
)

STATUS_REPROVADO = (
    "REPROVADO_ENCERRAMENTO_FORMAL_SECAO_02_PILOTO_V0_2_0"
)

DECISAO_ESPERADA = (
    "piloto_aprovado_sem_alteracao_dos_materializados"
)


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: Any) -> str:
    if valor is None:
        return ""

    return str(valor).strip()


def inteiro(valor: Any) -> int:
    try:
        return int(limpar(valor))

    except Exception:
        return 0


def ler_csv(
    caminho: Path,
) -> tuple[list[str], list[dict[str, str]]]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        leitor = csv.DictReader(
            arquivo,
            delimiter=";",
        )

        return (
            list(leitor.fieldnames or []),
            list(leitor),
        )


def escrever_csv(
    caminho: Path,
    registros: list[dict[str, Any]],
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
        escritor = csv.DictWriter(
            arquivo,
            fieldnames=list(registros[0]),
            delimiter=";",
            lineterminator="\n",
        )

        escritor.writeheader()
        escritor.writerows(registros)

    temporario.replace(caminho)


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

    temporario.write_text(
        conteudo,
        encoding="utf-8",
    )

    temporario.replace(caminho)


def sha256(caminho: Path) -> str:
    digest = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        for bloco in iter(
            lambda: arquivo.read(1024 * 1024),
            b"",
        ):
            digest.update(bloco)

    return digest.hexdigest()


def validar_sha256sums(
    diretorio: Path,
) -> tuple[int, int]:
    arquivo = diretorio / "SHA256SUMS.txt"

    linhas = [
        linha.strip()
        for linha in arquivo.read_text(
            encoding="utf-8"
        ).splitlines()
        if linha.strip()
    ]

    invalidos = 0

    for linha in linhas:
        partes = linha.split("  ", 1)

        if len(partes) != 2:
            invalidos += 1
            continue

        hash_esperado, nome = partes
        alvo = diretorio / nome

        if not alvo.exists():
            invalidos += 1
            continue

        if sha256(alvo) != hash_esperado:
            invalidos += 1

    return len(linhas), invalidos


def main() -> int:
    entradas = [
        ARQ_DECISAO_L,
        ARQ_MANIFESTO_L,
        ARQ_DOSSIE_L,
        ARQ_RELATORIO_L,
        ARQ_LOG_L,
        V01_DIR / "SHA256SUMS.txt",
        V02_DIR / "SHA256SUMS.txt",
    ]

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    if ausentes:
        print("ERRO: arquivos obrigatorios ausentes")

        for caminho in ausentes:
            print(caminho)

        return 2

    erros: list[str] = []

    _, decisoes = ler_csv(ARQ_DECISAO_L)

    if len(decisoes) != 1:
        erros.append(
            "quantidade_decisoes_l:"
            + str(len(decisoes))
        )

        decisao = {}

    else:
        decisao = decisoes[0]

    checks_decisao = {
        "status": (
            limpar(decisao.get("status")),
            STATUS_L_ESPERADO,
        ),
        "decisao_curatorial": (
            limpar(decisao.get("decisao_curatorial")),
            DECISAO_ESPERADA,
        ),
        "qtd_historicos": (
            inteiro(decisao.get("qtd_historicos")),
            2848,
        ),
        "qtd_correntes": (
            inteiro(decisao.get("qtd_correntes")),
            1055,
        ),
        "qtd_series_semanticas": (
            inteiro(decisao.get("qtd_series_semanticas")),
            4,
        ),
        "qtd_artefatos_manifestados": (
            inteiro(decisao.get("qtd_artefatos_manifestados")),
            25,
        ),
        "qtd_erros": (
            inteiro(decisao.get("qtd_erros")),
            0,
        ),
    }

    for nome, (encontrado, esperado) in checks_decisao.items():
        if encontrado != esperado:
            erros.append(
                "decisao_l_divergente:"
                + nome
                + ":encontrado="
                + str(encontrado)
                + ":esperado="
                + str(esperado)
            )

    _, manifesto = ler_csv(ARQ_MANIFESTO_L)

    if len(manifesto) != 25:
        erros.append(
            "quantidade_manifesto_l:"
            + str(len(manifesto))
        )

    manifesto_ausentes = 0
    manifesto_hashes_invalidos = 0

    for item in manifesto:
        relativo = limpar(
            item.get("caminho_relativo_base")
        )

        esperado = limpar(
            item.get("sha256")
        )

        caminho = BASE / Path(relativo)

        if not caminho.exists():
            manifesto_ausentes += 1
            continue

        if sha256(caminho) != esperado:
            manifesto_hashes_invalidos += 1

    if manifesto_ausentes:
        erros.append(
            "artefatos_manifesto_ausentes:"
            + str(manifesto_ausentes)
        )

    if manifesto_hashes_invalidos:
        erros.append(
            "hashes_manifesto_invalidos:"
            + str(manifesto_hashes_invalidos)
        )

    qtd_hashes_v01, invalidos_v01 = validar_sha256sums(
        V01_DIR
    )

    qtd_hashes_v02, invalidos_v02 = validar_sha256sums(
        V02_DIR
    )

    if qtd_hashes_v01 != 8:
        erros.append(
            "qtd_hashes_v01:"
            + str(qtd_hashes_v01)
        )

    if qtd_hashes_v02 != 10:
        erros.append(
            "qtd_hashes_v02:"
            + str(qtd_hashes_v02)
        )

    if invalidos_v01:
        erros.append(
            "hashes_invalidos_v01:"
            + str(invalidos_v01)
        )

    if invalidos_v02:
        erros.append(
            "hashes_invalidos_v02:"
            + str(invalidos_v02)
        )

    status = (
        STATUS_APROVADO
        if not erros
        else STATUS_REPROVADO
    )

    executado_em = agora_utc()

    resultado = [{
        "status": status,
        "executado_em_utc": executado_em,
        "secao": "02",
        "versao_piloto_encerrada": "piloto_secao_02_v0.2.0",
        "status_curadoria_anterior": limpar(
            decisao.get("status")
        ),
        "decisao_curatorial_anterior": limpar(
            decisao.get("decisao_curatorial")
        ),
        "qtd_historicos": 2848,
        "qtd_correntes": 1055,
        "qtd_series_semanticas": 4,
        "qtd_artefatos_manifestados": len(manifesto),
        "qtd_artefatos_manifesto_ausentes": manifesto_ausentes,
        "qtd_hashes_manifesto_invalidos": manifesto_hashes_invalidos,
        "qtd_hashes_v01": qtd_hashes_v01,
        "qtd_hashes_invalidos_v01": invalidos_v01,
        "qtd_hashes_v02": qtd_hashes_v02,
        "qtd_hashes_invalidos_v02": invalidos_v02,
        "materializados_alterados": "false",
        "qtd_erros": len(erros),
        "erros": "|".join(sorted(set(erros))),
        "decisao_final": (
            "secao_02_encerrada_formalmente"
            if not erros
            else "secao_02_nao_encerrada"
        ),
        "proximo_passo": (
            "preparar_proxima_secao_do_anuario"
            if not erros
            else "corrigir_pendencias_do_encerramento"
        ),
    }]

    escrever_csv(
        ARQ_ENCERRAMENTO_CSV,
        resultado,
    )

    linhas_md = [
        "# Encerramento formal da Seção 02",
        "",
        "## Status",
        "",
        "`" + status + "`",
        "",
        "## Piloto encerrado",
        "",
        "- Versão: `piloto_secao_02_v0.2.0`",
        "- Históricos: 2.848",
        "- Correntes: 1.055",
        "- Séries semânticas: 4",
        "- Artefatos manifestados: 25",
        "- Hashes válidos da v0.1.0: 8 de 8",
        "- Hashes válidos da v0.2.0: 10 de 10",
        "- Materializados alterados: não",
        "",
        "## Decisão",
        "",
        (
            "A Seção 02 foi encerrada formalmente com o "
            "piloto v0.2.0 aprovado, validado e curado."
            if not erros
            else (
                "A Seção 02 não pôde ser encerrada formalmente "
                "devido às pendências registradas."
            )
        ),
        "",
        "## Próximo passo",
        "",
        (
            "Preparar a próxima seção do Anuário Estatístico."
            if not erros
            else "Corrigir as pendências do encerramento."
        ),
    ]

    if erros:
        linhas_md.extend([
            "",
            "## Erros",
            "",
        ])

        for erro in sorted(set(erros)):
            linhas_md.append("- `" + erro + "`")

    escrever_texto(
        ARQ_ENCERRAMENTO_MD,
        "\n".join(linhas_md) + "\n",
    )

    linhas_relatorio = [
        "BLOCO 02H-F-M - ENCERRAMENTO FORMAL DA SECAO 02",
        "",
        "STATUS=" + status,
        "SECAO=02",
        "PILOTO=piloto_secao_02_v0.2.0",
        "STATUS_CURADORIA_L="
        + limpar(decisao.get("status")),
        "HISTORICOS=2848",
        "CORRENTES=1055",
        "SERIES_SEMANTICAS=4",
        "ARTEFATOS_MANIFESTADOS="
        + str(len(manifesto)),
        "ARTEFATOS_MANIFESTO_AUSENTES="
        + str(manifesto_ausentes),
        "HASHES_MANIFESTO_INVALIDOS="
        + str(manifesto_hashes_invalidos),
        "HASHES_V01="
        + str(qtd_hashes_v01),
        "HASHES_INVALIDOS_V01="
        + str(invalidos_v01),
        "HASHES_V02="
        + str(qtd_hashes_v02),
        "HASHES_INVALIDOS_V02="
        + str(invalidos_v02),
        "MATERIALIZADOS_ALTERADOS=false",
        "QTD_ERROS="
        + str(len(erros)),
        "ERROS="
        + "|".join(sorted(set(erros))),
        "",
        "DECISAO_FINAL="
        + resultado[0]["decisao_final"],
        "PROXIMO_PASSO="
        + resultado[0]["proximo_passo"],
    ]

    escrever_texto(
        ARQ_RELATORIO_M,
        "\n".join(linhas_relatorio) + "\n",
    )

    escrever_texto(
        ARQ_LOG_M,
        json.dumps(
            {
                "bloco": "02H-F-M",
                "status": status,
                "executado_em_utc": executado_em,
                "qtd_erros": len(erros),
                "erros": sorted(set(erros)),
                "artefatos_gerados": [
                    str(ARQ_ENCERRAMENTO_CSV),
                    str(ARQ_ENCERRAMENTO_MD),
                    str(ARQ_RELATORIO_M),
                    str(ARQ_LOG_M),
                    str(ARQ_MARCADOR),
                ],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )

    escrever_texto(
        ARQ_MARCADOR,
        "\n".join([
            "SECAO=02",
            "STATUS=" + status,
            "PILOTO=piloto_secao_02_v0.2.0",
            "ENCERRADO_EM_UTC=" + executado_em,
            "MATERIALIZADOS_ALTERADOS=false",
        ])
        + "\n",
    )

    print("=" * 60)
    print("BLOCO 02H-F-M - RESULTADO")
    print("=" * 60)
    print("STATUS: " + status)
    print("Piloto encerrado: piloto_secao_02_v0.2.0")
    print("Historicos / correntes: 2848 / 1055")
    print(
        "Manifesto validado: "
        + str(len(manifesto))
        + " artefatos"
    )
    print(
        "Ausentes / hashes invalidos: "
        + str(manifesto_ausentes)
        + " / "
        + str(manifesto_hashes_invalidos)
    )
    print(
        "Hashes v0.1.0 validos: "
        + str(qtd_hashes_v01 - invalidos_v01)
        + " / "
        + str(qtd_hashes_v01)
    )
    print(
        "Hashes v0.2.0 validos: "
        + str(qtd_hashes_v02 - invalidos_v02)
        + " / "
        + str(qtd_hashes_v02)
    )
    print("Materializados alterados: nao")
    print("Erros: " + str(len(erros)))
    print(
        "Decisao final: "
        + resultado[0]["decisao_final"]
    )
    print(
        "Proximo passo: "
        + resultado[0]["proximo_passo"]
    )

    for erro in sorted(set(erros)):
        print("[ERRO] " + erro)

    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main())
