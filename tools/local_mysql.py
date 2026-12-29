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

try:
    import MySQLdb
except ModuleNotFoundError as exc:
    if exc.name != "MySQLdb":
        raise
    raise SystemExit(r"Missing mysqlclient. Run .\.venv\Scripts\python.exe -m pip install -r requirements.txt") from exc

HOME = Path(__file__).resolve().parents[1] / ".mysql-local"
CLIENT = HOME / "client.json"
INIT = HOME / "first-run.sql"
DEFAULT_PORT = 13306
HOST = "127.0.0.1"


def connect(port):
    config = json.loads(CLIENT.read_text(encoding="utf-8"))
    return MySQLdb.connect(host=HOST, port=port, user="lablink", passwd=config["PASSWORD"],
                           db="lablink", connect_timeout=2, charset="utf8mb4")


def initialize(command, flags, port):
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
    CLIENT.write_text(json.dumps({"HOST": HOST, "PORT": port, "NAME": "lablink",
                                  "USER": "lablink", "PASSWORD": password}), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mysqld", help="Path to MySQL 8 mysqld executable")
    parser.add_argument("--port", type=int, help="Local port to remember after successful startup")
    args = parser.parse_args()
    config = json.loads(CLIENT.read_text(encoding="utf-8")) if CLIENT.exists() else {}
    saved_port = int(config.get("PORT", DEFAULT_PORT))
    port = saved_port if args.port is None else args.port
    if not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")
    default = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "MySQL/MySQL Server 8.4/bin/mysqld.exe"
    binary = args.mysqld or shutil.which("mysqld") or str(default)
    if not Path(binary).is_file():
        raise SystemExit("MySQL 8 server not found. Supply --mysqld PATH.")
    HOME.mkdir(mode=0o700, exist_ok=True)
    with socket.socket() as s:
        if s.connect_ex((HOST, port)) == 0:
            occupied = f"Port {port} is occupied. Use --port with a free local port."
            if not config or port != saved_port:
                raise SystemExit(occupied)
            try:
                connect(port).close()
            except MySQLdb.OperationalError as exc:
                raise SystemExit(f"Cannot verify the local instance. {occupied}") from exc
            print(f"LabLink MySQL is already running on {HOST}:{port}.")
            return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    command = [binary, "--no-defaults", "--datadir=./data", "--log-error=lablink.err",
               "--secure-file-priv=NULL", "--skip-log-bin", "--mysqlx=OFF",
               "--bind-address=" + HOST, f"--port={port}", "--skip-name-resolve",
               "--innodb-buffer-pool-size=64M", "--max-connections=35"]
    initialize(command, flags, port)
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
            db = connect(port)
        except MySQLdb.OperationalError:
            continue
        version = db.get_server_info()
        db.close()
        if config and port != saved_port:
            config["PORT"] = port
            temp = CLIENT.with_suffix(".tmp")
            temp.write_text(json.dumps(config), encoding="utf-8")
            temp.replace(CLIENT)
        INIT.unlink(missing_ok=True)
        print(f"MySQL {version} ready on {HOST}:{port} (lablink)")
        return
    raise SystemExit("Cannot start LabLink MySQL. See .mysql-local/data/lablink.err privately.")


if __name__ == "__main__":
    main()
