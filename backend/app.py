from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import chess.pgn
import io
import os
import asyncio
import tempfile
import edge_tts
from pydub import AudioSegment
import json

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = "/tmp/pgn_uploads"
SAMPLE_FOLDER = "/app/pgn_samples"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

piece_names = {"K": "King", "Q": "Queen", "R": "Rook", "B": "Bishop", "N": "Knight"}
file_names = {"a": "a", "b": "b", "c": "c", "d": "d", "e": "e", "f": "f", "g": "g", "h": "h"}
rank_names = {"1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight"}
country_map = {"FRA": "France", "USA": "United States", "ENG": "England", "GER": "Germany", "RUS": "Russia", "ESP": "Spain", "ITA": "Italy"}

VOICES = {
    "jenny": "en-US-JennyNeural",
    "guy": "en-US-GuyNeural",
    "aria": "en-US-AriaNeural",
    "davis": "en-US-DavisNeural",
    "ryan": "en-GB-RyanNeural",
    "sonia": "en-GB-SoniaNeural",
}


def clean_player_name(name):
    if not name or name == "?":
        return "Unknown"
    name = name.strip()
    if "," in name:
        parts = [p.strip() for p in name.split(",", 1)]
        if len(parts) == 2:
            return f"{parts[1]} {parts[0]}"
    return name


def clean_site(site):
    if not site or site == "?":
        return ""
    parts = site.strip().split()
    if len(parts) >= 2 and parts[-1].isupper() and len(parts[-1]) == 3:
        country_code = parts[-1]
        city = " ".join(parts[:-1])
        country = country_map.get(country_code, country_code)
        return f"{city} {country}"
    return site


def clean_event(event, site):
    if not event or event == "?":
        return ""
    event = event.strip()
    if not site:
        return event
    site_parts = site.strip().split()
    site_city = " ".join(site_parts[:-1]) if len(site_parts) >= 2 else site.strip()
    if event.lower() == site_city.lower():
        return ""
    return event


def clean_date(date_str):
    if not date_str or date_str == "?":
        return ""
    parts = date_str.split(".")
    known_parts = [p for p in parts if p and p != "??"]
    if len(known_parts) == 1:
        return known_parts[0]
    if len(known_parts) == 2:
        return f"{known_parts[0]}-{known_parts[1]}"
    if len(known_parts) == 3:
        return f"{known_parts[0]}-{known_parts[1]}-{known_parts[2]}"
    return date_str


def result_to_speech(result):
    if result == "1-0":
        return "White won."
    if result == "0-1":
        return "Black won."
    if result == "1/2-1/2":
        return "The game was drawn."
    return "The result is unknown."


def square_to_words(square):
    return f"{file_names[square[0]]} {rank_names[square[1]]}"


def san_to_speech(san):
    if san == "O-O":
        return "Castle kingside"
    if san == "O-O-O":
        return "Castle queenside"
    check = ""
    if "+" in san:
        check = " check"
        san = san.replace("+", "")
    if "#" in san:
        check = " checkmate"
        san = san.replace("#", "")
    promotion = ""
    if "=" in san:
        san, promoted_piece = san.split("=")
        promotion = f" promoting to {piece_names.get(promoted_piece, promoted_piece)}"
    capture = "x" in san
    san = san.replace("x", "")
    piece = "Pawn"
    if san[0] in piece_names:
        piece = piece_names[san[0]]
        san = san[1:]
    square = san[-2:]
    square_words = square_to_words(square)
    disambiguation = san[:-2]
    if disambiguation:
        if disambiguation in file_names:
            origin = file_names[disambiguation]
            speech = f"{piece} from {origin} {'takes' if capture else 'to'} {square_words}"
        elif disambiguation in rank_names:
            origin = rank_names[disambiguation]
            speech = f"{piece} from rank {origin} {'takes' if capture else 'to'} {square_words}"
        else:
            speech = f"{piece} {'takes' if capture else ''} {square_words}".strip()
    else:
        if piece == "Pawn":
            speech = f"Pawn takes {square_words}" if capture else f"{square_words}"
        else:
            speech = f"{piece} takes {square_words}" if capture else f"{piece} {square_words}"
    return speech + promotion + check


