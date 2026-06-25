from __future__ import annotations

import csv
import hashlib
import os
import re
import ssl
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
    / "catalogo"
)

LOG_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
    / "logs"
)

ARQ_ENTRADA = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_fisico.csv"
)

ARQ_RESULTADO = (
    CATALOGO_DIR
    / "anp_anuario_preflight_completo.csv"
)

ARQ_PENDENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_preflight_completo_pendencias.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_preflight_completo_resumo.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_01c_d_preflight_completo.log"
)

BYTES_TESTE = 4096
TIMEOUT = 45
TENTATIVAS = 2
PAUSA_ENTRE_REQUISICOES = 0.12
SALVAR_A_CADA = 20


CAMPOS_RESULTADO = [
    "id_recurso",
    "ano_anuario",
    "secao_numero",
    "tipo_recurso",
    "codigo_recurso",
    "extensao_fisica_esperada",
    "nome_arquivo_fisico",
    "pasta_relativa_destino",
    "url_original",
    "url_final",
    "fl_redirecionado",
    "status_http",
    "content_type",
    "fl_content_type_compativel",
    "content_length_resposta",
    "content_range",
    "tamanho_total_estimado_bytes",
    "bytes_lidos",
    "assinatura_detectada",
    "encoding_amostra",
    "hash_sha256_amostra",
    "resultado_preflight",
    "detalhe_preflight",
    "tentativa_utilizada",
    "duracao_ms",
    "data_teste_utc",
]


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    return "" if valor is None else str(valor).strip()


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


def escrever_csv(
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
    if os.environ.get(
        "ANP_SSL_NO_VERIFY",
        "",
    ).strip() == "1":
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

    if inicio:
        pares_nulos = sum(
            1
            for indice, byte in enumerate(inicio)
            if byte == 0 and indice % 2 == 1
        )

        impares_nulos = sum(
            1
            for indice, byte in enumerate(inicio)
            if byte == 0 and indice % 2 == 0
        )

        if max(pares_nulos, impares_nulos) > len(inicio) * 0.20:
            return "texto_utf16"

    if b"\x00" not in inicio:
        return "texto_ou_csv"

    return "binario_desconhecido"


def detectar_encoding(
    conteudo: bytes,
    assinatura: str,
) -> str:
    if conteudo.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"

    if conteudo.startswith(b"\xff\xfe"):
        return "utf-16-le"

    if conteudo.startswith(b"\xfe\xff"):
        return "utf-16-be"

    if assinatura == "texto_utf16":
        return "utf-16-provavel"

    if assinatura in {
        "texto_utf8_bom",
        "texto_ou_csv",
    }:
        try:
            conteudo.decode("utf-8")
            return "utf-8"
        except UnicodeDecodeError:
            return "encoding_legado_ou_cp1252"

    return ""


def content_type_compativel(
    extensao: str,
    content_type: str,
) -> bool:
    extensao = extensao.lower()
    content_type = content_type.lower().split(";")[0].strip()

    genericos = {
        "",
        "application/octet-stream",
        "binary/octet-stream",
    }

    if content_type in genericos:
        return True

    if extensao == ".pdf":
        return content_type == "application/pdf"

    if extensao == ".zip":
        return content_type in {
            "application/zip",
            "application/x-zip-compressed",
        }

    if extensao == ".csv":
        return (
            content_type in {
                "text/csv",
                "application/csv",
                "text/plain",
                "application/vnd.ms-excel",
            }
            or content_type.startswith("text/")
        )

    return True


def extrair_tamanho_total(
    content_range: str,
    content_length: str,
    status_http: int,
) -> str:
    content_range = limpar(content_range)
    content_length = limpar(content_length)

    achado = re.search(
        r"/(\d+)$",
        content_range,
    )

    if achado:
        return achado.group(1)

    if status_http == 200 and content_length.isdigit():
        return content_length

    return ""


def validar_recurso(
    extensao: str,
    assinatura: str,
    status_http: int | None,
    bytes_lidos: int,
    fl_content_type_compativel: bool,
) -> tuple[str, str]:
    if status_http not in {200, 206}:
        return (
            "erro",
            f"status_http_inesperado:{status_http}",
        )

    if bytes_lidos == 0:
        return "erro", "resposta_sem_conteudo"

    if assinatura == "html":
        return (
            "erro",
            "html_retornado_no_lugar_do_arquivo",
        )

    if extensao == ".pdf":
        if assinatura != "pdf":
            return (
                "erro",
                f"assinatura_pdf_invalida:{assinatura}",
            )

    elif extensao == ".zip":
        if assinatura != "zip_container":
            return (
                "erro",
                f"assinatura_zip_invalida:{assinatura}",
            )

    elif extensao == ".csv":
        if assinatura not in {
            "texto_utf8_bom",
            "texto_utf16",
            "texto_ou_csv",
        }:
            return (
                "erro",
                f"assinatura_csv_invalida:{assinatura}",
            )

    else:
        return (
            "alerta",
            f"extensao_fisica_sem_regra:{extensao}",
        )

    if not fl_content_type_compativel:
        return (
            "alerta",
            "assinatura_valida_content_type_divergente",
        )

    return "ok", "formato_fisico_confirmado"


def montar_resultado_erro(
    row: dict[str, str],
    detalhe: str,
) -> dict[str, str]:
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
        "extensao_fisica_esperada": limpar(
            row.get("extensao_fisica_final")
        ),
        "nome_arquivo_fisico": limpar(
            row.get(
                "nome_arquivo_padronizado_fisico"
            )
        ),
        "pasta_relativa_destino": limpar(
            row.get(
                "pasta_relativa_destino_final"
            )
        ),
        "url_original": limpar(
            row.get("url_recurso")
        ),
        "url_final": "",
        "fl_redirecionado": "",
        "status_http": "",
        "content_type": "",
        "fl_content_type_compativel": "",
        "content_length_resposta": "",
        "content_range": "",
        "tamanho_total_estimado_bytes": "",
        "bytes_lidos": "0",
        "assinatura_detectada": "",
        "encoding_amostra": "",
        "hash_sha256_amostra": "",
        "resultado_preflight": "erro",
        "detalhe_preflight": detalhe,
        "tentativa_utilizada": str(TENTATIVAS),
        "duracao_ms": "",
        "data_teste_utc": agora_utc(),
    }


