import os, random, requests, asyncio, feedparser
import edge_tts
from groq import Groq
from moviepy.editor import VideoFileClip, AudioFileClip, TextClip, CompositeVideoClip, concatenate_videoclips
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# 1. Fetch Latest Tech/AI News
rss_feed = "https://techcrunch.com" + "/category/artificial-intelligence/feed/"
feed = feedparser.parse(rss_feed)
news_item = random.choice(feed.entries[:5])
raw_news = f"{news_item.title}: {news_item.summary[:300]}"

# 2. Generate Hinglish Viral Script via Groq
client = Groq(api_key=os.environ["GROQ_API_KEY"])
prompt = f"""
Convert this AI/Tech news into a 35-second viral YouTube Short script in natural Hinglish (Hindi written in English script so Indian TTS reads it smoothly, keep English tech words in English).
News: {raw_news}

Output strictly in this format:
TITLE: <Catchy YouTube Title with #Shorts>
KEYWORD: <2-word English search term for stock video e.g. artificial intelligence>
SCRIPT: <Only the spoken narration, no stage directions, crisp & energetic>
"""
res = client.chat.completions.create(model="llama-3.3-70b-versatile", messages=[{"role": "user", "content": prompt}]).choices[0].message.content

lines = res.strip().split("\n")
title = [l.replace("TITLE:", "").strip() for l in lines if l.startswith("TITLE:")][0][:95]
keyword = [l.replace("KEYWORD:", "").strip() for l in lines if l.startswith("KEYWORD:")][0]
script = " ".join([l.replace("SCRIPT:", "").strip() for l in lines if l.startswith("SCRIPT:") or not l.startswith(("TITLE:", "KEYWORD:"))])

# 3. Generate Free Indian Neural Voice (Edge-TTS)
async def make_audio():
    communicate = edge_tts.Communicate(script, "hi-IN-MadhurNeural", rate="+12%")
    await communicate.save("voice.mp3")

asyncio.run(make_audio())
audio = AudioFileClip("voice.mp3")
duration = audio.duration

# 4. Download Free HD Stock Videos from Pixabay & Crop to 9:16
pixabay_api = "https://pixabay.com" + "/api/videos/"
p_res = requests.get(
    pixabay_api,
    params={"key": os.environ["PIXABAY_API_KEY"], "q": keyword, "per_page": 6}
).json()

hits = p_res.get("hits", [])
if not hits:
    hits = requests.get(
        pixabay_api,
        params={"key": os.environ["PIXABAY_API_KEY"], "q": "technology", "per_page": 6}
    ).json().get("hits", [])

clips = []
curr_dur = 0

for vid in hits:
    if curr_dur >= duration:
        break
    v_url = vid["videos"]["medium"]["url"]
    fname = f"clip_{len(clips)}.mp4"
    with open(fname, "wb") as f:
        f.write(requests.get(v_url).content)
    c = VideoFileClip(fname).without_audio()
    c = c.resize(height=1920)
    if c.w < 1080:
        c = c.resize(width=1080)
    c = c.crop(x_center=c.w / 2, y_center=c.h / 2, width=1080, height=1920)
    clips.append(c)
    curr_dur += c.duration

video = concatenate_videoclips(clips, method="compose").subclip(0, duration).set_audio(audio)

# 5. Add Clean Center Subtitles
words = script.split()
chunks = [" ".join(words[i:i+4]) for i in range(0, len(words), 4)]
chunk_dur = duration / max(len(chunks), 1)
txt_clips = [video]

for idx, text in enumerate(chunks):
    txt = TextClip(text, fontsize=65, color="yellow", stroke_color="black", stroke_width=3, font="DejaVu-Sans-Bold", method="caption", size=(900, None))
    txt = txt.set_position(("center", 1250)).set_start(idx * chunk_dur).set_duration(chunk_dur)
    txt_clips.append(txt)

final_video = CompositeVideoClip(txt_clips)
final_video.write_videofile("short.mp4", fps=24, codec="libx264", audio_codec="aac")

# 6. Auto-Upload to YouTube
creds = Credentials(
    token=None,
    refresh_token=os.environ["YT_REFRESH_TOKEN"],
    token_uri="https://googleapis.com" + "/token",
    client_id=os.environ["YT_CLIENT_ID"],
    client_secret=os.environ["YT_CLIENT_SECRET"]
)
youtube = build("youtube", "v3", credentials=creds)
body = {
    "snippet": {
        "title": title,
        "description": f"{script}\n\n#TechNews #AI #Shorts #HindiTech",
        "tags": ["AI", "Tech News", "Hindi Tech", "Shorts"],
        "categoryId": "28"
    },
    "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
}
youtube.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload("short.mp4", chunksize=-1, resumable=True)).execute()
print("Uploaded Successfully:", title)
