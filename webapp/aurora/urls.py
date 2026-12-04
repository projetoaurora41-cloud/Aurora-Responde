from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.views.generic import RedirectView
from django.urls import include, path

from chats.aurora_responde import views as chat_views
from core import views as core_views
from mapas import views as mapas_views
from painel import views as painel_views

urlpatterns = [
    path("admin/", admin.site.urls),

    # `/` = Início. O painel Aurora e o chat ficam em rotas próprias.
    path("", painel_views.inicio, name="home"),
    path("links-uteis/", painel_views.links_uteis, name="links_uteis"),
    path("perguntas-frequentes/", painel_views.perguntas_frequentes, name="perguntas_frequentes"),
    # Endereço antigo citado em materiais (relatório 30/11, item 26): /ajuda dava 404.
    path("ajuda/", RedirectView.as_view(pattern_name="perguntas_frequentes", permanent=True)),
    path("aurora/", painel_views.dashboards, name="dashboards"),
    path("aurora/distribuicao-geografica/", painel_views.distribuicao_geografica, name="distribuicao_geografica"),
    path("aurora/mapa-de-calor/", painel_views.mapa_calor, name="mapa_calor"),
    path("aurora/api/mapa-calor/", painel_views.mapa_calor_data, name="mapa_calor_data"),
    path("aurora/api/filters/", painel_views.filter_options, name="filter_options"),
    path("aurora/api/dashboard/<str:key>/", painel_views.dashboard_data, name="dashboard_data"),
    path("aurora/api/mapa/municipios/<str:uf>/", painel_views.map_municipalities, name="map_municipalities"),
    path("aurora/api/sipiact/filtros/", mapas_views.sipiact_filtros, name="sipiact_filtros"),
    path("aurora/api/sipiact/uf/", mapas_views.sipiact_uf, name="sipiact_uf"),
    path("aurora-responde/", chat_views.aurora_home, name="aurora_responde"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", core_views.signup, name="signup"),

    # Endpoints do chat (nova conversa, enviar mensagem, excluir, relatório).
    path("series-temporais/chat/", include(
        ("chats.aurora_responde.urls", "chat"), namespace="chat")),
]
