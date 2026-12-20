"""Manage the private Windows PostgreSQL instance used by StockSight."""

import argparse
import os
from pathlib import Path
import secrets
import subprocess

import psycopg
from psycopg import sql

BIN = Path(os.getenv("PG_BIN", r"C:\Program Files\PostgreSQL\17\bin"))
HOME_DIR = Path(os.environ["LOCALAPPDATA"]) / "StockSight"
DATA = HOME_DIR / "pgdata"
PASSFILE = HOME_DIR / "pgpass.conf"
HOST = "127.0.0.1"
PORT = 55432


def run(tool, *args, **kwargs):
    subprocess.run([BIN / f"{tool}.exe", *args], check=True, **kwargs)


def start():
    run("pg_ctl", "-D", DATA, "-l", HOME_DIR / "server.log", "-w", "start",
        creationflags=subprocess.CREATE_NO_WINDOW)


def init():
    # Refuse to take over an existing installation, even after a partial setup.
    HOME_DIR.mkdir(exist_ok=False)
    password = secrets.token_urlsafe(32)
    bootstrap = HOME_DIR / "init-password"
    bootstrap.write_text(password + "\n", encoding="ascii")
    try:
        run("initdb", "-D", DATA, "-U", "postgres", "-E", "UTF8", "--locale=C",
            "--auth=scram-sha-256", f"--pwfile={bootstrap}")
    finally:
        bootstrap.unlink(missing_ok=True)
    with (DATA / "postgresql.conf").open("a", encoding="ascii") as config:
        config.write(f"\nlisten_addresses = '{HOST}'\nport = {PORT}\n")
    # Keep the administrator password separate from the reporting login.
    (HOME_DIR / "admin.conf").write_text(
        f"{HOST}:{PORT}:*:postgres:{password}\n", encoding="ascii")
    start()
    with psycopg.connect(host=HOST, port=PORT, user="postgres", dbname="postgres",
                         password=password, autocommit=True) as db:
        owner_password = secrets.token_urlsafe(32)
        PASSFILE.write_text(
            f"{HOST}:{PORT}:stocksight:stocksight:{owner_password}\n", encoding="ascii")
        db.execute(sql.SQL("CREATE ROLE stocksight LOGIN PASSWORD {}").format(
            sql.Literal(owner_password)))
        db.execute("CREATE DATABASE stocksight OWNER stocksight")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "start", "stop", "status", "psql"])
    args = parser.parse_args()
    if args.action == "init":
        init()
    elif args.action == "start":
        start()
    elif args.action == "psql":
        run("psql", "-X", "-h", HOST, "-p", str(PORT), "-U", "stocksight",
            "-d", "stocksight", env={**os.environ, "PGPASSFILE": str(PASSFILE)})
    else:
        run("pg_ctl", "-D", DATA, args.action)


if __name__ == "__main__":
    main()
