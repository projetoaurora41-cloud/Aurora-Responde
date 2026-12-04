# Correções do relatório de erros de 30/11/2026 (João Sena)

Itens 4, 5, 14, 16, 17, 18, 22, 23 e 25: Rafael (commits de 02/12).
Demais itens: esta rodada (04/12).

| Item | O que mudou |
|------|-------------|
| 1 | Nova entrada na base jurídica: trabalho infantil (CF art. 7º, XXXIII; ECA arts. 60 e 67; CP arts. 136 e 149). |
| 2 | Art. 217-A reconhece "transar/sexo/relação com menina de 13 anos", consentimento etc. |
| 3 | Tráfico (CP 149-A / ECA 239) reconhece "levar para outro país", "vender criança". |
| 1–3 | A busca por palavras soltas só entra quando a pergunta cita lei/artigo; sem tema reconhecido, o assistente diz que não encontrou e sugere exemplos (não chuta artigo). |
| 6 | Sinônimos e linguagem comum (punição, cadeia, prostituição, conselheiros, mandato, tirar de casa, escuta, "ate quantos anos e crianca"). Pergunta sem nenhum sinal de dados recebe "não entendi" + exemplos, e não a série nacional. |
| 7 | Capital sem preposição ("tem Salvador"), ranking com "tem mais"/"quais cidades", perfil "meninas ou meninos", "como faço para filtrar o painel". |
| 8 | "Registros/atendimentos do Conselho Tutelar" vão ao SIPIA-CT, não ao SINAN. |
| 9 | Pergunta de população: resposta fixa (não está na base; IBGE). |
| 10, 13, 19 | **Recorte padrão de 0 a 17 anos** (inclui menores de 1 ano) em todo o painel e no assistente. "Estupro de vulnerável" conta violência sexual de 0 a 13 anos. Mapa: notificações com UF nula agora entram em `sem_uf` (mapa + sem_uf = cartão). |
| 11 | Coberto pelo commit do Rafael (ano por `DT_NOTIFIC`). |
| 12 | O "2009" do SIPIA-CT é o bloco acumulado out/2009–dez/2022 (um único CSV por indicador). Agora aparece como "2009–2022 (acumulado)" no assistente e no mapa; o exemplo do quadro "Tipos de consulta" foi trocado. |
| 15 | Cache das agregações em arquivo (ou Valkey), 24 h, versionado; comando `aquecer_cache`; tela de espera com tempo decorrido e aviso de até 2 min no lugar das etapas por relógio. |
| 21 | Fonte, recorte e data de extração no topo do painel (`AURORA_DATA_EXTRACAO` no `.env`); último mês da série marcado como "(preliminar)". |
| 26 | `/ajuda` redireciona para as Perguntas Frequentes. Redirecionamento de `dashboard.*` é no proxy (abaixo). |

## Fora do código (precisa de ação no servidor ou nos materiais)

- **Item 20 (Espírito Santo a partir de 2022)**: conferir a carga das tabelas `VIOLBR22` a `VIOLBR25` para `SG_UF_OCOR = '32'/'ES'`.
- **Item 12 (2024 no SIPIA-CT)**: em `SIPIA-CT/2024/` há um arquivo de jan–jul e outro só de jul (julho pode estar somado duas vezes) e não há o de novembro para "Sexo". Conferir a carga.
- **Item 24**: o roteiro do vídeo e o deck não estão no repositório; alinhar o menu (sem "Dados Demográficos" e "Fale Conosco") ou publicar essas áreas.
- **Item 26**: redirecionar o endereço antigo no proxy reverso, por exemplo no nginx:

```nginx
server {
    server_name dashboard.projetoauroramjsp.com.br;
    return 301 https://assistente.projetoauroramjsp.com.br$request_uri;
}
```

## Depois do deploy

```bash
python manage.py aquecer_cache --limpar        # pode rodar com nohup em segundo plano
```

Defina no `.env`: `AURORA_DATA_EXTRACAO=dd/mm/aaaa` (data da extração do SINAN).
Os totais do painel caem (todas as idades → 0 a 17 anos); números citados no
Relatório 4 com o total de todas as idades precisam ser revistos.
