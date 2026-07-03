# AI Shell Overlay

Nakładka na terminal (Termux / Linux), która podpowiada dalszy ciąg komendy
albo poprawia/ulepsza już wpisaną komendę, korzystając z lokalnie
uruchomionego modelu Ollama (domyślnie `phi3`).

## Funkcje

- **Tryb manualny** (domyślny) – naciśnij `Ctrl+G`, żeby poprosić AI o
  podpowiedź dalszego ciągu aktualnie wpisywanej komendy.
- **Tryb live** – podpowiedź generuje się automatycznie w trakcie pisania
  (wolniejsze, bo model jest odpytywany częściej).
- **Przełączanie trybów w locie** – `Ctrl+T`.
- **Ulepszanie komendy** – `Ctrl+U` wysyła całą wpisaną linię do modelu,
  który poprawia literówki/składnię i podmienia tekst w linii poleceń
  (komenda NIE wykonuje się automatycznie – możesz ją jeszcze obejrzeć
  i poprawić przed `Enter`).
- Podpowiedź (`Suggestion`) akceptujesz strzałką w prawo / `End`, tak jak
  zwykłe „ghost text” w fish shellu.
- Wbudowana obsługa `cd` (zmiana katalogu bez uruchamiania podprocesu) oraz
  historia poleceń zapisywana w `~/.ai_shell_history`.

## Instalacja

### 1. Ollama (na tym samym urządzeniu)

Na Linuksie:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &
ollama pull phi3
```

Na Termux/Androidzie – tak jak już masz skonfigurowane (Ollama + phi3
działające lokalnie). Upewnij się, że `ollama serve` jest uruchomione i
nasłuchuje na `localhost:11434` (domyślnie).

### 2. Python i zależności

Linux:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Termux:

```bash
pkg install python
pip install -r requirements.txt
```

## Uruchomienie

```bash
python3 ai_shell.py
```

Skrypt sam sprawdzi, czy Ollama odpowiada pod `localhost:11434`, i wypisze
ostrzeżenie, jeśli nie.

## Konfiguracja (zmienne środowiskowe)

| Zmienna                  | Domyślna wartość          | Opis                                   |
|---------------------------|---------------------------|-----------------------------------------|
| `AI_SHELL_OLLAMA_HOST`     | `http://localhost:11434`  | Adres API Ollama                        |
| `AI_SHELL_MODEL`           | `phi3`                    | Nazwa modelu do użycia                  |
| `AI_SHELL_TIMEOUT`         | `20`                      | Timeout zapytania do Ollama (sekundy)   |

Przykład (model zdalny na innym urządzeniu w sieci lokalnej):

```bash
AI_SHELL_OLLAMA_HOST=http://192.168.1.50:11434 python3 ai_shell.py
```

## Uwagi

- To jest nakładka nad powłoką (uruchamia polecenia przez `subprocess`),
  a nie pełnoprawny shell — nie obsługuje np. potoków budowanych krok po
  kroku interaktywnie ani zmiennych shellowych między sesjami. Same
  polecenia (w tym `|`, `&&`, przekierowania) działają normalnie, bo są
  przekazywane do `sh -c`.
- Jeśli chcesz, żeby nakładka uruchamiała się automatycznie zamiast
  zwykłego shella w Termuxie, dodaj na końcu `~/.bashrc`:

  ```bash
  python3 /ścieżka/do/ai_shell.py
  ```
