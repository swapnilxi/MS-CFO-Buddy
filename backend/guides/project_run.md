cd Microsoft_cfobuddy_agent/backend
uv venv .venv

source .venv/bin/activate 

uvicorn app:main:app --reload --port 8080
or python main.py


for frontend 
npm run dev:fe