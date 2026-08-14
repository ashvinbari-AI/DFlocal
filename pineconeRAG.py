from urllib import response

import streamlit as st
import json
import os
from dotenv import load_dotenv
from google import genai 
#from langsmith import wrappers 
from langsmith import traceable
from sentence_transformers import SentenceTransformer
from pinecone import Pinecone

# ----------------------------
# Load Environment Variables
# ----------------------------
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

JSON_PATH = r"A:\paper_agent\output\loksatta_complete.json"

# ----------------------------
# Pinecone Configuration
# ----------------------------

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")

INDEX_NAME = "test"

# ----------------------------
# Streamlit Config
# ----------------------------

st.set_page_config(
    page_title="लोकसत्ता सहाय्यक",
    page_icon="📰",
    layout="wide"
)

# ----------------------------
# Load JSON Metadata
# ----------------------------

@st.cache_resource
def load_metadata():

    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data["extraction_date"], len(data["pages"])


# ----------------------------
# Load Embedding Model
# ----------------------------

@st.cache_resource
def load_embedding_model():

    return SentenceTransformer(
        "BAAI/bge-m3",
        trust_remote_code=True
    )




# ----------------------------
# Connect to Pinecone
# ----------------------------

@st.cache_resource
def load_pinecone():
    """
    Connect to Pinecone.

    This function is cached by Streamlit,
    so the connection is created only once.
    """

    pc = Pinecone(
        api_key=PINECONE_API_KEY
    )

    index = pc.Index(INDEX_NAME)

    return index


# ----------------------------
# Gemini Client

@st.cache_resource
def load_gemini():

    return genai.Client(
        api_key=GEMINI_API_KEY
    )




@traceable(name="Retrieve Documents")
def retrieve(question, top_k=5):

    model = load_embedding_model()
    index = load_pinecone()

    query_vector = model.encode(
        question,
        normalize_embeddings=True
    ).tolist()

    response = index.query(
        vector=query_vector,
        top_k=top_k,
        include_metadata=True
    )

    unique_pages = {}
    docs = []

    for match in response["matches"]:
        metadata = match["metadata"]
        page = int(metadata["page"])

        if page in unique_pages:
            continue

        unique_pages[page] = True

        docs.append({
            "page": page,
            "text": metadata["text"],
            "score": match["score"]
        })
        print("=" * 80)
        print("Retrieved Documents:", len(docs))

        for d in docs:
            print("Page:", d["page"])
            print("Score:", d["score"])
            print("Text:", d["text"])
            print("-" * 40)
    return docs

# ----------------------------
# Ask Gemini
# ----------------------------

@traceable(name="Marathi Newspaper RAG")
def rag_pipeline(question, date):

    retrieved = retrieve(question)

    answer = ask_gemini(
        question,
        retrieved,
        date
    )

    return answer, retrieved
@traceable(name="Ask Gemini")
def ask_gemini(question, retrieved_docs, date):

    if not retrieved_docs:
        return "माफ करा, या विषयाची माहिती उपलब्ध नाही."

    context = ""

    pages = sorted(set(item["page"] for item in retrieved_docs))

    for item in retrieved_docs:

        context += f"""
    ----------------------------------------

    पान क्रमांक : {item['page']}

    मजकूर:

    {item['text']}

----------------------------------------
"""





    prompt = f"""
तुम्ही लोकसत्ता वृत्तपत्र सहाय्यक आहात.

फक्त दिलेल्या संदर्भाचा वापर करा.

जर माहिती उपलब्ध नसेल तर उत्तर द्या:

"माफ करा, ही माहिती लोकसत्ता वर्तमानपत्रात उपलब्ध नाही."

उत्तर मराठीत द्या.

उत्तर 100 शब्दांमध्ये द्या.

======================

दिनांक

{date}

======================

संदर्भ

{context}

======================

प्रश्न

{question}

======================

उत्तर
"""

    client = load_gemini()

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "temperature": 0.2,
            "top_p": 0.8,
            "max_output_tokens": 300
        }
    )

    print("\n" + "="*80)
    print("GEMINI RESPONSE")
    print("="*80) 
    

    try:
        print(response.text)
    except Exception:
        print(response)

    

    answer = response.text



    # pages = sorted(set(int(p) for p in pages))

    # answer += "\n\n---\n"
    # answer += "📄 **संदर्भ पृष्ठे:** "

    # answer += ", ".join([f"पान {p}" for p in pages])

    return answer
# ----------------------------
# Main App
# ----------------------------

def main():

    st.title("📰 लोकसत्ता बातमी सहाय्यक")

    date, total_pages = load_metadata()

    st.info(
        f"📅 दिनांक : {date} | 📄 पाने : {total_pages}"
    )

    if "messages" not in st.session_state:

        st.session_state.messages = [
            {
                "role": "assistant",
                "content": f"🙏 नमस्कार! मी {date} च्या लोकसत्ता बातम्यांचा AI सहाय्यक आहे."
            }
        ]

    for msg in st.session_state.messages:

        with st.chat_message(msg["role"]):

            st.markdown(msg["content"])

    question = st.chat_input("प्रश्न विचारा...")

    if question:

        st.session_state.messages.append(
            {
                "role": "user",
                "content": question
            }
        )

        with st.chat_message("user"):

            st.markdown(question)

        with st.chat_message("assistant"):

            with st.spinner("🔍 बातम्यांमध्ये शोध सुरू आहे..."):

                retrieved = retrieve(question)

                answer = ask_gemini(
                    question,
                    retrieved,
                    date
                )

                st.markdown(answer )

                

                
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": answer
            }
        )


if __name__ == "__main__":

    main()