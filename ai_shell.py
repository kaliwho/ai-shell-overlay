#!/usr/bin/env python3
"""
AI Shell Overlay
================
Nakładka na terminal (działa na Termux i na Linuksie), która:
  - podpowiada dalszy ciąg wpisywanej komendy (Ctrl+G lub tryb "live"),
  - potrafi poprawić/ulepszyć całą wpisaną komendę (Ctrl+U),
  - korzysta z lokalnie uruchomionego modelu Ollama (domyślnie phi3).

Wymaga: `pip install -r requirements.txt` oraz działającego `ollama serve`
z pobranym modelem (`ollama pull phi3`).
"""

import os
import shlex
import subprocess
import threading
from typing import Optional

import requests

from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggest, Suggestion, ThreadedAutoSuggest
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.document import Document

# ---------------------------------------------------------------------------
# Konfiguracja (można nadpisać zmiennymi środowiskowymi)
# ---------------------------------------------------------------------------

OLLAMA_HOST = os.environ.get("AI_SHELL_OLLAMA_HOST", "http://localhost:11434")
MODEL = os.environ.get("AI_SHELL_MODEL", "phi3")
HISTORY_FILE = os.path.expanduser("~/.ai_shell_history")
REQUEST_TIMEOUT = float(os.environ.get("AI_SHELL_TIMEOUT", "20"))

MODE_LIVE = "live"      # podpowiedź generowana automatycznie w trakcie pisania
MODE_MANUAL = "manual"  # podpowiedź tylko na żądanie (Ctrl+G) - domyślne


# ---------------------------------------------------------------------------
# Komunikacja z Ollama
# ---------------------------------------------------------------------------

def ollama_generate(prompt: str, max_tokens: int = 40) -> Optional[str]:
    """Wysyła zapytanie do lokalnego Ollama i zwraca tekst odpowiedzi."""
    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/generate",
            json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": max_tokens, "temperature": 0.2},
            },
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "").strip()
    except requests.exceptions.RequestException:
        return None


def suggest_completion(partial: str) -> Optional[str]:
    """Prosi model o dokończenie częściowo wpisanej komendy."""
    if not partial.strip():
        return None
    prompt = (
        "Jesteś asystentem dopowiadającym polecenia powłoki systemowej "
        "(bash/shell). Uzupełnij poniższe, częściowo wpisane polecenie. "
        "Odpowiedz WYŁĄCZNIE dalszym ciągiem tekstu do dopisania "
        "(bez powtarzania już wpisanej części), bez cudzysłowów, "
        "bez wyjaśnień, jedna linia.\n\n"
        f"Wpisano dotychczas: {partial}\n"
        "Dalszy ciąg:"
    )
    result = ollama_generate(prompt, max_tokens=32)
    if not result:
        return None
    if result.startswith(partial):
        result = result[len(partial):]
    return result.split("\n")[0].rstrip()


def improve_command(command: str) -> Optional[str]:
    """Prosi model o poprawienie/ulepszenie całej komendy."""
    if not command.strip():
        return None
    prompt = (
        "Jesteś ekspertem od powłoki systemowej (bash/shell, Linux/Termux). "
        "Popraw i ulepsz poniższe polecenie: napraw literówki, składnię, "
        "dopisz brakujące, oczywiste argumenty. Odpowiedz WYŁĄCZNIE jednym "
        "poprawionym poleceniem, bez wyjaśnień, bez cudzysłowów, bez bloków "
        "kodu.\n\n"
        f"Polecenie: {command}\n"
        "Poprawione polecenie:"
    )
    result = ollama_generate(prompt, max_tokens=64)
    if not result:
        return None
    return result.strip().strip("`").strip()


# ---------------------------------------------------------------------------
# Stan aplikacji
# ---------------------------------------------------------------------------

class ShellState:
    def __init__(self):
        self.mode = MODE_MANUAL
        self.cwd = os.getcwd()

    def toggle_mode(self):
        self.mode = MODE_LIVE if self.mode == MODE_MANUAL else MODE_MANUAL


# ---------------------------------------------------------------------------
# AutoSuggest korzystający z Ollama (aktywny tylko w trybie "live")
# ---------------------------------------------------------------------------

