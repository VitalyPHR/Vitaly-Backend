from fastapi import FastAPI

# Esta é a variável "app" que o uvicorn está procurando!
app = FastAPI() 

@app.get("/")
def read_root():
    return {"status": "IA online"} 