import os
from pathlib import Path
import psycopg

def connect():
    if os.getenv("DP_ENV") != "demo" or os.getenv("DP_DATABASE") not in {"dp_dev","dp_test"}:
        raise RuntimeError("Local demo disabled")
    socket = Path(os.environ["DP_SOCKET"]).resolve(strict=True)
    if not socket.is_dir():
        raise RuntimeError("Invalid local socket")
    conn = psycopg.connect(host=str(socket), port=15433 if os.getenv("DP_TEST_CLUSTER") else 15432, user="dp_runtime",
                           dbname=os.environ["DP_DATABASE"], connect_timeout=10)
    if conn.execute("show cluster_name").fetchone()[0] != "iscp_dp_local":
        conn.close()
        raise RuntimeError("Expected isolated DP cluster")
    return conn
