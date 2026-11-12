import os
import streamlit as st
from langchain_openai import ChatOpenAI
from langchain.tools import tool
from langchain.agents import create_agent 
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.callbacks.streamlit import StreamlitCallbackHandler

from dotenv import load_dotenv

load_dotenv()  # Carrega as variáveis do arquivo .env

# 1. SETUP DE PAGINA E MOCK DAS FERRAMENTAS
st.set_page_config(page_title="AskBug AI", page_icon="🍕")
st.title("🍕 AskBug - Seu Restaurante Digital")

@tool
def add_to_cart(item_name: str, item_price: float) -> str:
    """Adiciona um item ao carrinho. Use quando o usuario confirmar a compra."""
    return f"Item '{item_name}' adicionado ao carrinho por EUR {item_price}."

@tool
def document_search(query: str) -> str:
    """Busca informacoes normativas de seguranca alimentar."""
    return "Temos a certificacao HACCP."

toolkit = [add_to_cart, document_search]
llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0,
    default_headers={"Accept-Encoding": "gzip, deflate"}
)

# criacao do agente
system_prompt_text = (
    "Voce e o AskBug, assistente da Piadineria. "
    "Responda de forma amigavel e utilize as ferramentas quando necessario. "
    "Quando adicionar ao carrinho, retorne apenas o sucesso da acao."
)

agent = create_agent(
    model=llm,
    tools=toolkit,
    system_prompt=system_prompt_text,
)

# 3. GERENCIAMENTO DE ESTADO NO STREAMLIT
if "messages" not in st.session_state:
    st.session_state.messages = []

if "steps" not in st.session_state:
    st.session_state.steps = {}

# renderizacao da interface grafica e chat 
for idx, message in enumerate(st.session_state.messages):
    role = message["role"]
    with st.chat_message(role):
        # Renderiza passos intermediarios de ferramentas
        for step in st.session_state.steps.get(str(idx), []):
            if step[0].tool == "_Exception":
                continue
            with st.status(f"**{step[0].tool}**: {step[0].tool_input}", state="complete"):
                st.write(step[1])
        st.write(message["content"])

# caixa de Input do usuario
if user_input := st.chat_input("O que voce deseja pedir hoje?"):
    st.chat_message("user").write(user_input)
    st.session_state.messages.append({"role": "user", "content": user_input})

    # Container de Resposta do Assistente
    with st.chat_message("assistant"):
        st_cb = StreamlitCallbackHandler(st.container(), expand_new_thoughts=False)
        
        # Invocacao direta do agente passando o historico armazenado no session_state
        response = agent.invoke(
            {"messages": st.session_state.messages},
            {"callbacks": [st_cb]}
        )
        
        # Extrai a resposta final do agente (formato padrao de mensagens de saida)
        ai_output = response["messages"][-1].content
        st.write(ai_output)

        # Adiciona a resposta da IA ao historico de sessao
        st.session_state.messages.append({"role": "assistant", "content": ai_output})
        
        # Salva eventuais passos intermediarios vinculados ao indice da mensagem atual
        if "intermediate_steps" in response:
            msg_index = len(st.session_state.messages) - 1
            st.session_state.steps[str(msg_index)] = response["intermediate_steps"]
