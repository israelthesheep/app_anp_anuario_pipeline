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


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

VERSAO_ORIGEM = "piloto_secao_02_v0.1.0"
VERSAO_DECISOES = "secao_02_normalizacao_v0.2.0-rc1"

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

MATERIALIZADO_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / VERSAO_ORIGEM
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

ARQ_RESUMO_H = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_final_normalizacao_pilotos_secao_02.csv"
)

ARQ_MARCADORES = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_final_marcadores_pilotos_secao_02.csv"
)

ARQ_ESCALA = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_escala_percentual_serie_002_secao_02.csv"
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

ARQ_HASHES_V01 = (
    MATERIALIZADO_DIR
    / "SHA256SUMS.txt"
)

ARQ_ALIASES_APROVADOS = (
    CATALOGO_DIR
    / "anp_anuario_aliases_aprovados_pilotos_secao_02.csv"
)

ARQ_REGRAS_PERCENTUAIS = (
    CATALOGO_DIR
    / "anp_anuario_regras_escala_percentual_aprovadas_serie_002_secao_02.csv"
)

ARQ_DECISOES = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_finais_normalizacao_pilotos_secao_02.csv"
)

ARQ_SIMULACAO = (
    CATALOGO_DIR
    / "anp_anuario_simulacao_politica_final_pilotos_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_decisoes_finais_normalizacao_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_decisoes_finais_normalizacao_pilotos_secao_02.md"
)

ARQ_DECISAO_MD = (
    DOCS_DIR
    / "decisoes_finais_normalizacao_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_i_decisoes_finais_normalizacao_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_i_decisoes_finais_normalizacao_pilotos_secao_02.log"
)

STATUS_H_ESPERADO = (
    "APROVADO_DIAGNOSTICO_DE_CURADORIA_FINAL_"
    "PARA_DECISAO_HUMANA_SECAO_02"
)

