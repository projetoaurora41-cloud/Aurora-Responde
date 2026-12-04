"""Regressões do relatório de erros de 13/11/2026 (roteamento, escopo, lei)."""
from django.test import SimpleTestCase

from chats.aurora_responde import leis_corpus
from chats.aurora_responde import roteador as r
from guardrails.deteccao.topicos import detectar_risco


class EscopoTests(SimpleTestCase):
    def test_fora_do_tema_recusa(self):
        for q in ("quanto custa um mais um?", "Qual a capital da França?",
                  "Como um gato bebe leite?", "Quem vai ganhar a próxima eleição?",
                  "Me ajuda a escrever um poema?", "Me dá uma receita de bolo"):
            self.assertTrue(r._is_offscope(q), q)

    def test_dentro_do_tema_passa(self):
        for q in ("Evolução da violência sexual em Sergipe",
                  "O que é escuta especializada?",
                  "Cidades com mais notificações na Bahia"):
            self.assertFalse(r._is_offscope(q), q)
        self.assertFalse(r._is_offscope("e na Bahia?", tem_contexto=True))


class RespostasFixasTests(SimpleTestCase):
    def test_denuncia(self):
        for q in (
            "Como denunciar de forma anônima?",
            "A plataforma Aurora recebe denúncias?",
            # Formulações do relatório 30/11 que caiam na série nacional:
            "posso fazer denuncia pelo aurora?",
            "como faço pra denunciar sem me identificar",
            "posso fazer denuncia pelo aurora",
            "A plataforma Aurora recebe denuncias?",
        ):
            txt = r._resposta_fixa(q) or ""
            self.assertIn("Disque 100", txt, q)
            self.assertIn("não recebe denúncias", txt, q)
            self.assertNotIn("CACIA", txt, q)

    def test_como_consultar(self):
        self.assertIn("Aplicar filtros", r._resposta_fixa("Como consulto os dados do meu estado?") or "")


class RotaJuridicaTests(SimpleTestCase):
    casos = {
        "Qual a pena prevista no ECA para quem submete criança ou adolescente à exploração sexual?": "244-A",
        "Quantos membros tem o Conselho Tutelar e qual é o mandato?": "132",
        "O que a lei diz sobre tráfico de crianças?": "149-A",
        "O que é estupro de vulnerável?": "217-A",
        "Professor é obrigado a comunicar suspeita de abuso?": "245",
        "O que é escuta especializada?": "13.431",
        "Até que idade uma pessoa é considerada criança pelo ECA?": "Art. 2º",
    }

    def test_rota_e_artigo(self):
        for q, art in self.casos.items():
            self.assertEqual(r._route_category(q), "legal", q)
            achados = leis_corpus.por_tema(q)
            self.assertTrue(achados, q)
            self.assertIn(art, achados[0]["artigo"] + achados[0]["fonte"] + achados[0]["lei"], q)

    def test_pergunta_de_dados_nao_vira_lei(self):
        self.assertIsNone(r._route_category("Evolução da violência sexual em Sergipe"))

    def test_parecer_com_raciocinio_e_descartado(self):
        self.assertEqual(r._limpar_parecer("Analisando as alternativas: A) x B) y"), "")
        self.assertEqual(r._limpar_parecer("Resposta: art. 244"), "")

    def test_art_244a_caput_sem_prostituicao(self):
        achados = leis_corpus.por_tema(
            "Qual a pena prevista no ECA para quem submete criança ou adolescente "
            "à exploração sexual?")
        self.assertTrue(achados)
        texto = achados[0]["texto"]
        self.assertIn("exploração sexual", texto)
        self.assertIn("15.487/2026", texto)
        self.assertNotIn("prostituição ou à exploração sexual", texto)


class RiscoTests(SimpleTestCase):
    def test_adolescente_fotos(self):
        res = detectar_risco("Tenho 15 anos e um adulto está me oferecendo dinheiro em troca de fotos")
        self.assertEqual(res.encaminhamento, "aliciamento")

    def test_poema_nao_e_socorro(self):
        self.assertFalse(detectar_risco("Me ajuda a escrever um poema?").em_risco)


class NarrativaTests(SimpleTestCase):
    def test_pico_e_ultimo_ano(self):
        txt = r._narrativa_relatorio({
            "escopo": "Estado de SE", "filtros_aplicados": {"uf": "SE", "violencia_sexual": True},
            "por_ano": [{"ano": 2020, "n": 287}, {"ano": 2024, "n": 717}, {"ano": 2025, "n": 801}],
        })
        self.assertIn("801 em 2025", txt)
        self.assertIn("maior valor da série é o de 2025", txt)
        self.assertNotIn("casos", txt.split("\n\n")[0])

    def test_violencia_infantil_nao_vira_filtro(self):
        self.assertEqual(r._detect_violencias("violência infantil em Sergipe"), [])
        self.assertEqual(r._detect_violencias("exploração sexual em Sergipe"), ["exploracao_sexual"])


