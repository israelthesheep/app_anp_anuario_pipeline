from __future__ import annotations

import csv
import hashlib
import os
import zipfile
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
ORIGINAL_DIR = DATASET_DIR / "00_original_anp"

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_MANIFEST = (
    CATALOGO_DIR
    / "anp_anuario_manifest_download.csv"
)

ARQ_OPERACIONAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_operacional.csv"
)

ARQ_INDISPONIVEIS = (
    CATALOGO_DIR
    / "anp_anuario_recursos_indisponiveis_fonte.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_final.csv"
)

ARQ_INCONSISTENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_download_inconsistencias_pos_execucao.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_download_pos_execucao.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_01d_b_auditoria_download.log"
)

BUFFER_BYTES = 1024 * 1024

STATUS_DOWNLOAD_VALIDOS = {
    "baixado",
    "baixado_com_alerta_tamanho",
    "existente_validado",
    "existente_validado_com_alerta_tamanho",
}


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    return "" if valor is None else str(valor).strip()


def normalizar_caminho(valor: str | Path) -> str:
    return str(valor).replace("\\", "/").casefold()


def ler_csv(caminho: Path) -> list[dict[str, str]]:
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


def calcular_sha256(caminho: Path) -> str:
    hash_obj = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        while True:
            bloco = arquivo.read(BUFFER_BYTES)

            if not bloco:
                break

            hash_obj.update(bloco)

    return hash_obj.hexdigest()


def ler_inicio(
    caminho: Path,
    limite: int = 4096,
) -> bytes:
    with caminho.open("rb") as arquivo:
        return arquivo.read(limite)


def detectar_assinatura(conteudo: bytes) -> str:
    if not conteudo:
        return "vazio"

    sem_espacos = conteudo.lstrip(
        b"\xef\xbb\xbf\xff\xfe \t\r\n"
    )

    inicio_lower = sem_espacos[:1024].lower()

    if (
        inicio_lower.startswith(b"<!doctype html")
        or inicio_lower.startswith(b"<html")
        or b"<html" in inicio_lower
    ):
        return "html"

    if conteudo.startswith(b"%PDF"):
        return "pdf"

    if conteudo.startswith(
        (
            b"PK\x03\x04",
            b"PK\x05\x06",
            b"PK\x07\x08",
        )
    ):
        return "zip_container"

    if conteudo.startswith(b"\xef\xbb\xbf"):
        return "texto_utf8_bom"

    if conteudo.startswith(
        (
            b"\xff\xfe",
            b"\xfe\xff",
        )
    ):
        return "texto_utf16"

    inicio = conteudo[:1024]

    nulos_pares = sum(
        1
        for indice, byte in enumerate(inicio)
        if byte == 0 and indice % 2 == 0
    )

    nulos_impares = sum(
        1
        for indice, byte in enumerate(inicio)
        if byte == 0 and indice % 2 == 1
    )

    if (
        inicio
        and max(nulos_pares, nulos_impares)
        > len(inicio) * 0.20
    ):
        return "texto_utf16"

    if b"\x00" not in inicio:
        return "texto_ou_csv"

    return "binario_desconhecido"


def assinatura_valida(
    extensao: str,
    assinatura: str,
) -> bool:
    extensao = limpar(extensao).lower()

    if extensao == ".pdf":
        return assinatura == "pdf"

    if extensao == ".zip":
        return assinatura == "zip_container"

    if extensao == ".csv":
        return assinatura in {
            "texto_utf8_bom",
            "texto_utf16",
            "texto_ou_csv",
        }

    return False


def testar_zip(caminho: Path) -> tuple[str, str]:
    try:
        with zipfile.ZipFile(caminho, "r") as arquivo_zip:
            membros = arquivo_zip.infolist()
            primeiro_corrompido = arquivo_zip.testzip()

            if primeiro_corrompido is not None:
                return (
                    "erro",
                    f"membro_corrompido:{primeiro_corrompido}",
                )

            return (
                "ok",
                f"membros_validos:{len(membros)}",
            )

    except zipfile.BadZipFile as exc:
        return "erro", f"bad_zip_file:{exc}"

    except Exception as exc:
        return (
            "erro",
            f"{type(exc).__name__}:{exc}",
        )


