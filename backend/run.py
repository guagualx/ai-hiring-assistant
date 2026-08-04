import os
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))

AZP_HOST = os.environ.get("AZP_HOST", "0.0.0.0")
AZP_PORT = int(os.environ.get("AZP_PORT", "8090"))

if __name__ == "__main__":
    uvicorn.run("app.main:app", host=AZP_HOST, port=AZP_PORT, reload=False)
