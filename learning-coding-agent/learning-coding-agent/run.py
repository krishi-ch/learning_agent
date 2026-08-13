"""
Entrypoint: `python run.py`

Starts the FastAPI app with uvicorn, serving both the API and the static
frontend dashboard at http://localhost:8000
"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)
