"""Configuração compartilhada do pytest."""
import os  # monta o caminho da pasta src/
import sys  # adiciona src/ ao caminho de importação

import pytest  # framework de testes

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))  # permite "from fundos_utils import ..."


@pytest.fixture(scope="session")
def spark():
    """Sessão Spark: no Databricks reaproveita a do notebook; fora dele cria uma local."""
    from pyspark.sql import SparkSession  # importa aqui para não exigir Spark só para coletar os testes
    return SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()  # usa a ativa ou cria uma
