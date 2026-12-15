import os
import uvicorn


if __name__ == "__main__":
    port = int(os.getenv("PORT", os.getenv("API_PORT", "8765")))
    host = os.getenv("API_HOST", "0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
    uvicorn.run("backend.main:app", host=host, port=port)
