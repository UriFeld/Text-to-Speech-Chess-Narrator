# ♟ Chess Narrator

A web application that parses PGN chess game files and narrates them move-by-move using text-to-speech. Upload any PGN file, pick a narrator voice, and listen to the game unfold with real speech.

---

## Features

- **PGN parsing** — supports standard PGN headers (players, event, site, date, round, result)
- **Move-by-move narration** — converts chess notation (e.g. `Nf3`, `O-O`, `Rxd7#`) into natural spoken language
- **Multiple voices** — 6 neural TTS voices via Microsoft Edge TTS (US & UK English)
- **Flexible input** — drag-and-drop PGN upload, paste raw PGN text, or choose from bundled sample games
- **Playback controls** — play/pause, step forward/back, progress scrubbing, and variable speed
- **Move list** — scrollable, clickable move list with spoken annotations
- **Docker** — fully containerised, single command to run

---

## Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and [Docker Compose](https://docs.docker.com/compose/) installed

### Run

```bash
git clone <your-repo-url>
cd chess-narrator
docker compose up --build
```

Then open **http://localhost:8080** in your browser.

To run in the background:

```bash
docker compose up --build -d
```

To stop:

```bash
docker compose down
```

---

## Project Structure

```
chess-narrator/
├── backend/
│   ├── app.py              # Flask API server
│   ├── requirements.txt    # Python dependencies
│   └── Dockerfile
├── frontend/
│   ├── index.html          # Single-page app
│   ├── nginx.conf          # Nginx config (serves frontend + proxies API)
│   └── Dockerfile
├── pgn_samples/            # Sample PGN files (mounted into backend)
│   ├── Morphy_Opera_Game_1858.pgn
│   └── Immortal_Game_Anderssen_1851.pgn
├── docker-compose.yml
└── README.md
```

---

## Adding Sample Games

Place any `.pgn` file into the `pgn_samples/` directory before building (or while running — the folder is mounted as a volume). They'll appear in the **Sample Games** list automatically on next page load.

```bash
cp my_game.pgn pgn_samples/
```

---

## API Reference

The backend exposes a simple REST API:

### `GET /api/samples`
Returns a list of available sample PGN filenames.

**Response:**
```json
{ "samples": ["Morphy_Opera_Game_1858.pgn", ...] }
```

---

### `POST /api/parse`
Parses a PGN and returns structured game data.

**Request** (multipart file upload):
```
Content-Type: multipart/form-data
file: <pgn file>
```

**Request** (JSON — sample game):
```json
{ "sample": "Morphy_Opera_Game_1858.pgn" }
```

**Request** (JSON — raw PGN text):
```json
{ "pgn": "[Event ...]\n\n1. e4 e5 ..." }
```

**Response:**
```json
{
  "white": "Paul Morphy",
  "black": "Duke Karl / Count Isouard",
  "site": "Paris France",
  "event": "Opera Game",
  "date": "1858",
  "round": "",
  "result": "1-0",
  "result_speech": "White won.",
  "intro": "This game was played between Paul Morphy and Duke Karl / Count Isouard. ...",
  "moves": [
    {
      "number": 1,
      "color": "white",
      "san": "e4",
      "spoken": "e four",
      "uci": "e2e4"
    },
    ...
  ],
  "total_moves": 34
}
```

---

### `POST /api/tts`
Synthesises text to speech and returns an MP3 audio stream.

**Request:**
```json
{
  "texts": ["This game was played between..."],
  "voice": "jenny"
}
```

**Available voices:** `jenny`, `guy`, `aria`, `davis`, `ryan`, `sonia`

**Response:** `audio/mpeg` binary stream

---

## Configuration

### Ports

The app runs on port **8080** by default. To change it, edit `docker-compose.yml`:

```yaml
ports:
  - "3000:80"   # Change 8080 to any port you prefer
```

### Voices

Voice options are defined in `backend/app.py` under `VOICES`. All voices use [Microsoft Edge TTS](https://github.com/rany2/edge-tts) and require an active internet connection.

---

## How Move Narration Works

The original `main.py` script's narration logic is preserved in the backend. Examples:

| SAN notation | Spoken |
|---|---|
| `e4` | *e four* |
| `Nf3` | *Knight f three* |
| `Rxd7+` | *Rook takes d seven check* |
| `O-O` | *Castle kingside* |
| `O-O-O` | *Castle queenside* |
| `e8=Q#` | *e eight promoting to Queen checkmate* |
| `Rfd1` | *Rook from f to d one* |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, Flask, python-chess |
| TTS | edge-tts, pydub, ffmpeg |
| Frontend | Vanilla HTML/CSS/JS |
| Web server | Nginx |
| Containerisation | Docker, Docker Compose |

---

## Development (without Docker)

**Backend:**
```bash
cd backend
pip install -r requirements.txt
python app.py
```

**Frontend:**
Serve `frontend/index.html` from any static server. Update the `API` constant at the top of the `<script>` block if your backend runs on a different host/port.

---

## License

MIT
