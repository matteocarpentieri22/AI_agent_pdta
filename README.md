# AI RAG Agent per PDTA

Assistente AI basato su RAG (Retrieval-Augmented Generation) per consultare i Percorsi Diagnostico-Terapeutici Assistenziali (PDTA). L'applicazione utilizza LangChain, OpenAI e FAISS per fornire risposte accurate basate sui documenti PDTA caricati.

## 🚀 Caratteristiche

- **RAG (Retrieval-Augmented Generation)**: Consulta documenti PDTA in formato PDF e DOCX
- **Interfaccia Web**: Applicazione Streamlit user-friendly
- **Cache Intelligente**: Sistema di cache per ottimizzare le chiamate API
- **Supporto Multi-documento**: Indicizza e consulta più documenti contemporaneamente
- **Riferimenti alle Fonti**: Ogni risposta include riferimenti ai documenti originali

## 📋 Requisiti

- Python 3.8 o superiore
- Chiave API OpenAI (per embeddings e chat)
- Account OpenAI attivo

## 🔧 Installazione

### 1. Clona il repository

```bash
git clone https://github.com/matteocarpentieri22/AI_agent_pdta.git
cd AI_rag_agent
```

### 2. Crea un ambiente virtuale (consigliato)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### 3. Installa le dipendenze

```bash
pip install -r requirements.txt
```

### 4. Configura la chiave API OpenAI

1. Copia il file template `.env.example` in `.env`:
   ```bash
   # Windows
   copy .env.example .env
   
   # Linux/Mac
   cp .env.example .env
   ```

2. Apri il file `.env` e aggiungi la tua chiave API OpenAI:
   ```
   OPENAI_API_KEY=sk-tua-chiave-api-qui
   ```

   > **Nota**: Puoi ottenere una chiave API su [platform.openai.com](https://platform.openai.com/api-keys)

### 5. Prepara i documenti PDTA

Posiziona i tuoi documenti PDTA (PDF o DOCX) nella cartella `data/uploads/`. L'applicazione indicizzerà automaticamente questi documenti al primo avvio.

## 🎯 Utilizzo

### Avvia l'applicazione Streamlit

```bash
streamlit run streamlit_app.py
```

L'applicazione si aprirà automaticamente nel browser all'indirizzo `http://localhost:8501`.

### Funzionalità dell'interfaccia

- **Chat**: Fai domande sui PDTA nella chat principale
- **Reindicizzazione**: Usa il pulsante "Reindicizza documenti" nella sidebar per aggiornare l'indice quando aggiungi nuovi documenti
- **Impostazioni**: 
  - Modifica il numero di documenti recuperati (Top-K)
  - Cambia il modello OpenAI utilizzato
  - Visualizza statistiche sui documenti indicizzati

## 📁 Struttura del Progetto

```
AI_rag_agent/
├── data/
│   └── uploads/          # Cartella per i documenti PDTA (PDF/DOCX)
├── vectorstore/          # Indice FAISS (generato automaticamente)
├── agent_instructions.py # Istruzioni per l'agente AI
├── app.py                # Script principale (non-Streamlit)
├── streamlit_app.py      # Applicazione Streamlit
├── requirements.txt      # Dipendenze Python
├── .env.example          # Template per variabili d'ambiente
├── .gitignore           # File esclusi da Git
└── README.md            # Questo file
```

## 🔒 Sicurezza

- **⚠️ IMPORTANTE**: Non committare mai il file `.env` con la tua chiave API reale
- Il file `.env` è già escluso dal repository tramite `.gitignore`
- Se la tua chiave API è stata esposta, rigenerala immediatamente su OpenAI

## 🛠️ Tecnologie Utilizzate

- **Streamlit**: Interfaccia web
- **LangChain**: Framework per applicazioni LLM
- **OpenAI**: Embeddings e modelli di chat (GPT-4o-mini)
- **FAISS**: Vector store per ricerca semantica
- **SQLite**: Cache delle risposte LLM
- **python-dotenv**: Gestione variabili d'ambiente

## 📝 Note

- La prima esecuzione può richiedere tempo per indicizzare tutti i documenti
- I documenti vengono suddivisi in chunk di 800 caratteri con overlap di 200 caratteri
- Il sistema utilizza un cache per evitare chiamate API duplicate
- I file di cache SQLite (`llm_cache*.sqlite`) vengono generati automaticamente

## 🤝 Contribuire

1. Fai un fork del progetto
2. Crea un branch per la tua feature (`git checkout -b feature/AmazingFeature`)
3. Committa le tue modifiche (`git commit -m 'Add some AmazingFeature'`)
4. Pusha sul branch (`git push origin feature/AmazingFeature`)
5. Apri una Pull Request

## 📄 Licenza

Questo progetto è rilasciato sotto licenza MIT.

## 👤 Autore

**Matteo Carpentieri**
- GitHub: [@matteocarpentieri22](https://github.com/matteocarpentieri22)

## 🙏 Ringraziamenti

- OpenAI per i modelli e gli embeddings
- LangChain per il framework RAG
- Streamlit per l'interfaccia web