def parse_pgn(pgn_content):
    pgn_io = io.StringIO(pgn_content)
    game = chess.pgn.read_game(pgn_io)
    if not game:
        return None

    headers = game.headers
    white = clean_player_name(headers.get("White", "Unknown"))
    black = clean_player_name(headers.get("Black", "Unknown"))
    site_raw = headers.get("Site", "")
    site = clean_site(site_raw)
    event = clean_event(headers.get("Event", ""), site_raw)
    date = clean_date(headers.get("Date", ""))
    round_ = "" if headers.get("Round", "") == "?" else headers.get("Round", "")
    result = headers.get("Result", "*")
    result_speech = result_to_speech(result)

    intro_parts = [f"This game was played between {white} and {black}."]
    if event:
        intro_parts.append(f"The event was {event}.")
    if site and date:
        intro_parts.append(f"It took place in {site} in {date}.")
    elif site:
        intro_parts.append(f"It took place in {site}.")
    elif date:
        intro_parts.append(f"It was played in {date}.")
    intro = " ".join(intro_parts)

    board = game.board()
    moves = []
    white_move_san = None
    move_number = None

    for move in game.mainline_moves():
        san = board.san(move)
        spoken = san_to_speech(san)
        is_white = board.turn

        if is_white:
            move_number = board.fullmove_number
            white_move_san = san
            moves.append({
                "number": move_number,
                "color": "white",
                "san": san,
                "spoken": spoken,
                "uci": move.uci(),
            })
        else:
            moves.append({
                "number": move_number,
                "color": "black",
                "san": san,
                "spoken": spoken,
                "uci": move.uci(),
            })

        board.push(move)

    return {
        "white": white,
        "black": black,
        "site": site,
        "event": event,
        "date": date,
        "round": round_,
        "result": result,
        "result_speech": result_speech,
        "intro": intro,
        "moves": moves,
        "total_moves": len(moves),
    }


async def generate_audio_async(texts, voice_key="jenny"):
    voice = VOICES.get(voice_key, VOICES["jenny"])
    combined = AudioSegment.empty()
    silence_short = AudioSegment.silent(duration=400)
    silence_long = AudioSegment.silent(duration=900)

    for i, text in enumerate(texts):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            fname = f.name
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice)
            await communicate.save(fname)
            seg = AudioSegment.from_mp3(fname)
            combined += seg
            if i == 0:
                combined += silence_long
            else:
                combined += silence_short
        finally:
            if os.path.exists(fname):
                os.remove(fname)

    out = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
    combined.export(out.name, format="mp3")
    return out.name


@app.route("/api/samples", methods=["GET"])
def list_samples():
    samples = []
    if os.path.exists(SAMPLE_FOLDER):
        for f in os.listdir(SAMPLE_FOLDER):
            if f.endswith(".pgn"):
                samples.append(f)
    return jsonify({"samples": sorted(samples)})


@app.route("/api/parse", methods=["POST"])
def parse():
    pgn_content = None

    if "file" in request.files:
        f = request.files["file"]
        pgn_content = f.read().decode("utf-8")
    elif "sample" in request.json:
        sample_name = request.json["sample"]
        sample_path = os.path.join(SAMPLE_FOLDER, sample_name)
        if not os.path.exists(sample_path):
            return jsonify({"error": "Sample not found"}), 404
        with open(sample_path, "r", encoding="utf-8") as f:
            pgn_content = f.read()
    elif "pgn" in request.json:
        pgn_content = request.json["pgn"]
    else:
        return jsonify({"error": "No PGN provided"}), 400

    result = parse_pgn(pgn_content)
    if not result:
        return jsonify({"error": "Could not parse PGN"}), 400

    return jsonify(result)


@app.route("/api/tts", methods=["POST"])
def tts():
    data = request.json
    texts = data.get("texts", [])
    voice = data.get("voice", "jenny")

    if not texts:
        return jsonify({"error": "No text provided"}), 400

    audio_file = asyncio.run(generate_audio_async(texts, voice))
    return send_file(audio_file, mimetype="audio/mpeg", as_attachment=False)


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
