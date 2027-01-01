import os
from pathlib import Path
from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

socket = Path(os.environ['DP_SOCKET']).resolve(strict=True)
database = os.environ['DP_DATABASE']
if database not in {'dp_dev','dp_test'} or not socket.is_dir():
    raise RuntimeError("DP database target refused")
url = URL.create("postgresql+psycopg", username="dp_migrate", database=database,
                 query={"host": str(socket), "port":"15433" if os.getenv("DP_TEST_CLUSTER") else "15432"})
with create_engine(url).connect() as conn:
    actual = conn.execute(text("SELECT current_database(),current_user,current_setting('cluster_name')")).one()
    if tuple(actual) != (database,'dp_migrate','iscp_dp_local'):
        raise RuntimeError("Unexpected cluster or role")
    conn.commit()
    context.configure(connection=conn, version_table_schema="dp")
    with context.begin_transaction():
        context.run_migrations()
