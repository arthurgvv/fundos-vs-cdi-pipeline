-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Setup do Unity Catalog
-- MAGIC Cria os schemas das camadas e o Volume dos arquivos brutos no catálogo `workspace`.
-- MAGIC Pode rodar quantas vezes quiser: tudo usa `IF NOT EXISTS`.

-- COMMAND ----------

-- schema que só guarda o Volume com os arquivos como vieram da fonte
CREATE SCHEMA IF NOT EXISTS workspace.fundos_landing COMMENT 'Arquivos brutos (csv/json) da CVM e do BCB';
-- camada Bronze: cópia fiel da fonte em Delta
CREATE SCHEMA IF NOT EXISTS workspace.fundos_bronze COMMENT 'Dados brutos em Delta, tudo string + colunas de controle';
-- camada Silver: dados limpos e tipados
CREATE SCHEMA IF NOT EXISTS workspace.fundos_silver COMMENT 'Dados limpos, tipados e deduplicados';
-- camada Gold: métricas de negócio
CREATE SCHEMA IF NOT EXISTS workspace.fundos_gold COMMENT 'Métricas de desempenho dos fundos vs CDI';

-- COMMAND ----------

-- Volume gerenciado: pasta governada pelo Unity Catalog para guardar arquivos (não tabelas)
CREATE VOLUME IF NOT EXISTS workspace.fundos_landing.raw COMMENT 'Arquivos originais baixados da CVM e do BCB';
