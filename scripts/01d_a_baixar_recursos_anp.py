from __future__ import annotations

import csv
import hashlib
import os
import re
import shutil
import ssl
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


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

ARQ_ENTRADA = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_operacional.csv"
)

ARQ_MANIFEST = (
    CATALOGO_DIR
    / "anp_anuario_manifest_download.csv"
)

ARQ_PENDENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_download_pendencias.csv"
)

ARQ_CONFLITOS = (
    CATALOGO_DIR
    / "anp_anuario_download_conflitos_destino.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_download_resumo.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_01d_a_download_recursos.log"
)

TIMEOUT = 120
TENTATIVAS = 3
BUFFER_BYTES = 1024 * 1024
PAUSA_ENTRE_DOWNLOADS = 0.08
SALVAR_A_CADA = 10

STATUS_SUCESSO = {
    "baixado",
    "baixado_com_alerta_tamanho",
    "existente_validado",
    "existente_validado_com_alerta_tamanho",
}

CAMPOS_MANIFEST = [
    "id_recurso",
    "ano_anuario",
    "secao_numero",
    "tipo_recurso",
    "codigo_recurso",
    "url_original",
    "url_final_download",
    "fl_redirecionado",
    "pasta_relativa_destino",
    "nome_arquivo_fisico",
    "caminho_relativo_arquivo",
    "extensao_fisica_esperada",
    "status_http",
    "content_type",
    "content_length_resposta",
    "content_range",
    "resultado_download",
    "detalhe_download",
    "bytes_arquivo",
    "tamanho_estimado_preflight",
    "fl_tamanho_confere",
    "assinatura_detectada",
    "fl_assinatura_valida",
    "sha256_arquivo",
    "tentativa_utilizada",
    "duracao_ms",
    "data_download_utc",
]


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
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


def criar_contexto_ssl() -> ssl.SSLContext | None:
    if (
        os.environ.get(
            "ANP_SSL_NO_VERIFY",
            "",
        ).strip()
        == "1"
    ):
        print(
            "[AVISO] ANP_SSL_NO_VERIFY=1 ativo: "
            "verificacao SSL desabilitada nesta execucao."
        )

        return ssl._create_unverified_context()

    return None


def detectar_assinatura(
    conteudo: bytes,
) -> str:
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
        and max(
            nulos_pares,
            nulos_impares,
        )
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


def calcular_sha256(
    caminho: Path,
) -> str:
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


def extrair_total_content_range(
    content_range: str,
) -> int | None:
    achado = re.search(
        r"/(\d+)$",
        limpar(content_range),
    )

    if not achado:
        return None

    return int(achado.group(1))


def montar_caminho_relativo(
    row: dict[str, str],
) -> Path:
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

    return Path(pasta) / nome


def validar_destinos(
    catalogo: list[dict[str, str]],
) -> list[dict[str, str]]:
    por_destino: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in catalogo:
        relativo = montar_caminho_relativo(
            row
        )

        chave = str(relativo).replace(
            "\\",
            "/",
        ).casefold()

        por_destino[chave].append(row)

    conflitos = []

    for destino, grupo in por_destino.items():
        if len(grupo) <= 1:
            continue

        for row in grupo:
            conflitos.append({
                "caminho_relativo_destino": destino,
                "qtd_registros_no_destino": str(
                    len(grupo)
                ),
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "tipo_recurso": limpar(
                    row.get("tipo_recurso_final")
                ),
                "codigo_recurso": limpar(
                    row.get("codigo_recurso_curado")
                ),
                "url_recurso": limpar(
                    row.get("url_recurso")
                ),
            })

    return conflitos


def tamanho_referencia(
    row: dict[str, str],
) -> int | None:
    valor = limpar(
        row.get(
            "tamanho_total_estimado_bytes"
        )
    )

    if valor.isdigit():
        return int(valor)

    return None


