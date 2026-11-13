import uvicorn
import os
import sys

# Ensure backend directory is in python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

if __name__ == "__main__":
    print("=" * 70)
    print("Starting SaaS Churn & Retention Analytics FastAPI Server")
    print("Access interactive docs at: http://127.0.0.1:8000/docs")
    print("Health check endpoint:     http://127.0.0.1:8000/api/health")
    print("Executive overview API:    http://127.0.0.1:8000/api/overview/summary")
    print("=" * 70)
    uvicorn.run(
        "app.main:app", 
        host="127.0.0.1", 
        port=8000, 
        reload=True,
        reload_dirs=[os.path.join(current_dir, "app")]
    )
