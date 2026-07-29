from fastapi import FastAPI, APIRouter

app = FastAPI(title="Vitaly AI Service", version="1.0.0")

# Criamos um roteador para escutar no prefixo /api/v1/ai
router = APIRouter(prefix="/api/v1/ai", tags=["AI Health Check"])

@router.get("/")
def read_root():
    return {
        "status": "IA online",
        "service": "Vitaly AI Service",
        "framework": "FastAPI"
    }

@router.get("/health")
def health_check():
    return {"status": "healthy"}

# Registra as rotas na aplicação principal
app.include_router(router)