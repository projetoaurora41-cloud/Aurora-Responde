"""Cache leve das agregações (dashboards + mapas) para abertura rápida.

Reaproveitado do projeto original. Usa o cache padrão do Django (LocMemCache em
desenvolvimento). As agregações varrem milhões de linhas da tabela
``sinan.VIOLBR``; cacheá-las por alguns minutos torna reaberturas instantâneas.

O cache só deve ser aplicado quando lemos a tabela externa massiva (PostgreSQL)
— nunca com a tabela local/SQLite (testes, uploads), onde os dados mudam e a
consulta já é barata. Por isso os *call sites* passam por trás de um gate
(``analytics.caching_enabled()`` / ``_has_sipiact_view()``).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Callable

import os

from django.core.cache import InvalidCacheBackendError, caches

# Os dados só mudam a cada carga do SINAN/SIPIA-CT: 24 h por padrão (antes 15
# min, o que fazia quase toda 1ª consulta do dia varrer a base de novo).
DEFAULT_TTL = int(os.getenv("AURORA_CACHE_TTL", "86400"))

# Versão das agregações: mude quando a REGRA de contagem mudar, para não servir
# resultado antigo do cache. "0a17" = recorte padrão de 0 a 17 anos (12/2026).
VERSAO = os.getenv("AURORA_CACHE_VERSAO", "v3-0a17")


def _backend():
    try:
        return caches["dados"]
    except InvalidCacheBackendError:
        return caches["default"]


def _key(prefix: str, params: Any) -> str:
    raw = json.dumps(params, sort_keys=True, default=str)
    return f"aurora:{VERSAO}:{prefix}:{hashlib.md5(raw.encode()).hexdigest()}"


def cached(prefix: str, params: Any, fn: Callable[[], Any], ttl: int = DEFAULT_TTL):
    """Retorna ``fn()`` cacheado por ``ttl`` segundos, chaveado por ``params``."""
    cache = _backend()
    key = _key(prefix, params)
    val = cache.get(key)
    if val is None:
        val = fn()
        cache.set(key, val, ttl)
    return val


def limpar() -> None:
    """Esvazia o cache das agregações (use após uma nova carga de dados)."""
    _backend().clear()
