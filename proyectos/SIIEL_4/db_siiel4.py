#!/usr/bin/env python3
"""
db_siiel4.py — Conexión a BD de producción SIIEL_4 via SSH tunnel
Uso: python db_siiel4.py "SELECT * FROM tabla LIMIT 5"
     python db_siiel4.py  (modo interactivo)
"""

import subprocess
import sys
import os

# Configuración de conexión
SSH_HOST   = "siiel4"          # alias en ~/.ssh/config
DB_HOST    = "127.0.0.1"
DB_PORT    = 3306
DB_NAME    = "siiel_4"
DB_USER    = "sebastian"

def run_query(query: str) -> str:
    """Ejecuta una query en producción via SSH y retorna el resultado."""
    cmd = [
        "ssh", SSH_HOST,
        f"mysql -u {DB_USER} -p$DB_PASS -h {DB_HOST} {DB_NAME} "
        f"--table -e \"{query}\""
    ]
    env = os.environ.copy()
    # La contraseña se pasa como variable de entorno, nunca en el script
    if "DB_PASS" not in env:
        import getpass
        env["DB_PASS"] = getpass.getpass("Contraseña BD: ")

    result = subprocess.run(
        ["ssh", SSH_HOST,
         f"MYSQL_PWD=$DB_PASS mysql -u {DB_USER} {DB_NAME} --table -e \"{query}\""],
        capture_output=True, text=True, env=env
    )
    if result.returncode != 0:
        return f"ERROR: {result.stderr}"
    return result.stdout


def interactive():
    """Modo interactivo: escribe queries y ve resultados."""
    import getpass
    os.environ["DB_PASS"] = getpass.getpass("Contraseña BD producción: ")
    print(f"Conectado a {DB_NAME} en {SSH_HOST}. Escribe 'exit' para salir.\n")
    while True:
        try:
            query = input("siiel_4> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nCerrando.")
            break
        if not query or query.lower() in ("exit", "quit", "\\q"):
            break
        if not query.endswith(";"):
            query += ";"
        print(run_query(query))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Modo directo: python db_siiel4.py "SELECT ..."
        import getpass
        os.environ["DB_PASS"] = getpass.getpass("Contraseña BD: ")
        query = " ".join(sys.argv[1:])
        print(run_query(query))
    else:
        interactive()