def avaliar_tamanho(
    tamanho_arquivo: int,
    tamanho_esperado: int | None,
) -> tuple[str, str]:
    if tamanho_esperado is None:
        return "sem_referencia", "sem_tamanho_preflight"

    if tamanho_arquivo == tamanho_esperado:
        return "1", "tamanho_confere"

    return (
        "0",
        (
            f"tamanho_divergente:"
            f"esperado={tamanho_esperado};"
            f"obtido={tamanho_arquivo}"
        ),
    )


def registro_base(
    row: dict[str, str],
) -> dict[str, str]:
    relativo = montar_caminho_relativo(row)

    return {
        "id_recurso": limpar(
            row.get("id_recurso")
        ),
        "ano_anuario": limpar(
            row.get("ano_anuario")
        ),
        "secao_numero": limpar(
            row.get("secao_numero_curado")
        ),
        "tipo_recurso": limpar(
            row.get("tipo_recurso_final")
        ),
        "codigo_recurso": limpar(
            row.get("codigo_recurso_curado")
        ),
        "url_original": limpar(
            row.get("url_recurso")
        ),
        "url_final_download": "",
        "fl_redirecionado": "",
        "pasta_relativa_destino": limpar(
            row.get(
                "pasta_relativa_destino_final"
            )
        ),
        "nome_arquivo_fisico": limpar(
            row.get(
                "nome_arquivo_padronizado_fisico"
            )
        ),
        "caminho_relativo_arquivo": (
            str(relativo).replace("\\", "/")
        ),
        "extensao_fisica_esperada": limpar(
            row.get("extensao_fisica_final")
        ),
        "status_http": "",
        "content_type": "",
        "content_length_resposta": "",
        "content_range": "",
        "resultado_download": "",
        "detalhe_download": "",
        "bytes_arquivo": "",
        "tamanho_estimado_preflight": limpar(
            row.get(
                "tamanho_total_estimado_bytes"
            )
        ),
        "fl_tamanho_confere": "",
        "assinatura_detectada": "",
        "fl_assinatura_valida": "",
        "sha256_arquivo": "",
        "tentativa_utilizada": "",
        "duracao_ms": "",
        "data_download_utc": agora_utc(),
    }


def validar_existente(
    row: dict[str, str],
    destino: Path,
) -> dict[str, str]:
    registro = registro_base(row)
    inicio = time.perf_counter()

    try:
        tamanho = destino.stat().st_size
        primeiros_bytes = ler_inicio(destino)

        assinatura = detectar_assinatura(
            primeiros_bytes
        )

        valida = assinatura_valida(
            registro[
                "extensao_fisica_esperada"
            ],
            assinatura,
        )

        if not valida:
            registro.update({
                "resultado_download": "erro",
                "detalhe_download": (
                    "arquivo_existente_com_"
                    f"assinatura_invalida:{assinatura}"
                ),
                "bytes_arquivo": str(tamanho),
                "assinatura_detectada": assinatura,
                "fl_assinatura_valida": "0",
                "tentativa_utilizada": "0",
                "duracao_ms": str(
                    round(
                        (
                            time.perf_counter()
                            - inicio
                        )
                        * 1000
                    )
                ),
            })

            return registro

        hash_arquivo = calcular_sha256(
            destino
        )

        fl_tamanho, detalhe_tamanho = (
            avaliar_tamanho(
                tamanho,
                tamanho_referencia(row),
            )
        )

        status = (
            "existente_validado"
            if fl_tamanho != "0"
            else (
                "existente_validado_"
                "com_alerta_tamanho"
            )
        )

        registro.update({
            "resultado_download": status,
            "detalhe_download": detalhe_tamanho,
            "bytes_arquivo": str(tamanho),
            "fl_tamanho_confere": fl_tamanho,
            "assinatura_detectada": assinatura,
            "fl_assinatura_valida": "1",
            "sha256_arquivo": hash_arquivo,
            "tentativa_utilizada": "0",
            "duracao_ms": str(
                round(
                    (
                        time.perf_counter()
                        - inicio
                    )
                    * 1000
                )
            ),
            "data_download_utc": agora_utc(),
        })

        return registro

    except Exception as exc:
        registro.update({
            "resultado_download": "erro",
            "detalhe_download": (
                f"erro_validando_existente:"
                f"{type(exc).__name__}:{exc}"
            ),
            "tentativa_utilizada": "0",
        })

        return registro


