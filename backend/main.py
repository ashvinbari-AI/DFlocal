import json
import os
import uuid
from pathlib import Path
from urllib.parse import quote

import markdown as md_lib
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fpdf import FPDF
from pydantic import BaseModel
from pinecone import Pinecone, SearchQuery
from google import genai

# --------------------------------------------------
# Paths / ENV
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

load_dotenv(ROOT_DIR / ".env")

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "1234")
SITE_PASSWORD = os.getenv("SITE_PASSWORD", "1234")

INDEX_NAME = "loksttapune"
NAMESPACE = "__default__"
TOP_K = 50

CLIENTS_PATH = BASE_DIR / "clients.json"
FONT_DIR = BASE_DIR / "fonts"

# --------------------------------------------------
# Clients config
# --------------------------------------------------

def load_clients_list():
    with open(CLIENTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_clients_list(clients):
    with open(CLIENTS_PATH, "w", encoding="utf-8") as f:
        json.dump(clients, f, ensure_ascii=False, indent=2)


def load_clients():
    return {c["id"]: c for c in load_clients_list()}


def get_client_or_404(client_id: str):
    clients = load_clients()
    client = clients.get(client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Unknown client_id")
    return client


def require_site_password(x_site_password: str = Header(default="")):
    """Gates every endpoint except /api/site/verify itself. The frontend
    attaches this header (from a password entered once and cached in
    localStorage) to every request, so the whole app — not just the UI —
    is locked behind it once deployed somewhere public."""
    if x_site_password != SITE_PASSWORD:
        raise HTTPException(status_code=401, detail="साइट पासवर्ड चुकीचा आहे.")


def validate_client_fields(name: str, prompt_template: str):
    if not name:
        raise HTTPException(status_code=400, detail="क्लायंटचे नाव आवश्यक आहे.")
    if not prompt_template:
        raise HTTPException(status_code=400, detail="Prompt टेम्प्लेट आवश्यक आहे.")
    if "{query}" not in prompt_template or "{context}" not in prompt_template:
        raise HTTPException(
            status_code=400,
            detail="Prompt टेम्प्लेटमध्ये {query} आणि {context} हे दोन्ही placeholders असणे आवश्यक आहे."
        )

# --------------------------------------------------
# Pinecone / Gemini connections (created once)
# --------------------------------------------------

pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(INDEX_NAME)
gemini_client = genai.Client(api_key=GEMINI_API_KEY)

# --------------------------------------------------
# PDF generation (Marathi / Devanagari support)
# --------------------------------------------------

def build_pdf(client_name: str, query: str, answer_md: str) -> bytes:
    pdf = FPDF()
    pdf.add_page()

    # Noto Sans Devanagari is bundled under backend/fonts so PDFs render
    # Marathi correctly regardless of what's installed on the host OS.
    pdf.add_font("Devanagari", "", str(FONT_DIR / "NotoSansDevanagari-Regular.ttf"))
    pdf.add_font("Devanagari", "B", str(FONT_DIR / "NotoSansDevanagari-Bold.ttf"))
    # Devanagari has no distinct italic forms in this font; reuse the
    # upright glyphs so fpdf2 never errors out on <em>/<strong><em> runs.
    pdf.add_font("Devanagari", "I", str(FONT_DIR / "NotoSansDevanagari-Regular.ttf"))
    pdf.add_font("Devanagari", "BI", str(FONT_DIR / "NotoSansDevanagari-Bold.ttf"))

    # Devanagari matras/conjuncts are combining glyphs that need real
    # OpenType shaping (via HarfBuzz) to lay out correctly — without this,
    # fpdf2's naive per-codepoint layout miscalculates glyph widths and can
    # even throw "not enough horizontal space" errors.
    pdf.set_text_shaping(use_shaping_engine=True)

    # NOTE: with the HarfBuzz shaping engine enabled, fpdf2's multi_cell()
    # leaves the X cursor wherever the shaped text ended (near the right
    # margin) instead of resetting it to the left margin. The next call
    # then sees almost no width available and raises "not enough
    # horizontal space". Force the reset ourselves after every call.

    pdf.set_font("Devanagari", "B", 18)
    pdf.multi_cell(0, 10, f"{client_name} — दैनिक मीडिया ब्रीफिंग", align="C")
    pdf.set_x(pdf.l_margin)

    pdf.set_font("Devanagari", "", 11)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(0, 7, f"शोध विषय : {query}", align="C")
    pdf.set_x(pdf.l_margin)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(6)
    pdf.set_x(pdf.l_margin)

    html_body = md_lib.markdown(answer_md, extensions=["sane_lists"])

    pdf.set_font("Devanagari", "", 11)
    pdf.write_html(html_body, font_family="Devanagari")

    return bytes(pdf.output())

# --------------------------------------------------
# FastAPI app
# --------------------------------------------------

app = FastAPI(title="Loksatta Media Briefing API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SiteVerifyRequest(BaseModel):
    password: str


class SearchRequest(BaseModel):
    client_id: str


class AdminDeleteRequest(BaseModel):
    password: str


class ClientCreateRequest(BaseModel):
    password: str
    name: str
    query: str = ""
    prompt_template: str


class ClientUpdateRequest(BaseModel):
    password: str
    name: str
    query: str = ""
    prompt_template: str


class PdfRequest(BaseModel):
    client_name: str
    query: str
    answer: str


@app.post("/api/site/verify")
def verify_site_password(req: SiteVerifyRequest):
    if req.password != SITE_PASSWORD:
        raise HTTPException(status_code=401, detail="चुकीचा पासवर्ड.")
    return {"success": True}


@app.get("/api/clients", dependencies=[Depends(require_site_password)])
def list_clients():
    clients = load_clients()
    return [{"id": c["id"], "name": c["name"]} for c in clients.values()]


@app.post("/api/search", dependencies=[Depends(require_site_password)])
def search(req: SearchRequest):
    client = get_client_or_404(req.client_id)
    query = client["query"]

    # -----------------------------
    # Pinecone Search (embedding handled server-side by the index)
    # -----------------------------

    results = index.search_records(
        namespace=NAMESPACE,
        query=SearchQuery(
            inputs={"text": query},
            top_k=TOP_K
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
        key=lambda x: (x["page"], x["article_id"], x["chunk"])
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

    prompt = client["prompt_template"].format(query=query, context=context)

    response = gemini_client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )

    return {
        "client_id": client["id"],
        "client_name": client["name"],
        "query": query,
        "answer": response.text,
        "chunk_count": len(documents),
        "documents": documents
    }


@app.post("/api/pdf", dependencies=[Depends(require_site_password)])
def generate_pdf(req: PdfRequest):
    if not req.answer.strip():
        raise HTTPException(status_code=400, detail="PDF साठी उत्तर उपलब्ध नाही.")

    pdf_bytes = build_pdf(req.client_name, req.query, req.answer)

    ascii_fallback = "media-briefing.pdf"
    utf8_name = quote(f"{req.client_name} - Media Briefing.pdf")

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{ascii_fallback}"; '
                f"filename*=UTF-8''{utf8_name}"
            )
        }
    )


@app.post("/api/clients", dependencies=[Depends(require_site_password)])
def create_client(req: ClientCreateRequest):
    if req.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="चुकीचा पासवर्ड.")

    name = req.name.strip()
    prompt_template = req.prompt_template.strip()
    validate_client_fields(name, prompt_template)

    clients = load_clients_list()

    new_client = {
        "id": f"client-{uuid.uuid4().hex[:8]}",
        "name": name,
        "query": req.query.strip() or name,
        "prompt_template": prompt_template
    }

    clients.append(new_client)
    save_clients_list(clients)

    return {"id": new_client["id"], "name": new_client["name"]}


