"""Six-beat lighthouse animation. Coordinates in a 540 by 960 portrait frame."""
import random
import subprocess
import wave
from math import sin, cos, pi
from functools import lru_cache


def ramp(x):
    x = min(1, max(0, x))
    return x*x*(3-2*x)


def narrate(voice, lines, path):
    times = []
    with wave.open(str(path), "wb") as audio:
        rate = voice.config.sample_rate
        audio.setparams((1, 2, rate, 0, "NONE", ""))
        for line in lines:
            times.append(audio.getnframes()/rate)
            audio.writeframes(bytes(int(rate*.25)*2))
            for chunk in voice.synthesize(line):
                audio.writeframes(chunk.audio_int16_bytes)
            audio.writeframes(bytes(int(rate*.55)*2))
        times.append(audio.getnframes()/rate)
    return times


@lru_cache(maxsize=40)
def halo(radius):
    from PIL import Image, ImageDraw
    glow = Image.new("RGBA", (2*radius, 2*radius))
    pen = ImageDraw.Draw(glow)
    for r in range(radius, 0, -1):
        pen.ellipse((radius-r, radius-r, radius+r, radius+r), (255, 186, 49, int(230*(1-r/radius)**3)))
    return glow


def frames(times, fps):
    from PIL import Image, ImageDraw
    rng = random.Random(81)
    dots = [(rng.random(),rng.random(),rng.random()) for _ in range(180)]
    sky = Image.new("RGB", (540,960))
    d = ImageDraw.Draw(sky)
    for y in range(960):
        a = min(y/570,1)
        d.line((0,y,540,y), (int(12+70*a*a),int(13+75*a),int(47+108*a)))
    d.ellipse((280,112,446,278),'#e3ebff')
    d.ellipse((256,91,422,257),'#191e4d')
    for x,y,z in dots:
        d.point((540*x,480*y),'#b0dfff')
    for j in range(3):
        d.polygon([(x,475+j*36+34*sin(.018*x+j)+12*cos(.047*x+j)) for x in range(-5,561,5)]+[(560,700),(0,700)],
                  ['#404781','#273965','#132747'][j])
    for n in range(round(times[-1]*fps)):
        t = n/fps
        beat = next(i for i in range(6) if t < times[i+1])
        u = (t-times[beat])/(times[beat+1]-times[beat])
        b = beat+u
        img = sky.copy()
        d = ImageDraw.Draw(img)

        def oval(x,y,w,h,color):
            d.ellipse((x-w,y-h,x+w,y+h),color)

        def light(x,y,r):
            glow = halo(r)
            img.paste(glow,(int(x-r),int(y-r)),glow)

        for x,y,z in dots[:45]:
            if sin(t*2+x*50)>.65:
                oval(x*540,y*420,1,1,'white')
        for j in range(4):
            x = (j*190+t*9)%810-160
            y = 160+j*66
            for k in range(4):
                oval(x+k*32,y,55,5+9*sin(k), '#343968')
        # Beacon and painted tower
        if b<.45 or b>5.88:
            d.polygon([(112,342),(540,265+60*sin(t*2)),(540,410+60*sin(t*2))], '#dfaf69')
        d.polygon([(62,590),(87,368),(139,368),(165,590)],'#fce5be')
        d.polygon([(66,535),(73,476),(151,448),(158,501)],'#f25642')
        d.polygon([(88,375),(102,375),(94,590),(62,590)],'#644d69')
        for y in (415,519):
            d.rounded_rectangle((111,y,124,y+23),6,'#142347')
        d.rectangle((73,365,153,380),'#0b1735')
        d.rectangle((82,314,144,365),'#142641')
        for x in (88,108,128):
            d.rectangle((x,321,x+10,358),'#577599')
        d.polygon([(69,315),(113,276),(157,315)],'#fb5d46')
        d.line((113,258,113,281),'#13223d',4)
        d.polygon([(0,501),(55,546),(147,550),(218,642),(0,660)],'#081632')
        if b<.45 or b>5.88 or 4.34<b<5.1:
            light(113,340,142)
            oval(113,340,17,17,'#fffacd')
        # Moving water, reflected moon and lantern
        for j in range(16):
            y = 585+j*27
            d.polygon([(x,y+8*sin(x*.038+t*1.8+j)) for x in range(-10,561,10)]+[(560,970),(0,970)],
                      (10, max(18,78-j*5),max(44,115-j*6)))
            for k in range(6):
                x = (k*103+32*sin(t+j)+j*67)%570-30
                shade = '#ffc660' if 4.3<b<5.2 and abs(x-155)<65 else '#7dbaca' if abs(x-390)<60 else '#25668a'
                d.line((x,y+12,x+13+9*sin(j+k+t),y+12),shade,2)
        # Red fishing boat, rocking about its waterline
        x = 540-268*ramp(b/2.4)-184*ramp((b-4)*.94)
        y = 639+6*sin(3*t)
        def boat(a,c):
            return (x+a,y+c+a*.083*sin(t*2))
        d.polygon([boat(a,c) for a,c in [(-64,-26),(62,-21),(43,1),(-39,1)]],'#ff483e')
        d.polygon([boat(a,c) for a,c in [(-27,-25),(-21,-57),(24,-57),(31,-23)]],'#ffdfae')
        for k in (-13,7):
            d.polygon([boat(a+k,c) for a,c in [(0,-50),(13,-50),(13,-32),(0,-32)]],'#1b3552')
        d.line([boat(0,-57),boat(0,-99)],'#091932',4)
        d.polygon([boat(0,-98),boat(28,-93+4*sin(t*6)),boat(0,-84)],'#ff6345')
        # The answering swarm spirals into the lantern.
        for k,(a,c,z) in enumerate(dots):
            if b < 3.18+.72*a or b>5.49: continue
            q = ramp((b-3.18-.72*a)/.75)
            radius = 20+90*c+430*ramp((b-4.94)*2)
            xx = (1-q)*(230+300*c)+q*(113+radius*cos(t*1.6+z*40))
            yy = (1-q)*(460+60*z)+q*(340+.7*radius*sin(t*1.6+z*40))-90*sin(pi*q)
            if k%3==0: light(xx,yy,17)
            oval(xx,yy,1.8,1.8,'#fff387')
        # Pip's silhouette, articulated wings, blinking eyes and flashing tail.
        x = 290+86*sin(t*.95)-108*ramp(b-1.9)+102*ramp(b-5)
        y = 467+37*cos(t*1.6)-150*ramp(b-1.9)+130*ramp(b-5)
        s = 1.25-.63*ramp(b-1.9)+.52*ramp(b-5)
        def part(dx,dy,w,h,color):
            oval(x+dx*s,y+dy*s,w*s,h*s,color)
        flash = sin(t*5)>0 if beat!=2 else (u*11)%1<.45 and int(u*11) in (3,4,5,8,9,10)
        light(x+25*s,y,104 if flash else 50)
        for j in [1,-1]:
            h = 14+10*sin(29*t+j)
            part(4+10*j,-13-h,9,h+4,'#a4ebf8')
        part(12,0,28,18,'#0c1430')
        part(28,0,14,15,'#ffffac' if flash else '#f6a73a')
        for j in [-1,1]:
            tip=(x+(-16+j*17)*s,y-32*s)
            d.line([(x-16*s,y-10*s),tip],'#081125',2)
            oval(*tip,3,3,'#ffca63')
        part(-14,-1,23,21,'#10152d')
        for j in [-1,1]:
            part(-20+j*8,-4,4,1 if t%3<.14 else 7,'#ebfcff')
            part(-20+j*12,6,4,2,'#ff867b')
        yield img


def encode(times, wav, output, ffmpeg):
    fps = 24
    cmd = [ffmpeg,"-v","error","-f","rawvideo","-pix_fmt","rgb24","-s","540x960",
           "-r",str(fps),"-i","pipe:0","-i",str(wav),"-c:v","libx264","-preset","veryfast",
           "-crf","15","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart",str(output)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for frame in frames(times,fps):
            proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise ValueError("Animation encoding failed.")
