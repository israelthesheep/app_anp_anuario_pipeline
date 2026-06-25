# Decisões iniciais — Projeto ANP

## Projeto

ANP — Anuário Estatístico Brasileiro do Petróleo, Gás Natural e Biocombustíveis.

## Decisão de banco

Foi aprovado usar o banco PostgreSQL analises_db.

## Schemas aprovados

- anp_raw
- anp_stage
- anp_meta
- anp_mart
- anp_audit

## Padrão geral para projetos analíticos futuros

Formato aprovado:

<sigla_projeto>_raw
<sigla_projeto>_stage
<sigla_projeto>_meta
<sigla_projeto>_mart
<sigla_projeto>_audit

## Estrutura local aprovada

- 30_datasets_tratados/anp_anuario_estatistico
- 40_analises/anp_anuario_estatistico
- 10_apps_publicaveis/app_anp_anuario_pipeline

## Observação

O app de consultas públicas ainda não será criado. Ele será avaliado após a criação das tabelas/views analíticas em anp_mart.
