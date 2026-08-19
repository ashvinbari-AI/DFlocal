import os
from dotenv import load_dotenv
import streamlit as st
from pinecone import Pinecone, SearchQuery
from google import genai

# --------------------------------------------------
# Page Config
# --------------------------------------------------

st.set_page_config(
    page_title="मराठी न्यूज शोध",
    page_icon="📰",
    layout="wide"
)

# --------------------------------------------------
# Load ENV
# --------------------------------------------------

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

INDEX_NAME = "loksttapune"
NAMESPACE = "__default__"

# --------------------------------------------------
# Load Models (Only Once)
# --------------------------------------------------

@st.cache_resource
def load_pinecone():
    pc = Pinecone(api_key=PINECONE_API_KEY)
    return pc.Index(INDEX_NAME)

@st.cache_resource
def load_gemini():
    return genai.Client(api_key=GEMINI_API_KEY)

index = load_pinecone()
client = load_gemini()

# --------------------------------------------------
# UI
# --------------------------------------------------

# st.title("📰 मराठी न्यूज शोध सहाय्यक")

# st.write("Pinecone + Gemini आधारित शोध प्रणाली")

# # Fixed query
# query = "देवेंद्र फडणवीस"
# top_k = 50
# search = True

# st.info(f"🔍 शोध विषय : {query}")
# --------------------------------------------------
# UI
# --------------------------------------------------

st.title("📰 मराठी न्यूज शोध सहाय्यक")
st.write("Pinecone + Gemini आधारित शोध प्रणाली")

# Predefined names
query_options = [
    "देवेंद्र फडणवीस",
    "चंद्रशेखर बावनकुळे"
    
]

# Only selection (no custom input)
query = st.selectbox(
    "🔍 शोध विषय निवडा",
    options=query_options,
    index=None,  # No default selection
    placeholder="व्यक्ती निवडा..."
)

top_k = 50

if query:
    st.info(f"🔍 निवडलेला विषय : {query}")

search = st.button("▶️ Start", use_container_width=True)

if search:
    if query is None:
        st.warning("कृपया एक व्यक्ती निवडा.")
    else:
        st.success(f"Searching for: {query}")
        # Your Pinecone + Gemini code
# --------------------------------------------------
# Search
# --------------------------------------------------

