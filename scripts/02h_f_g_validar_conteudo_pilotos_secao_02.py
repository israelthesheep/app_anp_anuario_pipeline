from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

VERSAO = "piloto_secao_02_v0.1.0"

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

MATERIALIZADO_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / VERSAO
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

ARQ_RESUMO_MATERIALIZACAO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_materializacao_controlada_pilotos_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_OBS_HIST = (
    MATERIALIZADO_DIR
    / "observacoes_versionadas_piloto.csv"
)

ARQ_OBS_ATUAL = (
    MATERIALIZADO_DIR
    / "observacoes_correntes_piloto.csv"
)

ARQ_SNAPSHOT_HIST = (
    MATERIALIZADO_DIR
    / "snapshots_versionados_piloto.csv"
)

ARQ_SNAPSHOT_ATUAL = (
    MATERIALIZADO_DIR
    / "snapshots_correntes_piloto.csv"
)

ARQ_CADASTRO_HIST = (
    MATERIALIZADO_DIR
    / "cadastros_versionados_piloto.csv"
)

ARQ_CADASTRO_ATUAL = (
    MATERIALIZADO_DIR
    / "cadastros_correntes_piloto.csv"
)

ARQ_MANIFESTO = (
    MATERIALIZADO_DIR
    / "manifesto_materializacao_piloto.csv"
)

ARQ_HASHES = (
    MATERIALIZADO_DIR
    / "SHA256SUMS.txt"
)

ARQ_VALIDACAO_CONTEUDO = (
    CATALOGO_DIR
    / "anp_anuario_validacao_conteudo_materializado_pilotos_secao_02.csv"
)

ARQ_VALIDACAO_LINHAGEM = (
    CATALOGO_DIR
    / "anp_anuario_validacao_linhagem_materializada_pilotos_secao_02.csv"
)

ARQ_VALIDACAO_VERSIONAMENTO = (
    CATALOGO_DIR
    / "anp_anuario_validacao_versionamento_pilotos_secao_02.csv"
)

ARQ_AUDITORIA_MARCADORES = (
    CATALOGO_DIR
    / "anp_anuario_auditoria_marcadores_chave_pilotos_secao_02.csv"
)

ARQ_REVISOES_002 = (
    CATALOGO_DIR
    / "anp_anuario_auditoria_revisoes_serie_002_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_validacao_conteudo_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_validacao_conteudo_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_g_validacao_conteudo_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_g_validacao_conteudo_pilotos_secao_02.log"
)

STATUS_MATERIALIZACAO_ESPERADO = (
    "APROVADO_MATERIALIZACAO_CONTROLADA_DOS_"
    "PILOTOS_PARA_VALIDACAO_DE_CONTEUDO_SECAO_02"
)

SERIE_086 = "serie_semantica_secao_02_086"
SERIE_099 = "serie_semantica_secao_02_099"
SERIE_090 = "serie_semantica_secao_02_090"
SERIE_002 = "serie_semantica_secao_02_002"

SERIES = [
    SERIE_086,
    SERIE_099,
    SERIE_090,
    SERIE_002,
]

CONTAGENS_HISTORICAS_ESPERADAS = {
    SERIE_086: 1580,
    SERIE_099: 400,
    SERIE_090: 210,
    SERIE_002: 658,
}

TOKENS_AUSENCIA = {
    "",
    "-",
    "--",
    "---",
    ".",
    "..",
    "...",
    "n d",
    "nd",
    "n a",
    "na",
    "nao disponivel",
    "nao se aplica",
    "sem informacao",
    "s i",
    "si",
}

MARCADORES_SOBRESCRITOS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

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

    return re.sub(
        r"\s+",
        " ",
        str(valor).replace(
            "\xa0",
            " ",
        ),
    ).strip()


def inteiro(
    valor: str | None,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


def sem_acentos(
    valor: str,
) -> str:
    normalizado = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in normalizado
        if not unicodedata.combining(
            caractere
        )
    )


