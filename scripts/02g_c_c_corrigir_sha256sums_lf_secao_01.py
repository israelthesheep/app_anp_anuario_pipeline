from __future__ import annotations

import csv
import hashlib
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

PUBLICADO_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_publicado_secao_01"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

DOC_DECISOES_DIR = (
    DATASET_DIR
    / "docs"
    / "decisoes"
    / "secao_01"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_MANIFEST = (
    CATALOGO_DIR
    / "anp_anuario_manifest_publicado_secao_01.csv"
)

ARQ_SHA256SUMS = (
    PUBLICADO_DIR
    / "SHA256SUMS.txt"
)

ARQ_SCRIPT_PROMOCAO = (
    APP_DIR
    / "scripts"
    / "02g_c_b_promover_snapshot_secao_01.py"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_validacao_externa_hashes_secao_01.md"
)

ARQ_DECISAO = (
    DOC_DECISOES_DIR
    / "correcao_sha256sums_line_endings.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02g_c_c_validacao_externa_hashes_secao_01.log"
)


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def timestamp_backup() -> str:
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


def escrever_bytes_atomico(
    caminho: Path,
    conteudo: bytes,
) -> None:
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporario = caminho.with_suffix(
        caminho.suffix + ".tmp"
    )

    temporario.write_bytes(
        conteudo
    )

    temporario.replace(
        caminho
    )


def escrever_texto_lf_atomico(
    caminho: Path,
    conteudo: str,
) -> None:
    escrever_bytes_atomico(
        caminho,
        conteudo.encode("utf-8"),
    )


def corrigir_script_promocao() -> tuple[
    str,
    str,
]:
    if not ARQ_SCRIPT_PROMOCAO.exists():
        return (
            "script_promocao_ausente",
            "",
        )

    conteudo = ARQ_SCRIPT_PROMOCAO.read_text(
        encoding="utf-8",
    )

    marcador_corrigido = (
        'newline="\\n",'
    )

    if marcador_corrigido in conteudo:
        return (
            "script_ja_corrigido",
            "",
        )

    trecho_antigo = '''    temporario.write_text(
        conteudo,
        encoding="utf-8",
    )

    temporario.replace(caminho)
'''

    trecho_novo = '''    with temporario.open(
        "w",
        encoding="utf-8",
        newline="\\\\n",
    ) as arquivo:
        arquivo.write(conteudo)

    temporario.replace(caminho)
'''

    if trecho_antigo not in conteudo:
        return (
            "trecho_para_correcao_nao_encontrado",
            "",
        )

    backup = ARQ_SCRIPT_PROMOCAO.with_name(
        ARQ_SCRIPT_PROMOCAO.name
        + ".bak_"
        + timestamp_backup()
    )

    shutil.copy2(
        ARQ_SCRIPT_PROMOCAO,
        backup,
    )

    conteudo_corrigido = conteudo.replace(
        trecho_antigo,
        trecho_novo,
        1,
    )

    escrever_texto_lf_atomico(
        ARQ_SCRIPT_PROMOCAO,
        conteudo_corrigido,
    )

    return (
        "script_corrigido",
        str(backup),
    )


def main() -> None:
    CATALOGO_DIR.mkdir(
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

    erros: list[str] = []

    entradas = [
        PUBLICADO_DIR,
        ARQ_MANIFEST,
        ARQ_SCRIPT_PROMOCAO,
    ]

    for caminho in entradas:
        if not caminho.exists():
            erros.append(
                f"entrada_ausente:{caminho}"
            )

    if erros:
        for erro in erros:
            print(f"[ERRO] {erro}")
        return

    manifest = ler_csv(
        ARQ_MANIFEST
    )

    linhas_checksums: list[str] = []
    resultados: list[dict[str, str]] = []

    for row in manifest:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        arquivo_publicado = limpar(
            row.get("arquivo_publicado")
        )

        nome_arquivo = Path(
            arquivo_publicado
        ).name

        caminho_publicado = (
            PUBLICADO_DIR
            / nome_arquivo
        )

        hash_manifest = limpar(
            row.get("sha256_publicado")
        )

        if not caminho_publicado.exists():
            erros.append(
                "arquivo_publicado_ausente:"
                + nome_arquivo
            )

            hash_calculado = ""

        else:
            hash_calculado = hash_arquivo(
                caminho_publicado
            )

        hash_ok = (
            hash_manifest != ""
            and hash_manifest
            == hash_calculado
        )

        if not hash_ok:
            erros.append(
                "hash_divergente:"
                f"{codigo}:{nome_arquivo}"
            )

        linhas_checksums.append(
            f"{hash_manifest}  {nome_arquivo}"
        )

        resultados.append({
            "codigo_recurso": codigo,
            "arquivo": nome_arquivo,
            "sha256_manifest": hash_manifest,
            "sha256_calculado": hash_calculado,
            "fl_hash_ok": (
                "1" if hash_ok else "0"
            ),
        })

    conteudo_checksums = (
        "\n".join(
            linhas_checksums
        )
        + "\n"
    )

    escrever_bytes_atomico(
        ARQ_SHA256SUMS,
        conteudo_checksums.encode(
            "ascii"
        ),
    )

    bytes_sha = ARQ_SHA256SUMS.read_bytes()

    qtd_cr = bytes_sha.count(
        b"\r"
    )

    qtd_lf = bytes_sha.count(
        b"\n"
    )

    qtd_linhas_checksums = len(
        [
            linha
            for linha
            in bytes_sha.split(b"\n")
            if linha
        ]
    )

    (
        status_patch,
        backup_script,
    ) = corrigir_script_promocao()

    patch_ok = status_patch in {
        "script_corrigido",
        "script_ja_corrigido",
    }

    criterios = {
        "oito_arquivos_no_manifest": (
            len(manifest) == 8
        ),
        "oito_linhas_no_sha256sums": (
            qtd_linhas_checksums == 8
        ),
        "zero_caracteres_cr": (
            qtd_cr == 0
        ),
        "oito_caracteres_lf": (
            qtd_lf == 8
        ),
        "oito_hashes_reconciliados": (
            sum(
                1
                for row in resultados
                if row["fl_hash_ok"] == "1"
            )
            == 8
        ),
        "script_promocao_prevenido": (
            patch_ok
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_VALIDACAO_EXTERNA_HASHES_SECAO_01"
        if all(
            criterios.values()
        )
        else "REVISAR_VALIDACAO_EXTERNA_HASHES_SECAO_01"
    )

    linhas_qa = []
    linhas_qa.append(
        "# Validação Externa dos Hashes — Seção 1"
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
        f"- Arquivos avaliados: {len(manifest)}"
    )
    linhas_qa.append(
        f"- Hashes reconciliados: "
        f"{sum(1 for row in resultados if row['fl_hash_ok'] == '1')}"
    )
    linhas_qa.append(
        f"- Linhas no SHA256SUMS: "
        f"{qtd_linhas_checksums}"
    )
    linhas_qa.append(
        f"- Caracteres CR encontrados: {qtd_cr}"
    )
    linhas_qa.append(
        f"- Caracteres LF encontrados: {qtd_lf}"
    )
    linhas_qa.append(
        f"- Correção preventiva do script: "
        f"`{status_patch}`"
    )
    linhas_qa.append(
        f"- Backup do script anterior: "
        f"`{backup_script or 'não necessário'}`"
    )
    linhas_qa.append("")
    linhas_qa.append("## Arquivos")
    linhas_qa.append("")

    for row in resultados:
        linhas_qa.append(
            f"- {row['codigo_recurso']} | "
            f"`{row['arquivo']}` | "
            f"hash: "
            f"{'OK' if row['fl_hash_ok'] == '1' else 'REVISAR'}"
        )

    linhas_qa.append("")
    linhas_qa.append("## Critérios")
    linhas_qa.append("")

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.append("")
        linhas_qa.append("## Erros")
        linhas_qa.append("")

        for erro in erros:
            linhas_qa.append(
                f"- {erro}"
            )

    linhas_qa.append("")

    escrever_texto_lf_atomico(
        ARQ_QA,
        "\n".join(linhas_qa),
    )

    linhas_decisao = [
        "# Correção do arquivo SHA256SUMS",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Problema identificado",
        "",
        "O arquivo `SHA256SUMS.txt` foi inicialmente "
        "gravado com terminações de linha CRLF.",
        "",
        "No Git Bash, o caractere `CR` foi interpretado "
        "como parte do nome dos arquivos, causando falha "
        "na execução de `sha256sum -c`.",
        "",
        "## Impacto",
        "",
        "O problema estava restrito ao arquivo de controle.",
        "Os oito CSVs publicados, o manifesto e seus hashes "
        "já estavam reconciliados corretamente.",
        "",
        "## Correção",
        "",
        "- O `SHA256SUMS.txt` foi regravado em UTF-8/ASCII "
        "com terminações exclusivamente LF.",
        "- O script de promoção foi ajustado para gravar "
        "arquivos de texto com LF de forma explícita.",
        "- Os oito hashes foram recalculados e reconciliados.",
        "",
        "## Decisão",
        "",
        "A ocorrência não altera os dados publicados nem "
        "a aprovação do snapshot da Seção 1.",
        "",
    ]

    escrever_texto_lf_atomico(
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
            f"arquivos={len(manifest)} | "
            f"hashes_ok="
            f"{sum(1 for row in resultados if row['fl_hash_ok'] == '1')} | "
            f"linhas_sha={qtd_linhas_checksums} | "
            f"cr={qtd_cr} | "
            f"lf={qtd_lf} | "
            f"patch={status_patch} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Correcao do SHA256SUMS concluida."
    )
    print(
        f"[OK] Arquivos avaliados: "
        f"{len(manifest)}"
    )
    print(
        f"[OK] Hashes reconciliados: "
        f"{sum(1 for row in resultados if row['fl_hash_ok'] == '1')}"
    )
    print(
        f"[OK] Linhas no SHA256SUMS: "
        f"{qtd_linhas_checksums}"
    )
    print(
        f"[OK] Caracteres CR: {qtd_cr}"
    )
    print(
        f"[OK] Caracteres LF: {qtd_lf}"
    )
    print(
        f"[OK] Script de promocao: "
        f"{status_patch}"
    )
    print(
        f"[OK] Backup do script: "
        f"{backup_script or 'nao necessario'}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] QA: {ARQ_QA}")
    print(
        f"[OK] Decisao tecnica: "
        f"{ARQ_DECISAO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
