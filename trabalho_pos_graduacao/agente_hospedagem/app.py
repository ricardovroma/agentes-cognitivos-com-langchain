"""Aplicação Streamlit do Maré: formulários de entrada de dados e chat com o agente.

Uso: uv run streamlit run app.py
"""

from __future__ import annotations

import sys
import uuid
from datetime import timedelta
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from hospedagem_agente import agent, config, db, exemplo, memory, ui  # noqa: E402
from hospedagem_agente.db import ErroDeValidacao  # noqa: E402

st.set_page_config(page_title="Maré — Casa Maré Alta", page_icon="🌊", layout="wide")
db.criar_esquema()  # idempotente: cria o banco na primeira abertura


@st.cache_resource
def obter_agente(modo_dummy: bool, hoje: str):
    """Um agente por processo, com o histórico das conversas em SQLite (sobrevive a reinícios)."""
    return agent.criar_agente(checkpointer=agent.obter_checkpointer_em_disco())


def maré():
    return obter_agente(config.modo_dummy(), config.hoje().isoformat())


st.session_state.setdefault("sessao", uuid.uuid4().hex[:12])
st.session_state.setdefault("mensagens", [])
st.session_state.setdefault("aviso", None)


def avisar(texto: str) -> None:
    st.session_state["aviso"] = texto


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.title("🌊 Maré")
    st.caption(f"{config.IMOVEL['nome']} · {config.IMOVEL['cidade']}")
    secao = st.radio("Seção", ["Chat", "Reservas", "Hóspedes", "Bloqueios", "Lembranças"])
    st.divider()
    st.caption(f"Hoje: {config.hoje().strftime('%d/%m/%Y')}")
    st.caption(f"Conversa: `{st.session_state['sessao']}`")
    if not db.listar_hospedes() and not db.listar_reservas():
        st.info("O banco está vazio.")
        if st.button("Carregar dados de exemplo"):
            exemplo.popular()
            avisar("Dados de exemplo carregados: 15 hóspedes e 30 reservas.")
            st.rerun()

if config.modo_dummy():
    st.warning("Modo dummy: sem chave da OpenAI, o assistente devolve respostas de exemplo. "
               "Banco, formulários e ferramentas de lógica fixa funcionam normalmente.")
if st.session_state["aviso"]:
    st.success(st.session_state["aviso"])
    st.session_state["aviso"] = None


# ------------------------------------------------------------------ chat
def mostrar_mensagem(m: dict) -> None:
    with st.chat_message(m["papel"]):
        for f in m.get("ferramentas", []):
            with st.status(f"🔧 {f['nome']}", state="complete"):
                st.caption("Argumentos")
                st.json(f["argumentos"])
                st.caption("Resultado")
                st.code(f["saida"], language=None)
        st.markdown(m["texto"])
        if m.get("parecer") is not None:
            p = m["parecer"]
            icone = "✅" if p["aprovado"] else "⚠️"
            refeita = " · resposta refeita após reprovação" if m.get("refeita") else ""
            with st.expander(f"{icone} Verificação: {p['cabecalho']}{refeita}"):
                for a in p["afirmacoes"]:
                    marca = {"sustentada": "🟢", "contradita": "🔴", "neutra": "⚪"}[a["rotulo"]]
                    st.markdown(f"{marca} **{a['rotulo']}** — {a['texto']}")
                    if a["evidencia"]:
                        st.caption(f"Evidência: {a['evidencia']}")
                for problema in p["problemas"]:
                    st.markdown(f"🔴 **problema lógico** — {problema}")


