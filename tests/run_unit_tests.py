# Databricks notebook source
# MAGIC %md
# MAGIC # Testes unitários
# MAGIC Roda os testes de `tests/test_fundos_utils.py` com **pytest**: deduplicação da Silver e as contas da Gold
# MAGIC (retorno, drawdown, CDI composto, elegibilidade). Será a 1ª tarefa do job: se uma conta quebrar, o pipeline nem começa.

# COMMAND ----------

# MAGIC %pip install pytest -q

# COMMAND ----------

import sys  # controla a criação de arquivos .pyc

import pytest  # executor dos testes

sys.dont_write_bytecode = True  # não cria __pycache__ dentro do repositório

exit_code = pytest.main([".", "-v", "-p", "no:cacheprovider"])  # "." = pasta tests/; -v = mostra cada teste; sem cache no repositório

if exit_code != 0:  # algum teste falhou
    raise Exception(f"Testes unitários falharam (pytest exit code {exit_code})")  # a tarefa falha e o job para
print("Todos os testes passaram.")  # registra sucesso
