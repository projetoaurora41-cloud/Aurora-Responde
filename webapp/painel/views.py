"""Início, painel Aurora e distribuição geográfica."""

from __future__ import annotations

from collections import defaultdict

from django.conf import settings
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.formats import number_format
from django.views.decorators.http import require_GET

from mapas import queries as mapas_queries
from painel.data.faq import EIXOS_FAQ, ITENS_FAQ
from painel.data.recursos import CATEGORIAS_RECURSOS
from painel.forms import DashboardFilterForm
from painel.services import analytics, cache as agg_cache, municipios as municipios_lookup


def _fmt_int_pt(n) -> str:
    return number_format(int(n or 0), decimal_pos=0, force_grouping=True)


@require_GET
def inicio(request):
    return render(request, "painel/inicio.html")


@require_GET
def links_uteis(request):
    return render(request, "painel/links_uteis.html", {
        "categorias": CATEGORIAS_RECURSOS,
    })


@require_GET
def perguntas_frequentes(request):
    n_total = len(ITENS_FAQ)
    n_validados = sum(1 for i in ITENS_FAQ if i.get("validado"))
    return render(request, "painel/perguntas_frequentes.html", {
        "eixos": EIXOS_FAQ,
        "n_total": n_total,
        "n_validados": n_validados,
    })


@require_GET
def dashboards(request):
    filter_form = DashboardFilterForm(request.GET or None)
    Model = analytics.violbr_model()
    filters = filter_form.to_filters() if request.GET else {}
    caching = analytics.caching_enabled()
    has_data = (agg_cache.cached("has_data", "violbr", Model.objects.exists)
                if caching else Model.objects.exists())
    vazio = {"total": 0, "violencia_sexual": 0, "exploracao_sexual": 0, "municipios": 0}
    if has_data:
        kpis_raw = (agg_cache.cached("kpis_v2", filters, lambda: analytics.overview_kpis(filters))
                    if caching else analytics.overview_kpis(filters))
    else:
        kpis_raw = vazio
    kpis = {key: _fmt_int_pt(val) for key, val in kpis_raw.items()}
    return render(request, "painel/dashboards.html", {
        "filter_form": filter_form,
        "dashboards": analytics.DASHBOARDS,
        "has_data": has_data,
        # Filtros aplicados, mas nenhuma notificação corresponde a eles.
        "sem_resultados": bool(has_data and filters and not kpis_raw.get("total")),
        "kpis": kpis,
        "fonte_dados": settings.AURORA_FONTE_DADOS,
        "data_extracao": settings.AURORA_DATA_EXTRACAO,
    })


def _parse_geo_fonte(request) -> str:
    fonte = (request.GET.get("fonte") or "brasil").strip().lower()
    if fonte not in {"brasil", "sinan", "sipia-ct"}:
        return "brasil"
    return fonte


@require_GET
def distribuicao_geografica(request):
    fonte = _parse_geo_fonte(request)
    filter_form = DashboardFilterForm(request.GET or None)
    Model = analytics.violbr_model()
    has_data = Model.objects.exists()
    return render(request, "painel/distribuicao_geografica.html", {
        "fonte": fonte,
        "filter_form": filter_form,
        "has_data": has_data,
        "usando_dados_reais": mapas_queries.usando_dados_reais(),
    })


@require_GET
def mapa(request):
    qs = request.META.get("QUERY_STRING", "")
    url = reverse("distribuicao_geografica") + "?fonte=brasil"
    if qs:
        parts = [p for p in qs.split("&") if p and not p.startswith("fonte=")]
        if parts:
            url += "&" + "&".join(parts)
    return redirect(url)


@require_GET
def filter_options(request):
    def _compute():
        Model = analytics.violbr_model()
        qs = Model.objects.exclude(SG_UF_OCOR="")
        pairs = (
            qs.exclude(ID_MN_OCOR="")
            .values_list("SG_UF_OCOR", "ID_MN_OCOR")
            .distinct()
            .order_by("SG_UF_OCOR", "ID_MN_OCOR")
        )
        municipios_por_uf: dict[str, list[dict[str, str]]] = defaultdict(list)
        seen_codes: dict[str, set[str]] = defaultdict(set)
        for uf_raw, codigo in pairs:
            sigla = municipios_lookup.uf_sigla(uf_raw)
            if analytics.municipio_ignorado(codigo):
                continue
            if not analytics.municipio_da_uf(codigo, uf_raw):
                continue
            if codigo in seen_codes[sigla]:
                continue
            seen_codes[sigla].add(codigo)
            info = municipios_lookup.lookup(codigo)
            nome = info["n"] if info else codigo
            municipios_por_uf[sigla].append({
                "codigo": codigo,
                "nome": nome,
                "label": f"{nome} ({sigla})" if sigla else nome,
            })
        for lst in municipios_por_uf.values():
            lst.sort(key=lambda m: m["nome"].lower())
        ufs = sorted(municipios_por_uf.keys())
        anos = analytics.available_years()
        return {
            "ufs": ufs,
            "ufs_meta": [{"sigla": s, "label": municipios_lookup.uf_label(s)} for s in ufs],
            "municipios_por_uf": dict(municipios_por_uf),
            "anos": anos,
        }

    payload = agg_cache.cached("filters_v2", "all", _compute) if analytics.caching_enabled() else _compute()
    return JsonResponse(payload)