def secao_chat() -> None:
    topo = st.columns([5, 1])
    topo[0].subheader("Converse com o Maré")
    if topo[1].button("Nova conversa", use_container_width=True):
        try:
            episodio = memory.registrar_episodio(agent.mensagens_da_sessao(maré(), st.session_state["sessao"]))
        except Exception as erro:  # o resumo é um extra; não pode impedir a nova conversa
            episodio = None
            st.toast(f"Não foi possível resumir a conversa: {erro}")
        st.session_state["sessao"] = uuid.uuid4().hex[:12]
        st.session_state["mensagens"] = []
        if episodio:
            avisar("Conversa encerrada. O resumo dela foi guardado nas lembranças.")
        st.rerun()

    if not st.session_state["mensagens"]:
        st.caption("Experimente: “Quem chega essa semana?” · “Tenho vaga no próximo feriado?” · "
                   "“Vai chover no check-in da Marina?” · “O hóspede pode levar o cachorro?”")
    for m in st.session_state["mensagens"]:
        mostrar_mensagem(m)

    pergunta = st.chat_input("Pergunte sobre reservas, regras da casa, clima, feriados…")
    if not pergunta:
        return
    usuario = {"papel": "user", "texto": pergunta}
    st.session_state["mensagens"].append(usuario)
    mostrar_mensagem(usuario)
    try:
        with st.spinner("O Maré está consultando os dados…"):
            r = agent.responder(pergunta, st.session_state["sessao"], agente=maré())
        resposta = {
            "papel": "assistant", "texto": r.texto, "refeita": r.refeita,
            "ferramentas": [c.model_dump() for c in r.ferramentas],
            "parecer": None if r.parecer is None else {
                "aprovado": r.parecer.aprovado, "cabecalho": r.parecer.resumo().splitlines()[0],
                "afirmacoes": [a.model_dump() for a in r.parecer.afirmacoes],
                "problemas": list(r.parecer.problemas_logicos)},
        }
    except Exception as erro:
        resposta = {"papel": "assistant",
                    "texto": f"Não consegui responder agora ({type(erro).__name__}: {erro}). Tente novamente."}
    st.session_state["mensagens"].append(resposta)
    mostrar_mensagem(resposta)