@app.post("/api/clients/{client_id}/get", dependencies=[Depends(require_site_password)])
def get_client_details(client_id: str, req: AdminDeleteRequest):
    if req.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="चुकीचा पासवर्ड.")

    return get_client_or_404(client_id)


@app.post("/api/clients/{client_id}/update", dependencies=[Depends(require_site_password)])
def update_client(client_id: str, req: ClientUpdateRequest):
    if req.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="चुकीचा पासवर्ड.")

    name = req.name.strip()
    prompt_template = req.prompt_template.strip()
    validate_client_fields(name, prompt_template)

    clients = load_clients_list()
    updated = None

    for c in clients:
        if c["id"] == client_id:
            c["name"] = name
            c["query"] = req.query.strip() or name
            c["prompt_template"] = prompt_template
            updated = c
            break

    if updated is None:
        raise HTTPException(status_code=404, detail="Unknown client_id")

    save_clients_list(clients)

    return {"id": updated["id"], "name": updated["name"]}


@app.post("/api/clients/{client_id}/delete", dependencies=[Depends(require_site_password)])
def delete_client(client_id: str, req: AdminDeleteRequest):
    if req.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="चुकीचा पासवर्ड.")

    clients = load_clients_list()
    remaining = [c for c in clients if c["id"] != client_id]

    if len(remaining) == len(clients):
        raise HTTPException(status_code=404, detail="Unknown client_id")

    save_clients_list(remaining)

    return {"success": True, "id": client_id}


@app.post("/api/admin/delete", dependencies=[Depends(require_site_password)])
def admin_delete(req: AdminDeleteRequest):
    if req.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="चुकीचा पासवर्ड.")

    index.delete(delete_all=True, namespace=NAMESPACE)

    return {"success": True, "message": "सर्व डेटा यशस्वीरित्या हटवला गेला."}
