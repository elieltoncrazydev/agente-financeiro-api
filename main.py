from __future__ import annotations

import argparse

from banco import get_repositories, init_db
from servicos import processar_mensagem


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI local do agente financeiro")
    parser.add_argument("message", nargs="+", help="mensagem financeira")
    parser.add_argument("--user-id", default="local-user")
    args = parser.parse_args()
    init_db()
    result = processar_mensagem(args.user_id, " ".join(args.message), get_repositories())
    print(result)


if __name__ == "__main__":
    main()