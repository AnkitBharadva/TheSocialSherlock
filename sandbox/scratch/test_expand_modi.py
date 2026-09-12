import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath("."))
from app.services.dispatcher import expand_query

async def test():
    m = await expand_query("Narendra Modi")
    print("Matrix key_entities:", m.get("key_entities"))
    print("Matrix target_accounts:", m.get("target_accounts"))

if __name__ == "__main__":
    asyncio.run(test())
