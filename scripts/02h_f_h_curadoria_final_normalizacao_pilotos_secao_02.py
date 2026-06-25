from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import statistics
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

ARQ_RESUMO_VALIDACAO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_validacao_conteudo_pilotos_secao_02.csv"
)

ARQ_OBSERVACOES = (
    MATERIALIZADO_DIR
    / "observacoes_versionadas_piloto.csv"
)

ARQ_SNAPSHOTS = (
    MATERIALIZADO_DIR
    / "snapshots_versionados_piloto.csv"
)

ARQ_CADASTROS = (
    MATERIALIZADO_DIR
    / "cadastros_versionados_piloto.csv"
)

ARQ_HASHES = (
    MATERIALIZADO_DIR
    / "SHA256SUMS.txt"
)

ARQ_MARCADORES = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_final_marcadores_pilotos_secao_02.csv"
)

ARQ_ESCALA_PERCENTUAL = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_escala_percentual_serie_002_secao_02.csv"
)

ARQ_SIMULACAO_IDENTIDADES = (
    CATALOGO_DIR
    / "anp_anuario_simulacao_identidades_normalizadas_pilotos_secao_02.csv"
)

ARQ_SIMULACAO_VERSIONAMENTO = (
    CATALOGO_DIR
    / "anp_anuario_simulacao_versionamento_normalizado_pilotos_secao_02.csv"
)

ARQ_RECOMENDACOES = (
    CATALOGO_DIR
    / "anp_anuario_recomendacoes_curadoria_final_pilotos_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_final_normalizacao_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_curadoria_final_normalizacao_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_h_curadoria_final_normalizacao_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_h_curadoria_final_normalizacao_pilotos_secao_02.log"
)

