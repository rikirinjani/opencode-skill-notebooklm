import sys, os, json, tempfile, wave, re
from pathlib import Path

DEEPSEEK_KEY = os.environ.get("DEEPSEEK_KEY", "")
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"

def extract_text(filepath):
    ext = Path(filepath).suffix.lower()
    if ext == ".pdf":
        import pdfplumber
        text = []
        with pdfplumber.open(filepath) as pdf:
            for p in pdf.pages:
                t = p.extract_text()
                if t:
                    text.append(t)
        return "\n".join(text)
    elif ext in (".html", ".htm"):
        from html.parser import HTMLParser
        class Cleaner(HTMLParser):
            def __init__(self):
                super().__init__()
                self.text = []
                self.skip = False
            def handle_starttag(self, tag, attrs):
                if tag in ("script", "style"):
                    self.skip = True
            def handle_endtag(self, tag):
                if tag in ("script", "style"):
                    self.skip = False
            def handle_data(self, data):
                if not self.skip:
                    self.text.append(data)
        p = Cleaner()
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            p.feed(f.read())
        return "\n".join(p.text)
    else:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

def generate_script(text, api_key):
    import urllib.request
    prompt = f"""You are a podcast producer. Create a natural conversation between two hosts (David and Zira) discussing the following document. Make it engaging, conversational, with back-and-forth dialogue. Include questions, reactions, and summaries. Format as:

David: [dialogue]
Zira: [dialogue]

Document:
{text[:15000]}"""

    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "You produce podcast conversations. Output only the script."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "max_tokens": 4000
    }).encode()

    req = urllib.request.Request(DEEPSEEK_URL, data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"})
    resp = urllib.request.urlopen(req, timeout=120)
    data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"]

def text_to_speech_wav(text, voice_idx, output_wav):
    import win32com.client
    voice = win32com.client.Dispatch("SAPI.SpVoice")
    stream = win32com.client.Dispatch("SAPI.SpFileStream")
    stream.Open(output_wav, 3)  # 3 = SSFMCreateForWrite
    voice.AudioOutputStream = stream
    voices = voice.GetVoices()
    voice.Voice = voices.Item(voice_idx)
    voice.Speak(text)
    stream.Close()

def parse_and_speak(script, output_dir):
    lines = script.strip().split("\n")
    audio_segments = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        m = re.match(r"(David|Zira|Host|Speaker\s*[12])\s*:\s*(.+)", line, re.IGNORECASE)
        if not m:
            continue
        speaker = m.group(1).lower()
        text = m.group(2).strip()
        if not text:
            continue
        voice_idx = 0 if speaker.startswith("david") or speaker == "host" or "1" in speaker else 1
        wav = os.path.join(output_dir, f"seg_{len(audio_segments):03d}.wav")
        text_to_speech_wav(text, voice_idx, wav)
        audio_segments.append(wav)
        print(f"  [{speaker.capitalize()}] {text[:60]}...")
    return audio_segments

def combine_wavs(segments, output_file):
    data = []
    params: tuple | None = None
    for seg in segments:
        with wave.open(seg, "rb") as w:
            if params is None:
                params = w.getparams()
            data.append(w.readframes(w.getnframes()))
    with wave.open(output_file, "wb") as out:
        out.setparams(params)
        for d in data:
            out.writeframes(d)
    return output_file

def main():
    if len(sys.argv) < 2:
        print("Usage: podcast.py <document.pdf|txt>")
        return
    doc = sys.argv[1]
    if not os.path.exists(doc):
        print(f"File not found: {doc}")
        return

    key = DEEPSEEK_KEY
    if not key: print("Set DEEPSEEK_KEY env var"); return
    outdir = tempfile.mkdtemp(prefix="podcast_")

    print(f"[1/3] Reading document: {doc}")
    text = extract_text(doc)
    print(f"  Extracted {len(text)} chars")

    print(f"[2/3] Generating podcast script via DeepSeek...")
    script = generate_script(text, key)
    print(f"  Script:\n{script[:200]}...\n")

    print(f"[3/3] Converting to speech (David + Zira)...")
    segments = parse_and_speak(script, outdir)

    output = os.path.join(os.path.dirname(doc) or ".", "podcast_output.wav")
    combine_wavs(segments, output)
    print(f"\nDone! Podcast saved to: {output}")
    print(f"  ({len(segments)} segments, combined)")

if __name__ == "__main__":
    main()