def baixar_recurso(
    row: dict[str, str],
    destino: Path,
    contexto_ssl: ssl.SSLContext | None,
) -> dict[str, str]:
    registro = registro_base(row)
    url = registro["url_original"]

    destino.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporario = destino.with_name(
        destino.name + ".part"
    )

    ultimo_erro = ""

    for tentativa in range(
        1,
        TENTATIVAS + 1,
    ):
        inicio = time.perf_counter()

        try:
            if temporario.exists():
                temporario.unlink()

            requisicao = Request(
                url,
                headers={
                    "User-Agent": (
                        "israelthesheep-anp-downloader/0.1 "
                        "(dados-publicos)"
                    ),
                    "Accept": "*/*",
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                },
            )

            with urlopen(
                requisicao,
                timeout=TIMEOUT,
                context=contexto_ssl,
            ) as resposta:
                status_http = int(
                    getattr(
                        resposta,
                        "status",
                        200,
                    )
                )

                if status_http not in {
                    200,
                    206,
                }:
                    raise RuntimeError(
                        "status_http_inesperado:"
                        f"{status_http}"
                    )

                url_final = resposta.geturl()

                content_type = limpar(
                    resposta.headers.get(
                        "content-type",
                        "",
                    )
                )

                content_length = limpar(
                    resposta.headers.get(
                        "content-length",
                        "",
                    )
                )

                content_range = limpar(
                    resposta.headers.get(
                        "content-range",
                        "",
                    )
                )

                with temporario.open(
                    "wb"
                ) as arquivo:
                    while True:
                        bloco = resposta.read(
                            BUFFER_BYTES
                        )

                        if not bloco:
                            break

                        arquivo.write(bloco)

                    arquivo.flush()
                    os.fsync(
                        arquivo.fileno()
                    )

            tamanho = temporario.stat().st_size

            if tamanho == 0:
                raise RuntimeError(
                    "arquivo_baixado_vazio"
                )

            if content_length.isdigit():
                tamanho_resposta = int(
                    content_length
                )

                if tamanho != tamanho_resposta:
                    raise RuntimeError(
                        "content_length_divergente:"
                        f"cabecalho={tamanho_resposta};"
                        f"arquivo={tamanho}"
                    )

            total_content_range = (
                extrair_total_content_range(
                    content_range
                )
            )

            if (
                status_http == 206
                and total_content_range is not None
                and tamanho
                < total_content_range
            ):
                raise RuntimeError(
                    "resposta_parcial_incompleta:"
                    f"arquivo={tamanho};"
                    f"total={total_content_range}"
                )

            primeiros_bytes = ler_inicio(
                temporario
            )

            assinatura = detectar_assinatura(
                primeiros_bytes
            )

            valida = assinatura_valida(
                registro[
                    "extensao_fisica_esperada"
                ],
                assinatura,
            )

            if not valida:
                raise RuntimeError(
                    "assinatura_fisica_invalida:"
                    f"{assinatura}"
                )

            hash_arquivo = calcular_sha256(
                temporario
            )

            fl_tamanho, detalhe_tamanho = (
                avaliar_tamanho(
                    tamanho,
                    tamanho_referencia(row),
                )
            )

            temporario.replace(destino)

            status = (
                "baixado"
                if fl_tamanho != "0"
                else "baixado_com_alerta_tamanho"
            )

            duracao_ms = round(
                (
                    time.perf_counter()
                    - inicio
                )
                * 1000
            )

            registro.update({
                "url_final_download": url_final,
                "fl_redirecionado": (
                    "1"
                    if url_final != url
                    else "0"
                ),
                "status_http": str(
                    status_http
                ),
                "content_type": content_type,
                "content_length_resposta": (
                    content_length
                ),
                "content_range": content_range,
                "resultado_download": status,
                "detalhe_download": (
                    detalhe_tamanho
                ),
                "bytes_arquivo": str(tamanho),
                "fl_tamanho_confere": (
                    fl_tamanho
                ),
                "assinatura_detectada": assinatura,
                "fl_assinatura_valida": "1",
                "sha256_arquivo": hash_arquivo,
                "tentativa_utilizada": str(
                    tentativa
                ),
                "duracao_ms": str(
                    duracao_ms
                ),
                "data_download_utc": agora_utc(),
            })

            return registro

        except HTTPError as exc:
            ultimo_erro = (
                f"HTTPError {exc.code}: "
                f"{exc.reason}"
            )

        except URLError as exc:
            ultimo_erro = (
                f"URLError: {exc.reason}"
            )

        except TimeoutError as exc:
            ultimo_erro = (
                f"TimeoutError: {exc}"
            )

        except Exception as exc:
            ultimo_erro = (
                f"{type(exc).__name__}: "
                f"{exc}"
            )

        if temporario.exists():
            try:
                temporario.unlink()
            except OSError:
                pass

        if tentativa < TENTATIVAS:
            time.sleep(tentativa)

    registro.update({
        "resultado_download": "erro",
        "detalhe_download": ultimo_erro,
        "fl_assinatura_valida": "0",
        "tentativa_utilizada": str(
            TENTATIVAS
        ),
        "data_download_utc": agora_utc(),
    })

    return registro