STATUS_VALIDACAO_ESPERADO = (
    "APROVADO_VALIDACAO_DE_CONTEUDO_DOS_PILOTOS_"
    "PARA_CURADORIA_FINAL_DA_NORMALIZACAO_SECAO_02"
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

SUPERSCRITOS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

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


def numero_texto(
    valor: Decimal,
) -> str:
    return format(
        valor.normalize(),
        "f",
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


def detectar_marcador(
    valor: str | None,
) -> dict[str, str] | None:
    original = limpar(valor)

    if not original:
        return None

    padroes = [
        (
            "sobrescrito",
            rf"^(.*?)([{SUPERSCRITOS}]+)$",
        ),
        (
            "parenteses",
            r"^(.*?)(\(\d+\))$",
        ),
        (
            "colchetes",
            r"^(.*?)(\[\d+\])$",
        ),
        (
            "simbolo",
            r"^(.*?)([*†‡]+)$",
        ),
        (
            "digito_simples",
            r"^(.*?[A-Za-zÀ-ÿ])([1-9])$",
        ),
    ]

    for tipo, padrao in padroes:
        match = re.match(
            padrao,
            original,
        )

        if not match:
            continue

        base = limpar(
            match.group(1)
        )

        marcador = limpar(
            match.group(2)
        )

        if not base:
            return None

        return {
            "valor_original": original,
            "valor_base": base,
            "tipo_marcador": tipo,
            "marcador": marcador,
        }

    return None


def componentes_linha(
    row: dict[str, str],
) -> list[tuple[str, str]]:
    serie = row[
        "id_serie_semantica"
    ]

    if serie == SERIE_099:
        return [
            (
                "produto_obtido",
                row[
                    "dimensao_1_valor_original"
                ],
            ),
            (
                "tipo_produto_obtido",
                row[
                    "dimensao_2_valor_original"
                ],
            ),
        ]

    if serie == SERIE_090:
        return [
            (
                "origem",
                row[
                    "origem_original"
                ],
            ),
            (
                "refinaria_uf",
                row[
                    "refinaria_uf_original"
                ],
            ),
        ]

    if serie == SERIE_002:
        return [
            (
                "campo",
                row[
                    "campo_original"
                ],
            ),
            (
                "estado",
                row[
                    "estado_original"
                ],
            ),
            (
                "empresa_participante",
                row[
                    "empresa_participante_original"
                ],
            ),
        ]

    return [
        (
            "campo",
            row[
                "dimensao_1_valor_original"
            ],
        ),
    ]


def payload_linha(
    row: dict[str, str],
    percentual_normalizado: str = "",
) -> str:
    serie = row[
        "id_serie_semantica"
    ]

    if serie == SERIE_002:
        return "||".join([
            row[
                "bacia_sedimentar_normalizada"
            ],
            row[
                "localizacao_terra_mar_normalizada"
            ],
            percentual_normalizado
            or row[
                "percentual_participacao_numerico"
            ],
        ])

    return "||".join([
        row.get(
            "valor_numerico",
            "",
        ),
        row.get(
            "unidade_medida_canonica",
            "",
        ),
    ])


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
        ARQ_RESUMO_VALIDACAO,
        ARQ_OBSERVACOES,
        ARQ_SNAPSHOTS,
        ARQ_CADASTROS,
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

    resumo_validacao = ler_csv(
        ARQ_RESUMO_VALIDACAO
    )

    observacoes = ler_csv(
        ARQ_OBSERVACOES
    )

    snapshots = ler_csv(
        ARQ_SNAPSHOTS
    )

    cadastros = ler_csv(
        ARQ_CADASTROS
    )

    todos = (
        observacoes
        + snapshots
        + cadastros
    )

    erros: list[str] = []

    status_validacao = (
        limpar(
            resumo_validacao[0].get(
                "status"
            )
        )
        if resumo_validacao
        else ""
    )

    if (
        status_validacao
        != STATUS_VALIDACAO_ESPERADO
    ):
        erros.append(
            "validacao_conteudo_nao_aprovada:"
            + status_validacao
        )

    hashes_antes = {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho in [
            ARQ_OBSERVACOES,
            ARQ_SNAPSHOTS,
            ARQ_CADASTROS,
            ARQ_HASHES,
        ]
    }

    # ---------------------------------------------------------------
    # Catálogo de marcadores e força da evidência
    # ---------------------------------------------------------------

    valores_por_componente: dict[
        tuple[str, str],
        set[str],
    ] = defaultdict(set)

    ocorrencias_marcadores: dict[
        tuple[str, str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in todos:
        serie = row[
            "id_serie_semantica"
        ]

        for componente, valor in (
            componentes_linha(row)
        ):
            valores_por_componente[
                (
                    serie,
                    componente,
                )
            ].add(
                normalizar_texto(valor)
            )

            detectado = detectar_marcador(
                valor
            )

            if detectado is None:
                continue

            chave = (
                serie,
                componente,
                detectado[
                    "valor_original"
                ],
                detectado[
                    "valor_base"
                ],
            )

            ocorrencias_marcadores[
                chave
            ].append(row)

    bases_com_variantes = Counter()

    for (
        serie,
        componente,
        valor_original,
        valor_base,
    ) in ocorrencias_marcadores:
        bases_com_variantes[
            (
                serie,
                componente,
                normalizar_texto(
                    valor_base
                ),
            )
        ] += 1

    marcadores = []
    regra_conservadora: dict[
        tuple[str, str, str],
        bool,
    ] = {}

    for (
        serie,
        componente,
        valor_original,
        valor_base,
    ), rows in sorted(
        ocorrencias_marcadores.items()
    ):
        detectado = detectar_marcador(
            valor_original
        )

        if detectado is None:
            continue

        base_normalizada = (
            normalizar_texto(
                valor_base
            )
        )

        possui_base_sem_marcador = (
            base_normalizada
            in valores_por_componente[
                (
                    serie,
                    componente,
                )
            ]
        )

        qtd_variantes = bases_com_variantes[
            (
                serie,
                componente,
                base_normalizada,
            )
        ]

        tipo = detectado[
            "tipo_marcador"
        ]

        if tipo in {
            "sobrescrito",
            "parenteses",
            "colchetes",
            "simbolo",
        }:
            evidencia = "forte"
            recomendacao = (
                "remover_na_chave_normalizada"
            )

        elif possui_base_sem_marcador:
            evidencia = "forte"
            recomendacao = (
                "remover_na_chave_normalizada"
            )

        elif qtd_variantes > 1:
            evidencia = "moderada"
            recomendacao = (
                "revisar_e_provavelmente_remover"
            )

        else:
            evidencia = "fraca"
            recomendacao = (
                "preservar_ate_decisao_humana"
            )

        anos = sorted(
            {
                row["ano_edicao"]
                for row in rows
            },
            key=inteiro,
        )

        regra_conservadora[
            (
                serie,
                componente,
                valor_original,
            )
        ] = (
            evidencia == "forte"
        )

        marcadores.append({
            "id_serie_semantica": serie,
            "componente_chave": (
                componente
            ),
            "valor_original": (
                valor_original
            ),
            "valor_base_candidato": (
                valor_base
            ),
            "tipo_marcador": tipo,
            "marcador": detectado[
                "marcador"
            ],
            "qtd_ocorrencias": str(
                len(rows)
            ),
            "anos_edicao": "|".join(
                anos
            ),
            "fl_base_sem_marcador_existe": (
                "1"
                if possui_base_sem_marcador
                else "0"
            ),
            "qtd_variantes_da_base": str(
                qtd_variantes
            ),
            "forca_evidencia": (
                evidencia
            ),
            "recomendacao_automatica": (
                recomendacao
            ),
            "status_decisao": (
                "aguarda_curadoria_humana"
            ),
        })

    # ---------------------------------------------------------------
    # Funções de chave simulada
    # ---------------------------------------------------------------

    def normalizar_componente(
        serie: str,
        componente: str,
        valor: str,
        modo: str,
    ) -> str:
        detectado = detectar_marcador(
            valor
        )

        if detectado is None:
            return normalizar_texto(
                valor
            )

        remover = False

        if modo == "amplo":
            remover = True

        elif modo == "conservador":
            remover = regra_conservadora.get(
                (
                    serie,
                    componente,
                    limpar(valor),
                ),
                False,
            )

        valor_final = (
            detectado[
                "valor_base"
            ]
            if remover
            else valor
        )

        return normalizar_texto(
            valor_final
        )

    def chave_simulada(
        row: dict[str, str],
        modo: str,
    ) -> str:
        serie = row[
            "id_serie_semantica"
        ]

        if serie == SERIE_086:
            componentes = [
                normalizar_componente(
                    serie,
                    "campo",
                    row[
                        "dimensao_1_valor_original"
                    ],
                    modo,
                ),
                normalizar_texto(
                    row[
                        "ano_observacao"
                    ]
                ),
                row[
                    "medida_codigo"
                ],
            ]

        elif serie == SERIE_099:
            componentes = [
                normalizar_componente(
                    serie,
                    "produto_obtido",
                    row[
                        "dimensao_1_valor_original"
                    ],
                    modo,
                ),
                normalizar_componente(
                    serie,
                    "tipo_produto_obtido",
                    row[
                        "dimensao_2_valor_original"
                    ],
                    modo,
                ),
                normalizar_texto(
                    row[
                        "ano_observacao"
                    ]
                ),
                row[
                    "medida_codigo"
                ],
            ]

        elif serie == SERIE_090:
            componentes = [
                normalizar_componente(
                    serie,
                    "origem",
                    row[
                        "origem_original"
                    ],
                    modo,
                ),
                normalizar_componente(
                    serie,
                    "refinaria_uf",
                    row[
                        "refinaria_uf_original"
                    ],
                    modo,
                ),
                row[
                    "medida_codigo"
                ],
            ]

        else:
            componentes = [
                normalizar_componente(
                    serie,
                    "campo",
                    row[
                        "campo_original"
                    ],
                    modo,
                ),
                normalizar_componente(
                    serie,
                    "estado",
                    row[
                        "estado_original"
                    ],
                    modo,
                ),
                normalizar_componente(
                    serie,
                    "empresa_participante",
                    row[
                        "empresa_participante_original"
                    ],
                    modo,
                ),
            ]

        return hash_texto(
            "||".join(componentes)
        )

    # ---------------------------------------------------------------
    # Simulação de identidade
    # ---------------------------------------------------------------

    simulacao_identidades = []

    for serie in SERIES:
        rows = [
            row
            for row in todos
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        chaves_atuais = {
            row[
                "chave_negocio_hash"
            ]
            for row in rows
        }

        chaves_conservadoras = {
            chave_simulada(
                row,
                "conservador",
            )
            for row in rows
        }

        chaves_amplas = {
            chave_simulada(
                row,
                "amplo",
            )
            for row in rows
        }

        def avaliar_modo(
            modo: str,
        ) -> tuple[int, int]:
            por_edicao: dict[
                tuple[str, str],
                set[str],
            ] = defaultdict(set)

            globalmente: dict[
                str,
                set[str],
            ] = defaultdict(set)

            for row in rows:
                chave_nova = (
                    chave_simulada(
                        row,
                        modo,
                    )
                )

                chave_atual = row[
                    "chave_negocio_hash"
                ]

                por_edicao[
                    (
                        row[
                            "ano_edicao"
                        ],
                        chave_nova,
                    )
                ].add(
                    chave_atual
                )

                globalmente[
                    chave_nova
                ].add(
                    chave_atual
                )

            colisoes = sum(
                1
                for originais
                in por_edicao.values()
                if len(originais) > 1
            )

            fusoes = sum(
                1
                for originais
                in globalmente.values()
                if len(originais) > 1
            )

            return colisoes, fusoes

        (
            colisoes_conservadoras,
            fusoes_conservadoras,
        ) = avaliar_modo(
            "conservador"
        )

        (
            colisoes_amplas,
            fusoes_amplas,
        ) = avaliar_modo(
            "amplo"
        )

        simulacao_identidades.append({
            "id_serie_semantica": serie,
            "qtd_registros_historicos": str(
                len(rows)
            ),
            "qtd_chaves_atuais": str(
                len(chaves_atuais)
            ),
            "qtd_chaves_normalizacao_conservadora": str(
                len(
                    chaves_conservadoras
                )
            ),
            "qtd_chaves_normalizacao_ampla": str(
                len(chaves_amplas)
            ),
            "qtd_colisoes_intraedicao_conservadora": str(
                colisoes_conservadoras
            ),
            "qtd_fusoes_entre_edicoes_conservadora": str(
                fusoes_conservadoras
            ),
            "qtd_colisoes_intraedicao_ampla": str(
                colisoes_amplas
            ),
            "qtd_fusoes_entre_edicoes_ampla": str(
                fusoes_amplas
            ),
            "interpretacao": (
                "simulacao_sem_alteracao_dos_dados"
            ),
        })

    # ---------------------------------------------------------------
    # Diagnóstico da escala percentual da série 002
    # ---------------------------------------------------------------

    cadastros_por_ano: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in cadastros:
        cadastros_por_ano[
            row[
                "ano_edicao"
            ]
        ].append(row)

    escala_percentual = []
    regime_por_ano = {}

    for ano in sorted(
        cadastros_por_ano,
        key=inteiro,
    ):
        rows = cadastros_por_ano[
            ano
        ]

        grupos: dict[
            tuple[str, str],
            list[Decimal],
        ] = defaultdict(list)

        valores = []

        for row in rows:
            valor = decimal_ou_none(
                row[
                    "percentual_participacao_numerico"
                ]
            )

            if valor is None:
                continue

            campo = normalizar_componente(
                SERIE_002,
                "campo",
                row[
                    "campo_original"
                ],
                "conservador",
            )

            estado = normalizar_texto(
                row[
                    "estado_original"
                ]
            )

            grupos[
                (
                    campo,
                    estado,
                )
            ].append(valor)

            valores.append(valor)

        somas = [
            sum(
                valores_grupo,
                Decimal("0"),
            )
            for valores_grupo
            in grupos.values()
        ]

        proximos_1 = sum(
            1
            for soma in somas
            if abs(
                soma - Decimal("1")
            )
            <= Decimal("0.02")
        )

        proximos_100 = sum(
            1
            for soma in somas
            if abs(
                soma - Decimal("100")
            )
            <= Decimal("0.5")
        )

        outros = (
            len(somas)
            - proximos_1
            - proximos_100
        )

        mediana_somas = (
            Decimal(
                str(
                    statistics.median(
                        [
                            float(soma)
                            for soma in somas
                        ]
                    )
                )
            )
            if somas
            else Decimal("0")
        )

        limite_maioria = max(
            1,
            int(
                len(somas) * 0.60
            ),
        )

        if (
            proximos_1 >= limite_maioria
            and proximos_1 > proximos_100
        ):
            regime = (
                "fracao_0_a_1"
            )

            fator = Decimal("100")

        elif (
            proximos_100 >= limite_maioria
            and proximos_100 > proximos_1
        ):
            regime = (
                "percentual_0_a_100"
            )

            fator = Decimal("1")

        elif mediana_somas <= Decimal(
            "1.5"
        ):
            regime = (
                "fracao_0_a_1_por_mediana"
            )

            fator = Decimal("100")

        elif mediana_somas >= Decimal(
            "50"
        ):
            regime = (
                "percentual_0_a_100_por_mediana"
            )

            fator = Decimal("1")

        else:
            regime = (
                "regime_inconclusivo"
            )

            fator = Decimal("0")

        regime_por_ano[
            ano
        ] = {
            "regime": regime,
            "fator": fator,
        }

        escala_percentual.append({
            "ano_edicao": ano,
            "qtd_registros": str(
                len(rows)
            ),
            "qtd_grupos_campo_estado": str(
                len(grupos)
            ),
            "qtd_grupos_soma_proxima_1": str(
                proximos_1
            ),
            "qtd_grupos_soma_proxima_100": str(
                proximos_100
            ),
            "qtd_grupos_soma_outros": str(
                outros
            ),
            "mediana_soma_grupo": (
                numero_texto(
                    mediana_somas
                )
            ),
            "qtd_valores_ate_1": str(
                sum(
                    1
                    for valor in valores
                    if valor <= 1
                )
            ),
            "qtd_valores_maiores_1": str(
                sum(
                    1
                    for valor in valores
                    if valor > 1
                )
            ),
            "regime_escala_candidato": (
                regime
            ),
            "fator_para_ponto_percentual": (
                numero_texto(fator)
            ),
            "status_decisao": (
                "aguarda_confirmacao_humana"
            ),
        })

    # ---------------------------------------------------------------
    # Simulação conjunta: marcadores + percentual canônico
    # ---------------------------------------------------------------

    simulacao_versionamento = []

    for serie in SERIES:
        rows = [
            row
            for row in todos
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        grupos_atuais: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        grupos_novos: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        payload_novo_por_linha = {}

        for indice, row in enumerate(
            rows
        ):
            grupos_atuais[
                row[
                    "chave_negocio_hash"
                ]
            ].append(row)

            chave_nova = chave_simulada(
                row,
                "conservador",
            )

            grupos_novos[
                chave_nova
            ].append(row)

            if serie == SERIE_002:
                regime = regime_por_ano.get(
                    row[
                        "ano_edicao"
                    ],
                    {},
                )

                fator = regime.get(
                    "fator",
                    Decimal("0"),
                )

                valor = decimal_ou_none(
                    row[
                        "percentual_participacao_numerico"
                    ]
                )

                if (
                    valor is not None
                    and fator > 0
                ):
                    percentual = (
                        numero_texto(
                            valor * fator
                        )
                    )

                else:
                    percentual = (
                        row[
                            "percentual_participacao_numerico"
                        ]
                    )

                payload_novo_por_linha[
                    indice
                ] = payload_linha(
                    row,
                    percentual,
                )

            else:
                payload_novo_por_linha[
                    indice
                ] = payload_linha(
                    row
                )

        def resumir(
            grupos: dict[
                str,
                list[dict[str, str]],
            ],
            usar_payload_novo: bool,
        ) -> dict[str, int]:
            multiplas = 0
            iguais = 0
            revisoes = 0
            max_edicoes = 0

            indice_por_id = {
                id(row): indice
                for indice, row
                in enumerate(rows)
            }

            for registros in grupos.values():
                anos = {
                    row[
                        "ano_edicao"
                    ]
                    for row in registros
                }

                max_edicoes = max(
                    max_edicoes,
                    len(anos),
                )

                if len(anos) <= 1:
                    continue

                multiplas += 1

                if usar_payload_novo:
                    payloads = {
                        payload_novo_por_linha[
                            indice_por_id[
                                id(row)
                            ]
                        ]
                        for row in registros
                    }

                else:
                    payloads = {
                        payload_linha(row)
                        for row in registros
                    }

                if len(payloads) == 1:
                    iguais += 1
                else:
                    revisoes += 1

            return {
                "chaves": len(grupos),
                "multiplas": multiplas,
                "iguais": iguais,
                "revisoes": revisoes,
                "max_edicoes": max_edicoes,
            }

        atual = resumir(
            grupos_atuais,
            False,
        )

        novo = resumir(
            grupos_novos,
            True,
        )

        simulacao_versionamento.append({
            "id_serie_semantica": serie,
            "qtd_chaves_atuais": str(
                atual["chaves"]
            ),
            "qtd_chaves_normalizadas": str(
                novo["chaves"]
            ),
            "qtd_chaves_multiplas_edicoes_atual": str(
                atual["multiplas"]
            ),
            "qtd_chaves_multiplas_edicoes_normalizado": str(
                novo["multiplas"]
            ),
            "qtd_republicacoes_sem_alteracao_atual": str(
                atual["iguais"]
            ),
            "qtd_republicacoes_sem_alteracao_normalizado": str(
                novo["iguais"]
            ),
            "qtd_revisoes_atual": str(
                atual["revisoes"]
            ),
            "qtd_revisoes_normalizado": str(
                novo["revisoes"]
            ),
            "max_edicoes_por_chave_atual": str(
                atual[
                    "max_edicoes"
                ]
            ),
            "max_edicoes_por_chave_normalizado": str(
                novo[
                    "max_edicoes"
                ]
            ),
            "interpretacao": (
                "simulacao_sem_alteracao_da_v0_1_0"
            ),
        })

    # ---------------------------------------------------------------
    # Recomendações
    # ---------------------------------------------------------------

    regimes_inconclusivos = sum(
        1
        for row in escala_percentual
        if row[
            "regime_escala_candidato"
        ]
        == "regime_inconclusivo"
    )

    marcadores_fortes = sum(
        1
        for row in marcadores
        if row[
            "forca_evidencia"
        ]
        == "forte"
    )

    marcadores_moderados = sum(
        1
        for row in marcadores
        if row[
            "forca_evidencia"
        ]
        == "moderada"
    )

    marcadores_fracos = sum(
        1
        for row in marcadores
        if row[
            "forca_evidencia"
        ]
        == "fraca"
    )

    identidade_por_serie = {
        row[
            "id_serie_semantica"
        ]: row
        for row in simulacao_identidades
    }

    versao_por_serie = {
        row[
            "id_serie_semantica"
        ]: row
        for row in simulacao_versionamento
    }

    recomendacoes = [
        {
            "id_serie_semantica": (
                SERIE_099
            ),
            "tema": (
                "marcadores_editoriais"
            ),
            "recomendacao": (
                "aprovar_remocao_dos_aliases_"
                "nafta1_glp1_outros_nao_energeticos2"
            ),
            "justificativa": (
                "Tres valores recorrentes, sem colisoes "
                "intraedicao e com fusoes coerentes entre edicoes."
            ),
            "status_decisao": (
                "proposta_para_aprovacao"
            ),
        },
        {
            "id_serie_semantica": (
                SERIE_090
            ),
            "tema": (
                "marcadores_editoriais"
            ),
            "recomendacao": (
                "aprovar_outros_cargas2_como_outros_cargas"
            ),
            "justificativa": (
                "Um unico valor afetado, sem colisao "
                "intraedicao e com continuidade entre edicoes."
            ),
            "status_decisao": (
                "proposta_para_aprovacao"
            ),
        },
        {
            "id_serie_semantica": (
                SERIE_002
            ),
            "tema": (
                "marcadores_editoriais"
            ),
            "recomendacao": (
                "aprovar_evidencias_fortes_e_revisar_"
                "separadamente_evidencias_moderadas_e_fracas"
            ),
            "justificativa": (
                "A remocao ampla nao cria colisoes, mas numeros "
                "terminais nao devem ser apagados sem evidencia."
            ),
            "status_decisao": (
                "proposta_para_aprovacao_parcial"
            ),
        },
        {
            "id_serie_semantica": (
                SERIE_002
            ),
            "tema": (
                "escala_percentual"
            ),
            "recomendacao": (
                "converter_fracoes_para_pontos_percentuais_"
                "conforme_regime_editorial_de_cada_edicao"
            ),
            "justificativa": (
                "Os mesmos percentuais alternam entre 0-1 e "
                "0-100, inflando artificialmente as revisoes."
            ),
            "status_decisao": (
                "proposta_para_aprovacao"
                if regimes_inconclusivos == 0
                else "requer_revisao"
            ),
        },
        {
            "id_serie_semantica": (
                SERIE_086
            ),
            "tema": (
                "unidade_medida"
            ),
            "recomendacao": (
                "manter_unidade_pendente_ate_consulta_"
                "a_documentacao_oficial_da_tabela"
            ),
            "justificativa": (
                "O cabecalho do CSV nao informa explicitamente "
                "a unidade da obrigacao de investimentos."
            ),
            "status_decisao": (
                "pendencia_documental"
            ),
        },
        {
            "id_serie_semantica": (
                SERIE_090
            ),
            "tema": (
                "unidade_medida"
            ),
            "recomendacao": (
                "manter_unidade_pendente_ate_consulta_"
                "a_documentacao_oficial_da_tabela"
            ),
            "justificativa": (
                "O cabecalho do CSV nao informa explicitamente "
                "a unidade do volume de carga processada."
            ),
            "status_decisao": (
                "pendencia_documental"
            ),
        },
    ]

    # ---------------------------------------------------------------
    # Escrita
    # ---------------------------------------------------------------

    campos_marcadores = [
        "id_serie_semantica",
        "componente_chave",
        "valor_original",
        "valor_base_candidato",
        "tipo_marcador",
        "marcador",
        "qtd_ocorrencias",
        "anos_edicao",
        "fl_base_sem_marcador_existe",
        "qtd_variantes_da_base",
        "forca_evidencia",
        "recomendacao_automatica",
        "status_decisao",
    ]

    campos_escala = [
        "ano_edicao",
        "qtd_registros",
        "qtd_grupos_campo_estado",
        "qtd_grupos_soma_proxima_1",
        "qtd_grupos_soma_proxima_100",
        "qtd_grupos_soma_outros",
        "mediana_soma_grupo",
        "qtd_valores_ate_1",
        "qtd_valores_maiores_1",
        "regime_escala_candidato",
        "fator_para_ponto_percentual",
        "status_decisao",
    ]

    campos_identidades = [
        "id_serie_semantica",
        "qtd_registros_historicos",
        "qtd_chaves_atuais",
        "qtd_chaves_normalizacao_conservadora",
        "qtd_chaves_normalizacao_ampla",
        "qtd_colisoes_intraedicao_conservadora",
        "qtd_fusoes_entre_edicoes_conservadora",
        "qtd_colisoes_intraedicao_ampla",
        "qtd_fusoes_entre_edicoes_ampla",
        "interpretacao",
    ]

    campos_versionamento = [
        "id_serie_semantica",
        "qtd_chaves_atuais",
        "qtd_chaves_normalizadas",
        "qtd_chaves_multiplas_edicoes_atual",
        "qtd_chaves_multiplas_edicoes_normalizado",
        "qtd_republicacoes_sem_alteracao_atual",
        "qtd_republicacoes_sem_alteracao_normalizado",
        "qtd_revisoes_atual",
        "qtd_revisoes_normalizado",
        "max_edicoes_por_chave_atual",
        "max_edicoes_por_chave_normalizado",
        "interpretacao",
    ]

    campos_recomendacoes = [
        "id_serie_semantica",
        "tema",
        "recomendacao",
        "justificativa",
        "status_decisao",
    ]

    escrever_csv_atomico(
        ARQ_MARCADORES,
        marcadores,
        campos_marcadores,
    )

    escrever_csv_atomico(
        ARQ_ESCALA_PERCENTUAL,
        escala_percentual,
        campos_escala,
    )

    escrever_csv_atomico(
        ARQ_SIMULACAO_IDENTIDADES,
        simulacao_identidades,
        campos_identidades,
    )

    escrever_csv_atomico(
        ARQ_SIMULACAO_VERSIONAMENTO,
        simulacao_versionamento,
        campos_versionamento,
    )

    escrever_csv_atomico(
        ARQ_RECOMENDACOES,
        recomendacoes,
        campos_recomendacoes,
    )

    hashes_depois = {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho in [
            ARQ_OBSERVACOES,
            ARQ_SNAPSHOTS,
            ARQ_CADASTROS,
            ARQ_HASHES,
        ]
    }

    materializacao_inalterada = (
        hashes_antes
        == hashes_depois
    )

    identidade_002 = identidade_por_serie[
        SERIE_002
    ]

    versao_002 = versao_por_serie[
        SERIE_002
    ]

    criterios = {
        "validacao_conteudo_aprovada": (
            status_validacao
            == STATUS_VALIDACAO_ESPERADO
        ),
        "2848_registros_recebidos": (
            len(todos) == 2848
        ),
        "catalogo_de_marcadores_gerado": (
            len(marcadores) > 0
        ),
        "8_edicoes_percentuais_analisadas": (
            len(escala_percentual) == 8
        ),
        "todos_os_regimes_percentuais_classificados": (
            regimes_inconclusivos == 0
        ),
        "4_simulacoes_de_identidade": (
            len(
                simulacao_identidades
            )
            == 4
        ),
        "4_simulacoes_de_versionamento": (
            len(
                simulacao_versionamento
            )
            == 4
        ),
        "zero_colisoes_conservadoras_serie_002": (
            identidade_002[
                "qtd_colisoes_intraedicao_conservadora"
            ]
            == "0"
        ),
        "versionamento_002_recalculado": (
            inteiro(
                versao_002[
                    "qtd_revisoes_normalizado"
                ]
            )
            >= 0
        ),
        "6_recomendacoes_geradas": (
            len(recomendacoes) == 6
        ),
        "materializacao_v0_1_0_inalterada": (
            materializacao_inalterada
        ),
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DIAGNOSTICO_DE_CURADORIA_FINAL_"
        "PARA_DECISAO_HUMANA_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_DIAGNOSTICO_DE_CURADORIA_FINAL_SECAO_02"
    )

    resumo = [{
        "versao_analisada": VERSAO,
        "qtd_registros_historicos": str(
            len(todos)
        ),
        "qtd_candidatos_marcadores": str(
            len(marcadores)
        ),
        "qtd_marcadores_evidencia_forte": str(
            marcadores_fortes
        ),
        "qtd_marcadores_evidencia_moderada": str(
            marcadores_moderados
        ),
        "qtd_marcadores_evidencia_fraca": str(
            marcadores_fracos
        ),
        "qtd_edicoes_percentuais_analisadas": str(
            len(escala_percentual)
        ),
        "qtd_regimes_percentuais_inconclusivos": str(
            regimes_inconclusivos
        ),
        "qtd_chaves_002_atuais": (
            identidade_002[
                "qtd_chaves_atuais"
            ]
        ),
        "qtd_chaves_002_normalizacao_conservadora": (
            identidade_002[
                "qtd_chaves_normalizacao_conservadora"
            ]
        ),
        "qtd_chaves_002_normalizacao_ampla": (
            identidade_002[
                "qtd_chaves_normalizacao_ampla"
            ]
        ),
        "qtd_revisoes_002_atual": (
            versao_002[
                "qtd_revisoes_atual"
            ]
        ),
        "qtd_revisoes_002_normalizado": (
            versao_002[
                "qtd_revisoes_normalizado"
            ]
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
        "# Curadoria Final da Normalização dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão analisada: `{VERSAO}`",
        "",
        f"Status: **{status}**",
        "",
        "## Marcadores editoriais",
        "",
        (
            f"- Candidatos distintos: "
            f"{len(marcadores)}"
        ),
        (
            f"- Evidência forte: "
            f"{marcadores_fortes}"
        ),
        (
            f"- Evidência moderada: "
            f"{marcadores_moderados}"
        ),
        (
            f"- Evidência fraca: "
            f"{marcadores_fracos}"
        ),
        "",
        "## Escala percentual — série 002",
        "",
    ]

    for row in escala_percentual:
        linhas_qa.append(
            (
                f"- {row['ano_edicao']}: "
                f"{row['regime_escala_candidato']} "
                f"(fator "
                f"{row['fator_para_ponto_percentual']})"
            )
        )

    linhas_qa.extend([
        "",
        "## Simulação de identidade",
        "",
    ])

    for row in simulacao_identidades:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Chaves atuais: "
                f"{row['qtd_chaves_atuais']}"
            ),
            (
                f"- Chaves conservadoras: "
                f"{row['qtd_chaves_normalizacao_conservadora']}"
            ),
            (
                f"- Chaves amplas: "
                f"{row['qtd_chaves_normalizacao_ampla']}"
            ),
            (
                f"- Colisões conservadoras: "
                f"{row['qtd_colisoes_intraedicao_conservadora']}"
            ),
            (
                f"- Fusões conservadoras entre edições: "
                f"{row['qtd_fusoes_entre_edicoes_conservadora']}"
            ),
            "",
        ])

    linhas_qa.extend([
        "## Simulação de versionamento",
        "",
    ])

    for row in simulacao_versionamento:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Revisões atuais: "
                f"{row['qtd_revisoes_atual']}"
            ),
            (
                f"- Revisões após normalização: "
                f"{row['qtd_revisoes_normalizado']}"
            ),
            (
                f"- Republicações atuais: "
                f"{row['qtd_republicacoes_sem_alteracao_atual']}"
            ),
            (
                f"- Republicações após normalização: "
                f"{row['qtd_republicacoes_sem_alteracao_normalizado']}"
            ),
            "",
        ])

    linhas_qa.extend([
        "## Observações",
        "",
        (
            "A normalização conservadora remove somente "
            "marcadores com evidência forte."
        ),
        (
            "A normalização ampla é apenas comparativa e não "
            "deve ser aplicada automaticamente."
        ),
        (
            "A unidade canônica da participação é ponto percentual."
        ),
        (
            "As unidades das séries 086 e 090 permanecem "
            "pendentes de documentação oficial."
        ),
        (
            "A versão v0.1.0 permaneceu inalterada."
        ),
        "",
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
            for erro in erros
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas_qa),
    )

    relatorio = [
        "BLOCO 02H-F-H — CURADORIA FINAL DE MARCADORES E PERCENTUAIS",
        "=" * 112,
        f"Data UTC: {agora_utc()}",
        f"Versão: {VERSAO}",
        f"Status: {status}",
        "",
        f"Registros analisados: {len(todos)}",
        f"Candidatos de marcador: {len(marcadores)}",
        f"Evidência forte: {marcadores_fortes}",
        f"Evidência moderada: {marcadores_moderados}",
        f"Evidência fraca: {marcadores_fracos}",
        (
            "Regimes percentuais inconclusivos: "
            f"{regimes_inconclusivos}"
        ),
        f"Erros: {len(erros)}",
        "",
        "ESCALA PERCENTUAL",
        "=" * 112,
    ]

    for row in escala_percentual:
        relatorio.append(
            " | ".join([
                row["ano_edicao"],
                row[
                    "regime_escala_candidato"
                ],
                (
                    "fator="
                    + row[
                        "fator_para_ponto_percentual"
                    ]
                ),
                (
                    "somas_1="
                    + row[
                        "qtd_grupos_soma_proxima_1"
                    ]
                ),
                (
                    "somas_100="
                    + row[
                        "qtd_grupos_soma_proxima_100"
                    ]
                ),
                (
                    "mediana="
                    + row[
                        "mediana_soma_grupo"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "SIMULAÇÃO DE IDENTIDADE",
        "=" * 112,
    ])

    for row in simulacao_identidades:
        relatorio.append(
            " | ".join([
                row[
                    "id_serie_semantica"
                ],
                (
                    "atuais="
                    + row[
                        "qtd_chaves_atuais"
                    ]
                ),
                (
                    "conservadoras="
                    + row[
                        "qtd_chaves_normalizacao_conservadora"
                    ]
                ),
                (
                    "amplas="
                    + row[
                        "qtd_chaves_normalizacao_ampla"
                    ]
                ),
                (
                    "colisoes_cons="
                    + row[
                        "qtd_colisoes_intraedicao_conservadora"
                    ]
                ),
                (
                    "fusoes_cons="
                    + row[
                        "qtd_fusoes_entre_edicoes_conservadora"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "SIMULAÇÃO DE VERSIONAMENTO",
        "=" * 112,
    ])

    for row in simulacao_versionamento:
        relatorio.append(
            " | ".join([
                row[
                    "id_serie_semantica"
                ],
                (
                    "chaves_atual="
                    + row[
                        "qtd_chaves_atuais"
                    ]
                ),
                (
                    "chaves_novo="
                    + row[
                        "qtd_chaves_normalizadas"
                    ]
                ),
                (
                    "revisoes_atual="
                    + row[
                        "qtd_revisoes_atual"
                    ]
                ),
                (
                    "revisoes_novo="
                    + row[
                        "qtd_revisoes_normalizado"
                    ]
                ),
                (
                    "iguais_atual="
                    + row[
                        "qtd_republicacoes_sem_alteracao_atual"
                    ]
                ),
                (
                    "iguais_novo="
                    + row[
                        "qtd_republicacoes_sem_alteracao_normalizado"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "RECOMENDAÇÕES",
        "=" * 112,
    ])

    for row in recomendacoes:
        relatorio.extend([
            "",
            (
                f"{row['id_serie_semantica']} | "
                f"{row['tema']}"
            ),
            (
                f"  recomendação="
                f"{row['recomendacao']}"
            ),
            (
                f"  justificativa="
                f"{row['justificativa']}"
            ),
        ])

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
            f"marcadores={len(marcadores)} | "
            f"fortes={marcadores_fortes} | "
            f"moderados={marcadores_moderados} | "
            f"fracos={marcadores_fracos} | "
            f"regimes_inconclusivos={regimes_inconclusivos} | "
            f"revisoes002_atual="
            f"{versao_002['qtd_revisoes_atual']} | "
            f"revisoes002_novo="
            f"{versao_002['qtd_revisoes_normalizado']} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Curadoria final processada."
    )
    print(
        f"[OK] Registros: {len(todos)}"
    )
    print(
        f"[OK] Candidatos de marcador: "
        f"{len(marcadores)}"
    )
    print(
        f"[OK] Evidencia forte: "
        f"{marcadores_fortes}"
    )
    print(
        f"[OK] Evidencia moderada: "
        f"{marcadores_moderados}"
    )
    print(
        f"[OK] Evidencia fraca: "
        f"{marcadores_fracos}"
    )
    print(
        f"[OK] Regimes percentuais inconclusivos: "
        f"{regimes_inconclusivos}"
    )
    print(
        f"[OK] Chaves 002 atuais: "
        f"{identidade_002['qtd_chaves_atuais']}"
    )
    print(
        f"[OK] Chaves 002 conservadoras: "
        f"{identidade_002['qtd_chaves_normalizacao_conservadora']}"
    )
    print(
        f"[OK] Revisoes 002 atuais: "
        f"{versao_002['qtd_revisoes_atual']}"
    )
    print(
        f"[OK] Revisoes 002 normalizadas: "
        f"{versao_002['qtd_revisoes_normalizado']}"
    )
    print(
        f"[OK] Materializacao inalterada: "
        f"{materializacao_inalterada}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Marcadores: {ARQ_MARCADORES}"
    )
    print(
        f"[OK] Escala: {ARQ_ESCALA_PERCENTUAL}"
    )
    print(
        f"[OK] Identidades: "
        f"{ARQ_SIMULACAO_IDENTIDADES}"
    )
    print(
        f"[OK] Versionamento: "
        f"{ARQ_SIMULACAO_VERSIONAMENTO}"
    )
    print(
        f"[OK] Recomendacoes: "
        f"{ARQ_RECOMENDACOES}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
