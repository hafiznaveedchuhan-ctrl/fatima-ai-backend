from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select
from pydantic import BaseModel
from typing import Optional
import uuid
import json

from app.database import get_session, ChatMessage, ChatSession, EmailDraft
from app.services.ai_agent import chat_with_agent, stream_chat, generate_email_draft
from app.knowledge.products import PRODUCTS, detect_product

router = APIRouter(prefix="/chat", tags=["chat"])

# ── Schemas ──────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    platform: str = "website"  # website / whatsapp / email
    stream: bool = False

class ChatResponse(BaseModel):
    response: str
    session_id: str
    product_detected: Optional[str] = None
    affiliate_link: Optional[str] = None
    needs_approval: bool = False

class EmailDraftRequest(BaseModel):
    from_email: str
    subject: str
    message: str

class ApproveEmailRequest(BaseModel):
    draft_id: int
    approved: bool

# ── Endpoints ────────────────────────────────────────────────────────

@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: Session = Depends(get_session)
):
    """Main chat endpoint for website widget"""
    
    # Get or create session
    session_id = request.session_id or str(uuid.uuid4())
    
    # Get chat history
    history_records = db.exec(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
        .limit(20)
    ).all()
    
    history = [{"role": r.role, "content": r.content} for r in history_records]
    
    # Save user message
    user_msg = ChatMessage(
        session_id=session_id,
        role="user",
        content=request.message,
        platform=request.platform,
        product_detected=detect_product(request.message)
    )
    db.add(user_msg)
    
    # Get AI response
    try:
        response_text, product_id = chat_with_agent(
            request.message,
            history,
            request.platform
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Error: {str(e)}")
    
    # Check if needs approval (WhatsApp/Email)
    needs_approval = request.platform in ["whatsapp", "email"]
    
    # Save AI response
    ai_msg = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=response_text,
        product_detected=product_id,
        needs_approval=needs_approval,
        approved=not needs_approval,
        platform=request.platform
    )
    db.add(ai_msg)
    db.commit()
    
    # Get affiliate link
    affiliate_link = None
    if product_id and product_id in PRODUCTS:
        affiliate_link = PRODUCTS[product_id]["affiliate_link"]
    
    return ChatResponse(
        response=response_text,
        session_id=session_id,
        product_detected=product_id,
        affiliate_link=affiliate_link,
        needs_approval=needs_approval
    )

@router.get("/stream")
async def chat_stream(
    message: str,
    session_id: Optional[str] = None,
    db: Session = Depends(get_session)
):
    """Streaming chat endpoint for real-time responses"""
    
    sid = session_id or str(uuid.uuid4())
    
    # Get history
    history_records = db.exec(
        select(ChatMessage)
        .where(ChatMessage.session_id == sid)
        .limit(20)
    ).all()
    history = [{"role": r.role, "content": r.content} for r in history_records]
    
    # Save user message
    db.add(ChatMessage(session_id=sid, role="user", content=message))
    db.commit()
    
    async def generate():
        full_response = ""
        # Send session_id first
        yield f"data: {json.dumps({'type': 'session', 'session_id': sid})}\n\n"
        
        async for chunk in stream_chat(message, history):
            full_response += chunk
            yield f"data: {json.dumps({'type': 'text', 'content': chunk})}\n\n"
        
        # Save full response
        product_id = detect_product(message)
        db.add(ChatMessage(
            session_id=sid,
            role="assistant",
            content=full_response,
            product_detected=product_id,
            approved=True
        ))
        db.commit()
        
        # Send done signal with link
        affiliate_link = PRODUCTS.get(product_id, {}).get("affiliate_link") if product_id else None
        yield f"data: {json.dumps({'type': 'done', 'product': product_id, 'link': affiliate_link})}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )

@router.post("/email-draft")
async def create_email_draft(
    request: EmailDraftRequest,
    db: Session = Depends(get_session)
):
    """Create AI email draft for owner review - NOT auto-sent"""
    draft_text = generate_email_draft(
        request.from_email,
        request.message,
        request.subject
    )
    
    draft = EmailDraft(
        from_email=request.from_email,
        subject=request.subject,
        original_message=request.message,
        ai_draft_reply=draft_text,
        status="pending"
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    
    return {
        "draft_id": draft.id,
        "draft": draft_text,
        "status": "PENDING OWNER REVIEW",
        "message": "Draft created. Owner must review and approve before sending."
    }

@router.get("/pending-drafts")
async def get_pending_drafts(db: Session = Depends(get_session)):
    """Get all email drafts pending owner approval"""
    drafts = db.exec(
        select(EmailDraft).where(EmailDraft.status == "pending")
    ).all()
    return {"drafts": drafts, "count": len(drafts)}

@router.post("/approve-draft")
async def approve_draft(
    request: ApproveEmailRequest,
    db: Session = Depends(get_session)
):
    """Owner approves or rejects email draft"""
    draft = db.get(EmailDraft, request.draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    
    draft.status = "approved" if request.approved else "rejected"
    db.commit()
    
    return {
        "message": f"Draft {'approved' if request.approved else 'rejected'}",
        "next_step": "Send email manually from hafiznaveedchuhan@gmail.com" if request.approved else "Draft rejected"
    }

@router.get("/history/{session_id}")
async def get_history(session_id: str, db: Session = Depends(get_session)):
    """Get chat history for a session"""
    messages = db.exec(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    ).all()
    return {"messages": messages, "session_id": session_id}

@router.get("/sessions")
async def get_sessions(db: Session = Depends(get_session)):
    """Get recent chat sessions - for owner dashboard"""
    messages = db.exec(
        select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(50)
    ).all()
    return {"recent_messages": messages}
