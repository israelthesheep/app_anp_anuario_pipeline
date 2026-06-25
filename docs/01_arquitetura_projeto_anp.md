# Arquitetura do Projeto ANP — Pipeline

## Projeto

ANP — Anuário Estatístico Brasileiro do Petróleo, Gás Natural e Biocombustíveis.

## Objetivo geral

Construir um pipeline completo para coletar, organizar, catalogar, tratar, carregar e disponibilizar dados públicos do Anuário Estatístico da ANP.

## Escopo inicial

O projeto será conduzido em etapas:

1. Inventariar páginas, links, arquivos de metadados e datasets.
2. Baixar os arquivos públicos da ANP com rastreabilidade.
3. Organizar os arquivos por ano, seção e tipo.
4. Tratar os dados para publicação no Kaggle.
5. Criar catálogo de metadados e dicionário de dados.
6. Carregar dados no PostgreSQL.
7. Criar views e tabelas analíticas.
8. Produzir análises exploratórias e relatórios.
9. Preparar base para futuro app de consultas.
10. Avaliar futuramente um chatbot simples usando chave OpenAI fornecida pelo próprio usuário.

## Separação de responsabilidades

O projeto não será organizado em uma única pasta.

A separação aprovada é:

- 10_apps_publicaveis/app_anp_anuario_pipeline
  - código do pipeline, scripts, configurações não sensíveis, testes e documentação operacional.

- 30_datasets_tratados/anp_anuario_estatistico
  - arquivos originais públicos, arquivos tratados, catálogos e documentação de dados.

- 40_analises/anp_anuario_estatistico
  - notebooks, consultas SQL, relatórios, gráficos e apresentações.

## Banco de dados aprovado

Banco PostgreSQL:

analises_db

Schemas aprovados:

- anp_raw
- anp_stage
- anp_meta
- anp_mart
- anp_audit

## Papel dos schemas

anp_raw:
Dados brutos ou quase brutos, preservando a proximidade com o arquivo original.

anp_stage:
Dados tecnicamente tratados, com nomes, tipos, encoding e estruturas padronizadas.

anp_meta:
Catálogo de arquivos, tabelas, colunas, seções, origem, metadados e dicionário de dados.

anp_mart:
Tabelas e views prontas para análise, consulta pública, dashboard, Kaggle e aplicações.

anp_audit:
Logs de execução, hashes, validações, contagens, status de download e histórico de cargas.

## Padrão geral aprovado para projetos analíticos

Projetos futuros seguirão o padrão:

<sigla_projeto>_raw
<sigla_projeto>_stage
<sigla_projeto>_meta
<sigla_projeto>_mart
<sigla_projeto>_audit

Exemplo futuro:

vale_raw
vale_stage
vale_meta
vale_mart
vale_audit

## Regras de segurança

- Não armazenar segredos no projeto.
- Não versionar arquivos .env reais.
- Não expor credenciais no GitHub.
- Não misturar infraestrutura privada com código publicável.
- Usar o cofre local privado para arquivos sensíveis.
- Publicar somente versões limpas em 20_github_ready.

## Decisão sobre app de consultas

O app de consultas públicas ainda não será criado.

Ele será avaliado depois que houver dados tratados, catálogo criado e views maduras em anp_mart.

## Decisão sobre uso futuro de LLM

O uso de LLM poderá ser avaliado futuramente.

A ideia inicial é permitir que o usuário informe sua própria chave OpenAI em sessão temporária, sem armazenamento em banco, sem gravação em log e sem persistência local.