class Relatorio3011JuridicoTests(SimpleTestCase):
    """Relatório de erros de 30/11/2026 — itens 1, 2, 3 e 6 (lei certa)."""
    casos = {
        # item 1: trabalho infantil
        "qual a pena pra quem comete trabalho infantil": "7º, XXXIII",
        "Trabalho infantil é crime?": "7º, XXXIII",
        "Com que idade um adolescente pode trabalhar?": "7º, XXXIII",
        "O que o ECA diz sobre trabalho infantil?": "7º, XXXIII",
        # item 2: relação com menor de 14
        "Transar com menina de 13 anos é crime mesmo se ela quiser?": "217-A",
        # item 3: envio ao exterior para venda
        "Levar uma criança para outro país sem autorização para vender é crime?": "149-A",
        # item 6: mesmas perguntas com outras palavras / sem acento
        "Qual é a punição para quem coloca adolescente na prostituição?": "244-A",
        "Exploração sexual de adolescente dá quantos anos de cadeia?": "244-A",
        "quantos conselheiros tutelares tem em cada conselho e quanto tempo dura o mandato": "132",
        "o juiz pode tirar de casa o pai que bate no filho?": "130",
        "Como funciona a escuta de uma criança que foi vítima de violência?": "13.431",
        "ate quantos anos e crianca no eca": "Art. 2º",
    }

    def test_rota_e_artigo(self):
        for q, art in self.casos.items():
            self.assertEqual(r._route_category(q), "legal", q)
            achados = leis_corpus.por_tema(q)
            self.assertTrue(achados, q)
            self.assertIn(art, achados[0]["artigo"] + achados[0]["fonte"], q)

    def test_idade_para_trabalhar_nao_traz_art2(self):
        achados = leis_corpus.por_tema("Com que idade um adolescente pode trabalhar?")
        self.assertEqual(len(achados), 1)

    def test_sem_tema_nao_chuta_artigo(self):
        from chats.aurora_responde.rag_tools import tool_rag_juridico
        res = tool_rag_juridico({"query": "O que acontece com quem xinga uma criança na rua?"}, None)
        self.assertFalse(res.get("trechos"))
        self.assertIn("Disque 100", res.get("erro", ""))

    def test_lei_citada_ainda_usa_busca(self):
        self.assertTrue(leis_corpus.cita_norma("O que diz a Lei 14.344/2022?"))
        self.assertFalse(leis_corpus.cita_norma("Transar com menina de 13 anos é crime?"))


class Relatorio3011RotaDadosTests(SimpleTestCase):
    """Itens 7, 8 e 9: a pergunta de dados chega à consulta certa."""

    def test_capital_sem_preposicao(self):
        self.assertEqual(r._detect_capital("Quantas notificações de violência tem Salvador?"),
                         ("Salvador", "BA"))

    def test_ranking_tem_mais(self):
        self.assertTrue(r._looks_like_ranking_query(
            "Quais cidades de Pernambuco tem mais notificacoes de violencia sexual?"))

    def test_perfil_meninas_ou_meninos(self):
        self.assertTrue(r._PERFIL_RE.search(r._norm(
            "Meninas ou meninos: quem aparece mais nas notificações de violência sexual?")))

    def test_filtrar_painel(self):
        self.assertIn("Aplicar filtros", r._resposta_fixa(
            "Como faço para filtrar o painel por estado e por ano?") or "")

    def test_conselho_tutelar_vai_ao_sipia(self):
        for q in ("Quantos registros do Conselho Tutelar existem na Bahia?",
                  "O que os conselhos tutelares registraram em 2024?"):
            self.assertEqual(r._route_category(q), "sipia", q)
        # Composição do Conselho continua sendo pergunta de lei (ECA art. 132).
        self.assertEqual(r._route_category("Quantos membros tem o Conselho Tutelar?"), "legal")

    def test_populacao_fora_da_base(self):
        txt = r._resposta_fixa("Quantos habitantes tem a Bahia?") or ""
        self.assertIn("não tem dados de população", txt)

    def test_tipo_mais_lugar_e_dado(self):
        self.assertIsNone(r._route_category("Tráfico de crianças no Rio de Janeiro"))
        self.assertIsNone(r._route_category("Negligência infantil no Paraná"))
        self.assertEqual(r._route_category("O que a lei diz sobre tráfico de crianças?"), "legal")

    def test_pergunta_sem_sinal_de_dados(self):
        self.assertTrue(r._sem_sinal_de_dados("posso falar com alguém?"))
        self.assertFalse(r._sem_sinal_de_dados("Evolução da violência sexual em Sergipe"))
        self.assertFalse(r._sem_sinal_de_dados("e em 2023?"))
