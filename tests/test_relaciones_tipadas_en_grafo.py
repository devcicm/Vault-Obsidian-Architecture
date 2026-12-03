"""Plan de cierre P2c: toda relación tipada de `relations:` es arista conocida.

`RELACIONES_TIPADAS` (ADR-0009) es la fuente única. El grafo tenía su propia
copia de la lista y le faltaba `validates`: una arista `validates` salía
AMBIGUOUS y sin peso en el subgrafo. El test recorre el vocabulario, no una
lista escrita aquí, para que una relación nueva no vuelva a quedarse fuera.
"""
import pytest

from vault.consulta.subgraph import PREDICATE_WEIGHT
from vault.grafo.analisis import _PESO_PREDICADO_BASE
from vault.grafo.aristas import clasificar_arista_epistemica
from vault.kernel.normativa.relaciones import RELACIONES_TIPADAS


@pytest.mark.parametrize("predicado", RELACIONES_TIPADAS)
def test_cada_relacion_tipada_es_extracted(predicado):
    assert clasificar_arista_epistemica({"type": predicado}) == ("EXTRACTED", 1.0)


@pytest.mark.parametrize("predicado", RELACIONES_TIPADAS)
def test_cada_relacion_tipada_pesa_lo_mismo_en_subgrafo_y_analisis(predicado):
    assert PREDICATE_WEIGHT[predicado] == _PESO_PREDICADO_BASE[predicado] == 0.9
