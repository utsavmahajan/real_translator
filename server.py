import assemblyai as aai
import boto3
import base64
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
from starlette.responses import FileResponse
import os
from dotenv import load_dotenv

# --- CONFIGURATION ---
load_dotenv()

aai.settings.api_key = os.getenv("api_key")  # <--- REPLACE WITH YOUR AAI KEY
AWS_REGION = "us-east-1"  # <--- CHECK YOUR AWS REGION

# Polly Voice Mapping
VOICE_MAP = {
    "es": "Mia",  # Spanish
    "fr": "Lea",  # French
    "de": "Vicki",  # German
    "hi": "Kajal",  # Hindi (Neural)
    "ja": "Takumi",  # Japanese
    "it": "Bianca",  # Italian
    "en": "Matthew",  # English
}

# 1. Initialize Clients
transcriber = aai.Transcriber()
translate_client = boto3.client("translate", region_name=AWS_REGION)
polly_client = boto3.client("polly", region_name=AWS_REGION)

app = FastAPI()

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- API ENDPOINT ---
# NOTE: This MUST be defined before the static file mounting.
@app.post("/transcribe")
def process_audio(file: UploadFile = File(...), target_lang: str = Form(...)):
    print(f"\n🎤 Received Audio. Target: {target_lang}")

    # 1. Validate File Size
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)

    if size < 1000:
        raise HTTPException(status_code=400, detail="Audio file too short/empty.")

    try:
        # 2. Transcription (AssemblyAI)
        upload_url = transcriber.upload_file(file.file)
        transcript = transcriber.transcribe(upload_url)

        if transcript.status == aai.TranscriptStatus.error:
            raise Exception(transcript.error)

        original_text = transcript.text
        print(f"   🗣️ User Said: {original_text}")

        # 3. Translation (AWS Translate)
        translation_response = translate_client.translate_text(
            Text=original_text,
            SourceLanguageCode="auto",
            TargetLanguageCode=target_lang,
        )
        translated_text = translation_response.get("TranslatedText")
        print(f"   🌍 Translation: {translated_text}")

        # 4. Speech Synthesis (AWS Polly)
        voice_id = VOICE_MAP.get(target_lang, "Joanna")

        polly_response = polly_client.synthesize_speech(
            Text=translated_text, OutputFormat="mp3", VoiceId=voice_id, Engine="neural"
        )

        audio_stream = polly_response["AudioStream"].read()
        audio_base64 = base64.b64encode(audio_stream).decode("utf-8")

        return {
            "original_text": original_text,
            "translated_text": translated_text,
            "audio_base64": audio_base64,
        }

    except Exception as e:
        print(f"❌ Error: {e}")
        # Send a 500 status code, logging the internal error
        raise HTTPException(status_code=500, detail=str(e))


# --- STATIC FILE SERVING ---


# Serve the main index.html file when accessing the root URL (http://localhost:8000/)
@app.get("/")
async def serve_frontend():
    return FileResponse(os.path.join("static", "index.html"))


# Serve all other static files (JS, CSS, etc.) from the /static/ directory
app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    print("\n--- Starting Server ---")
    print("Access your application at: http://localhost:8000")
    print("-------------------------\n")
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
AWS_REGION = "us-east-1"

# Initialize AWS + AAI clients
transcriber = aai.Transcriber()
translate_client = boto3.client("translate", region_name=AWS_REGION)
polly_client = boto3.client("polly", region_name=AWS_REGION)

# Voice mapping
VOICE_MAP = {
    "es": "Mia",
    "fr": "Lea",
    "de": "Vicki",
    "hi": "Kajal",
    "ja": "Takumi",
    "it": "Bianca",
    "en": "Matthew",
}

app = FastAPI()

# Allow requests from same domain (frontend served by this app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # not strictly needed now, but safe
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------
# API ENDPOINT
# -------------------
@app.post("/transcribe")
def process_audio(file: UploadFile = File(...), target_lang: str = Form(...)):
    print(f"\n🎤 Received Audio. Target: {target_lang}")

    # Validate size
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)

    if size < 1000:
        raise HTTPException(status_code=400, detail="Audio file too short/empty.")

    try:
        # 1. Upload to AssemblyAI
        print("   1️⃣ Uploading to AssemblyAI…")
        upload_url = transcriber.upload_file(file.file)

        # 2. Transcribe
        print("   2️⃣ Transcribing…")
        transcript = transcriber.transcribe(upload_url)

        if transcript.status == aai.TranscriptStatus.error:
            raise Exception(transcript.error)

        original_text = transcript.text
        print(f"      🗣️ User Said: {original_text}")

        # 3. Translate
        print("   3️⃣ Translating…")
        translation_response = translate_client.translate_text(
            Text=original_text,
            SourceLanguageCode="auto",
            TargetLanguageCode=target_lang,
        )
        translated_text = translation_response["TranslatedText"]
        print(f"      🌍 Translation: {translated_text}")

        # 4. Polly TTS
        print("   4️⃣ Generating Audio…")
        voice_id = VOICE_MAP.get(target_lang, "Joanna")

        polly_response = polly_client.synthesize_speech(
            Text=translated_text, OutputFormat="mp3", VoiceId=voice_id, Engine="neural"
        )

        audio_stream = polly_response["AudioStream"].read()
        audio_base64 = base64.b64encode(audio_stream).decode("utf-8")

        return {
            "original_text": original_text,
            "translated_text": translated_text,
            "audio_base64": audio_base64,
        }

    except Exception as e:
        print(f"❌ Error: {e}")
        return {"error": str(e)}


# -----------------------------
# SERVE FRONTEND (static folder)
# -----------------------------
# This makes http://localhost:8000/ load index.html automatically
app.mount("/", StaticFiles(directory="static", html=True), name="static")


# -----------------------------
# RUN SERVER
# -----------------------------
if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