def ordenar_manifest(
    catalogo: list[dict[str, str]],
    resultados_por_id: dict[
        str,
        dict[str, str],
    ],
) -> list[dict[str, str]]:
    registros = []

    for row in catalogo:
        id_recurso = limpar(
            row.get("id_recurso")
        )

        if id_recurso in resultados_por_id:
            registros.append(
                resultados_por_id[id_recurso]
            )

    return registros


def montar_pendencia_nao_processada(
    row: dict[str, str],
) -> dict[str, str]:
    registro = registro_base(row)

    registro.update({
        "resultado_download": "nao_processado",
        "detalhe_download": (
            "recurso_ainda_nao_processado"
        ),
        "tentativa_utilizada": "0",
    })

    return registro


def salvar_saidas(
    catalogo: list[dict[str, str]],
    resultados_por_id: dict[
        str,
        dict[str, str],
    ],
) -> None:
    manifest = ordenar_manifest(
        catalogo,
        resultados_por_id,
    )

    escrever_csv_atomico(
        ARQ_MANIFEST,
        manifest,
        CAMPOS_MANIFEST,
    )

    pendencias = [
        row
        for row in manifest
        if row["resultado_download"]
        not in STATUS_SUCESSO
    ]

    ids_processados = set(
        resultados_por_id.keys()
    )

    for row in catalogo:
        id_recurso = limpar(
            row.get("id_recurso")
        )

        if id_recurso not in ids_processados:
            pendencias.append(
                montar_pendencia_nao_processada(
                    row
                )
            )

    escrever_csv_atomico(
        ARQ_PENDENCIAS,
        pendencias,
        CAMPOS_MANIFEST,
    )


