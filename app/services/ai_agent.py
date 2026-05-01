import anthropic
from app.config import get_settings
from app.knowledge.products import (
    PRODUCTS, BUSINESS_INFO, AGENT_SYSTEM_PROMPT,
    detect_product, get_product_context
)
from typing import AsyncGenerator

settings = get_settings()

def get_client():
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)

def build_context_for_query(message: str) -> tuple[str, str | None]:
    """Build rich context based on what product customer is asking about"""
    product_id = detect_product(message)
    
    if product_id:
        product_context = get_product_context(product_id)
        system = f"""{AGENT_SYSTEM_PROMPT}

RELEVANT PRODUCT FOR THIS QUERY:
{product_context}

BUSINESS INFO:
- Shop all products: {BUSINESS_INFO['linktree']}
- WhatsApp: {BUSINESS_INFO['whatsapp']}
- Email: {BUSINESS_INFO['email']}
- Ships to: {', '.join(BUSINESS_INFO['countries'])}"""
    else:
        # General query - give info on all products
        all_products = "\n\n".join([
            f"{p['emoji']} {p['name']}: {p['price_usd']} — {p['affiliate_link']}"
            for p in PRODUCTS.values()
        ])
        system = f"""{AGENT_SYSTEM_PROMPT}

ALL PRODUCTS:
{all_products}

BUSINESS INFO:
- Shop all: {BUSINESS_INFO['linktree']}
- WhatsApp: {BUSINESS_INFO['whatsapp']}"""
    
    return system, product_id

def chat_with_agent(
    message: str,
    history: list[dict],
    platform: str = "website"
) -> tuple[str, str | None]:
    """
    Synchronous chat with Claude AI agent.
    Returns (response_text, product_id_detected)
    """
    client = get_client()
    system_prompt, product_id = build_context_for_query(message)
    
    # Build messages
    messages = []
    for h in history[-10:]:  # Last 10 messages for context
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": message})
    
    # Platform-specific instruction
    if platform == "whatsapp":
        system_prompt += "\n\nIMPORTANT: End your response with 'AWAITING OWNER APPROVAL - This is an AI draft.'"
    elif platform == "email":
        system_prompt += "\n\nIMPORTANT: Format as professional email reply. End with 'DRAFT FOR OWNER REVIEW.'"
    
    response = client.messages.create(
        model=settings.claude_model,
        max_tokens=1000,
        system=system_prompt,
        messages=messages
    )
    
    return response.content[0].text, product_id

async def stream_chat(
    message: str,
    history: list[dict],
    platform: str = "website"
) -> AsyncGenerator[str, None]:
    """
    Streaming chat with Claude AI agent.
    Yields text chunks for SSE streaming.
    """
    import asyncio
    
    client = get_client()
    system_prompt, _ = build_context_for_query(message)
    
    messages = []
    for h in history[-10:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": message})
    
    with client.messages.stream(
        model=settings.claude_model,
        max_tokens=1000,
        system=system_prompt,
        messages=messages
    ) as stream:
        for text in stream.text_stream:
            yield text
            await asyncio.sleep(0)  # Allow event loop to process

def generate_email_draft(
    from_email: str,
    customer_message: str,
    subject: str
) -> str:
    """Generate email draft for owner review - NOT sent automatically"""
    client = get_client()
    
    system_prompt, product_id = build_context_for_query(customer_message)
    product_info = get_product_context(product_id) if product_id else "General inquiry"
    
    prompt = f"""A customer sent this email:
FROM: {from_email}
SUBJECT: {subject}
MESSAGE: {customer_message}

Write a professional, friendly email reply on behalf of FatimaZehraTopPicks.
Include relevant product info, pricing, and affiliate link.
Sign as: FatimaZehraTopPicks Team

THIS IS A DRAFT FOR OWNER REVIEW BEFORE SENDING."""

    response = client.messages.create(
        model=settings.claude_model,
        max_tokens=800,
        system=system_prompt,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return response.content[0].text
