# Resona Voice Agent

A real-time voice assistant built using LiveKit and OpenAI APIs.

This project demonstrates:

Speech → Text (STT) → AI Processing → Text → Speech (TTS)

The agent listens to audio in a LiveKit room, converts speech to text using OpenAI, generates a response, converts it back to speech, and plays it in the same room.

---

# Architecture Overview

User Speech  
→ LiveKit Audio Track  
→ Voice Activity Detection (VAD)  
→ OpenAI Speech-to-Text  
→ Response Generation  
→ OpenAI Text-to-Speech  
→ LiveKit Audio Playback  

---

# SDKs Used

## LiveKit
- livekit
- livekit.api
- livekit.rtc  

Used for:
- Room connection  
- Audio streaming  
- Publishing bot audio  

## OpenAI Python SDK

Used for:
- Speech-to-text (`gpt-4o-mini-transcribe`)  
- Text-to-speech (`gpt-4o-mini-tts`)  

## Other Python Libraries

- numpy  
- soundfile  
- python-dotenv  
- asyncio  

---

# External Services

This project depends on:

1. LiveKit Server  
   - Self-hosted or LiveKit Cloud  
   - Used for real-time WebRTC audio transport  

2. OpenAI API  
   - Used for speech transcription and speech synthesis  

---

# Setup Instructions

## 1. Clone the Repository

```bash
git clone <your-repo-url>
cd <project-folder>
```

## 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

## 3. Install Dependencies

```bash
pip install -r requirements.txt
```

## 4. Configure Environment Variables

Create a .env file in the project root:

```code
LIVEKIT_URL=<your-livekit-url>
LIVEKIT_API_KEY=<your-livekit-api-key>
LIVEKIT_API_SECRET=<your-livekit-api-secret>
OPENAI_API_KEY=<your-openai-api-key>
```

# How to run

Start the voice agent:

```bash
python resona_voice_agent.py
```

You should see:

```bash
✅ Resona connected to room
```

Run the token_generator.py file to get the token which is used to join the room

```bash
python token_generator.py
```

Then:

Open your LiveKit room (via meet.livekit.io or your custom UI)
Join the same room name defined in the code
Speak into your microphone
The bot will reply with:

```
You said: <your speech>
```

## Example Console Output

```code
✅ Resona connected to room
🎤 Speech started
🟢 Finalizing speech segment
📤 Sending audio to STT...
🗣 User said: Hi, how are you?
🤖 Bot replying: You said: Hi, how are you?
```

