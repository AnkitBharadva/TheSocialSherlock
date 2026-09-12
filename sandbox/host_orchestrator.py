"""
Host Orchestrator — Updated for Docker Compose deployment.
Use this to manage the OSINT pipeline from your host machine.
"""
import sys
import os
import subprocess


def docker_compose_up():
    """Start all services with Docker Compose."""
    print("🛡️  Starting OSINT Pipeline...")
    print("=" * 50)
    subprocess.run(
        ["docker", "compose", "up", "-d", "--build"],
        cwd=os.path.dirname(os.path.abspath(__file__)),
    )
    print("\n✅ Services started!")
    print("   Admin Panel:  http://localhost:8000")
    print("   API Docs:     http://localhost:8000/docs")
    print("   Login:        admin / admin123")
    print("\n⚠️  Make sure LM Studio is running on port 1234!")
    print("   See LM_STUDIO_SETUP.md for instructions.")


def docker_compose_down():
    """Stop all services."""
    print("🛑 Stopping OSINT Pipeline...")
    subprocess.run(
        ["docker", "compose", "down"],
        cwd=os.path.dirname(os.path.abspath(__file__)),
    )
    print("✅ All services stopped.")


def docker_compose_logs(service=None):
    """View logs."""
    cmd = ["docker", "compose", "logs", "-f", "--tail", "100"]
    if service:
        cmd.append(service)
    subprocess.run(cmd, cwd=os.path.dirname(os.path.abspath(__file__)))


def run_standalone_scan(url):
    """Run a quick standalone scan via Docker (backward-compatible)."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(current_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    print(f"🔍 Quick Scan: {url}")
    print(f"📂 Output: {output_dir}")

    command = [
        "docker", "compose", "run", "--rm",
        "-v", f"{output_dir}:/app/output",
        "osint-app",
        "python", "guest_scanner.py", url,
    ]

    try:
        result = subprocess.run(command, cwd=current_dir)
        if result.returncode == 0:
            print("\n✅ Scan complete! Check the output/ directory.")
        else:
            print(f"\n❌ Scan failed (exit code {result.returncode})")
    except Exception as e:
        print(f"\n❌ Error: {e}")


def run_full_pipeline_scan(url):
    """Run a full pipeline scan via Docker."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(current_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    print(f"🛡️  Full Pipeline Scan: {url}")

    command = [
        "docker", "compose", "run", "--rm",
        "-v", f"{output_dir}:/app/output",
        "osint-app",
        "python", "guest_scanner.py", url, "--full",
    ]

    try:
        result = subprocess.run(command, cwd=current_dir)
        if result.returncode == 0:
            print("\n✅ Pipeline complete! Data stored in PostgreSQL + Qdrant.")
        else:
            print(f"\n❌ Pipeline failed (exit code {result.returncode})")
    except Exception as e:
        print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    usage = """
🛡️  OSINT Pipeline — Host Orchestrator

Usage:
  python host_orchestrator.py up          — Start all Docker services
  python host_orchestrator.py down        — Stop all services
  python host_orchestrator.py logs [svc]  — View logs (optional: postgres/qdrant/osint-app)
  python host_orchestrator.py scan <URL>  — Quick standalone scan
  python host_orchestrator.py full <URL>  — Full LangGraph pipeline scan
"""

    if len(sys.argv) < 2:
        print(usage)
        sys.exit(0)

    action = sys.argv[1].lower()

    if action == "up":
        docker_compose_up()
    elif action == "down":
        docker_compose_down()
    elif action == "logs":
        service = sys.argv[2] if len(sys.argv) > 2 else None
        docker_compose_logs(service)
    elif action == "scan":
        if len(sys.argv) < 3:
            print("❌ Provide a URL: python host_orchestrator.py scan <URL>")
        else:
            run_standalone_scan(sys.argv[2])
    elif action == "full":
        if len(sys.argv) < 3:
            print("❌ Provide a URL: python host_orchestrator.py full <URL>")
        else:
            run_full_pipeline_scan(sys.argv[2])
    else:
        print(usage)