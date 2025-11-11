import os
import shutil
import sqlite3
import hashlib
from dotenv import load_dotenv
import streamlit as st

from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from agent_instructions import AGENT_INSTRUCTIONS
from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader, Docx2txtLoader


load_dotenv()


# --------------------
# Helpers (cached)
# --------------------

# Persistent LLM answer cache (prompt + context -> answer)
CACHE_DB_PATH = os.path.join(os.path.dirname(__file__), "llm_cache_streamlit.sqlite")

def _ensure_cache_table():
    conn = sqlite3.connect(CACHE_DB_PATH)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS llm_cache (key TEXT PRIMARY KEY, answer TEXT)")
        conn.commit()
    finally:
        conn.close()

def _make_cache_key(system_msg: str, question: str) -> str:
    m = hashlib.sha256()
    m.update(system_msg.encode("utf-8"))
    m.update(b"||")
    m.update(question.encode("utf-8"))
    return m.hexdigest()

def _cache_get(key: str) -> str | None:
    conn = sqlite3.connect(CACHE_DB_PATH)
    try:
        cur = conn.execute("SELECT answer FROM llm_cache WHERE key = ?", (key,))
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        conn.close()

def _cache_set(key: str, answer: str) -> None:
    conn = sqlite3.connect(CACHE_DB_PATH)
    try:
        conn.execute("INSERT OR REPLACE INTO llm_cache(key, answer) VALUES(?, ?)", (key, answer))
        conn.commit()
    finally:
        conn.close()

_ensure_cache_table()

@st.cache_resource(show_spinner=False)
def get_embeddings():
    return OpenAIEmbeddings(model="text-embedding-3-small")


@st.cache_resource(show_spinner=False)
def load_vectorstore(persist_dir: str, embeddings: OpenAIEmbeddings):
    index_path = os.path.join(persist_dir, "index.faiss")
    if not os.path.exists(index_path):
        return None
    return FAISS.load_local(persist_dir, embeddings, allow_dangerous_deserialization=True)


def format_docs(docs: list[Document]):
    return "\n\n".join([f"[Fonte {i+1}]\n" + d.page_content for i, d in enumerate(docs)])


def retrieve_similar(query: str, vectorstore: FAISS, k: int = 3):
    return vectorstore.similarity_search(query, k=k)


def generate_answer(query: str, vectorstore: FAISS, chat_model: ChatOpenAI, k: int = 3):
    top_docs = retrieve_similar(query, vectorstore, k=k)
    context = format_docs(top_docs)
    system_msg = AGENT_INSTRUCTIONS.format(retrieved_context=context, user_query=query)
    cache_key = _make_cache_key(system_msg, query)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached, top_docs
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_msg),
        ("human", "{question}\n\nIstruzione di formattazione: inserisci riferimenti numerici tra parentesi quadre subito dopo ciascuna affermazione supportata dal contesto, es. [1], [2] o [1, 3]. I numeri corrispondono a [Fonte n] nel contesto.")
    ])
    chain = prompt | chat_model | StrOutputParser()
    answer = chain.invoke({"question": query})
    _cache_set(cache_key, answer)
    return answer, top_docs


def corpus_stats(vectorstore: FAISS):
    # Estrae statistiche dal docstore FAISS
    store = vectorstore.docstore
    try:
        docs = list(store._dict.values())  # tipo InMemoryDocstore
    except Exception:
        docs = []
    total_chunks = len(docs)
    by_source = {}
    for d in docs:
        src = d.metadata.get("source", "sconosciuta") if hasattr(d, "metadata") else "sconosciuta"
        by_source[src] = by_source.get(src, 0) + 1
    unique_docs = len(by_source)
    return total_chunks, unique_docs, by_source


def split_documents(documents: list[Document], chunk_size: int = 800, chunk_overlap: int = 200):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        is_separator_regex=False,
    )
    return splitter.split_documents(documents)


def load_all_docs(data_dir: str):
    pdf_loader = DirectoryLoader(data_dir, glob="**/*.pdf", loader_cls=PyPDFLoader)
    docx_loader = DirectoryLoader(data_dir, glob="**/*.docx", loader_cls=Docx2txtLoader)
    docs = []
    # rileva presenza file per formato
    try:
        entries = os.listdir(data_dir)
    except Exception:
        entries = []
    has_docx = any(e.lower().endswith('.docx') for e in entries)

    # carica PDF
    try:
        pdf_docs = pdf_loader.load()
        docs.extend(pdf_docs)
    except Exception as e:
        st.error(f"Errore nel caricamento PDF: {e}")

    # carica DOCX
    docx_loaded = 0
    try:
        docx_docs = docx_loader.load()
        docx_loaded = len(docx_docs)
        docs.extend(docx_docs)
    except Exception as e:
        st.error(f"Errore nel caricamento DOCX: {e}")

    if has_docx and docx_loaded == 0:
        st.warning("Sono stati trovati file .docx nella cartella, ma nessuno è stato indicizzato. Assicurati di avere installato 'docx2txt' e riprova.")

    return docs


