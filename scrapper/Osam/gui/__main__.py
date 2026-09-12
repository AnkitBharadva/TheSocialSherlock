"""Entry point for running the GUI server via `python -m gui`."""
import sys
import webbrowser

def main():
    try:
        import uvicorn
    except ImportError:
        print("Missing GUI dependencies. Install them with:")
        print("  pip install -r gui/requirements.txt")
        sys.exit(1)

    port = 8000
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])

    print()
    print("  Social Sherlock Scraper Dashboard")
    print("  =================================")
    print(f"  Server:  http://localhost:{port}")
    print()

    webbrowser.open(f"http://127.0.0.1:{port}")
    try:
        uvicorn.run("gui.server:app", host="127.0.0.1", port=port, reload=False)
    except Exception as e:
        if "10048" in str(e) or "address" in str(e).lower():
            port = 8080
            print(f"Port occupied. Switching server to: http://localhost:{port}")
            webbrowser.open(f"http://127.0.0.1:{port}")
            uvicorn.run("gui.server:app", host="127.0.0.1", port=port, reload=False)

if __name__ == "__main__":
    main()
