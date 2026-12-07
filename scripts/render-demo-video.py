"""Render a captioned, silent demo from genuine headless browser capture."""
import json, subprocess, sys
from pathlib import Path

capture = Path(sys.argv[1]).resolve()
data = json.loads(capture.read_text(encoding='utf-8'))
assert data['passed'], 'Refuse to publish a failed recording'
out = Path('deliverables/demo-video-20261207').resolve()
out.mkdir(parents=True, exist_ok=True)
header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1600
PlayResY: 1000
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Microsoft YaHei,27,&H00FFFFFF,&H00FFFFFF,&H001E1410,&H001E1410,0,0,0,0,100,100,0,0,1,0,0,2,25,25,32,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
def stamp(seconds):
    cs = round(seconds*100)
    return f'{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}'
filters, labels, lines, timeline = [], [], [], []
t = 0
for i, s in enumerate(data['segments']):
    duration = s['end']-s['start']
    target = min(duration, s['maxSeconds'])
    filters.append(f"[0:v]trim=start={s['start']}:end={s['end']},setpts=(PTS-STARTPTS)*{target/duration:.9f},fps=25[v{i}]")
    labels.append(f'[v{i}]')
    lines.append(f"Dialogue: 0,{stamp(t)},{stamp(t+target)},Default,,0,0,0,,{s['caption']}")
    timeline.append(dict(name=s['name'],start=t,end=t+target,caption=s['caption']))
    t += target
filters.append(''.join(labels)+f'concat=n={len(labels)}:v=1:a=0,pad=1600:1000:0:0:color=0x10141e,ass=captions.ass[outv]')
(out/'captions.ass').write_text(header+'\n'.join(lines)+'\n',encoding='utf-8-sig')
(out/'filter.txt').write_text(';\n'.join(filters),encoding='utf-8')
(out/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf-8')
subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','warning','-threads','2','-i',data['video'],'-filter_complex_threads','2','-filter_complex_script','filter.txt','-map','[outv]','-an','-c:v','libx264','-threads','2','-preset','fast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart','jingjing-demo.mp4'],cwd=out,check=True)
print(json.dumps({'file':str(out/'jingjing-demo.mp4'),'duration':t}))
