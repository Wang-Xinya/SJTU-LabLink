"""Start a private MySQL 8 instance for local coursework, independent of Windows services."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import time

import MySQLdb

HOME = Path(__file__).resolve().parents[1] / ".mysql-local"
CLIENT = HOME / "client.json"
INIT = HOME / "first-run.sql"
PORT = 13306
HOST = "127.0.0.1"


def connect():
    config = json.loads(CLIENT.read_text(encoding="utf-8"))
    return MySQLdb.connect(host=HOST, port=PORT, user="lablink", passwd=config["PASSWORD"],
                           db="lablink", connect_timeout=2, charset="utf8mb4")


def initialize(command, flags):
    if CLIENT.exists():
        return
    if (HOME / "data").exists():
        raise SystemExit("Existing database files found without client.json. Restore the local credentials.")
    password = secrets.token_hex(32)
    # Server initializes offline, then creates the local application account
    # before accepting connections. MySQL generates its own temporary root secret.
    subprocess.run([*command, "--initialize"], cwd=HOME, check=True, creationflags=flags)
    INIT.write_text(
        "CREATE DATABASE lablink CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
        f"CREATE USER 'lablink'@'127.0.0.1' IDENTIFIED BY '{password}';\n"
        "GRANT ALL ON lablink.* TO 'lablink'@'127.0.0.1';\n"
        "GRANT ALL ON `test\\_lablink`.* TO 'lablink'@'127.0.0.1';\n"
        "GRANT ALL ON `demo\\_lablink`.* TO 'lablink'@'127.0.0.1';\n",
        encoding="ascii",
    )
    CLIENT.write_text(json.dumps({"HOST": HOST, "PORT": PORT, "NAME": "lablink",
                                  "USER": "lablink", "PASSWORD": password}), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mysqld", help="Path to MySQL 8 mysqld executable")
    args = parser.parse_args()
    default = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "MySQL/MySQL Server 8.4/bin/mysqld.exe"
    binary = args.mysqld or shutil.which("mysqld") or str(default)
    if not Path(binary).is_file():
        raise SystemExit("MySQL 8 server not found. Supply --mysqld PATH.")
    HOME.mkdir(mode=0o700, exist_ok=True)
    with socket.socket() as s:
        if s.connect_ex((HOST, PORT)) == 0:
            if not CLIENT.exists():
                raise SystemExit("Port 13306 is occupied. No changes made.")
            connect().close()
            print("LabLink MySQL is already running on 127.0.0.1:13306.")
            return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    command = [binary, "--no-defaults", "--datadir=./data", "--log-error=lablink.err",
               "--secure-file-priv=NULL", "--skip-log-bin", "--mysqlx=OFF",
               "--bind-address=" + HOST, f"--port={PORT}", "--skip-name-resolve",
               "--innodb-buffer-pool-size=64M", "--max-connections=35"]
    initialize(command, flags)
    if INIT.exists():
        # mysqld changes directory to datadir. Relative paths also work under
        # Windows workspaces whose full paths contain non-ASCII characters.
        command.append("--init-file=../first-run.sql")
    server = subprocess.Popen(command, cwd=HOME, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    for _ in range(60):
        time.sleep(0.5)
        if server.poll() is not None:
            break
        try:
            db = connect()
        except MySQLdb.OperationalError:
            continue
        print(f"MySQL {db.get_server_info()} ready on {HOST}:{PORT} (lablink)")
        db.close()
        INIT.unlink(missing_ok=True)
        return
    raise SystemExit("Cannot start LabLink MySQL. See .mysql-local/data/lablink.err privately.")


if __name__ == "__main__":
    main()
