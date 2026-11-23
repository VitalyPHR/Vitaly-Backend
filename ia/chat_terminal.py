"""Chat de desenvolvimento: docker compose exec ia python chat_terminal.py."""

import json
import os
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main():
    token = os.environ.get("AI_INTERNAL_TOKEN", "")
    if not token:
        print("Configure AI_INTERNAL_TOKEN no .env e recrie o serviço ia.")
        return 1

    scope = str(uuid.uuid4())
    history = []
    print("Chat de teste Vitaly. Use apenas dados fictícios.")
    print("Digite /sair para encerrar. Histórico mantido apenas nesta sessão.")
    while True:
        try:
            message = input("\nVocê: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nChat encerrado.")
            return 0
        if message.lower() == "/sair":
            return 0
        if not message:
            continue
        if len(message) > 8000:
            print("Use uma mensagem com até 8000 caracteres.")
            continue

        messages = history[-20:] + [{"role": "user", "content": message}]
        payload = {
            "request_id": str(uuid.uuid4()),
            "scope": scope,
            "messages": messages,
            "context": {},
        }
        request = Request(
            "http://localhost:8001/internal/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token,
            },
        )
        print("Aguardando resposta...", flush=True)
        try:
            with urlopen(request, timeout=45) as response:
                result = json.load(response)
            answer = result["answer"]
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("Resposta inválida")
            print("IA: " + answer)
            mode = "simulada" if result.get("simulated") else "real"
            print(f"[{result.get('model', '?')} | resposta {mode}]")
        except HTTPError as error:
            hints = {
                401: "Confira o token interno e recrie o serviço ia.",
                429: "Limite atingido. Aguarde antes de tentar novamente.",
                503: "Serviço ou provedor indisponível. Confira a configuração e tente mais tarde.",
            }
            print(f"Erro HTTP {error.code}. " + hints.get(error.code, "Confira a configuração do serviço."))
            continue
        except (URLError, TimeoutError, OSError):
            print("Falha de conexão ou tempo esgotado. Confira se o serviço ia está rodando.")
            continue
        except (ValueError, KeyError, TypeError):
            print("O serviço retornou uma resposta inválida.")
            continue
        history = messages + [{"role": "assistant", "content": answer}]


if __name__ == "__main__":
    raise SystemExit(main())
