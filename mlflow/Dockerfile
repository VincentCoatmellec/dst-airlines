FROM python:3.11-slim

# Pinned: an unpinned rebuild could pull a newer MLflow that requires a
# migration of its tables in Postgres (`mlflow db upgrade`) and refuses to
# start until it's done. 3.17.2 is the version prod was running when this
# was pinned. Keep it close to the client (mlflow-skinny in requirements.txt)
# and upgrade both on purpose, after a database backup.
RUN pip install --no-cache-dir mlflow==3.17.2 psycopg2-binary==2.9.11

EXPOSE 5000
