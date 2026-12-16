"""Read-only inventory check for the default Windows installation."""

from http.client import HTTPConnection, HTTPException
import json


def read(port, path):
    client = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        client.request("GET", path)
        response = client.getresponse()
        if response.status != 200:
            raise ValueError
        return json.loads(response.read(1024 * 1024))
    finally:
        client.close()


ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError)


def check(get=read, emit=print):
    try:
        if get(8765, "/health")["status"] != "ok":
            raise ValueError
        emit("OpenHybridAI disponível.")
    except ERRORS:
        emit("Abra OpenHybridAI pelo menu Iniciar e confira a porta 8765.")
        return 1

    try:
        installed = {item["name"] for item in get(11434, "/api/tags")["models"]}
        emit(f"Modelos instalados no Ollama: {len(installed)}")
    except ERRORS:
        emit("Inicie o Ollama e confira a porta 11434.")
        return 1

    try:
        runtime = get(8765, "/v1/runtimes")["runtimes"]["default"]
        if (runtime["state"] != "available"
                or runtime["base_url"] != "http://127.0.0.1:11434"):
            raise ValueError
        ready = installed.intersection(runtime["authorized_models"])
    except ERRORS:
        emit("Confira o runtime default do OpenHybridAI em 127.0.0.1:11434.")
        return 1
    if not ready:
        emit("Sem modelo em comum. Confira o download e a autorização em Modelos locais.")
        return 2
    emit(f"Modelos instalados e autorizados: {len(ready)}. Teste a conversa local.")
    try:
        loaded = [m for m in get(11434, "/api/ps")["models"] if m["name"] in ready]
        emit(f"Carregados: {len(loaded)}. Com VRAM alocada: "
             f"{sum(m['size_vram'] > 0 for m in loaded)}.")
    except ERRORS:
        emit("Leitura de modelos carregados indisponível.")
    return 0


if __name__ == "__main__":
    raise SystemExit(check())
