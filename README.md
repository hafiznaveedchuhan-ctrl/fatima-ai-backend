# FatimaZehraTopPicks AI Agent Backend

FastAPI + Claude AI Agent for customer service automation.

## Architecture

```
Customer Query → FastAPI Backend → Claude AI Agent (with Product RAG)
                                 → SQLite/PostgreSQL (Chat History)
                                 → Response (with Affiliate Link)
```

## Features

- ✅ AI Agent with full product knowledge (3 products)
- ✅ Auto-detects which product customer is asking about
- ✅ Streaming responses (SSE)
- ✅ Chat history stored in DB
- ✅ Email draft generation (owner reviews before sending)
- ✅ Website chat widget (embed in Next.js)

## Setup

### 1. Install UV & dependencies
```bash
pip install uv
uv pip install -e .
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env with your API keys
```

### 3. Run locally
```bash
uvicorn app.main:app --reload --port 8000
```

### 4. Deploy to Render.com
1. Push to GitHub
2. Go to render.com → New Web Service
3. Connect GitHub repo
4. Add env vars (ANTHROPIC_API_KEY)
5. Deploy!

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Health check |
| `/chat/` | POST | Chat with AI agent |
| `/chat/stream` | GET | Streaming chat |
| `/chat/email-draft` | POST | Create email draft |
| `/chat/pending-drafts` | GET | Owner: see pending drafts |
| `/chat/approve-draft` | POST | Owner: approve/reject draft |
| `/products` | GET | All products info |
| `/docs` | GET | API documentation |

## Chat Widget (Next.js)

Copy `ChatWidget.tsx` to your Next.js project:
```tsx
// In your layout.tsx or any page
import ChatWidget from '@/components/ChatWidget'

export default function Layout({ children }) {
  return (
    <>
      {children}
      <ChatWidget />
    </>
  )
}
```

Add to Vercel env vars:
```
NEXT_PUBLIC_BACKEND_URL=https://fatima-ai-backend.onrender.com
```

## Product Knowledge

The AI agent knows:
- Product names, prices (USD/GBP/PKR)
- All features for each product
- FAQs with Roman Urdu/English answers
- Affiliate links with ID: lrccn27i
- Shipping times to UK/USA/Canada
- Min/Max order quantities

## Owner Dashboard Flow

1. Customer asks question on website → AI replies automatically
2. Customer emails → AI creates DRAFT → Owner reviews at `/chat/pending-drafts`
3. Owner approves → Sends manually from Gmail
