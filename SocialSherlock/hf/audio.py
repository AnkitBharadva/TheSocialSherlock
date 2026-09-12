import librosa
from transformers import pipeline

# 1. Load pipeline WITH automatic chunking enabled
pipe = pipeline(
    "automatic-speech-recognition", 
    model="nvidia/nemotron-3.5-asr-streaming-0.6b",
    chunk_length_s=15,  # Slices audio into 15-second chunks
)

# 2. Load audio
audio_path = r"D:/trinetra/hf/2.mp3"
audio_array, sampling_rate = librosa.load(audio_path, sr=16000)

# 3. Process with explicit generation settings for Hindi
result = pipe(
    {"raw": audio_array, "sampling_rate": sampling_rate},
    generate_kwargs={
        "max_new_tokens": 256,   
        "language": "hindi"
    }
)

print("Transcription:")
print(result["text"])