#!/usr/bin/env bash
set -euo pipefail
umask 077
export PATH="$HOME/.local/bin:$PATH"
root="$HOME/.local/share/openhybridai/linux-alpha"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
wheel=openhybridai-0.1.0a0-py3-none-any.whl
digest=0f00cf6f6ee5e4842d64fac8c98f4bf13d2269b13742d9852c438272eedd9797

fail() {
    trap - ERR
    echo "$1" >&2
    if command -v zenity >/dev/null && [[ ! -t 2 ]]; then
        zenity --error --title=OpenHybridAI --text="$1" || true
    fi
    exit 1
}
trap 'fail "Instalação interrompida. Confira o espaço livre, Python e venv."' ERR
[[ $EUID != 0 ]] || fail "Execute como usuário comum, sem sudo."
[[ $root != *$'\n'* && $root != *'%'* && $root != *'"'* && $root != *'$'* && $root != *'\'* && $root != *'`'* ]] || fail "Caminho da pasta pessoal incompatível com o atalho."
for py in python3.12 python3.13 python3.11 python3; do
    if "$py" -I -c 'import sys,venv,ensurepip; assert (3,11)<=sys.version_info[:2]<=(3,13)' 2>/dev/null; then break; fi
    py=''
done
[[ -n $py ]] || fail "Instale Python 3.11, 3.12 ou 3.13 com venv e pip e tente novamente."
mkdir -p "$root" "$apps"
tmp=$(mktemp -d "$root/build.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
if grep -qx '__OHAI_PAYLOAD__' "$0"; then
    sed '1,/^__OHAI_PAYLOAD__$/d' "$0" | base64 -d > "$tmp/$wheel"
elif [[ -f $(dirname "$0")/$wheel ]]; then
    cp "$(dirname "$0")/$wheel" "$tmp/$wheel"
else
    curl -fsSL --proto '=https' --proto-redir '=https' --max-time 120 "https://github.com/MarceloG0m3s/OpenHybridAI/releases/download/v0.1.0-alpha/$wheel" -o "$tmp/$wheel"
fi
[[ $(sha256sum "$tmp/$wheel" | cut -d' ' -f1) == "$digest" ]] || fail "Arquivo inválido. Baixe novamente o instalador."
envdir="$root/venv-$digest"
if [[ ! -x $envdir/bin/python ]]; then
    "$py" -I -m venv "$envdir"
fi
"$envdir/bin/python" -I -m pip --isolated install --disable-pip-version-check --no-index --no-deps "$tmp/$wheel"
"$envdir/bin/python" -I -m openhybridai --version
cat > "$tmp/start" <<'START'
#!/usr/bin/env bash
set -e
umask 077
cd "$(dirname "$0")"
if [[ -f $HOME/.config/openhybridai/storage.env ]]; then
    source "$HOME/.config/openhybridai/storage.env"
fi
exec ./venv-0f00cf6f6ee5e4842d64fac8c98f4bf13d2269b13742d9852c438272eedd9797/bin/python -I launcher.py
START
cat > "$tmp/launcher.py" <<'PY'
import errno
import fcntl
import shutil
import subprocess
import time
import webbrowser
from pathlib import Path

from openhybridai.api import make_server
from openhybridai.config import load_config, probe_runtimes


def dialog(message, question=False):
    print(message, flush=True)
    if not shutil.which("zenity"):
        return False
    return subprocess.run(["zenity", "--question" if question else "--info",
                           "--title=OpenHybridAI", "--text=" + message]).returncode == 0


def open_chat(port):
    url = f"http://127.0.0.1:{port}/#chat"
    if not webbrowser.open(url):
        dialog("Abra o navegador em " + url)


def main():
    with Path("session").open("a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            for _ in range(30):
                lock.seek(0)
                port = lock.read().strip()
                if port.isdigit() and 8765 <= int(port) <= 8775:
                    open_chat(int(port))
                    return
                time.sleep(0.2)
            dialog("O OpenHybridAI está iniciando. Tente novamente em instantes.")
            return
        lock.truncate(0)
        config = load_config()
        for port in range(8765, 8776):
            try:
                server = make_server(port)
                break
            except OSError as exc:
                if exc.errno != errno.EADDRINUSE:
                    raise
        else:
            raise RuntimeError("Portas ocupadas")
        with server:
            states = probe_runtimes(config)
            units = []
            for name, port_number in (("amd", 11435), ("nvidia", 11434)):
                info = states.get(name, {})
                if (info.get("state") == "unavailable" and
                        info.get("base_url") == f"http://127.0.0.1:{port_number}" and
                        Path.home().joinpath(".config/containers/systemd",
                                             f"openhybridai-ollama-{name}.container").is_file()):
                    units.append(f"openhybridai-ollama-{name}.service")
            if units and shutil.which("systemctl") and dialog(
                    "Ligar os serviços locais do OpenHybridAI que estão parados?", True):
                subprocess.run(["systemctl", "--user", "start", *units])
                states = probe_runtimes(config)
            if not any(s.get("state") == "available" for s in states.values()):
                dialog("Ollama indisponível. Inicie o Ollama e clique em Atualizar status. "
                       "Para usar a NVIDIA online, acesse Configurações.")
            elif not any(s.get("authorized_models") for s in states.values()):
                dialog("Abra Modelos locais para escolher e confirmar o download de um modelo.")
            lock.write(str(port))
            lock.flush()
            print(f"OpenHybridAI em http://127.0.0.1:{port}", flush=True)
            import threading
            threading.Thread(target=open_chat, args=(port,), daemon=True).start()
            server.serve_forever()


try:
    main()
except Exception:
    dialog("Não foi possível iniciar. Confira a configuração, os volumes e as portas locais.")
    raise
PY
cat > "$tmp/icon.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">
<rect width="96" height="96" rx="23" fill="#10232d"/>
<g fill="none" stroke-width="9" transform="rotate(-35 48 48)">
<rect x="12" y="31" width="47" height="34" rx="17" stroke="#5fe0c4"/>
<rect x="37" y="31" width="47" height="34" rx="17" stroke="#94baff"/>
</g></svg>
SVG
cat > "$tmp/openhybridai.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=OpenHybridAI
Comment=Converse com modelos locais ou online
Exec="$root/start"
Icon=$root/icon.svg
Terminal=false
Categories=Utility;
EOF
chmod 700 "$tmp/start"
for file in icon.svg launcher.py start; do
    mv -f "$tmp/$file" "$root/$file"
done
mv -f "$tmp/openhybridai.desktop" "$apps/openhybridai.desktop"
echo "Instalado! Procure OpenHybridAI no menu de aplicativos."
if [[ ! -t 1 ]] && command -v zenity >/dev/null; then
    zenity --info --title=OpenHybridAI --text="Instalado! Abra OpenHybridAI no menu de aplicativos." || true
fi
exit 0