def testar_recurso(
    row: dict[str, str],
    contexto_ssl: ssl.SSLContext | None,
) -> dict[str, str]:
    url = limpar(row.get("url_recurso"))
    extensao = limpar(
        row.get("extensao_fisica_final")
    ).lower()

    ultimo_erro = ""

    for tentativa in range(1, TENTATIVAS + 1):
        inicio = time.perf_counter()

        try:
            requisicao = Request(
                url,
                headers={
                    "User-Agent": (
                        "israelthesheep-anp-preflight-completo/0.1 "
                        "(dados-publicos)"
                    ),
                    "Accept": "*/*",
                    "Range": f"bytes=0-{BYTES_TESTE - 1}",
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

                conteudo = resposta.read(
                    BYTES_TESTE
                )

            duracao_ms = round(
                (time.perf_counter() - inicio) * 1000
            )

            assinatura = detectar_assinatura(
                conteudo
            )

            encoding = detectar_encoding(
                conteudo,
                assinatura,
            )

            fl_ct_compativel = (
                content_type_compativel(
                    extensao,
                    content_type,
                )
            )

            resultado, detalhe = validar_recurso(
                extensao=extensao,
                assinatura=assinatura,
                status_http=status_http,
                bytes_lidos=len(conteudo),
                fl_content_type_compativel=(
                    fl_ct_compativel
                ),
            )

            tamanho_total = extrair_tamanho_total(
                content_range=content_range,
                content_length=content_length,
                status_http=status_http,
            )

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
                "extensao_fisica_esperada": (
                    extensao
                ),
                "nome_arquivo_fisico": limpar(
                    row.get(
                        "nome_arquivo_padronizado_fisico"
                    )
                ),
                "pasta_relativa_destino": limpar(
                    row.get(
                        "pasta_relativa_destino_final"
                    )
                ),
                "url_original": url,
                "url_final": url_final,
                "fl_redirecionado": (
                    "1" if url_final != url else "0"
                ),
                "status_http": str(status_http),
                "content_type": content_type,
                "fl_content_type_compativel": (
                    "1" if fl_ct_compativel else "0"
                ),
                "content_length_resposta": (
                    content_length
                ),
                "content_range": content_range,
                "tamanho_total_estimado_bytes": (
                    tamanho_total
                ),
                "bytes_lidos": str(len(conteudo)),
                "assinatura_detectada": assinatura,
                "encoding_amostra": encoding,
                "hash_sha256_amostra": (
                    hashlib.sha256(
                        conteudo
                    ).hexdigest()
                ),
                "resultado_preflight": resultado,
                "detalhe_preflight": detalhe,
                "tentativa_utilizada": str(
                    tentativa
                ),
                "duracao_ms": str(duracao_ms),
                "data_teste_utc": agora_utc(),
            }

        except HTTPError as exc:
            ultimo_erro = (
                f"HTTPError {exc.code}: {exc.reason}"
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
                f"{type(exc).__name__}: {exc}"
            )

        if tentativa < TENTATIVAS:
            time.sleep(1)

    return montar_resultado_erro(
        row,
        ultimo_erro,
    )


def ordenar_resultados(
    catalogo: list[dict[str, str]],
    resultados_por_id: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    ordenados = []

    for row in catalogo:
        id_recurso = limpar(
            row.get("id_recurso")
        )

        if id_recurso in resultados_por_id:
            ordenados.append(
                resultados_por_id[id_recurso]
            )

    return ordenados


def montar_pendencia_nao_testada(
    row: dict[str, str],
) -> dict[str, str]:
    resultado = montar_resultado_erro(
        row,
        "recurso_ainda_nao_testado",
    )

    resultado["resultado_preflight"] = (
        "nao_testado"
    )
    resultado["tentativa_utilizada"] = "0"

    return resultado


def gerar_saidas(
    catalogo: list[dict[str, str]],
    resultados_por_id: dict[str, dict[str, str]],
) -> None:
    resultados = ordenar_resultados(
        catalogo,
        resultados_por_id,
    )

    escrever_csv(
        ARQ_RESULTADO,
        resultados,
        CAMPOS_RESULTADO,
    )

    pendencias = [
        row
        for row in resultados
        if row["resultado_preflight"] != "ok"
    ]

    ids_testados = set(
        resultados_por_id.keys()
    )

    for row in catalogo:
        id_recurso = limpar(
            row.get("id_recurso")
        )

        if id_recurso not in ids_testados:
            pendencias.append(
                montar_pendencia_nao_testada(row)
            )

    escrever_csv(
        ARQ_PENDENCIAS,
        pendencias,
        CAMPOS_RESULTADO,
    )


def gerar_resumo(
    catalogo: list[dict[str, str]],
    resultados_por_id: dict[str, dict[str, str]],
    interrompido: bool,
) -> None:
    resultados = ordenar_resultados(
        catalogo,
        resultados_por_id,
    )

    por_resultado = Counter(
        row["resultado_preflight"]
        for row in resultados
    )

    por_ano = Counter(
        (
            row["ano_anuario"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    por_tipo = Counter(
        (
            row["tipo_recurso"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    por_extensao = Counter(
        (
            row["extensao_fisica_esperada"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    por_encoding_csv = Counter(
        row["encoding_amostra"]
        or "sem_encoding"
        for row in resultados
        if row["extensao_fisica_esperada"]
        == ".csv"
    )

    total_catalogo = len(catalogo)
    total_testado = len(resultados)
    total_restante = (
        total_catalogo - total_testado
    )

    erros = por_resultado.get("erro", 0)
    alertas = por_resultado.get("alerta", 0)

    if total_testado != total_catalogo:
        status = "INCOMPLETO"

    elif erros > 0:
        status = "REVISAR"

    elif alertas > 0:
        status = "APROVADO_COM_ALERTAS"

    else:
        status = "APROVADO"

    tamanho_total = sum(
        int(row["tamanho_total_estimado_bytes"])
        for row in resultados
        if row[
            "tamanho_total_estimado_bytes"
        ].isdigit()
    )

    linhas = []
    linhas.append(
        "# Preflight Completo — Recursos ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(f"Status: **{status}**")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Recursos no catálogo físico: "
        f"{total_catalogo}"
    )
    linhas.append(
        f"- Recursos testados: {total_testado}"
    )
    linhas.append(
        f"- Recursos restantes: {total_restante}"
    )
    linhas.append(
        f"- OK: {por_resultado.get('ok', 0)}"
    )
    linhas.append(
        f"- Alertas: {alertas}"
    )
    linhas.append(
        f"- Erros: {erros}"
    )
    linhas.append(
        f"- Execução interrompida: "
        f"{'sim' if interrompido else 'não'}"
    )
    linhas.append(
        f"- Tamanho total estimado dos recursos "
        f"já testados: {tamanho_total} bytes"
    )
    linhas.append("")
    linhas.append("## Resultado por ano")
    linhas.append("")

    for (ano, resultado), qtd in sorted(
        por_ano.items(),
        reverse=True,
    ):
        linhas.append(
            f"- {ano} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Resultado por tipo")
    linhas.append("")

    for (tipo, resultado), qtd in sorted(
        por_tipo.items()
    ):
        linhas.append(
            f"- {tipo} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Resultado por extensão física")
    linhas.append("")

    for (extensao, resultado), qtd in sorted(
        por_extensao.items()
    ):
        linhas.append(
            f"- {extensao} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Encodings detectados nos CSVs")
    linhas.append("")

    for encoding, qtd in sorted(
        por_encoding_csv.items()
    ):
        linhas.append(
            f"- {encoding}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Problemas encontrados")
    linhas.append("")

    problemas = [
        row
        for row in resultados
        if row["resultado_preflight"]
        != "ok"
    ]

    if not problemas:
        linhas.append(
            "- Nenhum alerta ou erro nos "
            "recursos já testados."
        )
    else:
        for row in problemas[:100]:
            linhas.append(
                f"- {row['ano_anuario']} | "
                f"{row['tipo_recurso']} | "
                f"{row['codigo_recurso']} | "
                f"{row['resultado_preflight']} | "
                f"{row['detalhe_preflight']}"
            )

        if len(problemas) > 100:
            linhas.append(
                f"- Outros {len(problemas) - 100} "
                f"problemas estão no CSV de pendências."
            )

    linhas.append("")
    linhas.append("## Execução retomável")
    linhas.append("")
    linhas.append(
        "O arquivo de resultados é salvo em checkpoints. "
        "Uma nova execução ignora recursos já testados "
        "e continua pelos recursos restantes."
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

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(f"[INFO] BASE: {BASE}")
    print(f"[INFO] Entrada: {ARQ_ENTRADA}")

    if not ARQ_ENTRADA.exists():
        print(
            "[ERRO] Catalogo fisico nao encontrado."
        )
        return

    catalogo = ler_csv(ARQ_ENTRADA)

    ids_catalogo = {
        limpar(row.get("id_recurso"))
        for row in catalogo
    }

    reiniciar = (
        os.environ.get(
            "ANP_PREFLIGHT_REINICIAR",
            "",
        ).strip()
        == "1"
    )

    resultados_por_id: dict[
        str,
        dict[str, str],
    ] = {}

    if ARQ_RESULTADO.exists() and not reiniciar:
        resultados_anteriores = ler_csv(
            ARQ_RESULTADO
        )

        for row in resultados_anteriores:
            id_recurso = limpar(
                row.get("id_recurso")
            )

            if (
                id_recurso
                and id_recurso in ids_catalogo
                and row.get(
                    "resultado_preflight"
                )
                in {
                    "ok",
                    "alerta",
                    "erro",
                }
            ):
                resultados_por_id[
                    id_recurso
                ] = row

        print(
            f"[INFO] Resultados anteriores "
            f"carregados: {len(resultados_por_id)}"
        )

    elif reiniciar and ARQ_RESULTADO.exists():
        backup = ARQ_RESULTADO.with_name(
            ARQ_RESULTADO.stem
            + "_backup_"
            + datetime.now().strftime(
                "%Y%m%d_%H%M%S"
            )
            + ARQ_RESULTADO.suffix
        )

        ARQ_RESULTADO.replace(backup)

        print(
            f"[INFO] Preflight reiniciado. "
            f"Backup criado em: {backup}"
        )

    pendentes = [
        row
        for row in catalogo
        if limpar(row.get("id_recurso"))
        not in resultados_por_id
    ]

    print(
        f"[INFO] Recursos no catalogo: "
        f"{len(catalogo)}"
    )
    print(
        f"[INFO] Ja testados: "
        f"{len(resultados_por_id)}"
    )
    print(
        f"[INFO] Pendentes: {len(pendentes)}"
    )

    contexto_ssl = criar_contexto_ssl()
    interrompido = False
    processados_nesta_execucao = 0

    try:
        for row in pendentes:
            processados_nesta_execucao += 1

            total_testado_projetado = (
                len(resultados_por_id) + 1
            )

            resultado = testar_recurso(
                row,
                contexto_ssl,
            )

            id_recurso = limpar(
                row.get("id_recurso")
            )

            resultados_por_id[
                id_recurso
            ] = resultado

            if (
                processados_nesta_execucao == 1
                or processados_nesta_execucao
                % 25
                == 0
                or resultado[
                    "resultado_preflight"
                ]
                != "ok"
            ):
                print(
                    f"[PROGRESSO] "
                    f"{total_testado_projetado}/"
                    f"{len(catalogo)} | "
                    f"ano={resultado['ano_anuario']} | "
                    f"tipo={resultado['tipo_recurso']} | "
                    f"codigo={resultado['codigo_recurso']} | "
                    f"resultado="
                    f"{resultado['resultado_preflight']}"
                )

                if (
                    resultado[
                        "resultado_preflight"
                    ]
                    != "ok"
                ):
                    print(
                        "  detalhe:",
                        resultado[
                            "detalhe_preflight"
                        ],
                    )

            if (
                processados_nesta_execucao
                % SALVAR_A_CADA
                == 0
            ):
                gerar_saidas(
                    catalogo,
                    resultados_por_id,
                )

            time.sleep(
                PAUSA_ENTRE_REQUISICOES
            )

    except KeyboardInterrupt:
        interrompido = True

        print()
        print(
            "[AVISO] Execucao interrompida "
            "pelo usuario."
        )
        print(
            "[AVISO] O checkpoint sera salvo. "
            "Execute novamente para continuar."
        )

    finally:
        gerar_saidas(
            catalogo,
            resultados_por_id,
        )

        gerar_resumo(
            catalogo,
            resultados_por_id,
            interrompido,
        )

    resultados = ordenar_resultados(
        catalogo,
        resultados_por_id,
    )

    por_resultado = Counter(
        row["resultado_preflight"]
        for row in resultados
    )

    restantes = (
        len(catalogo) - len(resultados)
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"catalogo={len(catalogo)} | "
            f"testados={len(resultados)} | "
            f"restantes={restantes} | "
            f"ok={por_resultado.get('ok', 0)} | "
            f"alertas="
            f"{por_resultado.get('alerta', 0)} | "
            f"erros="
            f"{por_resultado.get('erro', 0)} | "
            f"interrompido={interrompido}\n"
        )

    print()
    print("[OK] Preflight completo finalizado.")
    print(
        f"[OK] Recursos no catalogo: "
        f"{len(catalogo)}"
    )
    print(
        f"[OK] Recursos testados: "
        f"{len(resultados)}"
    )
    print(
        f"[OK] Recursos restantes: "
        f"{restantes}"
    )
    print(
        f"[OK] Resultados OK: "
        f"{por_resultado.get('ok', 0)}"
    )
    print(
        f"[OK] Alertas: "
        f"{por_resultado.get('alerta', 0)}"
    )
    print(
        f"[OK] Erros: "
        f"{por_resultado.get('erro', 0)}"
    )
    print(f"[OK] Resultado: {ARQ_RESULTADO}")
    print(f"[OK] Pendencias: {ARQ_PENDENCIAS}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