def registrar_inconsistencia(
    lista: list[dict[str, str]],
    tipo: str,
    detalhe: str,
    *,
    id_recurso: str = "",
    caminho: str = "",
    esperado: str = "",
    encontrado: str = "",
) -> None:
    lista.append({
        "tipo_inconsistencia": tipo,
        "id_recurso": id_recurso,
        "caminho_relativo": caminho,
        "valor_esperado": esperado,
        "valor_encontrado": encontrado,
        "detalhe": detalhe,
    })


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
    print(f"[INFO] Manifesto: {ARQ_MANIFEST}")
    print(f"[INFO] Dados originais: {ORIGINAL_DIR}")

    entradas = [
        ARQ_MANIFEST,
        ARQ_OPERACIONAL,
        ARQ_INDISPONIVEIS,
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

    manifest = ler_csv(ARQ_MANIFEST)
    operacional = ler_csv(ARQ_OPERACIONAL)
    indisponiveis = ler_csv(ARQ_INDISPONIVEIS)

    inconsistencias: list[dict[str, str]] = []
    inventario: list[dict[str, str]] = []

    manifest_por_id: dict[str, dict[str, str]] = {}
    caminhos_manifest: dict[str, str] = {}

    for row in manifest:
        id_recurso = limpar(row.get("id_recurso"))
        caminho_relativo = limpar(
            row.get("caminho_relativo_arquivo")
        )

        if id_recurso in manifest_por_id:
            registrar_inconsistencia(
                inconsistencias,
                "id_duplicado_manifesto",
                "Mesmo id_recurso aparece mais de uma vez.",
                id_recurso=id_recurso,
            )

        manifest_por_id[id_recurso] = row

        chave_caminho = normalizar_caminho(
            caminho_relativo
        )

        if chave_caminho in caminhos_manifest:
            registrar_inconsistencia(
                inconsistencias,
                "caminho_duplicado_manifesto",
                "Dois recursos apontam para o mesmo destino.",
                id_recurso=id_recurso,
                caminho=caminho_relativo,
                esperado=caminhos_manifest[chave_caminho],
                encontrado=id_recurso,
            )

        caminhos_manifest[chave_caminho] = id_recurso

    ids_operacional = {
        limpar(row.get("id_recurso"))
        for row in operacional
    }

    ids_manifest = set(manifest_por_id)

    for id_recurso in sorted(
        ids_operacional - ids_manifest
    ):
        registrar_inconsistencia(
            inconsistencias,
            "recurso_operacional_sem_manifesto",
            "Recurso operacional não aparece no manifesto.",
            id_recurso=id_recurso,
        )

    for id_recurso in sorted(
        ids_manifest - ids_operacional
    ):
        registrar_inconsistencia(
            inconsistencias,
            "recurso_manifesto_fora_operacional",
            "Recurso do manifesto não aparece no catálogo operacional.",
            id_recurso=id_recurso,
        )

    for indice, row in enumerate(
        manifest,
        start=1,
    ):
        id_recurso = limpar(row.get("id_recurso"))
        relativo_texto = limpar(
            row.get("caminho_relativo_arquivo")
        )

        relativo = Path(relativo_texto)
        caminho = DATASET_DIR / relativo

        status_manifest = limpar(
            row.get("resultado_download")
        )

        if status_manifest not in STATUS_DOWNLOAD_VALIDOS:
            registrar_inconsistencia(
                inconsistencias,
                "status_manifesto_nao_aprovado",
                "O manifesto contém status não aprovado.",
                id_recurso=id_recurso,
                caminho=relativo_texto,
                esperado="status de sucesso",
                encontrado=status_manifest,
            )

        if not caminho.exists():
            registrar_inconsistencia(
                inconsistencias,
                "arquivo_ausente",
                "Arquivo registrado no manifesto não existe no disco.",
                id_recurso=id_recurso,
                caminho=relativo_texto,
            )
            continue

        if not caminho.is_file():
            registrar_inconsistencia(
                inconsistencias,
                "destino_nao_e_arquivo",
                "O destino registrado não é um arquivo regular.",
                id_recurso=id_recurso,
                caminho=relativo_texto,
            )
            continue

        tamanho_disco = caminho.stat().st_size
        tamanho_manifest = limpar(
            row.get("bytes_arquivo")
        )

        primeiros_bytes = ler_inicio(caminho)
        assinatura = detectar_assinatura(
            primeiros_bytes
        )

        extensao = limpar(
            row.get("extensao_fisica_esperada")
        ).lower()

        fl_assinatura = assinatura_valida(
            extensao,
            assinatura,
        )

        hash_disco = calcular_sha256(caminho)
        hash_manifest = limpar(
            row.get("sha256_arquivo")
        ).lower()

        if (
            tamanho_manifest.isdigit()
            and tamanho_disco
            != int(tamanho_manifest)
        ):
            registrar_inconsistencia(
                inconsistencias,
                "tamanho_divergente",
                "Tamanho do disco difere do manifesto.",
                id_recurso=id_recurso,
                caminho=relativo_texto,
                esperado=tamanho_manifest,
                encontrado=str(tamanho_disco),
            )

        if not fl_assinatura:
            registrar_inconsistencia(
                inconsistencias,
                "assinatura_invalida",
                "Assinatura física incompatível com a extensão.",
                id_recurso=id_recurso,
                caminho=relativo_texto,
                esperado=extensao,
                encontrado=assinatura,
            )

        if hash_manifest != hash_disco:
            registrar_inconsistencia(
                inconsistencias,
                "sha256_divergente",
                "SHA-256 do disco difere do manifesto.",
                id_recurso=id_recurso,
                caminho=relativo_texto,
                esperado=hash_manifest,
                encontrado=hash_disco,
            )

        zip_status = ""
        zip_detalhe = ""

        if extensao == ".zip":
            zip_status, zip_detalhe = testar_zip(
                caminho
            )

            if zip_status != "ok":
                registrar_inconsistencia(
                    inconsistencias,
                    "zip_invalido",
                    "Falha na validação interna do ZIP.",
                    id_recurso=id_recurso,
                    caminho=relativo_texto,
                    encontrado=zip_detalhe,
                )

        inventario.append({
            "id_recurso": id_recurso,
            "ano_anuario": limpar(
                row.get("ano_anuario")
            ),
            "secao_numero": limpar(
                row.get("secao_numero")
            ),
            "tipo_recurso": limpar(
                row.get("tipo_recurso")
            ),
            "codigo_recurso": limpar(
                row.get("codigo_recurso")
            ),
            "caminho_relativo": relativo_texto,
            "nome_arquivo": caminho.name,
            "extensao": extensao,
            "bytes_arquivo": str(tamanho_disco),
            "assinatura_detectada": assinatura,
            "fl_assinatura_valida": (
                "1" if fl_assinatura else "0"
            ),
            "sha256_manifesto": hash_manifest,
            "sha256_recalculado": hash_disco,
            "fl_sha256_confere": (
                "1"
                if hash_manifest == hash_disco
                else "0"
            ),
            "status_zip": zip_status,
            "detalhe_zip": zip_detalhe,
            "data_auditoria_utc": agora_utc(),
        })

        if (
            indice == 1
            or indice % 100 == 0
        ):
            print(
                f"[PROGRESSO] {indice}/{len(manifest)} "
                f"arquivos auditados"
            )

    arquivos_disco = [
        caminho
        for caminho in ORIGINAL_DIR.rglob("*")
        if caminho.is_file()
    ]

    arquivos_part = [
        caminho
        for caminho in arquivos_disco
        if caminho.name.lower().endswith(".part")
    ]

    arquivos_finais = [
        caminho
        for caminho in arquivos_disco
        if not caminho.name.lower().endswith(".part")
    ]

    caminhos_disco = {
        normalizar_caminho(
            caminho.relative_to(DATASET_DIR)
        ): caminho
        for caminho in arquivos_finais
    }

    for caminho in arquivos_part:
        registrar_inconsistencia(
            inconsistencias,
            "arquivo_part_residual",
            "Arquivo temporário residual encontrado.",
            caminho=str(
                caminho.relative_to(DATASET_DIR)
            ).replace("\\", "/"),
        )

    for chave, caminho in caminhos_disco.items():
        if chave not in caminhos_manifest:
            registrar_inconsistencia(
                inconsistencias,
                "arquivo_extra_no_disco",
                "Arquivo físico não registrado no manifesto.",
                caminho=str(
                    caminho.relative_to(DATASET_DIR)
                ).replace("\\", "/"),
            )

    for chave, id_recurso in caminhos_manifest.items():
        if chave not in caminhos_disco:
            row = manifest_por_id[id_recurso]

            registrar_inconsistencia(
                inconsistencias,
                "manifesto_sem_arquivo_no_disco",
                "Caminho do manifesto não foi encontrado no inventário físico.",
                id_recurso=id_recurso,
                caminho=limpar(
                    row.get(
                        "caminho_relativo_arquivo"
                    )
                ),
            )

    campos_inventario = [
        "id_recurso",
        "ano_anuario",
        "secao_numero",
        "tipo_recurso",
        "codigo_recurso",
        "caminho_relativo",
        "nome_arquivo",
        "extensao",
        "bytes_arquivo",
        "assinatura_detectada",
        "fl_assinatura_valida",
        "sha256_manifesto",
        "sha256_recalculado",
        "fl_sha256_confere",
        "status_zip",
        "detalhe_zip",
        "data_auditoria_utc",
    ]

    campos_inconsistencias = [
        "tipo_inconsistencia",
        "id_recurso",
        "caminho_relativo",
        "valor_esperado",
        "valor_encontrado",
        "detalhe",
    ]

    escrever_csv_atomico(
        ARQ_INVENTARIO,
        inventario,
        campos_inventario,
    )

    escrever_csv_atomico(
        ARQ_INCONSISTENCIAS,
        inconsistencias,
        campos_inconsistencias,
    )

    por_extensao = Counter(
        row["extensao"]
        for row in inventario
    )

    por_tipo = Counter(
        row["tipo_recurso"]
        for row in inventario
    )

    por_ano = Counter(
        row["ano_anuario"]
        for row in inventario
    )

    bytes_totais = sum(
        int(row["bytes_arquivo"])
        for row in inventario
        if row["bytes_arquivo"].isdigit()
    )

    total_logico = (
        len(operacional)
        + len(indisponiveis)
    )

    zip_validos = sum(
        1
        for row in inventario
        if (
            row["extensao"] == ".zip"
            and row["status_zip"] == "ok"
        )
    )

    status = (
        "APROVADO"
        if (
            len(manifest) == 1994
            and len(operacional) == 1994
            and len(indisponiveis) == 15
            and total_logico == 2009
            and len(inventario) == 1994
            and len(arquivos_finais) == 1994
            and len(arquivos_part) == 0
            and len(inconsistencias) == 0
            and zip_validos == 1
        )
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# QA Pós-download — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da auditoria UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(f"Status: **{status}**")
    linhas.append("")
    linhas.append("## Reconciliação geral")
    linhas.append("")
    linhas.append(
        f"- Recursos lógicos esperados: "
        f"{total_logico}"
    )
    linhas.append(
        f"- Recursos operacionais: "
        f"{len(operacional)}"
    )
    linhas.append(
        f"- Recursos indisponíveis na fonte: "
        f"{len(indisponiveis)}"
    )
    linhas.append(
        f"- Registros no manifesto: "
        f"{len(manifest)}"
    )
    linhas.append(
        f"- Arquivos físicos finais: "
        f"{len(arquivos_finais)}"
    )
    linhas.append(
        f"- Arquivos auditados: "
        f"{len(inventario)}"
    )
    linhas.append(
        f"- Arquivos .part residuais: "
        f"{len(arquivos_part)}"
    )
    linhas.append(
        f"- Inconsistências encontradas: "
        f"{len(inconsistencias)}"
    )
    linhas.append("")
    linhas.append("## Integridade")
    linhas.append("")
    linhas.append(
        "- SHA-256 completo recalculado para "
        "todos os arquivos físicos."
    )
    linhas.append(
        "- Tamanhos confrontados com o manifesto."
    )
    linhas.append(
        "- Assinaturas físicas confrontadas "
        "com as extensões finais."
    )
    linhas.append(
        f"- ZIPs validados internamente: "
        f"{zip_validos}"
    )
    linhas.append("")
    linhas.append("## Arquivos por ano")
    linhas.append("")

    for ano, qtd in sorted(
        por_ano.items(),
        reverse=True,
    ):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Arquivos por tipo")
    linhas.append("")

    for tipo, qtd in sorted(
        por_tipo.items()
    ):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Arquivos por extensão")
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao.items()
    ):
        linhas.append(
            f"- {extensao}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Volume físico")
    linhas.append("")
    linhas.append(
        f"- Bytes auditados: {bytes_totais}"
    )
    linhas.append(
        f"- Volume aproximado: "
        f"{bytes_totais / 1024 / 1024:.2f} MiB"
    )
    linhas.append("")
    linhas.append("## Resultado")
    linhas.append("")

    if inconsistencias:
        linhas.append(
            "A auditoria encontrou inconsistências. "
            "Consulte o CSV específico antes de avançar."
        )
    else:
        linhas.append(
            "O conteúdo físico armazenado corresponde "
            "integralmente ao manifesto de download."
        )

    linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"manifest={len(manifest)} | "
            f"arquivos={len(arquivos_finais)} | "
            f"part={len(arquivos_part)} | "
            f"inconsistencias={len(inconsistencias)} | "
            f"status={status}\n"
        )

    print()
    print("[OK] Auditoria pos-download concluida.")
    print(f"[OK] Manifesto: {len(manifest)}")
    print(
        f"[OK] Arquivos fisicos: "
        f"{len(arquivos_finais)}"
    )
    print(
        f"[OK] Arquivos auditados: "
        f"{len(inventario)}"
    )
    print(
        f"[OK] Arquivos .part: "
        f"{len(arquivos_part)}"
    )
    print(
        f"[OK] Inconsistencias: "
        f"{len(inconsistencias)}"
    )
    print(f"[OK] Status QA: {status}")
    print(f"[OK] Inventario: {ARQ_INVENTARIO}")
    print(
        f"[OK] Inconsistencias: "
        f"{ARQ_INCONSISTENCIAS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
