# Topic to Reels Pipeline

Generate 30-second Instagram/TikTok reel scripts from any topic by finding the best YouTube video and extracting key concepts.

## Setup

```bash
pip install -r requirements.txt
```

Requires **Ollama** running locally with the `llama3` model:
```bash
ollama pull llama3
```

## Usage

```bash
python main.py
# Then enter a topic when prompted

# Or pass topic directly:
python main.py "python programming"
```

## Output

Reel scripts are saved as `.txt` files in a folder named `reels_<topic>/`.

## Project Structure

```
PROJECT/
├── main.py            # Main pipeline entry point
├── video_selector.py  # YouTube search & video ranking
├── video_rag.py       # Transcript fetching (captions/Whisper)
├── requirements.txt   # Python dependencies
└── README.md
```