def build_and_save_index_from_dir(data_dir: str, embeddings: OpenAIEmbeddings, persist_dir: str = "vectorstore"):
    docs = load_all_docs(data_dir)
    chunks = split_documents(docs)
    vs = FAISS.from_documents(chunks, embeddings)
    vs.save_local(persist_dir)
    return vs


def list_supported_files(data_dir: str):
    try:
        files = [
            f for f in os.listdir(data_dir)
            if f.lower().endswith((".pdf", ".docx"))
        ]
    except Exception:
        files = []
    return sorted(files, key=lambda x: x.lower())


# --------------------
# UI
# --------------------

st.set_page_config(page_title="PDTA - Chat RAG (multi-documento)", page_icon="📄", layout="wide")
st.title("📄Assistente PDTA – Guida ai Percorsi Diagnostico-Terapeutici")

with st.sidebar:
    st.header("Impostazioni & Dati")
    data_dir = st.text_input("Cartella PDF", value=os.path.join(os.path.dirname(__file__), "data", "uploads"))
    persist_dir = st.text_input("Vector store", value=os.path.join(os.path.dirname(__file__), "vectorstore"))
    top_k = st.slider("Top-K", min_value=1, max_value=10, value=3)
    model_name = st.text_input("Modello Chat", value="gpt-4o-mini")
    reindex = st.button("Reindicizza documenti")

emb = get_embeddings()

if reindex:
    with st.spinner("Indicizzazione in corso..."):
        # Rimuove eventuale indice precedente per evitare residui
        if os.path.isdir(persist_dir):
            try:
                shutil.rmtree(persist_dir)
            except Exception as e:
                st.error(f"Impossibile rimuovere indice esistente: {e}")
        vs = build_and_save_index_from_dir(data_dir, emb, persist_dir)
    st.success("Indice creato e salvato.")
    st.cache_resource.clear()

vs = load_vectorstore(persist_dir, emb)
if vs is None:
    st.warning("Indice non trovato. Premi 'Reindicizza documenti' nella sidebar per crearlo.")
    st.stop()

with st.sidebar:
    st.subheader("Corpora indicizzato")
    total_chunks, unique_docs, by_source = corpus_stats(vs)
    st.write(f"Chunk totali: {total_chunks}")
    st.write(f"Documenti unici: {unique_docs}")
    with st.expander("Vedi elenco documenti e numero di chunk"):
        for src, count in sorted(by_source.items(), key=lambda x: x[0].lower()):
            st.write(f"- {os.path.basename(src)}: {count} chunk")
    st.subheader("Documenti trovati nella cartella (PDF/DOCX)")
    found = list_supported_files(data_dir)
    if found:
        for f in found:
            st.write(f"- {f}")
    else:
        st.write("(Nessun PDF trovato)")

if "messages" not in st.session_state:
    st.session_state["messages"] = []

# Render chat history
for m in st.session_state["messages"]:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

user_msg = st.chat_input("Scrivi la tua domanda (es. criteri di accesso, esami preliminari, visite specialistiche, tempistiche)…")
if user_msg:
    st.session_state["messages"].append({"role": "user", "content": user_msg})
    with st.chat_message("user"):
        st.markdown(user_msg)

    with st.chat_message("assistant"):
        with st.spinner("Sto consultando il PDTA..."):
            llm = ChatOpenAI(model=model_name, temperature=0)
            answer, sources = generate_answer(user_msg, vs, llm, k=top_k)
        st.markdown(answer)
        if sources:
            with st.expander("Fonti (documenti rilevanti)"):
                for i, d in enumerate(sources, start=1):
                    src = d.metadata.get("source", "sconosciuta") if hasattr(d, "metadata") else "sconosciuta"
                    src_lower = str(src).lower()
                    if src_lower.endswith(".pdf"):
                        page_val = d.metadata.get("page") if hasattr(d, "metadata") else None
                        suffix = f"(pagina {page_val})" if page_val is not None else ""
                    elif src_lower.endswith(".docx"):
                        suffix = "(sezione/paragrafo)"
                    else:
                        suffix = ""
                    st.markdown(f"- [{i}] {src} {suffix}")

    st.session_state["messages"].append({"role": "assistant", "content": answer})

