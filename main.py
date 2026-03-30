import sys
import io
import os 
import warnings
warnings.filterwarnings("ignore")
from langchain_community.llms import Ollama

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


def save_reels_to_folder(results, folder_name="output_reels"):
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)

    saved_files = []

    for i, reel in enumerate(results, 1):
        topic_clean = reel['topic'].replace(' ', '_').replace('/', '-')[:30]
        filename = f"reel_{i:02d}_{topic_clean}.txt"
        filepath = os.path.join(folder_name, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"Topic: {reel['topic']}\n")
            f.write("=" * 40 + "\n")
            f.write(reel['script'])

        saved_files.append(filepath)
        print(f"Saved: {filepath}")

    return saved_files


def main():
    print("=" * 60)
    print("  TOPIC TO REELS PIPELINE")
    print("  Enter a topic -> Get best video -> Generate reel scripts")
    print("=" * 60)

    from video_selector import select_best_video
    from video_rag import get_transcript

    if len(sys.argv) < 2:
        print("\nEnter topic: ", end="")
        topic = input().strip()
    else:
        topic = sys.argv[1].strip()

    if not topic:
        print("Error: Please enter a valid topic.")
        sys.exit(1)

    print(f"\n=== STEP 1: Searching YouTube for '{topic}' ===")
    video_result = select_best_video(topic)

    if not video_result.get('success'):
        print(f"Error: {video_result.get('error', 'Failed to find video')}")
        sys.exit(1)

    videos = video_result.get('videos', [])
    if not videos:
        print("Error: No videos found")
        sys.exit(1)

    best_video = videos[0]
    video_url = best_video.get('url')
    video_title = best_video.get('title', 'video')

    print(f"\nSelected Video:")
    print(f"  Title: {video_title}")
    print(f"  Channel: {best_video.get('channel')}")
    print(f"  Views: {best_video.get('view_count', 0):,}")
    print(f"  URL: {video_url}")

    output_folder = f"reels_{video_title[:30].replace(' ', '_') if video_title else 'video'}"

    print(f"\n=== STEP 2: Fetching Transcript ===")
    transcript_result, temp_audio = get_transcript(video_url)
    transcript_text = str(transcript_result) if transcript_result else ""

    if not transcript_text or len(transcript_text) < 100:
        print("Error: Failed to get transcript")
        sys.exit(1)

    print(f"Transcript fetched ({len(transcript_text)} chars)")

    print(f"\n=== STEP 3: Extracting Key Topics ===")
    llm = Ollama(model="llama3")

    topic_prompt = f"""Extract exactly 5 key topics from this transcript.
Each topic should be 2-4 words, a distinct concept or skill suitable for a 30-second reel.
Return ONLY a numbered list with topic names, no descriptions.

Transcript (first 2000 chars): {transcript_text[:2000]}

Output format:
1. [Topic Name]
2. [Topic Name]
3. [Topic Name]
4. [Topic Name]
5. [Topic Name]
"""

    topics_response = llm.invoke(topic_prompt)

    topics = []
    for line in topics_response.strip().split('\n'):
        line = line.strip()
        if line and (line[0].isdigit() or line.startswith('-')):
            topic = line.lstrip('0123456789.-* ').strip()
            if topic and len(topic) < 50:
                topics.append(topic)

    MAX_TOPICS = 5
    topics = topics[:MAX_TOPICS] if len(topics) >= MAX_TOPICS else topics
    print(f"Found {len(topics)} topics: {topics}")

    print(f"\n=== STEP 4: Generating 30-Second Reel Scripts ===")
    print("=" * 60)

    results = []

    for i, topic in enumerate(topics, 1):
        script_prompt = f"""Create a 30-second reel script about "{topic}".

Requirements:
- Total spoken duration: ~25-30 seconds
- HOOK (3 sec): Grab attention
- CONTENT (25 sec): Explain the core concept simply
- CTA (2 sec): Tell viewers to follow for more

Style: Energetic, simple language, 1-2 emojis, conversational

Topic: {topic}
"""

        script = llm.invoke(script_prompt)

        results.append({
            "topic": topic,
            "script": script.strip()
        })

        print(f"\n--- REEL {i}/{len(topics)}: {topic} ---")
        print(script.strip())
        print("-" * 40)

    print(f"\n=== STEP 5: Saving Reels to Folder ===")
    print(f"Output folder: {output_folder}/")
    saved_files = save_reels_to_folder(results, output_folder)

    print("\n" + "=" * 60)
    print(f"COMPLETE: {len(results)} reel scripts generated")
    print("=" * 60)

    print("\n=== FINAL SUMMARY ===")
    print(f"Topic: '{topic}'")
    print(f"Video: {video_result.get('title')}")
    print(f"Output folder: {output_folder}/")
    print(f"Number of reels: {len(results)}")
    print("\nFiles saved:")
    for f in saved_files:
        print(f"  - {os.path.basename(f)}")


if __name__ == "__main__":
    main()
