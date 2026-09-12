import asyncio
import sys
import os
import uuid

sys.path.insert(0, os.getcwd())

from app.graph.workflow import run_pipeline

async def test_atoz_site():
    url = "https://atozcyber.co.in/"
    print(f"🕵️ Starting Full Swarm Scan on: {url}")
    print("--------------------------------------------------")
    
    try:
        # This will run the Scout -> Sniper -> Parallel Workers
        final_state = await run_pipeline(url, triggered_by="CLI-Test", scan_id=str(uuid.uuid4()))
        
        print("\n--- SCAN COMPLETE ---")
        logs = final_state.get("logs", [])
        for log in logs:
            node = log.get("node")
            status = log.get("status")
            if node == "crawler":
                # We can see the status of each parallel crawl
                print(f"Node: {node} | Status: {status}")
                
    except Exception as e:
        print(f"Scan Failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_atoz_site())
