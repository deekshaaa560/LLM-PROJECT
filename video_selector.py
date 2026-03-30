from tubescrape import YouTube
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class VideoResult:
    video_id: str
    title: str
    url: str
    channel: str
    channel_id: str
    view_count: int
    like_count: int
    duration: str
    published_text: str
    is_verified: bool
    score: float


def parse_view_count(view_count_str) -> int:
    if not view_count_str:
        return 0

    import re
    numbers = re.findall(r'[\d,]+', str(view_count_str))
    if numbers:
        return int(numbers[0].replace(',', ''))
    return 0


def parse_duration(duration_str: str) -> int:
    if not duration_str:
        return 0

    duration_str = duration_str.replace('PT', '').replace('H', 'h').replace('M', 'm').replace('S', 's')

    hours = 0
    minutes = 0
    seconds = 0

    if 'h' in duration_str:
        parts = duration_str.split('h')
        hours = int(parts[0])
        duration_str = parts[1] if len(parts) > 1 else ''

    if 'm' in duration_str:
        parts = duration_str.split('m')
        minutes = int(parts[0])
        duration_str = parts[1] if len(parts) > 1 else ''

    if 's' in duration_str:
        seconds = int(duration_str.replace('s', ''))

    return hours * 3600 + minutes * 60 + seconds


def calculate_quality_score(video) -> float:
    score = 0.0

    try:
        view_count = int(video.view_count) if video.view_count else 0
        like_count = int(video.like_count) if video.like_count else 0
    except (ValueError, TypeError):
        view_count = 0
        like_count = 0

    duration_seconds = parse_duration(video.duration)

    if duration_seconds > 240:
        score += 5
    if duration_seconds > 1200:
        score += 5
    if duration_seconds < 60:
        score -= 10

    if video.is_verified:
        score += 10

    try:
        if video.published_text:
            if 'hour' in video.published_text.lower() or 'day' in video.published_text.lower():
                score += 5
            elif 'week' in video.published_text.lower():
                score += 2
    except AttributeError:
        pass

    return score


def rank_videos(videos: list) -> list:
    ranked = []

    for video in videos:
        views = parse_view_count(video.view_count)
        likes = 0

        quality = calculate_quality_score(video)

        score = (views * 1) + (likes * 10) + (quality * 5)

        ranked.append(VideoResult(
            video_id=video.video_id,
            title=video.title,
            url=video.url,
            channel=str(video.channel) if video.channel else '',
            channel_id=video.channel_id or '',
            view_count=views,
            like_count=likes,
            duration=video.duration or '0:00',
            published_text=video.published_text or '',
            is_verified=video.is_verified if hasattr(video, 'is_verified') else False,
            score=score
        ))

    ranked.sort(key=lambda x: x.score, reverse=True)
    return ranked


def select_best_video(topic: str, max_results: int = 10) -> dict:
    with YouTube() as yt:
        results = yt.search(
            topic,
            max_results=max_results,
            type='video',
            sort_by='view_count'
        )

        if not results or not results.videos:
            return {
                'success': False,
                'error': 'No videos found for this topic'
            }

        ranked_videos = rank_videos(results.videos)

        videos_list = [
            {
                'video_id': v.video_id,
                'title': v.title,
                'url': v.url,
                'channel': v.channel,
                'view_count': v.view_count,
                'like_count': v.like_count,
                'duration': v.duration,
                'published': v.published_text,
                'score': v.score
            }
            for v in ranked_videos[:3]
        ]

        return {'success': True, 'videos': videos_list}


def display_top_videos(topic: str, max_results: int = 10, top_n: int = 5) -> list:
    with YouTube() as yt:
        results = yt.search(
            topic,
            max_results=max_results,
            type='video',
            sort_by='view_count'
        )

        if not results or not results.videos:
            return []

        ranked = rank_videos(results.videos)

        output = []
        print(f"\n=== Top {top_n} videos for '{topic}' ===\n")

        for i, video in enumerate(ranked[:top_n], 1):
            print(f"{i}. {video.title}")
            print(f"   URL: {video.url}")
            print(f"   Channel: {video.channel}")
            print(f"   Views: {video.view_count:,} | Likes: {video.like_count:,} | Duration: {video.duration}")
            print(f"   Published: {video.published_text}")
            print(f"   Score: {video.score:.2f}")
            print()

            output.append({
                'rank': i,
                'video_id': video.video_id,
                'title': video.title,
                'url': video.url,
                'channel': video.channel,
                'view_count': video.view_count,
                'like_count': video.like_count,
                'duration': video.duration,
                'score': video.score
            })

        return output


if __name__ == "__main__":
    import sys
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

    if len(sys.argv) < 2:
        print("=== YouTube Video Selector ===\n")
        topic = input("Enter topic: ").strip()

        if not topic:
            print("Please enter a valid topic.")
            sys.exit(1)

        result = select_best_video(topic)

        if result.get('success'):
            print(f"\nBest video selected:")
            print(f"Title: {result.get('title')}")
            print(f"URL: {result.get('url')}")
            print(f"Channel: {result.get('channel')}")
            print(f"Views: {result.get('view_count', 0):,}")
            print(f"Duration: {result.get('duration')}")
        else:
            print(f"Error: {result.get('error', 'Unknown error')}")
    else:
        if len(sys.argv) < 2:
            print("Usage: python video_selector.py <topic> [--top N]")
            print("Example: python video_selector.py 'python tutorial'")
            sys.exit(1)

        topic = sys.argv[1]
        top_n = 5

        if '--top' in sys.argv:
            try:
                idx = sys.argv.index('--top')
                top_n = int(sys.argv[idx + 1])
            except (IndexError, ValueError):
                pass

        results = display_top_videos(topic, max_results=15, top_n=top_n)

        if results:
            print("=" * 60)
            print(f"\nBEST VIDEO SELECTED:")
            best = results[0]
            print(f"Rank #{best['rank']}: {best['title']}")
            print(f"URL: {best['url']}")
            print(f"Views: {best['view_count']:,} | Likes: {best['like_count']:,}")
            print(f"Score: {best['score']:.2f}")
        else:
            print("No videos found.")
