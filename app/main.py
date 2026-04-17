from fastapi import FastAPI

app = FastAPI(
    title="RuaLivreIA API",
    description="API para monitoramento de alagamentos urbanos com IA",
    version="1.0.0",
)

@app.get("/")
def root():
    return {"app": "RuaLivreIA", "status": "online"}