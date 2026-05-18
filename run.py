#!/usr/bin/env python3
import os
import sys
import subprocess
import webbrowser
import time

def main():
    print("=" * 60)
    print("      FITNESS OVERLAY GENERATOR - DA VINCI RESOLVE TOOL")
    print("=" * 60)
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    venv_python = os.path.join(base_dir, "venv", "bin", "python")
    
    # Fallback to sys.executable if virtual environment python isn't found
    if not os.path.exists(venv_python):
        venv_python = sys.executable
        print(f"Warning: Virtualenv Python not found. Using system Python: {venv_python}")
    else:
        print(f"Using virtual environment Python: {venv_python}")
        
    print("\n[1/3] Preparing workspace folders...")
    os.makedirs(os.path.join(base_dir, "data", "uploads"), exist_ok=True)
    os.makedirs(os.path.join(base_dir, "data", "exports"), exist_ok=True)
    os.makedirs(os.path.join(base_dir, "fonts"), exist_ok=True)
    print(" -> Folders prepared.")
    
    print("\n[2/3] Downloading high-fidelity Google Fonts (Montserrat & Share Tech Mono)...")
    # Trigger fonts download by importing the renderer in Python
    try:
        subprocess.run([
            venv_python, 
            "-c", 
            "from backend.renderer import download_fonts; download_fonts()"
        ], check=True)
        print(" -> Typography ready.")
    except Exception as e:
        print(f" -> Warning: Could not complete automatic fonts download: {e}")
        print("    The system will fallback to Arial or basic system fonts.")

    print("\n[3/3] Starting FastAPI local server at http://localhost:8000 ...")
    print(" -> Auto-opening application dashboard in your default browser...")
    
    # Wait 1.5 seconds, then open the browser
    def open_browser():
        time.sleep(1.5)
        webbrowser.open("http://localhost:8000")
        
    import threading
    threading.Thread(target=open_browser, daemon=True).start()
    
    try:
        # Launch Uvicorn
        cmd = [
            venv_python, "-m", "uvicorn", 
            "backend.main:app", 
            "--host", "0.0.0.0", 
            "--port", "8000"
        ]
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n\nServer stopped by user. Goodbye!")
    except Exception as e:
        print(f"\nError running uvicorn server: {e}")

if __name__ == "__main__":
    main()
