from langchain_community.document_loaders.pdf import PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from dotenv import load_dotenv
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
import os
from agent_instructions import AGENT_INSTRUCTIONS
import sqlite3
import hashlib


load_dotenv()

# Cache LLM personalizzata su SQLite (prompt + contesto -> risposta)
CACHE_DB_PATH = os.path.join(os.path.dirname(__file__), "llm_cache.sqlite")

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

 

# Carica i PDF dalla cartella data/uploads
def load_pdf(pdf_path):
    document_loader = PyPDFDirectoryLoader(pdf_path)
    return document_loader.load()

# Suddivide i documenti in chunk
def split_documents(documents: list[Document]):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=800, 
        chunk_overlap=200,
        length_function=len,
        is_separator_regex=False,
        )
    return text_splitter.split_documents(documents)

# Ottiene gli embeddings per i chunk
def getEmbeddings():
    embeddings = OpenAIEmbeddings(
        model="text-embedding-3-small"
    )
    return embeddings

def embed_chunks(chunks: list[Document], embeddings):
    texts = [chunk.page_content for chunk in chunks]
    vectors = embeddings.embed_documents(texts)
    return vectors

def build_and_persist_faiss_index(chunks: list[Document], embeddings, persist_dir: str = "vectorstore"):
    vectorstore = FAISS.from_documents(chunks, embeddings)
    vectorstore.save_local(persist_dir)
    return vectorstore

def load_faiss_index(persist_dir: str, embeddings):
    # allow_dangerous_deserialization richiesto da FAISS load
    return FAISS.load_local(persist_dir, embeddings, allow_dangerous_deserialization=True)

def retrieve_similar(query: str, vectorstore: FAISS, k: int = 5):
    return vectorstore.similarity_search(query, k=k)

def format_docs(docs: list[Document]):
    return "\n\n".join([f"[Fonte {i+1}]\n" + d.page_content for i, d in enumerate(docs)])

def generate_answer(query: str, vectorstore: FAISS, llm: ChatOpenAI, k: int = 5):
    top_docs = retrieve_similar(query, vectorstore, k=k)
    context = format_docs(top_docs)
    system_msg = AGENT_INSTRUCTIONS.format(pdta_text=context)
    # Cache lookup
    cache_key = _make_cache_key(system_msg, query)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached, top_docs
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_msg),
        ("human", "{question}\n\nIstruzione di formattazione: inserisci riferimenti numerici tra parentesi quadre subito dopo ciascuna affermazione supportata dal contesto, es. [1], [2] o [1, 3]. I numeri corrispondono a [Fonte n] nel contesto.")
    ])
    chain = prompt | llm | StrOutputParser()
    answer = chain.invoke({"question": query})
    _cache_set(cache_key, answer)
    return answer, top_docs


embeddings = getEmbeddings()
persist_dir = "vectorstore"

# Carica l'indice se esiste, altrimenti costruiscilo e salvalo
index_path = os.path.join(persist_dir, "index.faiss")
if os.path.exists(index_path):
    vs = load_faiss_index(persist_dir, embeddings)
    print("Vector store FAISS caricato dalla cartella 'vectorstore'.")
else:
    documents = load_pdf("data/uploads")
    chunks = split_documents(documents)
    print(chunks[0])
    vs = build_and_persist_faiss_index(chunks, embeddings, persist_dir=persist_dir)
    print("Vector store FAISS creato e salvato nella cartella 'vectorstore'.")

# Step: retrieval + generazione risposta con LLM
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
example_query = "Paziente donna di 59 anni, fumatrice, con tosse persistente e dolore toracico localizzato.RX torace ha mostrato un piccolo nodulo apicale destro di 1,2 cm. Quali sono i prossimi accertamenti raccomandati dal PDTA prima di un eventuale invio allo IOV?"
answer, source_docs = generate_answer(example_query, vs, llm, k=5)
print("\nRisposta:\n" + answer)
print("\nFonti:")
for i, d in enumerate(source_docs, start=1):
    src = d.metadata.get("source", "sconosciuta") if hasattr(d, "metadata") else "sconosciuta"
    src_lower = str(src).lower()
    if src_lower.endswith(".pdf"):
        page_val = d.metadata.get("page") if hasattr(d, "metadata") else None
        suffix = f"(pagina {page_val})" if page_val is not None else ""
    elif src_lower.endswith(".docx"):
        suffix = "(sezione/paragrafo)"
    else:
        suffix = ""
    print(f"- [{i}] {src} {suffix}")