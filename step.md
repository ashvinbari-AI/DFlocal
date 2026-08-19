. Create & activate a Python virtual environment
In PowerShell, from the project root (c:\Users\itstr\Desktop\DFlocal):


python -m venv venv
.\venv\Scripts\Activate.ps1
Your prompt should now show (venv) at the start. (If PowerShell blocks the activation script with an execution-policy error, run this once: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned, then retry.)

Every new terminal session, re-run the Activate.ps1 line before working on the project.

2. Install Python dependencies (into the venv)

pip install -r requirements.txt
This pulls in fastapi, uvicorn, pinecone, google-genai, etc. — everything backend/main.py needs.

3. Run the backend (FastAPI)
Still in the activated venv, from the project root:


python -m uvicorn backend.main:app --reload --port 8000
Leave this running. --reload auto-restarts it when you edit backend code. It reads PINECONE_API_KEY / GEMINI_API_KEY from your existing .env at the project root.

4. Run the frontend (React/Vite)
Open a second PowerShell terminal (venv activation isn't needed here — this part is Node, not Python):


cd frontend
npm install
npm run dev
(npm install only needed the first time, or after package.json changes.)

5. Open the app
Go to http://localhost:5173 in your browser. The frontend proxies /api/* calls to the backend on port 8000 automatically.

Day-to-day after this first setup, you just need two terminals:


# terminal 1
.\venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --port 8000

# terminal 2
cd frontend
npm run dev