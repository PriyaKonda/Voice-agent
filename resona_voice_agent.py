import os
import asyncio
import time
import numpy as np
import soundfile as sf
from dotenv import load_dotenv
from livekit import rtc
from livekit.api import AccessToken, VideoGrants
from openai import OpenAI


ROOM_NAME = "resona-room"
IDENTITY = "voice-agent"
BOT_NAME = "Resona"
SILENCE_TIMEOUT = 20
AUDIO_THRESHOLD = 0.01  

load_dotenv()

LIVEKIT_URL = os.getenv("LIVEKIT_URL")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=OPENAI_API_KEY)


def generate_token():
    return (
        AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        .with_identity(IDENTITY)
        .with_name(BOT_NAME)
        .with_grants(VideoGrants(room_join=True, room=ROOM_NAME))
        .to_jwt()
    )

class ResonaVoiceAgent:
    def __init__(self, room):
        self.room = room
        self.state = "IDLE"
        self.last_user_speech = time.time()
        self.current_track = None
        self.audio_source = None
        self.reminder_played = False
        self.current_publication = None
        self.speak_lock = asyncio.Lock()

    def is_user_speaking(self, event):
        frame = event.frame
        pcm = np.frombuffer(frame.data, dtype=np.int16)
        energy = np.abs(pcm).mean()
        return energy > 500 

    async def handle_audio(self, track):
        stream = rtc.AudioStream(track)

        frames = []
        pre_buffer = []
        silence_counter = 0

        SILENCE_FRAMES = 30        
        PRE_BUFFER_FRAMES = 15    
        POST_BUFFER_FRAMES = 10   

        sample_rate = None
        num_channels = None

        async for event in stream:
            frame = event.frame

            if sample_rate is None:
                sample_rate = frame.sample_rate
                num_channels = frame.num_channels

            pcm = np.frombuffer(frame.data, dtype=np.int16)
            energy = np.abs(pcm).mean()

            # Always maintain rolling pre-buffer
            pre_buffer.append(frame.data)
            if len(pre_buffer) > PRE_BUFFER_FRAMES:
                pre_buffer.pop(0)

            if energy > 500:
                self.last_user_speech = time.time()
                self.reminder_played = False

                if self.state == "SPEAKING":
                    await self.stop_speaking()

                if self.state != "LISTENING":
                    print("🎤 Speech started")
                    frames.extend(pre_buffer)  # include buffered audio

                self.state = "LISTENING"
                frames.append(frame.data)
                silence_counter = 0

            else:
                if self.state == "LISTENING":
                    silence_counter += 1
                    frames.append(frame.data)  # keep tail audio

                    if silence_counter > SILENCE_FRAMES:
                        print("🟢 Finalizing speech segment")

                        # Add post padding
                        frames.extend(pre_buffer[:POST_BUFFER_FRAMES])

                        full_audio = b"".join(frames)

                        frames = []
                        silence_counter = 0
                        self.state = "THINKING"

                        await self.process_speech(
                            full_audio,
                            sample_rate,
                            num_channels
                        )

                        self.state = "IDLE"

    async def process_speech(self, audio_bytes, sample_rate, num_channels):
        pcm = np.frombuffer(audio_bytes, dtype=np.int16)

        if len(pcm) == 0:
            return

        if num_channels > 1:
            pcm = pcm.reshape(-1, num_channels)
            pcm = pcm.mean(axis=1).astype(np.int16)

        duration = len(pcm) / sample_rate

        if duration < 0.7:
            print("⚠️ Audio too short, skipping")
            return

        audio_float = pcm.astype(np.float32) / 32768.0

        sf.write("input.wav", audio_float, sample_rate, subtype="PCM_16")

        print("📤 Sending audio to STT...")

        with open("input.wav", "rb") as f:
            transcript = client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe",
                file=f
            )

        user_text = transcript.text.strip()

        print("🗣 User said:", user_text)

        if not user_text:
            print("⚠️ Empty transcript")
            return

        reply = f"You said: {user_text}"
        print("🤖 Bot replying:", reply)

        await self.speak(reply)

    async def speak(self, text):
        async with self.speak_lock:

            if self.state == "SPEAKING":
                return

            self.state = "SPEAKING"

            speech = client.audio.speech.create(
                model="gpt-4o-mini-tts",
                voice="alloy",
                input=text
            )

            with open("response.wav", "wb") as f:
                f.write(speech.content)

            data, samplerate = sf.read("response.wav", dtype="float32")
            pcm_data = (data * 32767).astype(np.int16)

            self.audio_source = rtc.AudioSource(
                sample_rate=samplerate,
                num_channels=1
            )

            self.current_track = rtc.LocalAudioTrack.create_audio_track(
                "bot-audio",
                self.audio_source
            )

            publication = await self.room.local_participant.publish_track(
                self.current_track
            )

            self.current_publication = publication

            frame = rtc.AudioFrame(
                data=pcm_data.tobytes(),
                sample_rate=samplerate,
                num_channels=1,
                samples_per_channel=len(pcm_data),
            )

            try:
                await self.audio_source.capture_frame(frame)
                await asyncio.sleep(len(pcm_data) / samplerate)
            except Exception:
                pass  # ignore if interrupted

            await self.stop_speaking()

    async def stop_speaking(self):
        if self.state != "SPEAKING":
            return

        try:
            if self.current_publication:
                await self.room.local_participant.unpublish_track(
                    self.current_publication.sid
                )
        except Exception:
            pass

        self.current_track = None
        self.current_publication = None
        self.audio_source = None
        self.state = "IDLE"

    async def silence_monitor(self):
        while True:
            await asyncio.sleep(1)

            if (
                time.time() - self.last_user_speech > SILENCE_TIMEOUT
                and self.state == "IDLE"
                and not self.reminder_played
            ):
                self.reminder_played = True
                await self.speak("I'm still here if you need me.")


async def main():
    token = generate_token()
    room = rtc.Room()
    agent = ResonaVoiceAgent(room)

    @room.on("track_subscribed")
    def on_track(track, publication, participant):
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            asyncio.create_task(agent.handle_audio(track))

    await room.connect(LIVEKIT_URL, token)
    print("✅ Resona connected to room")

    asyncio.create_task(agent.silence_monitor())

    await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())