# ------------------------------------------------------------------ reservas
def secao_reservas() -> None:
    st.subheader("Reservas")
    reservas = db.listar_reservas()
    if reservas:
        st.dataframe([{"id": r["id"], "hóspede": r["hospede_nome"], "check-in": ui.data_br(r["checkin"]),
                       "check-out": ui.data_br(r["checkout"]), "pessoas": r["pessoas"],
                       "valor (R$)": r["valor_total"], "canal": r["canal"], "status": r["status"],
                       "observações": r["observacoes"]} for r in reservas],
                     use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma reserva cadastrada.")

    hospedes = {h["nome"]: h["id"] for h in db.listar_hospedes()}
    st.markdown("#### Nova reserva")
    with st.form("form_reserva"):
        c1, c2, c3 = st.columns(3)
        nome = c1.selectbox("Hóspede", list(hospedes) or ["(cadastre um hóspede primeiro)"], key="reserva_hospede")
        checkin = c2.date_input("Check-in", value=config.hoje() + timedelta(days=30), key="reserva_checkin", format="DD/MM/YYYY")
        checkout = c3.date_input("Check-out", value=config.hoje() + timedelta(days=33), key="reserva_checkout", format="DD/MM/YYYY")
        c4, c5, c6 = st.columns(3)
        pessoas = c4.number_input("Pessoas", min_value=1, max_value=20, value=2, key="reserva_pessoas")
        valor = c5.number_input("Valor total (R$) — 0 calcula pela diária base", min_value=0.0, value=0.0,
                                step=50.0, key="reserva_valor")
        canal = c6.selectbox("Canal", list(db.CANAIS), key="reserva_canal")
        observacoes = st.text_input("Observações (pedidos especiais)", key="reserva_obs")
        if st.form_submit_button("Salvar reserva"):
            hospede_id = hospedes.get(nome)
            erros = ui.validar_formulario_reserva(hospede_id, checkin, checkout, int(pessoas))
            if not erros:
                try:
                    total = float(valor) or ui.valor_sugerido(checkin, checkout)
                    db.criar_reserva(hospede_id, checkin, checkout, int(pessoas), total, canal, observacoes)
                    avisar(f"Reserva de {nome} salva: {checkin:%d/%m/%Y} a {checkout:%d/%m/%Y}, R$ {total:.2f}.")
                    st.rerun()
                except ErroDeValidacao as erro:
                    erros = [str(erro)]
            for e in erros:
                st.error(e)

    confirmadas = [r for r in reservas if r["status"] == "confirmada"]
    if confirmadas:
        st.markdown("#### Cancelar reserva")
        with st.form("form_cancelar"):
            escolhida = st.selectbox("Reserva confirmada", confirmadas, format_func=ui.rotulo_reserva, key="cancelar_reserva")
            if st.form_submit_button("Cancelar reserva"):
                db.cancelar_reserva(escolhida["id"])
                avisar(f"Reserva {ui.rotulo_reserva(escolhida)} cancelada.")
                st.rerun()


# ------------------------------------------------------------------ hóspedes
def secao_hospedes() -> None:
    st.subheader("Hóspedes")
    hospedes = db.listar_hospedes()
    if hospedes:
        st.dataframe([{"id": h["id"], "nome": h["nome"], "telefone": h["telefone"], "e-mail": h["email"],
                       "país": h["pais"], "observações": h["observacoes"]} for h in hospedes],
                     use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum hóspede cadastrado.")
    st.markdown("#### Novo hóspede")
    with st.form("form_hospede"):
        c1, c2 = st.columns(2)
        nome = c1.text_input("Nome", key="hospede_nome")
        telefone = c2.text_input("Telefone", key="hospede_telefone")
        c3, c4 = st.columns(2)
        email = c3.text_input("E-mail", key="hospede_email")
        pais = c4.text_input("País", value="Brasil", key="hospede_pais")
        observacoes = st.text_input("Observações", key="hospede_obs")
        if st.form_submit_button("Salvar hóspede"):
            try:
                db.criar_hospede(nome, telefone, email, pais, observacoes)
                avisar(f"Hóspede {nome.strip()} cadastrado.")
                st.rerun()
            except ErroDeValidacao as erro:
                st.error(str(erro))


# ------------------------------------------------------------------ bloqueios
def secao_bloqueios() -> None:
    st.subheader("Bloqueios do calendário")
    bloqueios = db.listar_bloqueios()
    if bloqueios:
        st.dataframe([{"id": b["id"], "início": ui.data_br(b["inicio"]), "fim (dia liberado)": ui.data_br(b["fim"]),
                       "motivo": b["motivo"]} for b in bloqueios], use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum bloqueio cadastrado.")
    st.markdown("#### Novo bloqueio")
    with st.form("form_bloqueio"):
        c1, c2 = st.columns(2)
        inicio = c1.date_input("Primeiro dia bloqueado", value=config.hoje() + timedelta(days=60), key="bloqueio_inicio", format="DD/MM/YYYY")
        fim = c2.date_input("Dia em que volta a ficar livre", value=config.hoje() + timedelta(days=62), key="bloqueio_fim", format="DD/MM/YYYY")
        motivo = st.text_input("Motivo", key="bloqueio_motivo")
        if st.form_submit_button("Salvar bloqueio"):
            try:
                db.criar_bloqueio(inicio, fim, motivo)
                avisar(f"Bloqueio salvo: {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}.")
                st.rerun()
            except ErroDeValidacao as erro:
                st.error(str(erro))
    if bloqueios:
        with st.form("form_remover_bloqueio"):
            escolhido = st.selectbox("Remover bloqueio", bloqueios, key="remover_bloqueio",
                                     format_func=lambda b: f"#{b['id']} — {b['motivo']} ({ui.data_br(b['inicio'])} a {ui.data_br(b['fim'])})")
            if st.form_submit_button("Remover bloqueio"):
                db.remover_bloqueio(escolhido["id"])
                avisar("Bloqueio removido.")
                st.rerun()


# ------------------------------------------------------------------ lembranças
def secao_lembrancas() -> None:
    st.subheader("Lembranças do Maré (memória de longo prazo)")
    st.caption("Fatos e preferências que o assistente guardou (semânticas) e resumos de conversas encerradas "
               "(episódicas). Valem entre conversas e sobrevivem a reinícios da aplicação.")
    lembrancas = memory.obter_memoria().listar()
    if not lembrancas:
        st.info("Nenhuma lembrança guardada ainda. No chat, diga por exemplo: "
                "“Lembre que o João sempre pede check-in antecipado.”")
    for l in lembrancas:
        c1, c2 = st.columns([8, 1])
        c1.markdown(f"**{l.tipo}** · {ui.data_br(l.criada_em)} — {l.texto}")
        if c2.button("Apagar", key=f"apagar_{l.id}"):
            memory.obter_memoria().apagar(l.id)
            avisar("Lembrança apagada.")
            st.rerun()


{"Chat": secao_chat, "Reservas": secao_reservas, "Hóspedes": secao_hospedes,
 "Bloqueios": secao_bloqueios, "Lembranças": secao_lembrancas}[secao]()
