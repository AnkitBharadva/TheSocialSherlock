"""
Evaluator Node (Semantic Sniper) — Uses the LLM to filter child URLs before crawling.
"""
import json
import time
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
import config
from app.graph.state import PipelineState

def get_evaluator_llm():
    return ChatOpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        model=config.LLM_CHAT_MODEL,
        temperature=0.1, # Keep it strictly logical
    )

SYSTEM_PROMPT = """You are SENTINEL, a targeting agent for an OSINT pipeline.
Your job is to evaluate a list of URLs and return ONLY the URLs that are highly relevant to our intelligence objectives.

TARGET DOMAINS OF INTEREST:
- Geopolitics & International Relations
- Technology, Cyber Security, & AI
- Defense, Military, & Conflict
- Core Indian Domestic Politics & Economics

STRICTLY REJECT:
- Sports (Cricket, IPL, Football, etc.)
- Entertainment, Gossip, Movies, Bollywood
- Astrology, Horoscopes, Puzzles
- Login pages, Shopping, Ads, Privacy Policies

Output ONLY a raw JSON array of approved URL strings. No markdown, no explanations.
Example: ["https://example.com/tech/news1", "https://example.com/politics/news2"]
"""

async def evaluator_node(state: PipelineState) -> dict:
    """Filters scraped links through an LLM to drop irrelevant noise."""
    start = time.time()
    child_urls = state.get("child_urls", [])
    
    if not child_urls:
        return {"approved_urls": [], "logs": [{"node": "evaluator", "status": "skipped"}]}

    # Don't overload the LLM; evaluate a max of 50 links per page
    urls_to_eval = child_urls[:50]
    
    user_message = "Evaluate these URLs and return the JSON array of approved targets:\n" + "\n".join(urls_to_eval)
    
    try:
        llm = get_evaluator_llm()
        response = await llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_message)
        ])
        
        # Clean up the JSON response
        raw_output = response.content.replace("```json", "").replace("```", "").strip()
        approved_urls = json.loads(raw_output)
        
        # Ensure it's a list
        if not isinstance(approved_urls, list):
            approved_urls = []
            
        duration_ms = int((time.time() - start) * 1000)
        print(f"[SNIPER DEBUG] Evaluated {len(urls_to_eval)} links. Approved {len(approved_urls)} targets.")

        return {
            "approved_urls": approved_urls,
            "processing_times": {"evaluator": duration_ms},
            "logs": [{
                "node": "evaluator", 
                "status": "completed", 
                "approved_count": len(approved_urls)
            }]
        }

    except Exception as e:
        print(f"[SNIPER ERROR] LLM failed to evaluate links: {e}")
        return {"approved_urls": []} # Failsafe: return none to stop runaway crawling
