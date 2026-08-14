import json
import uuid
import os
import time
from dotenv import load_dotenv
from pinecone import Pinecone
from pinecone.exceptions import PineconeApiException

# ------------------------------------
# Load Environment Variables
# ------------------------------------

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")

JSON_PATH = r"C:\Users\itstr\Desktop\DFlocal\output\loksatta_complete.json"

INDEX_NAME = "loksttapune"
NAMESPACE = "__default__"

# ------------------------------------
# Split text into chunks
# ------------------------------------

def split_text(text, chunk_size=700, overlap=100):
    """
    Split text into overlapping chunks.

    chunk_size = Maximum characters in one chunk
    overlap = Characters shared between consecutive chunks
    """

    chunks = []

    start = 0

    while start < len(text):

        end = start + chunk_size

        chunks.append(text[start:end])

        start += chunk_size - overlap

    return chunks

# ------------------------------------
# Upsert one batch, retrying on rate limits
# ------------------------------------

def upsert_with_retry(index, namespace, batch, max_retries=6, base_delay=20):

    for attempt in range(1, max_retries + 1):

        try:
            index.upsert_records(namespace=namespace, records=batch)
            return

        except PineconeApiException as e:

            is_rate_limited = getattr(e, "status", None) == 429

            if is_rate_limited and attempt < max_retries:
                wait = base_delay * attempt
                print(f"Rate limited by embedding model, waiting {wait}s (retry {attempt}/{max_retries})...")
                time.sleep(wait)
                continue

            raise

# ------------------------------------
# Connect Pinecone
# ------------------------------------

pc = Pinecone(
    api_key=PINECONE_API_KEY
)

index = pc.Index(INDEX_NAME)
#whole page wise 
# ------------------------------------
# Load JSON
# ------------------------------------

with open(JSON_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)

records = []


# ------------------------------------
# Build records for every chunk
# (embedding happens server-side in Pinecone via the index's
# integrated model, so we just send the raw text)
# ------------------------------------

for page in data["pages"]:

    page_number = page["page_number"]

    page_text = page["text"]

    # Split page into chunks
    chunks = split_text(
        page_text,
        chunk_size=700,
        overlap=100
    )

    for chunk_id, chunk in enumerate(chunks):

        records.append(
            {
                "_id": str(uuid.uuid4()),
                "text": chunk,
                "page": page_number,
                "chunk": chunk_id,
                "date": data["extraction_date"]
            }
        )

# ------------------------------------
# Upload to Pinecone
# ------------------------------------

print("Uploading records...")

print(f"Uploading {len(records)} chunks...")

BATCH_SIZE = 96  # integrated-embedding upsert_records batch limit
SLEEP_BETWEEN_BATCHES = 5  # seconds, keeps us under the 250K tokens/min embedding cap

for i in range(0, len(records), BATCH_SIZE):

    batch = records[i:i + BATCH_SIZE]

    upsert_with_retry(index, NAMESPACE, batch)

    print(f"Uploaded {min(i + BATCH_SIZE, len(records))}/{len(records)}")

    time.sleep(SLEEP_BETWEEN_BATCHES)

print("Upload Completed Successfully!")