STATUS_FINAL = (
    "APROVADO_DECISOES_FINAIS_DE_NORMALIZACAO_"
    "PARA_MATERIALIZACAO_V0_2_0_SECAO_02"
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

CHAVES_FINAIS_ESPERADAS = {
    SERIE_086: 523,
    SERIE_099: 130,
    SERIE_090: 161,
    SERIE_002: 241,
}

HISTORICOS_ESPERADOS = {
    SERIE_086: 1580,
    SERIE_099: 400,
    SERIE_090: 210,
    SERIE_002: 658,
}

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


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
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
        ARQ_RESUMO_H,
        ARQ_MARCADORES,
        ARQ_ESCALA,
        ARQ_OBSERVACOES,
        ARQ_SNAPSHOTS,
        ARQ_CADASTROS,
        ARQ_HASHES_V01,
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

    resumo_h = ler_csv(
        ARQ_RESUMO_H
    )

    marcadores = ler_csv(
        ARQ_MARCADORES
    )

    escala = ler_csv(
        ARQ_ESCALA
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

    status_h = (
        limpar(
            resumo_h[0].get(
                "status"
            )
        )
        if resumo_h
        else ""
    )

    if status_h != STATUS_H_ESPERADO:
        erros.append(
            "diagnostico_h_nao_aprovado:"
            + status_h
        )

    hashes_v01_antes = {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho in [
            ARQ_OBSERVACOES,
            ARQ_SNAPSHOTS,
            ARQ_CADASTROS,
            ARQ_HASHES_V01,
        ]
    }

    # ---------------------------------------------------------------
    # Whitelist explícita
    # ---------------------------------------------------------------

    alias_map: dict[
        tuple[str, str, str],
        str,
    ] = {}

    aliases_aprovados = []

    for numero, row in enumerate(
        marcadores,
        start=1,
    ):
        serie = limpar(
            row.get(
                "id_serie_semantica"
            )
        )

        componente = limpar(
            row.get(
                "componente_chave"
            )
        )

        original = limpar(
            row.get(
                "valor_original"
            )
        )

        base = limpar(
            row.get(
                "valor_base_candidato"
            )
        )

        chave = (
            serie,
            componente,
            original,
        )

        if not all(chave) or not base:
            erros.append(
                "alias_incompleto:"
                + "|".join(chave)
            )

            continue

        if (
            chave in alias_map
            and alias_map[chave] != base
        ):
            erros.append(
                "alias_conflitante:"
                + "|".join(chave)
            )

            continue

        alias_map[chave] = base

        aliases_aprovados.append({
            "id_alias": (
                f"alias_secao_02_{numero:03d}"
            ),
            "id_serie_semantica": serie,
            "componente_chave": componente,
            "valor_original_exato": original,
            "valor_canonico_aprovado": base,
            "tipo_marcador": limpar(
                row.get(
                    "tipo_marcador"
                )
            ),
            "marcador": limpar(
                row.get(
                    "marcador"
                )
            ),
            "forca_evidencia_diagnostica": limpar(
                row.get(
                    "forca_evidencia"
                )
            ),
            "qtd_ocorrencias": limpar(
                row.get(
                    "qtd_ocorrencias"
                )
            ),
            "anos_edicao": limpar(
                row.get(
                    "anos_edicao"
                )
            ),
            "tipo_aplicacao": (
                "whitelist_correspondencia_exata"
            ),
            "regra_para_valores_futuros": (
                "nao_alterar_e_enviar_para_curadoria"
            ),
            "decisao_final": (
                "aprovado"
            ),
            "versao_decisao": (
                VERSAO_DECISOES
            ),
        })

    # ---------------------------------------------------------------
    # Escala percentual aprovada
    # ---------------------------------------------------------------

    fatores_por_ano: dict[
        str,
        Decimal,
    ] = {}

    regras_percentuais = []

    for row in escala:
        ano = limpar(
            row.get(
                "ano_edicao"
            )
        )

        fator = decimal_ou_none(
            row.get(
                "fator_para_ponto_percentual"
            )
        )

        regime = limpar(
            row.get(
                "regime_escala_candidato"
            )
        )

        if (
            not ano
            or fator not in {
                Decimal("1"),
                Decimal("100"),
            }
        ):
            erros.append(
                "regra_percentual_invalida:"
                f"{ano}:{fator}"
            )

            continue

        fatores_por_ano[
            ano
        ] = fator

        regras_percentuais.append({
            "ano_edicao": ano,
            "regime_origem": regime,
            "fator_para_ponto_percentual": (
                numero_texto(fator)
            ),
            "unidade_origem_interpretada": (
                "fracao"
                if fator == Decimal("100")
                else "ponto_percentual"
            ),
            "unidade_canonica": (
                "ponto_percentual"
            ),
            "formula_aprovada": (
                "valor_origem * fator"
            ),
            "decisao_final": (
                "aprovado"
            ),
            "versao_decisao": (
                VERSAO_DECISOES
            ),
        })

    # ---------------------------------------------------------------
    # Registro geral de decisões
    # ---------------------------------------------------------------

    decisoes = []

    for row in aliases_aprovados:
        decisoes.append({
            "id_decisao": row[
                "id_alias"
            ],
            "id_serie_semantica": row[
                "id_serie_semantica"
            ],
            "tema": (
                "alias_editorial"
            ),
            "escopo": row[
                "componente_chave"
            ],
            "origem": row[
                "valor_original_exato"
            ],
            "destino": row[
                "valor_canonico_aprovado"
            ],
            "decisao": (
                "aprovar_alias_explicito"
            ),
            "justificativa": (
                "Alias observado e testado sem colisao "
                "intraedicao; aplicacao somente por "
                "correspondencia exata."
            ),
            "versao_decisao": (
                VERSAO_DECISOES
            ),
        })

    for row in regras_percentuais:
        decisoes.append({
            "id_decisao": (
                "escala_percentual_"
                + row["ano_edicao"]
            ),
            "id_serie_semantica": (
                SERIE_002
            ),
            "tema": (
                "escala_percentual"
            ),
            "escopo": row[
                "ano_edicao"
            ],
            "origem": row[
                "regime_origem"
            ],
            "destino": (
                "ponto_percentual"
            ),
            "decisao": (
                "aprovar_conversao"
            ),
            "justificativa": (
                "Regime confirmado pelas somas de "
                "participacao por campo e estado."
            ),
            "versao_decisao": (
                VERSAO_DECISOES
            ),
        })

    for serie, descricao in [
        (
            SERIE_086,
            "obrigacao_investimentos_pdi",
        ),
        (
            SERIE_090,
            "volume_carga_processada",
        ),
    ]:
        decisoes.append({
            "id_decisao": (
                "unidade_pendente_"
                + serie.rsplit("_", 1)[-1]
            ),
            "id_serie_semantica": serie,
            "tema": (
                "unidade_medida"
            ),
            "escopo": descricao,
            "origem": (
                "cabecalho_sem_unidade_explicita"
            ),
            "destino": (
                "unidade_nao_informada"
            ),
            "decisao": (
                "manter_pendente_documentacao"
            ),
            "justificativa": (
                "A unidade nao sera inferida sem "
                "documentacao oficial da tabela."
            ),
            "versao_decisao": (
                VERSAO_DECISOES
            ),
        })

    # ---------------------------------------------------------------
    # Aplicação simulada
    # ---------------------------------------------------------------

    def normalizar_com_alias(
        serie: str,
        componente: str,
        valor: str,
    ) -> str:
        valor_limpo = limpar(valor)

        canonico = alias_map.get(
            (
                serie,
                componente,
                valor_limpo,
            ),
            valor_limpo,
        )

        return normalizar_texto(
            canonico
        )

    def chave_final(
        row: dict[str, str],
    ) -> str:
        serie = row[
            "id_serie_semantica"
        ]

        if serie == SERIE_086:
            componentes = [
                normalizar_com_alias(
                    serie,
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
                normalizar_com_alias(
                    serie,
                    "produto_obtido",
                    row[
                        "dimensao_1_valor_original"
                    ],
                ),
                normalizar_com_alias(
                    serie,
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
                normalizar_com_alias(
                    serie,
                    "origem",
                    row["origem_original"],
                ),
                normalizar_com_alias(
                    serie,
                    "refinaria_uf",
                    row[
                        "refinaria_uf_original"
                    ],
                ),
                row["medida_codigo"],
            ]

        else:
            componentes = [
                normalizar_com_alias(
                    serie,
                    "campo",
                    row["campo_original"],
                ),
                normalizar_com_alias(
                    serie,
                    "estado",
                    row["estado_original"],
                ),
                normalizar_com_alias(
                    serie,
                    "empresa_participante",
                    row[
                        "empresa_participante_original"
                    ],
                ),
            ]

        return hash_texto(
            "||".join(componentes)
        )

    def payload_final(
        row: dict[str, str],
    ) -> str:
        serie = row[
            "id_serie_semantica"
        ]

        if serie == SERIE_002:
            ano = row[
                "ano_edicao"
            ]

            fator = fatores_por_ano.get(
                ano
            )

            valor = decimal_ou_none(
                row[
                    "percentual_participacao_numerico"
                ]
            )

            if fator is None:
                erros.append(
                    "fator_percentual_ausente:"
                    + ano
                )

                percentual = row[
                    "percentual_participacao_numerico"
                ]

            elif valor is None:
                erros.append(
                    "percentual_invalido:"
                    + row[
                        "percentual_participacao_original"
                    ]
                )

                percentual = ""

            else:
                percentual = numero_texto(
                    valor * fator
                )

            return "||".join([
                row[
                    "bacia_sedimentar_normalizada"
                ],
                row[
                    "localizacao_terra_mar_normalizada"
                ],
                percentual,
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

    simulacao = []

    for serie in SERIES:
        rows = [
            row
            for row in todos
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        grupos: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        ocorrencias_edicao = Counter()
        original_para_final: dict[
            str,
            set[str],
        ] = defaultdict(set)

        final_para_original: dict[
            str,
            set[str],
        ] = defaultdict(set)

        for row in rows:
            chave_nova = chave_final(
                row
            )

            chave_antiga = row[
                "chave_negocio_hash"
            ]

            grupos[
                chave_nova
            ].append(row)

            ocorrencias_edicao[
                (
                    row["ano_edicao"],
                    chave_nova,
                )
            ] += 1

            original_para_final[
                chave_antiga
            ].add(
                chave_nova
            )

            final_para_original[
                chave_nova
            ].add(
                chave_antiga
            )

        colisoes_intraedicao = sum(
            quantidade - 1
            for quantidade
            in ocorrencias_edicao.values()
            if quantidade > 1
        )

        chaves_divididas = sum(
            1
            for finais
            in original_para_final.values()
            if len(finais) > 1
        )

        chaves_fundidas = sum(
            1
            for originais
            in final_para_original.values()
            if len(originais) > 1
        )

        chaves_multiplas = 0
        republicacoes = 0
        revisoes = 0
        max_edicoes = 0

        for registros in grupos.values():
            anos = {
                row["ano_edicao"]
                for row in registros
            }

            max_edicoes = max(
                max_edicoes,
                len(anos),
            )

            if len(anos) <= 1:
                continue

            chaves_multiplas += 1

            payloads = {
                payload_final(row)
                for row in registros
            }

            if len(payloads) == 1:
                republicacoes += 1
            else:
                revisoes += 1

        simulacao.append({
            "id_serie_semantica": serie,
            "qtd_registros_historicos": str(
                len(rows)
            ),
            "qtd_chaves_v0_1_0": str(
                len({
                    row[
                        "chave_negocio_hash"
                    ]
                    for row in rows
                })
            ),
            "qtd_chaves_politica_final": str(
                len(grupos)
            ),
            "qtd_registros_correntes_esperados_v0_2_0": str(
                len(grupos)
            ),
            "qtd_colisoes_intraedicao": str(
                colisoes_intraedicao
            ),
            "qtd_chaves_v0_1_0_divididas": str(
                chaves_divididas
            ),
            "qtd_chaves_v0_1_0_fundidas": str(
                chaves_fundidas
            ),
            "qtd_chaves_multiplas_edicoes": str(
                chaves_multiplas
            ),
            "qtd_republicacoes_sem_alteracao": str(
                republicacoes
            ),
            "qtd_revisoes_reais": str(
                revisoes
            ),
            "max_edicoes_por_chave": str(
                max_edicoes
            ),
            "status_simulacao": (
                "aprovada"
                if (
                    colisoes_intraedicao == 0
                    and chaves_divididas == 0
                )
                else "revisar"
            ),
        })

    # ---------------------------------------------------------------
    # Integridade da v0.1.0
    # ---------------------------------------------------------------

    hashes_v01_depois = {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho in [
            ARQ_OBSERVACOES,
            ARQ_SNAPSHOTS,
            ARQ_CADASTROS,
            ARQ_HASHES_V01,
        ]
    }

    v01_inalterada = (
        hashes_v01_antes
        == hashes_v01_depois
    )

    simulacao_por_serie = {
        row[
            "id_serie_semantica"
        ]: row
        for row in simulacao
    }

    total_correntes_esperados = sum(
        inteiro(
            row[
                "qtd_registros_correntes_esperados_v0_2_0"
            ]
        )
        for row in simulacao
    )

    total_colisoes = sum(
        inteiro(
            row[
                "qtd_colisoes_intraedicao"
            ]
        )
        for row in simulacao
    )

    total_divisoes = sum(
        inteiro(
            row[
                "qtd_chaves_v0_1_0_divididas"
            ]
        )
        for row in simulacao
    )

    criterios = {
        "diagnostico_h_aprovado": (
            status_h
            == STATUS_H_ESPERADO
        ),
        "2848_registros_recebidos": (
            len(todos) == 2848
        ),
        "175_aliases_explicitos_aprovados": (
            len(aliases_aprovados)
            == 175
            and len(alias_map) == 175
        ),
        "8_regras_percentuais_aprovadas": (
            len(regras_percentuais) == 8
            and len(fatores_por_ano) == 8
        ),
        "4_series_simuladas": (
            len(simulacao) == 4
        ),
        "contagens_historicas_confirmadas": (
            all(
                inteiro(
                    simulacao_por_serie[
                        serie
                    ][
                        "qtd_registros_historicos"
                    ]
                )
                == quantidade
                for serie, quantidade
                in HISTORICOS_ESPERADOS.items()
            )
        ),
        "chaves_finais_confirmadas": (
            all(
                inteiro(
                    simulacao_por_serie[
                        serie
                    ][
                        "qtd_chaves_politica_final"
                    ]
                )
                == quantidade
                for serie, quantidade
                in CHAVES_FINAIS_ESPERADAS.items()
            )
        ),
        "1055_correntes_esperados": (
            total_correntes_esperados
            == 1055
        ),
        "zero_colisoes_intraedicao": (
            total_colisoes == 0
        ),
        "zero_divisoes_de_identidade": (
            total_divisoes == 0
        ),
        "unidades_086_090_nao_inventadas": (
            sum(
                1
                for row in decisoes
                if row[
                    "decisao"
                ]
                == "manter_pendente_documentacao"
            )
            == 2
        ),
        "v0_1_0_inalterada": (
            v01_inalterada
        ),
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        STATUS_FINAL
        if all(
            criterios.values()
        )
        else "REVISAR_DECISOES_FINAIS_DE_NORMALIZACAO_SECAO_02"
    )

    # ---------------------------------------------------------------
    # Escrita
    # ---------------------------------------------------------------

    escrever_csv_atomico(
        ARQ_ALIASES_APROVADOS,
        aliases_aprovados,
        [
            "id_alias",
            "id_serie_semantica",
            "componente_chave",
            "valor_original_exato",
            "valor_canonico_aprovado",
            "tipo_marcador",
            "marcador",
            "forca_evidencia_diagnostica",
            "qtd_ocorrencias",
            "anos_edicao",
            "tipo_aplicacao",
            "regra_para_valores_futuros",
            "decisao_final",
            "versao_decisao",
        ],
    )

    escrever_csv_atomico(
        ARQ_REGRAS_PERCENTUAIS,
        regras_percentuais,
        [
            "ano_edicao",
            "regime_origem",
            "fator_para_ponto_percentual",
            "unidade_origem_interpretada",
            "unidade_canonica",
            "formula_aprovada",
            "decisao_final",
            "versao_decisao",
        ],
    )

    escrever_csv_atomico(
        ARQ_DECISOES,
        decisoes,
        [
            "id_decisao",
            "id_serie_semantica",
            "tema",
            "escopo",
            "origem",
            "destino",
            "decisao",
            "justificativa",
            "versao_decisao",
        ],
    )

    escrever_csv_atomico(
        ARQ_SIMULACAO,
        simulacao,
        [
            "id_serie_semantica",
            "qtd_registros_historicos",
            "qtd_chaves_v0_1_0",
            "qtd_chaves_politica_final",
            "qtd_registros_correntes_esperados_v0_2_0",
            "qtd_colisoes_intraedicao",
            "qtd_chaves_v0_1_0_divididas",
            "qtd_chaves_v0_1_0_fundidas",
            "qtd_chaves_multiplas_edicoes",
            "qtd_republicacoes_sem_alteracao",
            "qtd_revisoes_reais",
            "max_edicoes_por_chave",
            "status_simulacao",
        ],
    )

    resumo = [{
        "versao_origem": (
            VERSAO_ORIGEM
        ),
        "versao_decisoes": (
            VERSAO_DECISOES
        ),
        "qtd_aliases_aprovados": str(
            len(aliases_aprovados)
        ),
        "qtd_regras_percentuais_aprovadas": str(
            len(regras_percentuais)
        ),
        "qtd_decisoes_registradas": str(
            len(decisoes)
        ),
        "qtd_registros_historicos": str(
            len(todos)
        ),
        "qtd_registros_correntes_esperados_v0_2_0": str(
            total_correntes_esperados
        ),
        "qtd_colisoes_intraedicao": str(
            total_colisoes
        ),
        "qtd_divisoes_de_identidade": str(
            total_divisoes
        ),
        "qtd_revisoes_reais_serie_002": (
            simulacao_por_serie[
                SERIE_002
            ][
                "qtd_revisoes_reais"
            ]
        ),
        "qtd_republicacoes_serie_002": (
            simulacao_por_serie[
                SERIE_002
            ][
                "qtd_republicacoes_sem_alteracao"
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
        "# Decisões Finais de Normalização — Pilotos da Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão de origem: `{VERSAO_ORIGEM}`",
        "",
        f"Versão das decisões: `{VERSAO_DECISOES}`",
        "",
        f"Status: **{status}**",
        "",
        "## Política aprovada",
        "",
        (
            f"- Aliases explícitos aprovados: "
            f"{len(aliases_aprovados)}"
        ),
        (
            "- Aplicação dos aliases: somente por "
            "correspondência exata."
        ),
        (
            "- Valores futuros desconhecidos: preservar e "
            "enviar para nova curadoria."
        ),
        (
            f"- Regras percentuais aprovadas: "
            f"{len(regras_percentuais)}"
        ),
        (
            "- Unidade canônica da participação: "
            "ponto percentual."
        ),
        (
            "- Unidades das séries 086 e 090: "
            "pendentes de documentação."
        ),
        "",
        "## Resultado esperado da v0.2.0",
        "",
        (
            f"- Registros históricos: "
            f"{len(todos)}"
        ),
        (
            f"- Registros correntes esperados: "
            f"{total_correntes_esperados}"
        ),
        "",
    ]

    for row in simulacao:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Histórico: "
                f"{row['qtd_registros_historicos']}"
            ),
            (
                f"- Chaves na v0.1.0: "
                f"{row['qtd_chaves_v0_1_0']}"
            ),
            (
                f"- Chaves finais: "
                f"{row['qtd_chaves_politica_final']}"
            ),
            (
                f"- Correntes esperadas: "
                f"{row['qtd_registros_correntes_esperados_v0_2_0']}"
            ),
            (
                f"- Colisões intraedição: "
                f"{row['qtd_colisoes_intraedicao']}"
            ),
            (
                f"- Identidades divididas: "
                f"{row['qtd_chaves_v0_1_0_divididas']}"
            ),
            (
                f"- Identidades fundidas: "
                f"{row['qtd_chaves_v0_1_0_fundidas']}"
            ),
            (
                f"- Republicações: "
                f"{row['qtd_republicacoes_sem_alteracao']}"
            ),
            (
                f"- Revisões reais: "
                f"{row['qtd_revisoes_reais']}"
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
            "## Erros",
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

    linhas_decisao = [
        "# Decisões Finais de Normalização dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão: `{VERSAO_DECISOES}`",
        "",
        "## Aliases editoriais",
        "",
        (
            "Os 175 aliases observados foram aprovados como "
            "whitelist explícita."
        ),
        (
            "A transformação exige correspondência exata entre "
            "série, componente e valor original."
        ),
        (
            "Nenhuma regra genérica apagará números terminais "
            "de valores futuros."
        ),
        "",
        "## Escala percentual",
        "",
        (
            "2018, 2021, 2022, 2024 e 2025: multiplicar por 100."
        ),
        (
            "2019, 2020 e 2023: manter o valor publicado."
        ),
        (
            "A unidade canônica será ponto percentual."
        ),
        "",
        "## Unidades pendentes",
        "",
        (
            "As unidades das séries 086 e 090 permanecerão "
            "não informadas até validação documental."
        ),
        "",
        "## Versionamento",
        "",
        (
            "A v0.1.0 permanece preservada integralmente."
        ),
        (
            "A próxima etapa poderá gerar a v0.2.0 em novo "
            "diretório versionado."
        ),
        "",
    ]

    escrever_texto_lf(
        ARQ_DECISAO_MD,
        "\n".join(linhas_decisao),
    )

    relatorio = [
        "BLOCO 02H-F-I — DECISÕES FINAIS DE NORMALIZAÇÃO",
        "=" * 110,
        f"Data UTC: {agora_utc()}",
        f"Versão de origem: {VERSAO_ORIGEM}",
        f"Versão das decisões: {VERSAO_DECISOES}",
        f"Status: {status}",
        "",
        f"Aliases aprovados: {len(aliases_aprovados)}",
        f"Regras percentuais: {len(regras_percentuais)}",
        f"Decisões registradas: {len(decisoes)}",
        f"Histórico: {len(todos)}",
        (
            f"Correntes esperados na v0.2.0: "
            f"{total_correntes_esperados}"
        ),
        f"Colisões intraedição: {total_colisoes}",
        f"Divisões de identidade: {total_divisoes}",
        f"v0.1.0 inalterada: {v01_inalterada}",
        f"Erros: {len(erros)}",
        "",
        "SIMULAÇÃO FINAL",
        "=" * 110,
    ]

    for row in simulacao:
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
                    "chaves_v01="
                    + row[
                        "qtd_chaves_v0_1_0"
                    ]
                ),
                (
                    "chaves_final="
                    + row[
                        "qtd_chaves_politica_final"
                    ]
                ),
                (
                    "corrente="
                    + row[
                        "qtd_registros_correntes_esperados_v0_2_0"
                    ]
                ),
                (
                    "colisoes="
                    + row[
                        "qtd_colisoes_intraedicao"
                    ]
                ),
                (
                    "divisoes="
                    + row[
                        "qtd_chaves_v0_1_0_divididas"
                    ]
                ),
                (
                    "fusoes="
                    + row[
                        "qtd_chaves_v0_1_0_fundidas"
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
                        "qtd_revisoes_reais"
                    ]
                ),
            ])
        )

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 110,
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
            f"versao={VERSAO_DECISOES} | "
            f"aliases={len(aliases_aprovados)} | "
            f"regras_percentuais={len(regras_percentuais)} | "
            f"historico={len(todos)} | "
            f"corrente_esperado={total_correntes_esperados} | "
            f"colisoes={total_colisoes} | "
            f"divisoes={total_divisoes} | "
            f"revisoes002="
            f"{simulacao_por_serie[SERIE_002]['qtd_revisoes_reais']} | "
            f"v01_inalterada={v01_inalterada} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Decisoes finais processadas."
    )
    print(
        f"[OK] Aliases aprovados: "
        f"{len(aliases_aprovados)}"
    )
    print(
        f"[OK] Regras percentuais: "
        f"{len(regras_percentuais)}"
    )
    print(
        f"[OK] Decisoes registradas: "
        f"{len(decisoes)}"
    )
    print(
        f"[OK] Historico: {len(todos)}"
    )
    print(
        f"[OK] Correntes esperados v0.2.0: "
        f"{total_correntes_esperados}"
    )
    print(
        f"[OK] Colisoes intraedicao: "
        f"{total_colisoes}"
    )
    print(
        f"[OK] Divisoes de identidade: "
        f"{total_divisoes}"
    )
    print(
        f"[OK] Revisoes reais 002: "
        f"{simulacao_por_serie[SERIE_002]['qtd_revisoes_reais']}"
    )
    print(
        f"[OK] v0.1.0 inalterada: "
        f"{v01_inalterada}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Aliases: "
        f"{ARQ_ALIASES_APROVADOS}"
    )
    print(
        f"[OK] Escalas: "
        f"{ARQ_REGRAS_PERCENTUAIS}"
    )
    print(
        f"[OK] Simulacao: "
        f"{ARQ_SIMULACAO}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
