import os, subprocess, shutil, tempfile, base64
from pathlib import Path
def ffmpeg():
    if shutil.which('ffmpeg'):return shutil.which('ffmpeg')
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
def available():
    try:
        from PIL import Image
        return bool(ffmpeg())
    except Exception:return False
def font(size,bold=True):
    from PIL import ImageFont
    for file in (['segoeuib.ttf','arialbd.ttf','DejaVuSans-Bold.ttf'] if bold else ['segoeui.ttf','arial.ttf','DejaVuSans.ttf']):
        try:return ImageFont.truetype(file,size)
        except OSError:pass
    return ImageFont.load_default(size=size)
def wrap(draw,msg,width):
    for size in range(73,22,-2):
        f=font(size)
        lines=['']
        for word in msg.split():
            trial=(lines[-1]+' '+word).strip()
            if draw.textlength(trial,font=f)<=width:lines[-1]=trial
            else:
                if lines[-1]:lines.append('')
                for ch in word:
                    if draw.textlength(lines[-1]+ch,font=f)>width:lines.append('')
                    lines[-1]+=ch
        if len(lines)*size*1.32<575:return lines,f
    raise ValueError('Persingkat teks pada kartu video.')
def card(v,i):
    from PIL import Image,ImageDraw
    ink,cream,lime,purple='#192a35','#fff9ed','#daf48f','#ccb8fc'
    colors=[(ink,cream,lime),(purple,ink,cream),(cream,ink,purple),(lime,ink,cream),(ink,cream,purple),(cream,ink,lime)]
    bg,fg,accent=colors[i%len(colors)]
    im=Image.new('RGB',(720,1280),bg)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((55,91,103,139),12,fill=accent)
    for j in range(3):d.line((65+j*11,122-j*4,65+j*11,129-6*j),fill=ink,width=6)
    d.text((119,112),v['brand'][:23],font=font(25),fill=fg,anchor='lm')
    d.text((646,114),f'0{i+1} / {len(v["lines"]):02}',font=font(22),fill=fg,anchor='rm')
    d.line((55,174,652,174),fill=fg,width=2)
    for j in range(7):
        t=j*32
        box=(85+t,245+abs(j-3)*18,316+t+10*i,455-abs(j-3)*18)
        if i in (0,3):d.ellipse(box,outline=fg if j!=6 else fg,width=5,fill=accent if j==6 else None)
        else:d.rounded_rectangle(box,26,outline=fg,width=4,fill=accent if j==6 else None)
    d.line((354,347,422,347),fill=ink,width=8)
    d.line((394,320,422,347,394,374),fill=ink,width=8)
    lines,f=wrap(d,v['lines'][i],553)
    top=529+(553-len(lines)*f.size*1.32)/2
    for j,line in enumerate(lines):
        d.text((58,top+j*f.size*1.32),line,font=f,anchor='lt',fill=fg)
    total=len(v['lines'])
    for j in range(total):
        x=58+j*(594//total)
        d.rounded_rectangle((x,1110,x+(560//total),1118),4,fill=accent if j==i else fg)
    return im
def srt_time(n):
    s,ms=divmod(round(n*1000),1000)
    return f'00:{s//60:02}:{s%60:02},{ms:03}'
def render(v,path,audio=''):
    exe=ffmpeg()
    duration=v['seconds']
    weights=[max(4,len(t.split())) for t in v['lines']]
    count=len(v['lines'])
    if not 3<=count<=8:raise ValueError('Jumlah adegan harus 3 sampai 8.')
    points=[round(duration*sum(weights[:i])/sum(weights)*24)/24 for i in range(count+1)]
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        text=''
        parts=['ffconcat version 1.0']
        for i in range(count):
            card(v,i).save(wd/f'{i}.png')
            text+=f'{i+1}\n{srt_time(points[i])} --> {srt_time(points[i+1])}\n{v["lines"][i]}\n\n'
            parts.extend([f'file {i}.png',f'duration {points[i+1]-points[i]}'])
        parts.append(f'file {count-1}.png')
        (wd/'list.txt').write_text('\n'.join(parts)+'\n',encoding='ascii')
        args=[exe,'-v','error','-nostdin','-f','concat','-safe','1','-i','list.txt']
        if audio:
            (wd/'narasi.bin').write_bytes(base64.b64decode(audio,validate=True))
            args+=['-protocol_whitelist','file','-f','mp3','-i','narasi.bin','-map','0:v:0','-map','1:a:0','-af','apad','-c:a','aac','-b:a','160k']
        args+=['-vf','fps=24,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','17','-threads','3','-movflags','+faststart','-t',str(duration),'hasil.mp4']
        result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=wd,timeout=150,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if result.returncode:raise ValueError('Gagal render. Periksa format narasi MP3 dan pemasangan FFmpeg.')
        shutil.copyfile(wd/'0.png',path.with_suffix('.png'))
        path.with_suffix('.srt').write_text(text,encoding='utf8')
        shutil.copyfile(wd/'hasil.mp4',path)


