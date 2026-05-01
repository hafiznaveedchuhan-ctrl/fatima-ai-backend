from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import create_db
from app.routers import chat
from app.knowledge.products import PRODUCTS, BUSINESS_INFO

settings = get_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    create_db()
    print(f"✅ {settings.app_name} started!")
    print(f"✅ Database initialized")
    print(f"✅ {len(PRODUCTS)} products loaded in knowledge base")
    yield
    # Shutdown
    print("👋 Shutting down...")

app = FastAPI(
    title="FatimaZehraTopPicks AI Agent",
    description="AI-powered customer service agent for health & wellness products",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(chat.router)

@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "status": "🟢 Online",
        "products": len(PRODUCTS),
        "endpoints": {
            "chat": "/chat/",
            "stream": "/chat/stream",
            "email_draft": "/chat/email-draft",
            "pending_drafts": "/chat/pending-drafts",
            "docs": "/docs"
        }
    }

@app.get("/health")
async def health():
    return {"status": "healthy", "agent": "active"}

@app.get("/products")
async def get_products():
    """Get all products info"""
    return {
        "products": [
            {
                "id": p["id"],
                "name": p["name"],
                "emoji": p["emoji"],
                "price_usd": p["price_usd"],
                "price_gbp": p["price_gbp"],
                "rating": p["rating"],
                "affiliate_link": p["affiliate_link"]
            }
            for p in PRODUCTS.values()
        ],
        "linktree": BUSINESS_INFO["linktree"]
    }
