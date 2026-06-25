from __future__ import annotations

import csv
import json
import os
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

V01_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / "piloto_secao_02_v0.1.0"
)

V02_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / "piloto_secao_02_v0.2.0"
)

ARQUIVOS = {
    "observacoes": {
        "v01": V01_DIR / "observacoes_versionadas_piloto.csv",
        "v02": V02_DIR / "observacoes_versionadas_piloto.csv",
        "localizador": [
            "id_serie_semantica",
            "arquivo_relativo",
            "linha_origem",
            "medida_codigo",
        ],
    },
    "snapshots": {
        "v01": V01_DIR / "snapshots_versionados_piloto.csv",
        "v02": V02_DIR / "snapshots_versionados_piloto.csv",
        "localizador": [
            "id_serie_semantica",
            "arquivo_relativo",
            "linha_origem",
            "medida_codigo",
        ],
    },
    "cadastros": {
        "v01": V01_DIR / "cadastros_versionados_piloto.csv",
        "v02": V02_DIR / "cadastros_versionados_piloto.csv",
        "localizador": [
            "id_serie_semantica",
            "arquivo_relativo",
            "linha_origem",
        ],
    },
}

ARQ_ALIASES = (
    V02_DIR
    / "aliases_aplicados_snapshot.csv"
)

ARQ_REGRAS = (
    V02_DIR
    / "regras_percentuais_snapshot.csv"
)

SERIE_002 = "serie_semantica_secao_02_002"

csv.field_size_limit(
    100 * 1024 * 1024
)


def limpar(valor: object) -> str:
    if valor is None:
        return ""

    return str(valor).strip()


