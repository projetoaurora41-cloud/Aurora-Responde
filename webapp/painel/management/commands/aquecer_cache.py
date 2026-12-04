"""Pré-calcula as agregações mais usadas do Painel e do Aurora Responde.

A 1ª consulta de cada recorte varre ~3 milhões de linhas do ``sinan.VIOLBR`` e
chegava a levar quase 2 minutos (relatório de erros de 30/11/2026, item 15).
Este comando faz essas consultas uma vez e grava o resultado no cache das
agregações (cache em arquivo ou Valkey — ver ``CACHES["dados"]`` no settings),
de modo que o visitante já encontra o resultado pronto.

Uso (no servidor, depois de cada deploy ou de cada nova carga de dados):

    python manage.py aquecer_cache            # Brasil + 27 UFs (demora)
    python manage.py aquecer_cache --rapido   # só o recorte nacional
    python manage.py aquecer_cache --limpar   # esvazia antes de recalcular

Pode rodar em segundo plano (``nohup ... &``): o site continua no ar e cada
recorte fica rápido assim que é calculado.
"""
from __future__ import annotations

import time

from django.core.management.base import BaseCommand
from django.test import RequestFactory

UFS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS",
       "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC",
       "SE", "SP", "TO")

# Tipos de violência mais perguntados ao assistente.
TIPOS = ({}, {"violencia_sexual": True}, {"trafico_pessoas": True},
         {"exploracao_sexual": True}, {"negligencia": True}, {"violencia_fisica": True})


class Command(BaseCommand):
    help = "Pré-calcula as agregações do Painel e do Aurora Responde (cache)."

    def add_arguments(self, parser):
        parser.add_argument("--rapido", action="store_true",
                            help="Só o recorte nacional (sem as 27 UFs).")
        parser.add_argument("--limpar", action="store_true",
                            help="Esvazia o cache das agregações antes de recalcular.")

    def handle(self, *args, **opts):
        from painel import views
        from painel.services import analytics
        from painel.services import cache as agg_cache

        if not analytics.caching_enabled():
            self.stdout.write(self.style.WARNING(
                "Sem a tabela sinan.VIOLBR: o cache não é usado nesta instalação."))
            return
        if opts["limpar"]:
            agg_cache.limpar()
            self.stdout.write("Cache das agregações esvaziado.")

        rf = RequestFactory()
        t_ini = time.time()

        def passo(rotulo, fn):
            t0 = time.time()
            try:
                fn()
                self.stdout.write(f"  ok  {rotulo} ({time.time() - t0:.1f} s)")
            except Exception as exc:  # noqa: BLE001 - segue para o próximo recorte
                self.stdout.write(self.style.ERROR(f"  erro {rotulo}: {exc}"))

        # --- Painel (mesmas views/chaves que o navegador usa) -------------------
        self.stdout.write("Painel:")
        passo("filtros", lambda: views.filter_options(rf.get("/")))
        passo("cartões", lambda: agg_cache.cached(
            "kpis_v2", {}, lambda: analytics.overview_kpis({})))
        passo("período", lambda: analytics.period_label({}))
        passo("mapa de calor (SINAN e SIPIA-CT)", lambda: views.mapa_calor_data(rf.get("/")))
        for d in analytics.DASHBOARDS:
            passo(f"gráfico {d['key']}", lambda k=d["key"]: views.dashboard_data(rf.get("/"), k))

        # --- Aurora Responde (mesmas ferramentas/chaves do roteador) ------------
        from chats.aurora_responde.tools import ToolContext, run_tool
        ctx = ToolContext(forecaster="chronos2")
        self.stdout.write("Aurora Responde:")
        ufs = () if opts["rapido"] else UFS
        for tipo in TIPOS:
            rot = next(iter(tipo), "todos")
            passo(f"Brasil/{rot}", lambda t=tipo: run_tool(
                "relatorio_brasil", {"filters_extra": dict(t)}, ctx))
            passo(f"ranking Brasil/{rot}", lambda t=tipo: run_tool(
                "ranking_municipios", {"uf": None, "top": 10, "filters_extra": dict(t)}, ctx))
            passo(f"perfil Brasil/{rot}", lambda t=tipo: run_tool(
                "perfil_vitimas", {"uf": None, "filters_extra": dict(t)}, ctx))
            for uf in ufs:
                passo(f"{uf}/{rot}", lambda u=uf, t=tipo: run_tool(
                    "relatorio_uf", {"uf": u, "filters_extra": dict(t)}, ctx))
                passo(f"ranking {uf}/{rot}", lambda u=uf, t=tipo: run_tool(
                    "ranking_municipios", {"uf": u, "top": 10, "filters_extra": dict(t)}, ctx))
        self.stdout.write(self.style.SUCCESS(
            f"Cache aquecido em {(time.time() - t_ini) / 60:.1f} min."))
