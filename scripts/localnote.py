import sys, os, json, tempfile, wave, re, urllib.request
from pathlib import Path
from html.parser import HTMLParser

DEEPSEEK_KEY = os.environ.get("DEEPSEEK_KEY", "")
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"
VOICE_NAMES = ["David", "Zira"]

def extract_text(filepath):
    ext = Path(filepath).suffix.lower()
    if ext == ".pdf":
        import pdfplumber
        with pdfplumber.open(filepath) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages)
    elif ext in (".html", ".htm"):
        class Cleaner(HTMLParser):
            def __init__(self):
                super().__init__(); self.text = []; self.skip = False
            def handle_starttag(self, tag, attrs):
                if tag in ("script","style"): self.skip = True
            def handle_endtag(self, tag):
                if tag in ("script","style"): self.skip = False
            def handle_data(self, data):
                if not self.skip: self.text.append(data)
        p = Cleaner()
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            p.feed(f.read())
        return "\n".join(p.text)
    else:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

def extract_texts(paths):
    texts = []
    for p in paths:
        t = extract_text(p)
        texts.append(f"--- {os.path.basename(p)} ---\n{t[:8000]}")
    return "\n\n".join(texts)

def ask_deepseek(system, user, temp=0.7, max_tokens=4000):
    key = DEEPSEEK_KEY
    if not key: raise RuntimeError("Set DEEPSEEK_KEY env var")
    body = json.dumps({"model": "deepseek-chat", "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": user[:25000]}
    ], "temperature": temp, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(DEEPSEEK_URL, data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    resp = urllib.request.urlopen(req, timeout=120)
    return json.loads(resp.read())["choices"][0]["message"]["content"]

def cmd_study(text, docname):
    print(ask_deepseek(
        "You are a study guide creator. Output structured: key terms, main concepts, discussion questions, summary.",
        f"Create a comprehensive study guide from this document:\n\n{docname}\n\n{text[:15000]}"))

def cmd_faq(text, docname):
    print(ask_deepseek(
        "You create FAQ documents. Output as Q&A pairs with clear questions and concise answers.",
        f"Generate a FAQ from this document:\n\n{docname}\n\n{text[:15000]}"))

def cmd_brief(text, docname):
    print(ask_deepseek(
        "You write executive briefing documents. Be concise, structured: overview, key points, implications.",
        f"Write a briefing document for:\n\n{docname}\n\n{text[:15000]}"))

def cmd_timeline(text, docname):
    print(ask_deepseek(
        "You extract chronological events from documents. Output as a timeline with dates/periods and events.",
        f"Extract a timeline from:\n\n{docname}\n\n{text[:15000]}"))

def cmd_multi(texts, docnames):
    combined = "\n\n".join(f"=== {n} ===\n{t[:8000]}" for n, t in zip(docnames, texts))
    print(ask_deepseek(
        "You analyze multiple documents together. Compare, contrast, find connections, and synthesize insights.",
        f"Analyze these documents together:\n\n{combined}"))

def cmd_podcast(text, docname):
    script = ask_deepseek(
        "You produce podcast conversations. Output only the script as:\nDavid: [dialogue]\nZira: [dialogue]",
        f"Create a natural conversation between David and Zira discussing:\n\n{docname}\n\n{text[:15000]}",
        temp=0.8, max_tokens=4000)
    print(f"\nScript:\n{script}\n")
    import win32com.client
    outdir = tempfile.mkdtemp(prefix="podcast_")
    segments = []
    for line in script.strip().split("\n"):
        line = line.strip()
        if not line: continue
        m = re.match(r"(David|Zira|Host|Speaker\s*[12])\s*:\s*(.+)", line, re.IGNORECASE)
        if not m: continue
        speaker = m.group(1).lower()
        txt = m.group(2).strip()
        if not txt: continue
        vi = 0 if speaker.startswith("david") or speaker == "host" or "1" in speaker else 1
        wav = os.path.join(outdir, f"seg_{len(segments):03d}.wav")
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        stream = win32com.client.Dispatch("SAPI.SpFileStream")
        stream.Open(wav, 3); voice.AudioOutputStream = stream
        voice.Voice = voice.GetVoices().Item(vi); voice.Speak(txt); stream.Close()
        segments.append(wav)
        print(f"  [{VOICE_NAMES[vi]}] {txt[:60]}...")
    if not segments: return
    data = []; params = None
    for seg in segments:
        with wave.open(seg, "rb") as w:
            if params is None: params = w.getparams()
            data.append(w.readframes(w.getnframes()))
    out = os.path.join(os.path.dirname(os.path.abspath(docname)) if docname else ".", "podcast_output.wav")
    with wave.open(out, "wb") as w:
        w.setparams(params)
        for d in data: w.writeframes(d)
    print(f"\nPodcast saved: {out} ({len(segments)} segments)")

CMDS = {
    "study": ("Study Guide", cmd_study),
    "faq": ("FAQ", cmd_faq),
    "brief": ("Briefing Doc", cmd_brief),
    "timeline": ("Timeline", cmd_timeline),
    "podcast": ("Audio Podcast", cmd_podcast),
    "multi": ("Multi-Source Analysis", cmd_multi),
}

def main():
    if len(sys.argv) < 3:
        print("Usage:\n  python localnote.py <command> <document> [document2 ...]")
        print(f"Commands: {', '.join(CMDS.keys())}")
        print("Examples:")
        print('  python localnote.py study doc.pdf')
        print('  python localnote.py faq article.html')
        print('  python localnote.py brief doc.pdf')
        print('  python localnote.py timeline doc.txt')
        print('  python localnote.py podcast doc.pdf')
        print('  python localnote.py multi doc1.pdf doc2.html')
        return
    cmd = sys.argv[1].lower()
    if cmd not in CMDS:
        print(f"Unknown command: {cmd}. Available: {', '.join(CMDS.keys())}")
        return
    files = [p for p in sys.argv[2:] if os.path.exists(p)]
    if not files:
        print("No valid files found")
        return
    missing = [p for p in sys.argv[2:] if not os.path.exists(p)]
    if missing:
        print(f"Files not found: {', '.join(missing)}")
    name, fn = CMDS[cmd]
    print(f"{'='*50}\n  {name}\n{'='*50}\n")
    if cmd == "multi":
        texts = [extract_text(f) for f in files]
        names = [os.path.basename(f) for f in files]
        cmd_multi(texts, names)
    else:
        text = extract_text(files[0])
        fn(text, os.path.basename(files[0]))

if __name__ == "__main__":
    main()
