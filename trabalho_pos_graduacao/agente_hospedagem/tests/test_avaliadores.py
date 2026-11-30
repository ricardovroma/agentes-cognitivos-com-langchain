from types import SimpleNamespace as NS

from avaliacao import avaliadores, casos
from hospedagem_agente import agent


def par(chamadas, esperadas, alternativas=None, aprovado=None, categoria="sql"):
    run = NS(outputs={"resposta": "x", "ferramentas": chamadas, "aprovado": aprovado})
    example = NS(inputs={"pergunta": "p"}, outputs={"referencia": "r", "ferramentas_esperadas": esperadas,
                                                   "alternativas": alternativas or [], "categoria": categoria})
    return run, example


def test_trajetoria_correta_igual():
    assert avaliadores.trajetoria_correta(*par(["a", "b"], ["a", "b"])) == {"key": "trajetoria_correta", "score": 1}


def test_trajetoria_correta_ordem_nao_importa():
    assert avaliadores.trajetoria_correta(*par(["b", "a"], ["a", "b"]))["score"] == 1


def test_trajetoria_correta_repeticao_nao_importa():
    assert avaliadores.trajetoria_correta(*par(["a", "a", "b"], ["a", "b"]))["score"] == 1


def test_trajetoria_ferramenta_a_mais_reprova():
    assert avaliadores.trajetoria_correta(*par(["a", "b", "c"], ["a", "b"]))["score"] == 0


def test_trajetoria_ferramenta_a_menos_reprova():
    assert avaliadores.trajetoria_correta(*par(["a"], ["a", "b"]))["score"] == 0


def test_trajetoria_aceita_alternativa():
    assert avaliadores.trajetoria_correta(*par(["c"], ["a", "b"], alternativas=[["c"]]))["score"] == 1


def test_trajetoria_vazia_esperada_e_vazia_chamada():
    assert avaliadores.trajetoria_correta(*par([], []))["score"] == 1
    assert avaliadores.trajetoria_correta(*par(["a"], []))["score"] == 0


def test_cobertura_parcial():
    assert avaliadores.trajetoria_cobertura(*par(["a"], ["a", "b"])) == {"key": "trajetoria_cobertura", "score": 0.5}


def test_cobertura_sem_esperadas_e_sem_chamadas():
    assert avaliadores.trajetoria_cobertura(*par([], []))["score"] == 1


def test_cobertura_usa_a_melhor_alternativa():
    assert avaliadores.trajetoria_cobertura(*par(["c"], ["a", "b"], alternativas=[["c"]]))["score"] == 1


def test_verificacao_aprovada_sem_parecer():
    assert avaliadores.verificacao_aprovada(*par([], [], aprovado=None)) == {"key": "verificacao_aprovada", "score": 1}
    assert avaliadores.verificacao_aprovada(*par(["a"], ["a"], aprovado=True))["score"] == 1
    assert avaliadores.verificacao_aprovada(*par(["a"], ["a"], aprovado=False))["score"] == 0


def test_qualidade_no_dummy_devolve_nota_entre_0_e_1():
    resultado = avaliadores.qualidade_resposta(*par(["a"], ["a"]))
    assert resultado["key"] == "qualidade_resposta" and 0 <= resultado["score"] <= 1 and resultado["comment"]


def test_casos_sao_quinze_e_ferramentas_existem():
    nomes = {t.name for t in agent.TODAS_AS_FERRAMENTAS}
    assert len(casos.CASOS) == 15
    for c in casos.CASOS:
        assert {"pergunta", "referencia", "ferramentas_esperadas", "categoria"} <= set(c)
        assert set(c["ferramentas_esperadas"]) <= nomes
        assert all(set(alt) <= nomes for alt in c.get("alternativas", []))
    categorias = [c["categoria"] for c in casos.CASOS]
    assert {k: categorias.count(k) for k in set(categorias)} == {
        "sql": 3, "rag": 3, "clima": 2, "feriados": 1, "combinado": 2, "hardcoded": 1,
        "saudacao": 1, "fora_do_escopo": 1, "armadilha": 1}


def test_nome_do_dataset_muda_com_os_casos():
    assert casos.nome_do_dataset().startswith("agente-hospedagem-")
    assert casos.nome_do_dataset() == casos.nome_do_dataset()


def test_veredito_correto():
    from avaliacao import casos_verificador

    acerto = avaliadores.veredito_correto(NS(outputs={"aprovado": False}), NS(outputs={"aprovado_esperado": False}))
    erro = avaliadores.veredito_correto(NS(outputs={"aprovado": True}), NS(outputs={"aprovado_esperado": False}))
    assert acerto == {"key": "veredito_correto", "score": 1} and erro["score"] == 0
    esperados = [c["aprovado_esperado"] for c in casos_verificador.CASOS_VERIFICADOR]
    assert len(esperados) == 12 and esperados.count(True) == esperados.count(False) == 6


def test_juiz_recebe_a_data_de_hoje():
    assert "hoje" in avaliadores.PROMPT_JUIZ.input_variables