@require_GET
def map_municipalities(request, uf: str):
    sigla = municipios_lookup.uf_sigla(uf)
    if " — " not in municipios_lookup.uf_label(sigla):
        return JsonResponse({"error": "UF invalida"}, status=400)

    filter_form = DashboardFilterForm(request.GET or None)
    filters = filter_form.to_filters() if request.GET else {}
    filters["uf"] = sigla

    def _compute():
        qs = (
            analytics.apply_filters(analytics.base_queryset(), filters)
            .exclude(ID_MN_OCOR="")
            .values("ID_MN_OCOR")
            .annotate(
                total=Count("id"),
                violencia_sexual=Count("id", filter=Q(VIOL_SEXU="1")),
                trafico=Count("id", filter=Q(VIOL_TRAF="1")),
                exploracao_sexual=Count("id", filter=Q(SEX_EXPLO="1")),
            )
            .order_by("-total")
        )
        municipios: dict[str, dict] = {}
        total_uf = 0
        sem_municipio = 0
        for row in qs:
            codigo = row["ID_MN_OCOR"]
            if analytics.municipio_ignorado(codigo) or not analytics.municipio_da_uf(codigo, sigla):
                sem_municipio += row["total"]
                total_uf += row["total"]
                continue
            info = municipios_lookup.lookup(codigo)
            nome = info["n"] if info else codigo
            municipios[codigo] = {
                "codigo": codigo,
                "nome": nome,
                "total": row["total"],
                "violencia_sexual": row["violencia_sexual"],
                "trafico": row["trafico"],
                "exploracao_sexual": row["exploracao_sexual"],
            }
            total_uf += row["total"]
        return municipios, total_uf, sem_municipio

    if analytics.caching_enabled():
        municipios, total_uf, sem_municipio = agg_cache.cached(
            "mapa_muni_v3", {"uf": sigla, "f": filters}, _compute)
    else:
        municipios, total_uf, sem_municipio = _compute()
    return JsonResponse({
        "uf": sigla,
        "uf_label": municipios_lookup.uf_label(sigla),
        "total": total_uf,
        "sem_municipio": sem_municipio,
        "municipios": municipios,
    })


@require_GET
def dashboard_data(request, key: str):
    dash = analytics.get_dashboard(key)
    if dash is None:
        return JsonResponse({"error": f"Unknown dashboard '{key}'"}, status=404)

    filter_form = DashboardFilterForm(request.GET or None)
    filters = filter_form.to_filters() if request.GET else {}

    def _compute():
        return dash["fn"](filters=filters)

    payload = agg_cache.cached(f"dash:{key}", filters, _compute) if analytics.caching_enabled() else _compute()
    response = {
        "key": dash["key"],
        "title": dash["title"],
        "chart": dash["chart"],
        "period": analytics.period_label(filters),
        "data": payload,
    }
    if dash.get("subtitle"):
        response["subtitle"] = dash["subtitle"]
    return JsonResponse(response)


# --------------------------------------------------------------------------- #
# Mapa de calor — SINAN e SIPIA-CT lado a lado                                 #
# --------------------------------------------------------------------------- #


@require_GET
def mapa_calor(request):
    return render(request, "painel/mapa_calor.html", {
        "fonte_dados": settings.AURORA_FONTE_DADOS,
        "data_extracao": settings.AURORA_DATA_EXTRACAO,
    })


@require_GET
def mapa_calor_data(request):
    """UF × ano das duas fontes. O filtro de ano é aplicado no navegador."""
    from chats.aurora_responde import sipia_ct

    def _sinan():
        return analytics.heatmap_sinan_uf_ano()

    def _sipia():
        return sipia_ct.por_uf_ano()

    sinan = (agg_cache.cached("calor_sinan", "all", _sinan)
             if analytics.caching_enabled() else _sinan())
    sipia = agg_cache.cached("calor_sipia", "all", _sipia) if sipia_ct.table_exists() else _sipia()
    return JsonResponse({
        "sinan": sinan,
        "sipia": sipia,
        "periodo_sinan": analytics.period_label({}),
    })
