import os
import re
import tempfile
import whisper
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from moviepy import VideoFileClip
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_community.llms import Ollama
from langchain_classic.chains import RetrievalQA


def extract_video_id(url):
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11}).*",
        r"(?:youtu\.be\/)([0-9A-Za-z_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def is_youtube_url(source):
    youtube_patterns = [
        r"(https?://)?(www\.)?youtube\.com/watch\?v=",
        r"(https?://)?youtu\.be/",
        r"(https?://)?(www\.)?youtube\.com/embed/",
        r"(https?://)?(www\.)?youtube\.com/shorts/",
    ]
    return any(re.match(p, source) for p in youtube_patterns)


def extract_youtube_transcript(url):
    video_id = extract_video_id(url)
    if not video_id:
        print(f"Could not extract video ID from: {url}")
        return None

    try:
        ytt_api = YouTubeTranscriptApi()
        transcript = ytt_api.fetch(video_id)
        full_text = " ".join([snippet.text for snippet in transcript])
        print(f"Successfully fetched YouTube captions ({len(full_text)} chars)")
        return full_text
    except Exception as e:
        error_msg = str(e)
        if "blocked" in error_msg.lower() or "bot" in error_msg.lower() or "could not retrieve" in error_msg.lower():
            print(f"YouTube blocked transcript API - skipping to Whisper fallback")
        else:
            print(f"No captions available: {e}")
        return None


def download_audio_ytdlp(url):
    output_dir = tempfile.mkdtemp()
    output_template = os.path.join(output_dir, "audio.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "cookiesfrombrowser": ("chrome",),
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    audio_path = os.path.join(output_dir, "audio.mp3")
    if os.path.exists(audio_path):
        print(f"Audio downloaded to: {audio_path}")
        return audio_path

    for f in os.listdir(output_dir):
        if f.startswith("audio."):
            return os.path.join(output_dir, f)

    raise FileNotFoundError("Failed to download audio")


def extract_audio_from_video(video_path):
    output_dir = tempfile.mkdtemp()
    audio_path = os.path.join(output_dir, "extracted_audio.mp3")

    video = VideoFileClip(video_path)
    video.audio.write_audiofile(audio_path, logger=None)
    video.close()

    print(f"Audio extracted to: {audio_path}")
    return audio_path


def transcribe_with_whisper(audio_path):
    print("Loading Whisper base model (first run downloads ~150MB)...")
    model = whisper.load_model("base")

    print("Transcribing audio... (this may take a while)")
    result = model.transcribe(audio_path)
    text = result["text"]

    print(f"Transcription complete ({len(text)} chars)")
    return text


def cleanup_file(file_path):
    try:
        if file_path and os.path.exists(file_path):
            dir_path = os.path.dirname(file_path)
            os.remove(file_path)
            if os.path.isdir(dir_path) and not os.listdir(dir_path):
                os.rmdir(dir_path)
    except Exception:
        pass


def get_transcript(source):
    temp_audio = None

    if is_youtube_url(source):
        transcript = extract_youtube_transcript(source)
        if transcript:
            return transcript, None

        print("Falling back to Whisper transcription...")
        temp_audio = download_audio_ytdlp(source)
        transcript = transcribe_with_whisper(temp_audio)
        return transcript, temp_audio

    elif os.path.isfile(source):
        print(f"Processing local video: {source}")
        temp_audio = extract_audio_from_video(source)
        transcript = transcribe_with_whisper(temp_audio)
        return transcript, temp_audio

    else:
        raise ValueError(f"Source not found or unsupported: {source}")


if __name__ == "__main__":
    video_source = "https://www.youtube.com/watch?v=SQux0OTe9sQ&list=PLZxIFAN12m6wmm5K8fPkApSB1F90885hS"
    query = "What is the main topic of this video? Summarize the key points."

    transcript_text, temp_audio = get_transcript(video_source)

    documents = [Document(page_content=transcript_text, metadata={"source": video_source})]
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    chunks = text_splitter.split_documents(documents)
    print(f"Split transcript into {len(chunks)} chunks")

    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vector_db = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory="./chroma_db_video"
    )

    llm = Ollama(model="llama3")

    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",
        retriever=vector_db.as_retriever(search_kwargs={"k": 3})
    )

    print(f"\n--- Query: {query} ---")
    response = qa_chain.invoke({"query": query})
    print(f"\nAnswer:\n{response['result']}")

    cleanup_file(temp_audio)
