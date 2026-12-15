"""Start the local Windows session from a Start menu shortcut."""

import threading
import webbrowser

from .api import make_server


def main():
    try:
        with make_server(8765) as server:
            url = "http://127.0.0.1:8765/#chat"
            print(f"OpenHybridAI: {url}\nMantenha esta janela aberta. Ctrl+C para sair.")
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
            server.serve_forever()
    except KeyboardInterrupt:
        return
    except (OSError, ValueError):
        input("Confira a porta 8765, a pasta de dados e a configuração. Enter para sair.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