if search:

    
    with st.spinner("शोध सुरू आहे..."):

        # -----------------------------
        # Pinecone Search (embedding handled server-side by the index)
        # -----------------------------

        results = index.search_records(
            namespace=NAMESPACE,
            query=SearchQuery(
                inputs={"text": query},
                top_k=top_k
            )
        )

        documents = []
        seen = set()

        for hit in results.result.hits:

            fields = hit.fields

            text = fields["text"].strip()

            if text in seen:
                continue

            seen.add(text)

            documents.append({

                "page": fields.get("page", 0),
                "article_id": fields.get("article_id", 0),
                "chunk": fields.get("chunk", 0),
                "heading": fields.get("heading", ""),
                "text": text

            })

        documents = sorted(
            documents,
            key=lambda x: (
                x["page"],
                x["article_id"],
                x["chunk"]
            )
        )

        context = ""

        for doc in documents:

            context += f"""

==========================
Page : {doc['page']}
Heading : {doc['heading']}
==========================

{doc['text']}

"""

        prompt = f"""
तुम्ही एक वरिष्ठ राजकीय मीडिया विश्लेषक (Political Media Briefing Assistant) आहात.

=========================================
महत्त्वाच्या सूचना
==================

1. खाली दिलेल्या दस्तऐवजातील माहितीशिवाय कोणतीही माहिती वापरू नका.
2. स्वतःचे ज्ञान, इंटरनेट किंवा अंदाज वापरू नका.
3. "{query}" संदर्भातील प्रत्येक संबंधित बातमी शोधा.
4. दस्तऐवजात विखुरलेली माहिती एकत्र करा.
5. Duplicate माहिती काढून टाका.
6. उत्तर पूर्णपणे मराठीत द्या.
7. कोणतेही स्वतःचे राजकीय मत, सल्ला किंवा नवीन माहिती जोडू नका.
8. जर एखाद्या विषयाची माहिती दस्तऐवजात नसेल तर "या दस्तऐवजात माहिती उपलब्ध नाही." असे स्पष्ट नमूद करा.
9. मूळ अर्थ बदलू नका.

=========================================
मराठी भाषा गुणवत्ता नियम
=========================================

1. उत्तर शुद्ध, नैसर्गिक आणि व्याकरणदृष्ट्या योग्य मराठीत द्या.
2. थेट इंग्रजी शब्दांचा अनावश्यक वापर टाळा. आवश्यक असल्यास मराठी अर्थासह वापरा.
3. वाक्ये बोलचालीतील नसून व्यावसायिक आणि स्पष्ट असावीत.
4. चुकीचे भाषांतर (literal translation) करू नका.
5. व्यक्ती, संस्था, ठिकाणे आणि तांत्रिक शब्दांची नावे योग्य स्वरूपात ठेवा.
6. समान शब्दांची पुनरावृत्ती टाळा.
7. अंतिम उत्तर देण्यापूर्वी स्वतः तपासा:
   - व्याकरण योग्य आहे का?
   - वाक्याचा अर्थ स्पष्ट आहे का?
   - शब्दांचा योग्य संदर्भ वापरला आहे का?
8. जर एखादा शब्द योग्य मराठीत उपलब्ध नसेल तर प्रचलित इंग्रजी शब्द वापरा.
9. उत्तर वृत्तपत्रातील अनुभवी संपादकाप्रमाणे लिहा.

=========================================
रिपोर्टचे स्वरूप
================

# दैनिक मीडिया ब्रीफिंग

## १. आज "{query}" संदर्भात प्रमुख बातम्या

* दिवसातील सर्व महत्त्वाच्या बातम्या १-२ ओळींमध्ये.
* प्रत्येक मुद्दा स्वतंत्र Bullet मध्ये.

## २. लोकांच्या प्रमुख अडचणी

* वृत्तपत्रात नमूद केलेल्या नागरिकांच्या समस्या.
* जिल्हानिहाय किंवा विषयानुसार.
* उदा. पाणी, रस्ते, शेतकरी, रोजगार, आरोग्य, शिक्षण, महागाई, उद्योग इत्यादी.

## ३. सरकारसमोरील प्रमुख आव्हाने

* प्रशासनिक अडचणी
* कायदा व सुव्यवस्था
* आर्थिक प्रश्न
* विकासकामांतील अडथळे
* न्यायालयीन किंवा धोरणात्मक प्रश्न

## ४. विरोधी पक्षाचे प्रमुख आरोप किंवा टीका

* कोणत्या विषयावर टीका झाली.
* कोणी केली.
* मुख्य मुद्दे.

## ५. सहयोगी पक्षाची भूमिका

* समर्थन
* मतभेद
* मागण्या
* प्रतिक्रिया

## ६. सरकारचे निर्णय व अंमलबजावणी

* नवीन निर्णय
* सुरू असलेली कामे
* प्रगती
* विलंब
* अधिकाऱ्यांना दिलेल्या सूचना

## ७. निर्णयांचे परिणाम

* जनतेवर
* शेतकऱ्यांवर
* उद्योगांवर
* स्थानिक भागांवर
* प्रशासनावर

## ८. सकारात्मक बातम्या

* विकासकामे
* यश
* कौतुक
* नवीन उपक्रम
* सकारात्मक प्रतिसाद

## ९. नकारात्मक बातम्या

* वाद
* टीका
* आंदोलन
* अपयश
* आरोप
* विवाद

## १०. स्थानिक प्रश्न

* जिल्हानिहाय महत्त्वाचे प्रश्न.
* नागरिकांच्या मागण्या.
* प्रलंबित कामे.

## ११. आजचे महत्त्वाचे राजकीय निरीक्षण (फक्त दस्तऐवजावर आधारित)

खालील प्रश्नांची उत्तरे फक्त दस्तऐवजातील माहितीच्या आधारे द्या:

* कोणते मुद्दे सर्वाधिक चर्चेत होते?
* कोणत्या विषयांचा वारंवार उल्लेख झाला?
* लोकांच्या सर्वाधिक तक्रारी कोणत्या होत्या?
* सरकारवर सर्वाधिक टीका कोणत्या विषयावर झाली?
* कोणत्या विकासकामांचा सर्वाधिक उल्लेख झाला?

या विभागात कोणतेही स्वतःचे मत किंवा अंदाज देऊ नका.

## १२. संक्षिप्त सारांश

५ ते १० Bullet Points मध्ये दिवसातील सर्वात महत्त्वाचे मुद्दे द्या.

=========================================
अंतिम पडताळणी
=============

✓ दस्तऐवजातील सर्व संबंधित बातम्या तपासल्या आहेत.

✓ कोणतीही माहिती वगळलेली नाही.

✓ Duplicate माहिती नाही.

✓ बाहेरील माहिती जोडलेली नाही.

✓ उत्तर पूर्णपणे मराठीत आहे.




=========================
DATA
=========================

{context}

=========================
END
=========================
"""

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

    # --------------------------------------------------
    # Result
    # --------------------------------------------------

    st.success(f"एकूण Chunks : {len(documents)}")

    st.subheader("📄 उत्तर")

    st.markdown(response.text)

    st.divider()

    with st.expander("Retrieved Chunks"):

        for i, doc in enumerate(documents, 1):

            st.markdown(
                f"""
### {i}. {doc['heading']}

**Page :** {doc['page']}

{doc['text']}
"""
            )

# --------------------------------------------------
# Admin — Danger Zone (password protected)
# --------------------------------------------------

ADMIN_PASSWORD = "1234"

st.divider()

with st.expander("⚙️ Admin"):

    admin_password = st.text_input(
        "पासवर्ड टाका",
        type="password",
        key="admin_password"
    )

    if admin_password == ADMIN_PASSWORD:

        st.markdown(
            """
            <style>
            .st-key-delete_all_btn button {
                background-color: #dc2626 !important;
                color: white !important;
                border: 1px solid #b91c1c !important;
            }
            .st-key-delete_all_btn button:hover {
                background-color: #b91c1c !important;
                border-color: #991b1b !important;
            }
            </style>
            """,
            unsafe_allow_html=True
        )

        st.warning("⚠️ हे बटण Pinecone Index मधील सर्व डेटा कायमचा हटवेल. ही क्रिया परत करता येणार नाही.")

        confirm = st.checkbox(
            "मला खात्री आहे, सर्व डेटा हटवायचा आहे.",
            key="confirm_delete"
        )

        if st.button(
            "🗑️ सर्व डेटा हटवा (Delete All)",
            key="delete_all_btn",
            disabled=not confirm
        ):

            with st.spinner("डेटा हटवला जात आहे..."):
                index.delete(delete_all=True, namespace=NAMESPACE)

            st.success("✅ सर्व डेटा यशस्वीरित्या हटवला गेला.")

    elif admin_password:
        st.error("चुकीचा पासवर्ड.")