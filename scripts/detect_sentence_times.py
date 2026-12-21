#!/usr/bin/env python3
"""自動偵測教育部課文影片每句起始時間（黃色標記），更新 sentence-times.json。
讀雲端書櫃，找出還沒有時間點的 Drive 影片，逐支下載分析。"""
import json, os, re, subprocess, sys, urllib.request

BOOKSHELF = "https://tsl-learning-5681f-default-rtdb.asia-southeast1.firebasedatabase.app/bookshelf.json"
OUT = "sentence-times.json"

def drive_id(url):
    m = re.search(r"drive\.google\.com/file/d/([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else None

def detect(fid, count):
    tmpdir = os.path.expanduser("~/workspace/github-work/tmp-video")
    os.makedirs(tmpdir, exist_ok=True)
    path = os.path.join(tmpdir, f"{fid}.mp4")
    subprocess.run(["curl","-sL","-o",path,
        f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"], check=True)
    try:
        raw = subprocess.run(["ffmpeg","-v","error","-i",path,"-vf","fps=2,scale=480:270",
            "-f","rawvideo","-pix_fmt","rgb24","-"], capture_output=True).stdout
    finally:
        os.remove(path)
    W,H = 480,270; fs = W*H*3; n = len(raw)//fs
    segs, in_seg = [], False
    for i in range(n):
        f = raw[i*fs:(i+1)*fs]; cnt = 0
        for y in range(0,170):
            row = y*W*3
            for x in range(0,300):
                j = row+x*3; r,g,b = f[j],f[j+1],f[j+2]
                if (r>230 and g>200 and b<120) or (r>150 and g>195 and b<115 and g>=r): cnt += 1
        if cnt>1000 and not in_seg:
            segs.append(round(i/2-1)); in_seg = True
        elif cnt<=1000:
            in_seg = False
    # 課文第一次播放 = 最後 count 段之前的那一輪；取第一輪連續 count 段
    # 實務上黃色標記只出現在課文段落，前 count 段即第一次播放
    segs=[x for x in segs if x>=120]
    return segs[:count] if len(segs) >= count else segs

def main():
    times = json.load(open(OUT)) if os.path.exists(OUT) else {}
    shelf = json.load(urllib.request.urlopen(BOOKSHELF))
    changed = False
    for book in shelf.get("books", []):
        for lesson in book.get("lessons", []):
            fid = drive_id(lesson.get("videoUrl"))
            count = len(lesson.get("sentences", []))
            if not fid or count == 0: continue
            if fid in times and len(times[fid]) >= count: continue
            print(f"detect {book['meta'].get('title')} unit {lesson.get('unit')} sentences={count}", flush=True)
            segs = detect(fid, count)
            print(" ->", segs, flush=True)
            if len(segs) == count:
                times[fid] = segs; changed = True
            else:
                print("  !! segment count mismatch, skipped", flush=True)
    if changed:
        json.dump(times, open(OUT,"w"), ensure_ascii=False)
        print("updated", OUT)
    else:
        print("nothing to update")

if __name__ == "__main__":
    main()