class OllamaAutoSuggest(AutoSuggest):
    def __init__(self, state: ShellState):
        self.state = state
        self._cache = {}

    def get_suggestion(self, buffer, document: Document) -> Optional[Suggestion]:
        if self.state.mode != MODE_LIVE:
            return None
        text = document.text
        if len(text) < 3:
            return None
        if text in self._cache:
            cached = self._cache[text]
            return Suggestion(cached) if cached else None
        suggestion = suggest_completion(text)
        self._cache[text] = suggestion
        return Suggestion(suggestion) if suggestion else None


# ---------------------------------------------------------------------------
# Skróty klawiszowe
# ---------------------------------------------------------------------------

def build_keybindings(state: ShellState) -> KeyBindings:
    kb = KeyBindings()

    @kb.add("c-g")
    def _(event):
        """Ctrl+G: poproś AI o podpowiedź teraz (przydatne w trybie manual)."""
        buf = event.app.current_buffer
        text = buf.text
        if not text.strip():
            return

        def worker():
            suggestion = suggest_completion(text)
            if suggestion:
                buf.suggestion = Suggestion(suggestion)
                event.app.invalidate()

        threading.Thread(target=worker, daemon=True).start()

    @kb.add("c-u")
    def _(event):
        """Ctrl+U: popros AI o poprawienie/ulepszenie całej komendy."""
        buf = event.app.current_buffer
        text = buf.text
        if not text.strip():
            return

        def worker():
            improved = improve_command(text)
            if improved:
                buf.text = improved
                buf.cursor_position = len(improved)
                event.app.invalidate()

        threading.Thread(target=worker, daemon=True).start()

    @kb.add("c-t")
    def _(event):
        """Ctrl+T: przełącz tryb live <-> manual."""
        state.toggle_mode()
        event.app.invalidate()

    return kb


# ---------------------------------------------------------------------------
# Wykonywanie komend
# ---------------------------------------------------------------------------

def run_command(command: str, state: ShellState) -> None:
    command = command.strip()
    if not command:
        return
    if command in ("exit", "quit"):
        raise EOFError

    if command.startswith("cd"):
        parts = shlex.split(command)
        target = parts[1] if len(parts) > 1 else os.path.expanduser("~")
        target = os.path.expanduser(target)
        new_path = os.path.normpath(os.path.join(state.cwd, target))
        if os.path.isdir(new_path):
            state.cwd = new_path
        else:
            print(f"cd: brak takiego katalogu: {target}")
        return

    try:
        subprocess.run(command, shell=True, cwd=state.cwd)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Błąd wykonania: {e}")


# ---------------------------------------------------------------------------
# Główna pętla
# ---------------------------------------------------------------------------

def bottom_toolbar(state: ShellState):
    mode_label = "LIVE (auto)" if state.mode == MODE_LIVE else "MANUAL (Ctrl+G)"
    return (
        f" [{mode_label}]  Ctrl+G: podpowiedz  Ctrl+U: ulepsz  "
        f"Ctrl+T: zmien tryb  model: {MODEL}"
    )


def check_ollama() -> bool:
    try:
        r = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=3)
        return r.status_code == 200
    except requests.exceptions.RequestException:
        return False


def main():
    state = ShellState()
    kb = build_keybindings(state)
    auto_suggest = ThreadedAutoSuggest(OllamaAutoSuggest(state))

    session = PromptSession(
        history=FileHistory(HISTORY_FILE),
        auto_suggest=auto_suggest,
        key_bindings=kb,
        bottom_toolbar=lambda: bottom_toolbar(state),
    )

    print("=== AI Shell Overlay ===")
    print(f"Model: {MODEL}  |  Ollama: {OLLAMA_HOST}")
    if not check_ollama():
        print("UWAGA: nie mogę połączyć się z Ollama. Uruchom najpierw: ollama serve")
    print("Ctrl+G = podpowiedz | Ctrl+U = ulepsz komende | Ctrl+T = zmien tryb | exit = wyjscie\n")

    while True:
        try:
            prompt_str = f"{os.path.basename(state.cwd) or '/'} $ "
            text = session.prompt(prompt_str)
            run_command(text, state)
        except KeyboardInterrupt:
            continue
        except EOFError:
            print("\nDo zobaczenia!")
            break


if __name__ == "__main__":
    main()
