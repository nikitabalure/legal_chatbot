import streamlit as st
import google.generativeai as genai
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
import os

# Configuration
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION = "legal_docs"
QDRANT_PATH = "./qdrant_data"

st.set_page_config(page_title="Legal Doc Chatbot", layout="wide")

@st.cache_resource
def load_resources():
    model = SentenceTransformer(MODEL_NAME)
    client = QdrantClient(path=QDRANT_PATH)
    return model, client

model, qclient = load_resources()

def retrieve_context(query, top_k=5):
    qvec = model.encode(query, convert_to_numpy=True)
    hits = qclient.query_points(collection_name=COLLECTION, query=qvec, limit=top_k).points
    
    context_parts = []
    sources = []
    
    for h in hits:
        payload = h.payload
        text = payload.get("text", "")
        doc_id = payload.get("doc_id", "unknown")
        source_type = payload.get("source_type", "unknown")
        
        context_parts.append(f"Source ({doc_id}):\n{text}")
        sources.append({"doc_id": doc_id, "type": source_type})
        
    return "\n\n".join(context_parts), sources

def generate_answer(query, context, api_key):
    if not api_key:
        return "Please provide a Gemini API Key to generate answers."
    
    genai.configure(api_key=api_key)
    gemini_model = genai.GenerativeModel('gemini-pro')
    
    prompt = f"""You are a helpful legal assistant. Answer the user's question based ONLY on the following context.
    
    IMPORTANT: If the user asks for a legal format or draft (e.g., "draft a notice", "format for affidavit"), provide the COMPLETE verbatim text from the context that matches the request. Do not summarize formats.
    
    If the answer is not in the context, say "I cannot find the answer in the provided documents."
    
    Context:
    {context}
    
    Question: {query}
    
    Answer:"""
    
    try:
        response = gemini_model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error generating answer: {str(e)}"

# UI Layout
st.title("⚖️ Legal Document Chatbot")

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input("Gemini API Key", type="password", help="Get one from aistudio.google.com")
    st.markdown("---")
    st.markdown("### About")
    st.markdown("This bot answers questions based on your indexed legal documents.")

# Main Chat Interface
if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask a legal question..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Searching documents..."):
            context, sources = retrieve_context(prompt)
            
            if not context:
                response = "I couldn't find any relevant information in the documents."
            else:
                with st.spinner("Generating answer..."):
                    response = generate_answer(prompt, context, api_key)
            
            st.markdown(response)
            
            with st.expander("View Sources"):
                for s in sources:
                    st.caption(f"📄 {s['doc_id']} ({s['type']})")
                st.text(context)
                
    st.session_state.messages.append({"role": "assistant", "content": response})