def gerar_resumo(
    catalogo: list[dict[str, str]],
    resultados_por_id: dict[
        str,
        dict[str, str],
    ],
    interrompido: bool,
) -> None:
    manifest = ordenar_manifest(
        catalogo,
        resultados_por_id,
    )

    por_status = Counter(
        row["resultado_download"]
        for row in manifest
    )

    por_ano_sucesso = Counter(
        row["ano_anuario"]
        for row in manifest
        if row["resultado_download"]
        in STATUS_SUCESSO
    )

    por_tipo_sucesso = Counter(
        row["tipo_recurso"]
        for row in manifest
        if row["resultado_download"]
        in STATUS_SUCESSO
    )

    por_extensao_sucesso = Counter(
        row["extensao_fisica_esperada"]
        for row in manifest
        if row["resultado_download"]
        in STATUS_SUCESSO
    )

    total_catalogo = len(catalogo)
    total_processado = len(manifest)

    total_sucesso = sum(
        1
        for row in manifest
        if row["resultado_download"]
        in STATUS_SUCESSO
    )

    total_erros = por_status.get(
        "erro",
        0,
    )

    total_alertas = sum(
        qtd
        for status, qtd in por_status.items()
        if "alerta" in status
    )

    restantes = (
        total_catalogo - total_processado
    )

    bytes_sucesso = sum(
        int(row["bytes_arquivo"])
        for row in manifest
        if (
            row["resultado_download"]
            in STATUS_SUCESSO
            and row["bytes_arquivo"].isdigit()
        )
    )

    if restantes > 0:
        status_qa = "INCOMPLETO"
    elif total_erros > 0:
        status_qa = "REVISAR"
    elif total_alertas > 0:
        status_qa = "APROVADO_COM_ALERTAS"
    elif total_sucesso == total_catalogo:
        status_qa = "APROVADO"
    else:
        status_qa = "REVISAR"

    linhas = []
    linhas.append(
        "# Download dos Recursos ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status_qa}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Recursos no catálogo operacional: "
        f"{total_catalogo}"
    )
    linhas.append(
        f"- Recursos processados: "
        f"{total_processado}"
    )
    linhas.append(
        f"- Recursos concluídos com sucesso: "
        f"{total_sucesso}"
    )
    linhas.append(
        f"- Recursos restantes: {restantes}"
    )
    linhas.append(
        f"- Erros: {total_erros}"
    )
    linhas.append(
        f"- Resultados com alerta: "
        f"{total_alertas}"
    )
    linhas.append(
        f"- Execução interrompida: "
        f"{'sim' if interrompido else 'não'}"
    )
    linhas.append(
        f"- Bytes armazenados com sucesso: "
        f"{bytes_sucesso}"
    )
    linhas.append(
        f"- Tamanho aproximado em MiB: "
        f"{bytes_sucesso / 1024 / 1024:.2f}"
    )
    linhas.append("")
    linhas.append("## Resultado por status")
    linhas.append("")

    for status, qtd in sorted(
        por_status.items()
    ):
        linhas.append(
            f"- {status}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Recursos concluídos por ano"
    )
    linhas.append("")

    for ano, qtd in sorted(
        por_ano_sucesso.items(),
        reverse=True,
    ):
        linhas.append(
            f"- {ano}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Recursos concluídos por tipo"
    )
    linhas.append("")

    for tipo, qtd in sorted(
        por_tipo_sucesso.items()
    ):
        linhas.append(
            f"- {tipo}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Recursos concluídos por extensão"
    )
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao_sucesso.items()
    ):
        linhas.append(
            f"- {extensao}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Integridade")
    linhas.append("")
    linhas.append(
        "Cada arquivo concluído possui tamanho, "
        "assinatura física e SHA-256 registrados "
        "no manifesto de download."
    )
    linhas.append(
        "Os arquivos são gravados inicialmente com "
        "sufixo .part e publicados somente após a "
        "validação física."
    )
    linhas.append("")
    linhas.append("## Retomada")
    linhas.append("")
    linhas.append(
        "Uma nova execução reutiliza os arquivos "
        "já validados e tenta novamente apenas os "
        "recursos ausentes ou com erro."
    )
    linhas.append("")

    ARQ_RESUMO.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    ORIGINAL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(f"[INFO] BASE: {BASE}")
    print(f"[INFO] Entrada: {ARQ_ENTRADA}")
    print(f"[INFO] Destino: {ORIGINAL_DIR}")

    if not ARQ_ENTRADA.exists():
        print(
            "[ERRO] Catalogo operacional "
            "nao encontrado."
        )
        return

    catalogo = ler_csv(
        ARQ_ENTRADA
    )

    print(
        f"[INFO] Recursos operacionais: "
        f"{len(catalogo)}"
    )

    conflitos = validar_destinos(
        catalogo
    )

    campos_conflitos = [
        "caminho_relativo_destino",
        "qtd_registros_no_destino",
        "id_recurso",
        "ano_anuario",
        "tipo_recurso",
        "codigo_recurso",
        "url_recurso",
    ]

    escrever_csv_atomico(
        ARQ_CONFLITOS,
        conflitos,
        campos_conflitos,
    )

    if conflitos:
        print(
            f"[ERRO] Foram encontrados "
            f"{len(conflitos)} registros em "
            f"conflito de destino."
        )
        print(
            f"[ERRO] Consulte: {ARQ_CONFLITOS}"
        )
        return

    tamanho_estimado = sum(
        int(
            limpar(
                row.get(
                    "tamanho_total_estimado_bytes"
                )
            )
        )
        for row in catalogo
        if limpar(
            row.get(
                "tamanho_total_estimado_bytes"
            )
        ).isdigit()
    )

    espaco_livre = shutil.disk_usage(
        DATASET_DIR
    ).free

    margem_necessaria = int(
        tamanho_estimado * 1.25
    )

    print(
        f"[INFO] Volume estimado: "
        f"{tamanho_estimado / 1024 / 1024:.2f} MiB"
    )

    print(
        f"[INFO] Espaco livre: "
        f"{espaco_livre / 1024 / 1024:.2f} MiB"
    )

    if espaco_livre < margem_necessaria:
        print(
            "[ERRO] Espaco livre insuficiente "
            "para o download com margem de seguranca."
        )
        return

    ids_catalogo = {
        limpar(row.get("id_recurso"))
        for row in catalogo
    }

    resultados_por_id: dict[
        str,
        dict[str, str],
    ] = {}

    reiniciar_manifest = (
        os.environ.get(
            "ANP_DOWNLOAD_REINICIAR_MANIFEST",
            "",
        ).strip()
        == "1"
    )

    if (
        ARQ_MANIFEST.exists()
        and not reiniciar_manifest
    ):
        anteriores = ler_csv(
            ARQ_MANIFEST
        )

        for row in anteriores:
            id_recurso = limpar(
                row.get("id_recurso")
            )

            if (
                id_recurso
                and id_recurso in ids_catalogo
            ):
                resultados_por_id[
                    id_recurso
                ] = row

        print(
            f"[INFO] Registros anteriores "
            f"carregados: {len(resultados_por_id)}"
        )

    elif (
        ARQ_MANIFEST.exists()
        and reiniciar_manifest
    ):
        backup = ARQ_MANIFEST.with_name(
            ARQ_MANIFEST.stem
            + "_backup_"
            + datetime.now().strftime(
                "%Y%m%d_%H%M%S"
            )
            + ARQ_MANIFEST.suffix
        )

        ARQ_MANIFEST.replace(
            backup
        )

        print(
            f"[INFO] Manifesto reiniciado. "
            f"Backup: {backup}"
        )

    contexto_ssl = criar_contexto_ssl()

    interrompido = False
    processados_nesta_execucao = 0

    limite_texto = os.environ.get(
        "ANP_DOWNLOAD_LIMITE",
        "",
    ).strip()

    limite = (
        int(limite_texto)
        if limite_texto.isdigit()
        else 0
    )

    try:
        for row in catalogo:
            id_recurso = limpar(
                row.get("id_recurso")
            )

            relativo = montar_caminho_relativo(
                row
            )

            destino = DATASET_DIR / relativo

            resultado_anterior = (
                resultados_por_id.get(
                    id_recurso
                )
            )

            if (
                resultado_anterior
                and resultado_anterior.get(
                    "resultado_download"
                )
                in STATUS_SUCESSO
                and destino.exists()
                and destino.stat().st_size
                == int(
                    resultado_anterior.get(
                        "bytes_arquivo",
                        "0",
                    )
                    or "0"
                )
            ):
                continue

            if (
                limite > 0
                and processados_nesta_execucao
                >= limite
            ):
                print(
                    f"[INFO] Limite desta execucao "
                    f"atingido: {limite}"
                )
                break

            processados_nesta_execucao += 1

            if destino.exists():
                resultado = validar_existente(
                    row,
                    destino,
                )

                if (
                    resultado[
                        "resultado_download"
                    ]
                    == "erro"
                ):
                    try:
                        destino.unlink()
                    except OSError:
                        pass

                    resultado = baixar_recurso(
                        row,
                        destino,
                        contexto_ssl,
                    )
            else:
                resultado = baixar_recurso(
                    row,
                    destino,
                    contexto_ssl,
                )

            resultados_por_id[
                id_recurso
            ] = resultado

            concluidos = sum(
                1
                for registro
                in resultados_por_id.values()
                if registro.get(
                    "resultado_download"
                )
                in STATUS_SUCESSO
            )

            if (
                processados_nesta_execucao == 1
                or processados_nesta_execucao
                % 25
                == 0
                or resultado[
                    "resultado_download"
                ]
                not in STATUS_SUCESSO
                or "alerta"
                in resultado[
                    "resultado_download"
                ]
            ):
                print(
                    f"[PROGRESSO] "
                    f"concluidos={concluidos}/"
                    f"{len(catalogo)} | "
                    f"ano={resultado['ano_anuario']} | "
                    f"tipo={resultado['tipo_recurso']} | "
                    f"codigo={resultado['codigo_recurso']} | "
                    f"status="
                    f"{resultado['resultado_download']}"
                )

                if (
                    resultado[
                        "resultado_download"
                    ]
                    not in STATUS_SUCESSO
                    or "alerta"
                    in resultado[
                        "resultado_download"
                    ]
                ):
                    print(
                        "  detalhe:",
                        resultado[
                            "detalhe_download"
                        ],
                    )

            if (
                processados_nesta_execucao
                % SALVAR_A_CADA
                == 0
            ):
                salvar_saidas(
                    catalogo,
                    resultados_por_id,
                )

            time.sleep(
                PAUSA_ENTRE_DOWNLOADS
            )

    except KeyboardInterrupt:
        interrompido = True

        print()
        print(
            "[AVISO] Download interrompido "
            "pelo usuario."
        )
        print(
            "[AVISO] O checkpoint sera salvo. "
            "Execute novamente para continuar."
        )

    finally:
        salvar_saidas(
            catalogo,
            resultados_por_id,
        )

        gerar_resumo(
            catalogo,
            resultados_por_id,
            interrompido,
        )

    manifest = ordenar_manifest(
        catalogo,
        resultados_por_id,
    )

    por_status = Counter(
        row["resultado_download"]
        for row in manifest
    )

    total_sucesso = sum(
        1
        for row in manifest
        if row["resultado_download"]
        in STATUS_SUCESSO
    )

    restantes = (
        len(catalogo) - len(manifest)
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"catalogo={len(catalogo)} | "
            f"manifest={len(manifest)} | "
            f"sucesso={total_sucesso} | "
            f"restantes={restantes} | "
            f"erros={por_status.get('erro', 0)} | "
            f"interrompido={interrompido}\n"
        )

    print()
    print("[OK] Execucao de download finalizada.")
    print(
        f"[OK] Recursos no catalogo: "
        f"{len(catalogo)}"
    )
    print(
        f"[OK] Registros no manifesto: "
        f"{len(manifest)}"
    )
    print(
        f"[OK] Concluidos com sucesso: "
        f"{total_sucesso}"
    )
    print(
        f"[OK] Ainda sem processamento: "
        f"{restantes}"
    )
    print(
        f"[OK] Erros registrados: "
        f"{por_status.get('erro', 0)}"
    )
    print(f"[OK] Manifesto: {ARQ_MANIFEST}")
    print(f"[OK] Pendencias: {ARQ_PENDENCIAS}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