def normalizar_texto(
    valor: str | None,
) -> str:
    texto = sem_acentos(
        limpar(valor)
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    return re.sub(
        r"\s+",
        " ",
        texto,
    ).strip()


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    if re.search(
        r"[A-Za-zÀ-ÿ]",
        texto,
    ):
        return None

    texto = (
        texto.replace("%", "")
        .replace("R$", "")
        .replace("US$", "")
        .replace("USD", "")
        .replace(" ", "")
    )

    if "," in texto and "." in texto:
        texto = (
            texto.replace(".", "")
            .replace(",", ".")
        )

    elif "," in texto:
        texto = texto.replace(
            ",",
            ".",
        )

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def valor_ausencia_reconhecida(
    valor: str | None,
) -> bool:
    return (
        normalizar_texto(valor)
        in TOKENS_AUSENCIA
    )


def hash_texto(
    valor: str,
) -> str:
    return hashlib.sha256(
        valor.encode("utf-8")
    ).hexdigest()


def hash_arquivo(
    caminho: Path,
) -> str:
    digest = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        for bloco in iter(
            lambda: arquivo.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(bloco)

    return digest.hexdigest()


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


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


def ler_linhas_origem(
    caminho: Path,
    encoding: str,
    delimitador: str,
) -> dict[int, str]:
    hashes = {}

    with caminho.open(
        "r",
        encoding=encoding,
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=delimitador,
        )

        encontrou_header = False
        numero_logico = 1

        for row in reader:
            if not any(
                limpar(valor)
                for valor in row
            ):
                continue

            if not encontrou_header:
                encontrou_header = True
                continue

            numero_logico += 1

            linha_json = json.dumps(
                [
                    str(valor)
                    for valor in row
                ],
                ensure_ascii=False,
                separators=(",", ":"),
            )

            hashes[
                numero_logico
            ] = hash_texto(
                linha_json
            )

    return hashes


def remover_marcador_terminal(
    valor: str | None,
) -> tuple[str, bool]:
    original = limpar(valor)
    texto = original

    if not texto:
        return "", False

    alterado = False

    padroes = [
        rf"\s*[{MARCADORES_SOBRESCRITOS}]+$",
        r"\s*\(\d+\)$",
        r"\s*\[\d+\]$",
        r"\s*[*†‡]+$",
        r"(?<=[A-Za-zÀ-ÿ])\d+$",
    ]

    while True:
        anterior = texto

        for padrao in padroes:
            texto = re.sub(
                padrao,
                "",
                texto,
            ).strip()

        if texto == anterior:
            break

        alterado = True

    return texto, alterado


def chave_alternativa(
    row: dict[str, str],
) -> tuple[str, list[dict[str, str]]]:
    serie = row[
        "id_serie_semantica"
    ]

    componentes_auditados = []

    def limpar_componente(
        nome: str,
        valor: str,
    ) -> str:
        sem_marcador, alterado = (
            remover_marcador_terminal(
                valor
            )
        )

        if alterado:
            componentes_auditados.append({
                "componente": nome,
                "valor_original": valor,
                "valor_sem_marcador": (
                    sem_marcador
                ),
            })

        return normalizar_texto(
            sem_marcador
        )

    if serie == SERIE_086:
        componentes = [
            limpar_componente(
                "campo",
                row[
                    "dimensao_1_valor_original"
                ],
            ),
            normalizar_texto(
                row["ano_observacao"]
            ),
            row["medida_codigo"],
        ]

    elif serie == SERIE_099:
        componentes = [
            limpar_componente(
                "produto_obtido",
                row[
                    "dimensao_1_valor_original"
                ],
            ),
            limpar_componente(
                "tipo_produto_obtido",
                row[
                    "dimensao_2_valor_original"
                ],
            ),
            normalizar_texto(
                row["ano_observacao"]
            ),
            row["medida_codigo"],
        ]

    elif serie == SERIE_090:
        componentes = [
            limpar_componente(
                "origem",
                row["origem_original"],
            ),
            limpar_componente(
                "refinaria_uf",
                row[
                    "refinaria_uf_original"
                ],
            ),
            row["medida_codigo"],
        ]

    else:
        componentes = [
            limpar_componente(
                "campo",
                row["campo_original"],
            ),
            limpar_componente(
                "estado",
                row["estado_original"],
            ),
            limpar_componente(
                "empresa_participante",
                row[
                    "empresa_participante_original"
                ],
            ),
        ]

    return (
        hash_texto(
            "||".join(componentes)
        ),
        componentes_auditados,
    )


def payload_versionamento(
    row: dict[str, str],
) -> str:
    serie = row[
        "id_serie_semantica"
    ]

    if serie == SERIE_002:
        valores = [
            row[
                "bacia_sedimentar_normalizada"
            ],
            row[
                "localizacao_terra_mar_normalizada"
            ],
            row[
                "percentual_participacao_numerico"
            ],
        ]

    else:
        valores = [
            row.get(
                "valor_numerico",
                "",
            ),
            row.get(
                "unidade_medida_canonica",
                "",
            ),
        ]

    return "||".join(valores)


def validar_versionamento(
    historico: list[dict[str, str]],
    corrente: list[dict[str, str]],
) -> list[dict[str, str]]:
    saida = []

    for serie in SERIES:
        hist_serie = [
            row
            for row in historico
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        atual_serie = [
            row
            for row in corrente
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        grupos: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        for row in hist_serie:
            grupos[
                row["chave_negocio_hash"]
            ].append(row)

        versoes_esperadas = set()
        chaves_multiplas = 0
        republicacoes = 0
        revisoes = 0
        max_edicoes = 0

        for rows in grupos.values():
            maior_ano = max(
                inteiro(
                    row["ano_edicao"]
                )
                for row in rows
            )

            rows_maior_ano = [
                row
                for row in rows
                if inteiro(
                    row["ano_edicao"]
                )
                == maior_ano
            ]

            versoes_esperadas.update(
                row["chave_versao_hash"]
                for row in rows_maior_ano
            )

            anos = {
                row["ano_edicao"]
                for row in rows
            }

            max_edicoes = max(
                max_edicoes,
                len(anos),
            )

            if len(anos) <= 1:
                continue

            chaves_multiplas += 1

            payloads = {
                payload_versionamento(
                    row
                )
                for row in rows
            }

            if len(payloads) == 1:
                republicacoes += 1
            else:
                revisoes += 1

        versoes_atuais = {
            row["chave_versao_hash"]
            for row in atual_serie
        }

        chaves_atuais = [
            row["chave_negocio_hash"]
            for row in atual_serie
        ]

        duplicidades_corrente = sum(
            quantidade - 1
            for quantidade
            in Counter(
                chaves_atuais
            ).values()
            if quantidade > 1
        )

        saida.append({
            "id_serie_semantica": serie,
            "qtd_registros_historicos": str(
                len(hist_serie)
            ),
            "qtd_chaves_negocio": str(
                len(grupos)
            ),
            "qtd_registros_correntes_esperados": str(
                len(versoes_esperadas)
            ),
            "qtd_registros_correntes_encontrados": str(
                len(atual_serie)
            ),
            "qtd_versoes_correntes_ausentes": str(
                len(
                    versoes_esperadas
                    - versoes_atuais
                )
            ),
            "qtd_versoes_correntes_excedentes": str(
                len(
                    versoes_atuais
                    - versoes_esperadas
                )
            ),
            "qtd_duplicidades_corrente": str(
                duplicidades_corrente
            ),
            "qtd_chaves_multiplas_edicoes": str(
                chaves_multiplas
            ),
            "qtd_republicacoes_sem_alteracao": str(
                republicacoes
            ),
            "qtd_revisoes": str(
                revisoes
            ),
            "max_edicoes_por_chave": str(
                max_edicoes
            ),
            "fl_corrente_derivada_corretamente": (
                "1"
                if (
                    versoes_esperadas
                    == versoes_atuais
                    and duplicidades_corrente
                    == 0
                )
                else "0"
            ),
        })

    return saida


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_RESUMO_MATERIALIZACAO,
        ARQ_INVENTARIO,
        ARQ_OBS_HIST,
        ARQ_OBS_ATUAL,
        ARQ_SNAPSHOT_HIST,
        ARQ_SNAPSHOT_ATUAL,
        ARQ_CADASTRO_HIST,
        ARQ_CADASTRO_ATUAL,
        ARQ_MANIFESTO,
        ARQ_HASHES,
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

    resumo_materializacao = ler_csv(
        ARQ_RESUMO_MATERIALIZACAO
    )

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    observacoes_hist = ler_csv(
        ARQ_OBS_HIST
    )

    observacoes_atual = ler_csv(
        ARQ_OBS_ATUAL
    )

    snapshots_hist = ler_csv(
        ARQ_SNAPSHOT_HIST
    )

    snapshots_atual = ler_csv(
        ARQ_SNAPSHOT_ATUAL
    )

    cadastros_hist = ler_csv(
        ARQ_CADASTRO_HIST
    )

    cadastros_atual = ler_csv(
        ARQ_CADASTRO_ATUAL
    )

    manifesto = ler_csv(
        ARQ_MANIFESTO
    )

    todos_historicos = (
        observacoes_hist
        + snapshots_hist
        + cadastros_hist
    )

    todos_correntes = (
        observacoes_atual
        + snapshots_atual
        + cadastros_atual
    )

    erros: list[str] = []

    status_materializacao = (
        limpar(
            resumo_materializacao[0].get(
                "status"
            )
        )
        if resumo_materializacao
        else ""
    )

    if (
        status_materializacao
        != STATUS_MATERIALIZACAO_ESPERADO
    ):
        erros.append(
            "materializacao_nao_aprovada:"
            + status_materializacao
        )

    # ---------------------------------------------------------------
    # Integridade dos hashes do diretório versionado
    # ---------------------------------------------------------------

    linhas_hash = [
        linha.strip()
        for linha
        in ARQ_HASHES.read_text(
            encoding="utf-8"
        ).splitlines()
        if linha.strip()
    ]

    hashes_saida_invalidos = 0

    for linha in linhas_hash:
        partes = linha.split(
            "  ",
            1,
        )

        if len(partes) != 2:
            hashes_saida_invalidos += 1
            continue

        sha_esperado, nome = partes

        caminho = (
            MATERIALIZADO_DIR
            / nome
        )

        if (
            not caminho.exists()
            or hash_arquivo(caminho)
            != sha_esperado
        ):
            hashes_saida_invalidos += 1

    # ---------------------------------------------------------------
    # Linhagem e integridade das entradas
    # ---------------------------------------------------------------

    inventario_por_arquivo = {
        limpar(
            row.get(
                "arquivo_relativo"
            )
        ): row
        for row in inventario
    }

    entradas_manifesto = [
        row
        for row in manifesto
        if limpar(
            row.get(
                "tipo_artefato"
            )
        )
        == "entrada"
    ]

    hashes_linhas_por_arquivo = {}
    hashes_entrada_invalidos = 0
    arquivos_origem_ausentes = 0

    for entrada in entradas_manifesto:
        arquivo_relativo = limpar(
            entrada.get("arquivo")
        )

        caminho = (
            DATASET_DIR
            / arquivo_relativo
        )

        row_inventario = (
            inventario_por_arquivo.get(
                arquivo_relativo
            )
        )

        if (
            not caminho.exists()
            or row_inventario is None
        ):
            arquivos_origem_ausentes += 1
            continue

        if (
            hash_arquivo(caminho)
            != limpar(
                entrada.get("sha256")
            )
        ):
            hashes_entrada_invalidos += 1

        encoding = (
            limpar(
                row_inventario.get(
                    "encoding"
                )
            )
            or "utf-8-sig"
        )

        delimitador = delimitador_real(
            row_inventario.get(
                "delimitador"
            )
        )

        hashes_linhas_por_arquivo[
            arquivo_relativo
        ] = ler_linhas_origem(
            caminho,
            encoding,
            delimitador,
        )

    linhagem_por_serie = defaultdict(
        lambda: {
            "registros": 0,
            "linhas_encontradas": 0,
            "hashes_conferentes": 0,
            "hashes_divergentes": 0,
            "linhas_ausentes": 0,
        }
    )

    for row in todos_historicos:
        serie = row[
            "id_serie_semantica"
        ]

        arquivo_relativo = row[
            "arquivo_relativo"
        ]

        linha_origem = inteiro(
            row["linha_origem"]
        )

        esperado = row[
            "hash_linha_origem"
        ]

        encontrado = (
            hashes_linhas_por_arquivo
            .get(
                arquivo_relativo,
                {},
            )
            .get(
                linha_origem
            )
        )

        dados = linhagem_por_serie[
            serie
        ]

        dados["registros"] += 1

        if encontrado is None:
            dados[
                "linhas_ausentes"
            ] += 1

        else:
            dados[
                "linhas_encontradas"
            ] += 1

            if encontrado == esperado:
                dados[
                    "hashes_conferentes"
                ] += 1
            else:
                dados[
                    "hashes_divergentes"
                ] += 1

    validacao_linhagem = []

    for serie in SERIES:
        dados = linhagem_por_serie[
            serie
        ]

        validacao_linhagem.append({
            "id_serie_semantica": serie,
            "qtd_registros_materializados": str(
                dados["registros"]
            ),
            "qtd_linhas_origem_encontradas": str(
                dados[
                    "linhas_encontradas"
                ]
            ),
            "qtd_hashes_linha_conferentes": str(
                dados[
                    "hashes_conferentes"
                ]
            ),
            "qtd_hashes_linha_divergentes": str(
                dados[
                    "hashes_divergentes"
                ]
            ),
            "qtd_linhas_origem_ausentes": str(
                dados[
                    "linhas_ausentes"
                ]
            ),
            "status_linhagem": (
                "validada"
                if (
                    dados[
                        "hashes_divergentes"
                    ]
                    == 0
                    and dados[
                        "linhas_ausentes"
                    ]
                    == 0
                    and dados[
                        "registros"
                    ]
                    == dados[
                        "hashes_conferentes"
                    ]
                )
                else "revisar"
            ),
        })

    # ---------------------------------------------------------------
    # Conteúdo, conversões numéricas e unidades
    # ---------------------------------------------------------------

    validacao_conteudo = []

    for serie in SERIES:
        if serie in {
            SERIE_086,
            SERIE_099,
        }:
            rows = [
                row
                for row in observacoes_hist
                if row[
                    "id_serie_semantica"
                ]
                == serie
            ]

            campo_original = (
                "valor_original"
            )

            campo_numerico = (
                "valor_numerico"
            )

            campo_unidade = (
                "unidade_medida_canonica"
            )

        elif serie == SERIE_090:
            rows = snapshots_hist

            campo_original = (
                "valor_original"
            )

            campo_numerico = (
                "valor_numerico"
            )

            campo_unidade = (
                "unidade_medida_canonica"
            )

        else:
            rows = cadastros_hist

            campo_original = (
                "percentual_participacao_original"
            )

            campo_numerico = (
                "percentual_participacao_numerico"
            )

            campo_unidade = (
                "unidade_medida"
            )

        numericos_validos = 0
        ausencias_reconhecidas = 0
        falhas_inesperadas = 0
        fora_intervalo = 0
        unidades = Counter()
        exemplos_falhas = []

        for row in rows:
            original = limpar(
                row.get(
                    campo_original
                )
            )

            numerico_texto = limpar(
                row.get(
                    campo_numerico
                )
            )

            unidade = limpar(
                row.get(
                    campo_unidade
                )
            )

            unidades[unidade] += 1

            if numerico_texto:
                numericos_validos += 1

                numero = decimal_ou_none(
                    numerico_texto
                )

                if (
                    serie == SERIE_002
                    and numero is not None
                    and (
                        numero < 0
                        or numero > 100
                    )
                ):
                    fora_intervalo += 1

            elif valor_ausencia_reconhecida(
                original
            ):
                ausencias_reconhecidas += 1

            else:
                falhas_inesperadas += 1

                if len(
                    exemplos_falhas
                ) < 20:
                    exemplos_falhas.append(
                        original
                    )

        if serie == SERIE_099:
            status_unidade = (
                "validada"
                if (
                    unidades.get(
                        "",
                        0,
                    )
                    == 0
                    and set(
                        unidades
                    )
                    <= {
                        "m3",
                        "t",
                    }
                )
                else "revisar"
            )

        elif serie == SERIE_002:
            status_unidade = (
                "validada_percentual"
                if (
                    set(unidades)
                    == {
                        "percentual"
                    }
                )
                else "revisar"
            )

        else:
            status_unidade = (
                "pendente_documentacao_da_fonte"
                if (
                    set(unidades)
                    <= {
                        "",
                    }
                )
                else "unidade_identificada"
            )

        validacao_conteudo.append({
            "id_serie_semantica": serie,
            "qtd_registros_historicos": str(
                len(rows)
            ),
            "qtd_valores_numericos_validos": str(
                numericos_validos
            ),
            "qtd_ausencias_reconhecidas": str(
                ausencias_reconhecidas
            ),
            "qtd_falhas_conversao_inesperadas": str(
                falhas_inesperadas
            ),
            "qtd_valores_fora_intervalo": str(
                fora_intervalo
            ),
            "unidades_json": json.dumps(
                dict(
                    sorted(
                        unidades.items()
                    )
                ),
                ensure_ascii=False,
            ),
            "status_unidade": (
                status_unidade
            ),
            "exemplos_falhas_json": (
                json.dumps(
                    exemplos_falhas,
                    ensure_ascii=False,
                )
            ),
            "status_conteudo": (
                "validado"
                if (
                    falhas_inesperadas == 0
                    and fora_intervalo == 0
                )
                else "revisar"
            ),
        })

    # ---------------------------------------------------------------
    # Versionamento
    # ---------------------------------------------------------------

    validacao_versionamento = (
        validar_versionamento(
            todos_historicos,
            todos_correntes,
        )
    )

    # ---------------------------------------------------------------
    # Auditoria de marcadores nas chaves
    # ---------------------------------------------------------------

    auditoria_marcadores = []

    for serie in SERIES:
        rows = [
            row
            for row in todos_historicos
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        registros_com_marcador = set()
        valores_marcados = Counter()
        componentes_marcados = Counter()

        chaves_alt_por_edicao: dict[
            tuple[str, str],
            set[str],
        ] = defaultdict(set)

        chaves_alt_global: dict[
            str,
            set[str],
        ] = defaultdict(set)

        chaves_originais = set()
        chaves_alternativas = set()

        for indice, row in enumerate(
            rows
        ):
            (
                chave_alt,
                componentes,
            ) = chave_alternativa(row)

            chave_original = row[
                "chave_negocio_hash"
            ]

            chaves_originais.add(
                chave_original
            )

            chaves_alternativas.add(
                chave_alt
            )

            chaves_alt_por_edicao[
                (
                    row["ano_edicao"],
                    chave_alt,
                )
            ].add(
                chave_original
            )

            chaves_alt_global[
                chave_alt
            ].add(
                chave_original
            )

            if componentes:
                registros_com_marcador.add(
                    indice
                )

            for componente in componentes:
                nome = componente[
                    "componente"
                ]

                original = componente[
                    "valor_original"
                ]

                sem_marcador = componente[
                    "valor_sem_marcador"
                ]

                componentes_marcados[
                    nome
                ] += 1

                valores_marcados[
                    (
                        nome,
                        original,
                        sem_marcador,
                    )
                ] += 1

        colisoes_intra_edicao = sum(
            1
            for originais
            in chaves_alt_por_edicao.values()
            if len(originais) > 1
        )

        fusoes_inter_edicoes = sum(
            1
            for originais
            in chaves_alt_global.values()
            if len(originais) > 1
        )

        exemplos = [
            {
                "componente": chave[0],
                "valor_original": chave[1],
                "valor_sem_marcador": chave[2],
                "quantidade": quantidade,
            }
            for chave, quantidade
            in valores_marcados.most_common(
                30
            )
        ]

        auditoria_marcadores.append({
            "id_serie_semantica": serie,
            "qtd_registros_historicos": str(
                len(rows)
            ),
            "qtd_registros_com_marcador_terminal_candidato": str(
                len(
                    registros_com_marcador
                )
            ),
            "qtd_valores_distintos_com_marcador": str(
                len(valores_marcados)
            ),
            "componentes_afetados_json": (
                json.dumps(
                    dict(
                        sorted(
                            componentes_marcados.items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "qtd_chaves_originais": str(
                len(chaves_originais)
            ),
            "qtd_chaves_alternativas": str(
                len(chaves_alternativas)
            ),
            "qtd_colisoes_intra_edicao": str(
                colisoes_intra_edicao
            ),
            "qtd_fusoes_potenciais_entre_edicoes": str(
                fusoes_inter_edicoes
            ),
            "exemplos_json": json.dumps(
                exemplos,
                ensure_ascii=False,
            ),
            "interpretacao": (
                "evidencia_para_curadoria_nao_aplicada"
            ),
            "status_auditoria": (
                "revisar_marcadores"
                if valores_marcados
                else "nenhum_marcador_detectado"
            ),
        })

    # ---------------------------------------------------------------
    # Auditoria integral das revisões da série 002
    # ---------------------------------------------------------------

    grupos_002: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in cadastros_hist:
        grupos_002[
            row["chave_negocio_hash"]
        ].append(row)

    revisoes_002 = []

    for chave_hash, rows in sorted(
        grupos_002.items()
    ):
        anos = sorted(
            {
                row["ano_edicao"]
                for row in rows
            },
            key=inteiro,
        )

        if len(anos) <= 1:
            continue

        payloads = {
            payload_versionamento(
                row
            )
            for row in rows
        }

        classificacao = (
            "republicacao_sem_alteracao"
            if len(payloads) == 1
            else "revisao_cadastral"
        )

        rows_ordenadas = sorted(
            rows,
            key=lambda row: (
                inteiro(
                    row["ano_edicao"]
                ),
                inteiro(
                    row["linha_origem"]
                ),
            ),
        )

        row_inicial = rows_ordenadas[0]
        row_final = rows_ordenadas[-1]

        historico_json = [
            {
                "ano_edicao": row[
                    "ano_edicao"
                ],
                "bacia_sedimentar": row[
                    "bacia_sedimentar_original"
                ],
                "localizacao_terra_mar": row[
                    "localizacao_terra_mar_original"
                ],
                "percentual_participacao": row[
                    "percentual_participacao_original"
                ],
                "papel_empresa_fonte": row[
                    "papel_empresa_fonte"
                ],
            }
            for row in rows_ordenadas
        ]

        revisoes_002.append({
            "chave_negocio_hash": (
                chave_hash
            ),
            "campo_original": (
                row_final[
                    "campo_original"
                ]
            ),
            "estado_original": (
                row_final[
                    "estado_original"
                ]
            ),
            "empresa_participante_original": (
                row_final[
                    "empresa_participante_original"
                ]
            ),
            "anos_edicao": "|".join(
                anos
            ),
            "qtd_edicoes": str(
                len(anos)
            ),
            "qtd_payloads_distintos": str(
                len(payloads)
            ),
            "classificacao": (
                classificacao
            ),
            "ano_inicial": (
                row_inicial[
                    "ano_edicao"
                ]
            ),
            "ano_corrente": (
                row_final[
                    "ano_edicao"
                ]
            ),
            "historico_json": (
                json.dumps(
                    historico_json,
                    ensure_ascii=False,
                )
            ),
        })

    # ---------------------------------------------------------------
    # Escrita
    # ---------------------------------------------------------------

    campos_conteudo = [
        "id_serie_semantica",
        "qtd_registros_historicos",
        "qtd_valores_numericos_validos",
        "qtd_ausencias_reconhecidas",
        "qtd_falhas_conversao_inesperadas",
        "qtd_valores_fora_intervalo",
        "unidades_json",
        "status_unidade",
        "exemplos_falhas_json",
        "status_conteudo",
    ]

    campos_linhagem = [
        "id_serie_semantica",
        "qtd_registros_materializados",
        "qtd_linhas_origem_encontradas",
        "qtd_hashes_linha_conferentes",
        "qtd_hashes_linha_divergentes",
        "qtd_linhas_origem_ausentes",
        "status_linhagem",
    ]

    campos_versionamento = [
        "id_serie_semantica",
        "qtd_registros_historicos",
        "qtd_chaves_negocio",
        "qtd_registros_correntes_esperados",
        "qtd_registros_correntes_encontrados",
        "qtd_versoes_correntes_ausentes",
        "qtd_versoes_correntes_excedentes",
        "qtd_duplicidades_corrente",
        "qtd_chaves_multiplas_edicoes",
        "qtd_republicacoes_sem_alteracao",
        "qtd_revisoes",
        "max_edicoes_por_chave",
        "fl_corrente_derivada_corretamente",
    ]

    campos_marcadores = [
        "id_serie_semantica",
        "qtd_registros_historicos",
        "qtd_registros_com_marcador_terminal_candidato",
        "qtd_valores_distintos_com_marcador",
        "componentes_afetados_json",
        "qtd_chaves_originais",
        "qtd_chaves_alternativas",
        "qtd_colisoes_intra_edicao",
        "qtd_fusoes_potenciais_entre_edicoes",
        "exemplos_json",
        "interpretacao",
        "status_auditoria",
    ]

    campos_revisoes_002 = [
        "chave_negocio_hash",
        "campo_original",
        "estado_original",
        "empresa_participante_original",
        "anos_edicao",
        "qtd_edicoes",
        "qtd_payloads_distintos",
        "classificacao",
        "ano_inicial",
        "ano_corrente",
        "historico_json",
    ]

    escrever_csv_atomico(
        ARQ_VALIDACAO_CONTEUDO,
        validacao_conteudo,
        campos_conteudo,
    )

    escrever_csv_atomico(
        ARQ_VALIDACAO_LINHAGEM,
        validacao_linhagem,
        campos_linhagem,
    )

    escrever_csv_atomico(
        ARQ_VALIDACAO_VERSIONAMENTO,
        validacao_versionamento,
        campos_versionamento,
    )

    escrever_csv_atomico(
        ARQ_AUDITORIA_MARCADORES,
        auditoria_marcadores,
        campos_marcadores,
    )

    escrever_csv_atomico(
        ARQ_REVISOES_002,
        revisoes_002,
        campos_revisoes_002,
    )

    # ---------------------------------------------------------------
    # QA e resumo
    # ---------------------------------------------------------------

    contagens_historicas = Counter(
        row[
            "id_serie_semantica"
        ]
        for row in todos_historicos
    )

    total_falhas_numericas = sum(
        inteiro(
            row[
                "qtd_falhas_conversao_inesperadas"
            ]
        )
        for row in validacao_conteudo
    )

    total_fora_intervalo = sum(
        inteiro(
            row[
                "qtd_valores_fora_intervalo"
            ]
        )
        for row in validacao_conteudo
    )

    total_hashes_linha_divergentes = sum(
        inteiro(
            row[
                "qtd_hashes_linha_divergentes"
            ]
        )
        for row in validacao_linhagem
    )

    total_linhas_origem_ausentes = sum(
        inteiro(
            row[
                "qtd_linhas_origem_ausentes"
            ]
        )
        for row in validacao_linhagem
    )

    versionamento_ok = all(
        row[
            "fl_corrente_derivada_corretamente"
        ]
        == "1"
        for row in validacao_versionamento
    )

    versionamento_002 = next(
        row
        for row in validacao_versionamento
        if row[
            "id_serie_semantica"
        ]
        == SERIE_002
    )

    unidades_099_ok = any(
        row[
            "id_serie_semantica"
        ]
        == SERIE_099
        and row[
            "status_unidade"
        ]
        == "validada"
        for row in validacao_conteudo
    )

    marcadores_detectados = sum(
        inteiro(
            row[
                "qtd_registros_com_marcador_terminal_candidato"
            ]
        )
        for row in auditoria_marcadores
    )

    colisoes_marcadores = sum(
        inteiro(
            row[
                "qtd_colisoes_intra_edicao"
            ]
        )
        for row in auditoria_marcadores
    )

    criterios = {
        "materializacao_controlada_aprovada": (
            status_materializacao
            == STATUS_MATERIALIZACAO_ESPERADO
        ),
        "2848_registros_historicos": (
            len(todos_historicos)
            == 2848
        ),
        "1169_registros_correntes": (
            len(todos_correntes)
            == 1169
        ),
        "contagens_por_serie_confirmadas": (
            all(
                contagens_historicas[
                    serie
                ]
                == quantidade
                for serie, quantidade
                in CONTAGENS_HISTORICAS_ESPERADAS.items()
            )
        ),
        "20_entradas_no_manifesto": (
            len(entradas_manifesto)
            == 20
        ),
        "zero_arquivos_origem_ausentes": (
            arquivos_origem_ausentes == 0
        ),
        "zero_hashes_entrada_divergentes": (
            hashes_entrada_invalidos == 0
        ),
        "8_hashes_saida_conferentes": (
            len(linhas_hash) == 8
            and hashes_saida_invalidos == 0
        ),
        "zero_hashes_linha_divergentes": (
            total_hashes_linha_divergentes
            == 0
        ),
        "zero_linhas_origem_ausentes": (
            total_linhas_origem_ausentes
            == 0
        ),
        "zero_falhas_numericas_inesperadas": (
            total_falhas_numericas == 0
        ),
        "zero_percentuais_fora_intervalo": (
            total_fora_intervalo == 0
        ),
        "unidades_099_validadas": (
            unidades_099_ok
        ),
        "camadas_correntes_derivadas_corretamente": (
            versionamento_ok
        ),
        "166_chaves_002_multiplas_edicoes": (
            versionamento_002[
                "qtd_chaves_multiplas_edicoes"
            ]
            == "166"
        ),
        "24_republicacoes_002_sem_alteracao": (
            versionamento_002[
                "qtd_republicacoes_sem_alteracao"
            ]
            == "24"
        ),
        "142_revisoes_cadastrais_002": (
            versionamento_002[
                "qtd_revisoes"
            ]
            == "142"
        ),
        "166_auditorias_002_geradas": (
            len(revisoes_002) == 166
        ),
        "auditoria_de_marcadores_gerada": (
            len(auditoria_marcadores)
            == 4
        ),
        "nenhum_arquivo_materializado_alterado": (
            hashes_saida_invalidos == 0
        ),
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_VALIDACAO_DE_CONTEUDO_DOS_PILOTOS_"
        "PARA_CURADORIA_FINAL_DA_NORMALIZACAO_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_VALIDACAO_DE_CONTEUDO_PILOTOS_SECAO_02"
    )

    resumo = [{
        "versao_materializacao": (
            VERSAO
        ),
        "qtd_registros_historicos": str(
            len(todos_historicos)
        ),
        "qtd_registros_correntes": str(
            len(todos_correntes)
        ),
        "qtd_arquivos_origem": str(
            len(entradas_manifesto)
        ),
        "qtd_hashes_saida": str(
            len(linhas_hash)
        ),
        "qtd_hashes_saida_invalidos": str(
            hashes_saida_invalidos
        ),
        "qtd_hashes_entrada_invalidos": str(
            hashes_entrada_invalidos
        ),
        "qtd_hashes_linha_divergentes": str(
            total_hashes_linha_divergentes
        ),
        "qtd_linhas_origem_ausentes": str(
            total_linhas_origem_ausentes
        ),
        "qtd_falhas_numericas_inesperadas": str(
            total_falhas_numericas
        ),
        "qtd_percentuais_fora_intervalo": str(
            total_fora_intervalo
        ),
        "qtd_registros_com_marcadores_candidatos": str(
            marcadores_detectados
        ),
        "qtd_colisoes_intra_edicao_apos_remocao_candidata": str(
            colisoes_marcadores
        ),
        "qtd_revisoes_auditadas_serie_002": str(
            len(revisoes_002)
        ),
        "qtd_erros": str(
            len(erros)
        ),
        "status": status,
    }]

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        list(
            resumo[0].keys()
        ),
    )

    linhas_qa = [
        "# Validação de Conteúdo dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão validada: `{VERSAO}`",
        "",
        f"Status: **{status}**",
        "",
        "## Integridade e linhagem",
        "",
        (
            f"- Registros históricos: "
            f"{len(todos_historicos)}"
        ),
        (
            f"- Registros correntes: "
            f"{len(todos_correntes)}"
        ),
        (
            f"- Arquivos de origem: "
            f"{len(entradas_manifesto)}"
        ),
        (
            f"- Hashes de saída inválidos: "
            f"{hashes_saida_invalidos}"
        ),
        (
            f"- Hashes de entrada divergentes: "
            f"{hashes_entrada_invalidos}"
        ),
        (
            f"- Hashes de linha divergentes: "
            f"{total_hashes_linha_divergentes}"
        ),
        (
            f"- Linhas de origem ausentes: "
            f"{total_linhas_origem_ausentes}"
        ),
        "",
        "## Conteúdo",
        "",
        (
            f"- Falhas numéricas inesperadas: "
            f"{total_falhas_numericas}"
        ),
        (
            f"- Percentuais fora de 0 a 100: "
            f"{total_fora_intervalo}"
        ),
        (
            f"- Unidades da série 099 validadas: "
            f"{'SIM' if unidades_099_ok else 'NÃO'}"
        ),
        "",
        "## Versionamento",
        "",
    ]

    for row in validacao_versionamento:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Chaves de negócio: "
                f"{row['qtd_chaves_negocio']}"
            ),
            (
                f"- Correntes esperadas/encontradas: "
                f"{row['qtd_registros_correntes_esperados']}/"
                f"{row['qtd_registros_correntes_encontrados']}"
            ),
            (
                f"- Chaves em múltiplas edições: "
                f"{row['qtd_chaves_multiplas_edicoes']}"
            ),
            (
                f"- Republicações sem alteração: "
                f"{row['qtd_republicacoes_sem_alteracao']}"
            ),
            (
                f"- Revisões: "
                f"{row['qtd_revisoes']}"
            ),
            (
                f"- Corrente correta: "
                f"{row['fl_corrente_derivada_corretamente']}"
            ),
            "",
        ])

    linhas_qa.extend([
        "## Auditoria de marcadores terminais",
        "",
        (
            f"- Registros com marcador candidato: "
            f"{marcadores_detectados}"
        ),
        (
            "- Colisões dentro da mesma edição após "
            f"remoção simulada: {colisoes_marcadores}"
        ),
        (
            "Nenhum marcador foi removido nesta etapa. "
            "O resultado será submetido à curadoria."
        ),
        "",
    ])

    for row in auditoria_marcadores:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Registros afetados: "
                f"{row['qtd_registros_com_marcador_terminal_candidato']}"
            ),
            (
                f"- Valores distintos afetados: "
                f"{row['qtd_valores_distintos_com_marcador']}"
            ),
            (
                f"- Componentes: "
                f"{row['componentes_afetados_json']}"
            ),
            (
                f"- Colisões intraedição: "
                f"{row['qtd_colisoes_intra_edicao']}"
            ),
            (
                f"- Fusões potenciais entre edições: "
                f"{row['qtd_fusoes_potenciais_entre_edicoes']}"
            ),
            "",
        ])

    linhas_qa.extend([
        "## Critérios",
        "",
    ])

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros técnicos",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:200]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas_qa),
    )

    relatorio = [
        "BLOCO 02H-F-G — VALIDAÇÃO DE CONTEÚDO DOS PILOTOS",
        "=" * 112,
        f"Data UTC: {agora_utc()}",
        f"Versão: {VERSAO}",
        f"Status: {status}",
        "",
        f"Histórico: {len(todos_historicos)}",
        f"Corrente: {len(todos_correntes)}",
        f"Falhas numéricas: {total_falhas_numericas}",
        f"Percentuais fora do intervalo: {total_fora_intervalo}",
        f"Hashes de linha divergentes: {total_hashes_linha_divergentes}",
        f"Linhas de origem ausentes: {total_linhas_origem_ausentes}",
        f"Marcadores candidatos: {marcadores_detectados}",
        f"Colisões intraedição simuladas: {colisoes_marcadores}",
        f"Auditorias da série 002: {len(revisoes_002)}",
        f"Erros: {len(erros)}",
        "",
        "VERSIONAMENTO",
        "=" * 112,
    ]

    for row in validacao_versionamento:
        relatorio.append(
            " | ".join([
                row[
                    "id_serie_semantica"
                ],
                (
                    "historico="
                    + row[
                        "qtd_registros_historicos"
                    ]
                ),
                (
                    "chaves="
                    + row[
                        "qtd_chaves_negocio"
                    ]
                ),
                (
                    "corrente="
                    + row[
                        "qtd_registros_correntes_encontrados"
                    ]
                ),
                (
                    "multiplas="
                    + row[
                        "qtd_chaves_multiplas_edicoes"
                    ]
                ),
                (
                    "iguais="
                    + row[
                        "qtd_republicacoes_sem_alteracao"
                    ]
                ),
                (
                    "revisoes="
                    + row[
                        "qtd_revisoes"
                    ]
                ),
                (
                    "ok="
                    + row[
                        "fl_corrente_derivada_corretamente"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "AUDITORIA DE MARCADORES",
        "=" * 112,
    ])

    for row in auditoria_marcadores:
        relatorio.extend([
            "",
            row[
                "id_serie_semantica"
            ],
            (
                "  registros afetados="
                + row[
                    "qtd_registros_com_marcador_terminal_candidato"
                ]
            ),
            (
                "  componentes="
                + row[
                    "componentes_afetados_json"
                ]
            ),
            (
                "  colisões intraedição="
                + row[
                    "qtd_colisoes_intra_edicao"
                ]
            ),
            (
                "  fusões entre edições="
                + row[
                    "qtd_fusoes_potenciais_entre_edicoes"
                ]
            ),
            (
                "  exemplos="
                + row[
                    "exemplos_json"
                ]
            ),
        ])

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 112,
        ])

        relatorio.extend(erros)

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(relatorio)
        + "\n",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"versao={VERSAO} | "
            f"historico={len(todos_historicos)} | "
            f"corrente={len(todos_correntes)} | "
            f"falhas_numericas={total_falhas_numericas} | "
            f"hashes_linha_divergentes="
            f"{total_hashes_linha_divergentes} | "
            f"marcadores={marcadores_detectados} | "
            f"colisoes={colisoes_marcadores} | "
            f"revisoes002={len(revisoes_002)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Validacao de conteudo processada."
    )
    print(
        f"[OK] Historico: "
        f"{len(todos_historicos)}"
    )
    print(
        f"[OK] Corrente: "
        f"{len(todos_correntes)}"
    )
    print(
        f"[OK] Falhas numericas: "
        f"{total_falhas_numericas}"
    )
    print(
        f"[OK] Percentuais fora do intervalo: "
        f"{total_fora_intervalo}"
    )
    print(
        f"[OK] Hashes de linha divergentes: "
        f"{total_hashes_linha_divergentes}"
    )
    print(
        f"[OK] Linhas de origem ausentes: "
        f"{total_linhas_origem_ausentes}"
    )
    print(
        f"[OK] Marcadores candidatos: "
        f"{marcadores_detectados}"
    )
    print(
        f"[OK] Colisoes intraedicao simuladas: "
        f"{colisoes_marcadores}"
    )
    print(
        f"[OK] Auditorias serie 002: "
        f"{len(revisoes_002)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Conteudo: "
        f"{ARQ_VALIDACAO_CONTEUDO}"
    )
    print(
        f"[OK] Linhagem: "
        f"{ARQ_VALIDACAO_LINHAGEM}"
    )
    print(
        f"[OK] Versionamento: "
        f"{ARQ_VALIDACAO_VERSIONAMENTO}"
    )
    print(
        f"[OK] Marcadores: "
        f"{ARQ_AUDITORIA_MARCADORES}"
    )
    print(
        f"[OK] Revisoes 002: "
        f"{ARQ_REVISOES_002}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