def decimal_ou_none(
    valor: object,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    texto = texto.replace(
        ".",
        "",
    ).replace(
        ",",
        ".",
    )

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def ler_csv(
    caminho: Path,
) -> tuple[
    list[str],
    list[dict[str, str]],
]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        reader = csv.DictReader(
            arquivo,
            delimiter=";",
        )

        campos = list(
            reader.fieldnames or []
        )

        registros = list(reader)

    return campos, registros


def mostrar_json(
    objeto: object,
) -> None:
    print(
        json.dumps(
            objeto,
            ensure_ascii=True,
            sort_keys=True,
        )
    )


def chave_localizadora(
    row: dict[str, str],
    campos: list[str],
) -> tuple[str, ...]:
    return tuple(
        limpar(
            row.get(campo)
        )
        for campo in campos
    )


def indexar(
    rows: list[dict[str, str]],
    campos: list[str],
) -> tuple[
    dict[
        tuple[str, ...],
        dict[str, str],
    ],
    int,
]:
    indice = {}
    duplicados = 0

    for row in rows:
        chave = chave_localizadora(
            row,
            campos,
        )

        if chave in indice:
            duplicados += 1
        else:
            indice[chave] = row

    return indice, duplicados


def inspecionar_comparacao(
    tipo: str,
    config: dict,
) -> None:
    print()
    print(
        "=" * 60
    )
    print(
        f"COMPARACAO: {tipo}"
    )
    print(
        "=" * 60
    )

    campos_v01, rows_v01 = ler_csv(
        config["v01"]
    )

    campos_v02, rows_v02 = ler_csv(
        config["v02"]
    )

    set_v01 = set(campos_v01)
    set_v02 = set(campos_v02)

    comuns = sorted(
        set_v01 & set_v02
    )

    somente_v01 = sorted(
        set_v01 - set_v02
    )

    somente_v02 = sorted(
        set_v02 - set_v01
    )

    print(
        f"ARQUIVO_V01={config['v01']}"
    )
    print(
        f"ARQUIVO_V02={config['v02']}"
    )
    print(
        f"LINHAS_V01={len(rows_v01)}"
    )
    print(
        f"LINHAS_V02={len(rows_v02)}"
    )
    print(
        f"COLUNAS_V01={len(campos_v01)}"
    )
    print(
        f"COLUNAS_V02={len(campos_v02)}"
    )

    print()
    print(
        "CABECALHO_V01:"
    )
    print(
        "|".join(campos_v01)
    )

    print()
    print(
        "CABECALHO_V02:"
    )
    print(
        "|".join(campos_v02)
    )

    print()
    print(
        "COLUNAS_SOMENTE_V01:"
    )
    print(
        "|".join(somente_v01)
        if somente_v01
        else "(nenhuma)"
    )

    print()
    print(
        "COLUNAS_SOMENTE_V02:"
    )
    print(
        "|".join(somente_v02)
        if somente_v02
        else "(nenhuma)"
    )

    if somente_v02:
        print()
        print(
            "PREENCHIMENTO_COLUNAS_SOMENTE_V02:"
        )

        for campo in somente_v02:
            preenchidos = sum(
                1
                for row in rows_v02
                if limpar(
                    row.get(campo)
                )
            )

            unicos = len({
                limpar(
                    row.get(campo)
                )
                for row in rows_v02
                if limpar(
                    row.get(campo)
                )
            })

            print(
                f"{campo}: "
                f"preenchidos={preenchidos}; "
                f"unicos={unicos}"
            )

    indice_v01, duplicados_v01 = indexar(
        rows_v01,
        config["localizador"],
    )

    indice_v02, duplicados_v02 = indexar(
        rows_v02,
        config["localizador"],
    )

    chaves_v01 = set(indice_v01)
    chaves_v02 = set(indice_v02)

    print()
    print(
        f"LOCALIZADORES_V01={len(chaves_v01)}"
    )
    print(
        f"LOCALIZADORES_V02={len(chaves_v02)}"
    )
    print(
        "LOCALIZADORES_AUSENTES_V02="
        f"{len(chaves_v01 - chaves_v02)}"
    )
    print(
        "LOCALIZADORES_EXCEDENTES_V02="
        f"{len(chaves_v02 - chaves_v01)}"
    )
    print(
        f"DUPLICADOS_LOCALIZADOR_V01={duplicados_v01}"
    )
    print(
        f"DUPLICADOS_LOCALIZADOR_V02={duplicados_v02}"
    )

    diferencas = Counter()
    exemplos = defaultdict(list)

    ignorar = {
        "versao_modelo_transformacao",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
    }

    for chave in sorted(
        chaves_v01 & chaves_v02
    ):
        row_v01 = indice_v01[chave]
        row_v02 = indice_v02[chave]

        for campo in comuns:
            valor_v01 = limpar(
                row_v01.get(campo)
            )

            valor_v02 = limpar(
                row_v02.get(campo)
            )

            if valor_v01 == valor_v02:
                continue

            diferencas[campo] += 1

            if len(
                exemplos[campo]
            ) < 3:
                exemplos[campo].append({
                    "localizador": chave,
                    "valor_v01": valor_v01,
                    "valor_v02": valor_v02,
                })

    print()
    print(
        "DIFERENCAS_EM_COLUNAS_COMUNS:"
    )

    if not diferencas:
        print(
            "(nenhuma)"
        )
    else:
        for campo, quantidade in (
            diferencas.most_common()
        ):
            classificacao = (
                "TECNICA_ESPERADA"
                if campo in ignorar
                else "REVISAR"
            )

            print(
                f"{campo}: "
                f"{quantidade}; "
                f"classificacao_preliminar="
                f"{classificacao}"
            )

            for exemplo in exemplos[campo]:
                mostrar_json(exemplo)

    print()
    print(
        "CONTAGEM_POR_SERIE_V01:"
    )

    contagem_v01 = Counter(
        limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        for row in rows_v01
    )

    for serie, quantidade in sorted(
        contagem_v01.items()
    ):
        print(
            f"{serie}={quantidade}"
        )

    print()
    print(
        "CONTAGEM_POR_SERIE_V02:"
    )

    contagem_v02 = Counter(
        limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        for row in rows_v02
    )

    for serie, quantidade in sorted(
        contagem_v02.items()
    ):
        print(
            f"{serie}={quantidade}"
        )


def inspecionar_arquivo_generico(
    titulo: str,
    caminho: Path,
    limite_amostra: int = 8,
) -> tuple[
    list[str],
    list[dict[str, str]],
]:
    print()
    print(
        "=" * 60
    )
    print(titulo)
    print(
        "=" * 60
    )

    campos, rows = ler_csv(caminho)

    print(
        f"ARQUIVO={caminho}"
    )
    print(
        f"LINHAS={len(rows)}"
    )
    print(
        f"COLUNAS={len(campos)}"
    )

    print()
    print(
        "CABECALHO:"
    )
    print(
        "|".join(campos)
    )

    print()
    print(
        "PERFIL_DAS_COLUNAS:"
    )

    for campo in campos:
        valores = [
            limpar(
                row.get(campo)
            )
            for row in rows
            if limpar(
                row.get(campo)
            )
        ]

        unicos = len(set(valores))

        valores_numericos = [
            decimal_ou_none(valor)
            for valor in valores
        ]

        valores_numericos_validos = [
            valor
            for valor in valores_numericos
            if valor is not None
        ]

        texto_numerico = ""

        if valores_numericos_validos:
            texto_numerico = (
                "; numericos="
                f"{len(valores_numericos_validos)}"
                "; soma="
                f"{sum(valores_numericos_validos, Decimal('0'))}"
            )

        print(
            f"{campo}: "
            f"preenchidos={len(valores)}; "
            f"unicos={unicos}"
            f"{texto_numerico}"
        )

    print()
    print(
        f"AMOSTRA_PRIMEIRAS_{limite_amostra}_LINHAS:"
    )

    for row in rows[
        :limite_amostra
    ]:
        mostrar_json(row)

    return campos, rows


def auditar_percentuais(
    campos: list[str],
    rows: list[dict[str, str]],
) -> None:
    print()
    print(
        "=" * 60
    )
    print(
        "AUDITORIA EXPLORATORIA DOS PERCENTUAIS DA SERIE 002"
    )
    print(
        "=" * 60
    )

    rows_002 = [
        row
        for row in rows
        if limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        == SERIE_002
    ]

    print(
        f"REGISTROS_SERIE_002={len(rows_002)}"
    )

    candidatos_valor = [
        "percentual_participacao_numerico",
        "percentual_participacao_original",
    ]

    campo_valor = next(
        (
            campo
            for campo in candidatos_valor
            if campo in campos
        ),
        "",
    )

    print(
        f"CAMPO_PERCENTUAL_USADO={campo_valor}"
    )

    if not campo_valor:
        print(
            "ERRO_DIAGNOSTICO: nenhum campo percentual encontrado."
        )
        return

    agrupamentos_candidatos = [
        [
            "ano_edicao",
            "campo_normalizado",
            "estado_normalizado",
            "bacia_sedimentar_normalizada",
            "localizacao_terra_mar_normalizada",
        ],
        [
            "ano_edicao",
            "campo_normalizado",
            "estado_normalizado",
            "bacia_sedimentar_normalizada",
        ],
        [
            "ano_edicao",
            "campo_normalizado",
            "estado_normalizado",
        ],
        [
            "ano_edicao",
            "campo_normalizado",
        ],
        [
            "ano_edicao",
            "campo_original",
        ],
    ]

    tolerancia = Decimal(
        "0.01"
    )

    for agrupamento_original in (
        agrupamentos_candidatos
    ):
        agrupamento = [
            campo
            for campo in agrupamento_original
            if campo in campos
        ]

        if not agrupamento:
            continue

        grupos = defaultdict(list)

        for row in rows_002:
            chave = tuple(
                limpar(
                    row.get(campo)
                )
                for campo in agrupamento
            )

            grupos[chave].append(row)

        invalidos = []

        for chave, registros in grupos.items():
            valores = [
                valor
                for valor in (
                    decimal_ou_none(
                        row.get(
                            campo_valor
                        )
                    )
                    for row in registros
                )
                if valor is not None
            ]

            soma = sum(
                valores,
                Decimal("0"),
            )

            if (
                not valores
                or abs(
                    soma
                    - Decimal("100")
                )
                > tolerancia
            ):
                invalidos.append({
                    "chave": chave,
                    "qtd_registros": (
                        len(registros)
                    ),
                    "qtd_valores": (
                        len(valores)
                    ),
                    "soma": str(soma),
                    "registros": registros,
                })

        print()
        print(
            "AGRUPAMENTO="
            + "|".join(agrupamento)
        )
        print(
            f"TOTAL_GRUPOS={len(grupos)}"
        )
        print(
            f"GRUPOS_INVALIDOS={len(invalidos)}"
        )

        for invalido in invalidos[:5]:
            resumo = {
                "chave": invalido[
                    "chave"
                ],
                "qtd_registros": invalido[
                    "qtd_registros"
                ],
                "qtd_valores": invalido[
                    "qtd_valores"
                ],
                "soma": invalido[
                    "soma"
                ],
            }

            mostrar_json(resumo)

            for row in invalido[
                "registros"
            ][:10]:
                amostra = {
                    campo: limpar(
                        row.get(campo)
                    )
                    for campo in [
                        "ano_edicao",
                        "campo_original",
                        "campo_normalizado",
                        "estado_original",
                        "estado_normalizado",
                        "empresa_participante_original",
                        "empresa_participante_normalizada",
                        "papel_empresa_fonte",
                        "bacia_sedimentar_original",
                        "bacia_sedimentar_normalizada",
                        "localizacao_terra_mar_original",
                        "localizacao_terra_mar_normalizada",
                        "percentual_participacao_original",
                        "percentual_participacao_numerico",
                        "arquivo_relativo",
                        "linha_origem",
                    ]
                    if campo in campos
                }

                mostrar_json(amostra)


def main() -> None:
    print(
        "BASE="
        + str(BASE)
    )

    ausentes = []

    for config in ARQUIVOS.values():
        for versao in [
            "v01",
            "v02",
        ]:
            if not config[
                versao
            ].exists():
                ausentes.append(
                    config[versao]
                )

    for caminho in [
        ARQ_ALIASES,
        ARQ_REGRAS,
    ]:
        if not caminho.exists():
            ausentes.append(caminho)

    if ausentes:
        print()
        print(
            "ARQUIVOS_AUSENTES:"
        )

        for caminho in ausentes:
            print(caminho)

        return

    for tipo, config in (
        ARQUIVOS.items()
    ):
        inspecionar_comparacao(
            tipo,
            config,
        )

    campos_aliases, rows_aliases = (
        inspecionar_arquivo_generico(
            "ESTRUTURA REAL DO SNAPSHOT DE ALIASES",
            ARQ_ALIASES,
        )
    )

    print()
    print(
        "RESUMO_ALIASES:"
    )
    print(
        f"TOTAL_LINHAS={len(rows_aliases)}"
    )

    for campo in campos_aliases:
        quantidade_unica = len({
            limpar(
                row.get(campo)
            )
            for row in rows_aliases
            if limpar(
                row.get(campo)
            )
        })

        if quantidade_unica in {
            175,
            782,
        }:
            print(
                "COLUNA_COM_QUANTIDADE_RELEVANTE="
                f"{campo}; unicos={quantidade_unica}"
            )

    campos_regras, rows_regras = (
        inspecionar_arquivo_generico(
            "ESTRUTURA REAL DAS REGRAS PERCENTUAIS",
            ARQ_REGRAS,
        )
    )

    print()
    print(
        "RESUMO_REGRAS:"
    )
    print(
        f"TOTAL_LINHAS={len(rows_regras)}"
    )

    _, rows_cadastros = ler_csv(
        ARQUIVOS[
            "cadastros"
        ][
            "v02"
        ]
    )

    campos_cadastros, _ = ler_csv(
        ARQUIVOS[
            "cadastros"
        ][
            "v02"
        ]
    )

    auditar_percentuais(
        campos_cadastros,
        rows_cadastros,
    )

    print()
    print(
        "=" * 60
    )
    print(
        "FIM DO DIAGNOSTICO ESTRUTURAL"
    )
    print(
        "=" * 60
    )


if __name__ == "__main__":
    main()
