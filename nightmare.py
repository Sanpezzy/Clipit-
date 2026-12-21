"""Script-directed paper-cut horror shorts."""
import random
import re
import subprocess
from math import sin, cos, pi
from functools import lru_cache

INK = '#090b15'
BONE = '#ffe4bf'
RED = '#e43234'
MODE = 'Story animation'


def plan(script):
    lines = script.strip().splitlines()
    if not 4 <= len(lines) <= 12 or any(not line.strip() for line in lines):
        raise ValueError('Write 4–12 nonempty lines, one shot per line.')
    location, actor, color = 'woods', 'stranger', RED
    shots = []
    trapped = None
    for line in lines:
        words = set(re.findall('[a-z]+', line.lower()))
        for place, cues in [
            ('woods','woods forest trees park'),
            ('house','house mansion cabin cottage'),
            ('hall','hallway hall corridor'),
            ('mirror','mirror glass reflection bedroom'),
            ('city','city street skyline buildings'),
            ('sea','sea ocean beach lake shore')]:
            if words.intersection(cues.split()):
                location = place
                break
        for role, cues in [('cat','cat kitten'),('ghost','ghost spirit phantom'),
                           ('boy','boy son brother'),('girl','sister woman girls girl mother'),
                           ('stranger','man stranger father')]:
            if words.intersection(cues.split()):
                actor = role
                break
        for name, paint in [('blue','#319fca'),('yellow','#ffb62e'),('red',RED),('green','#26aa86')]:
            if name in words:
                color = paint
        if "trapped" in words and location == "mirror":
            trapped = actor
        if trapped and location == "mirror":
            words.add("reflection_" + trapped)
        shots.append((location,actor,color,words))
    return shots


def ease(x):
    x = min(1,max(0,x))
    return x*x*(3-2*x)


@lru_cache(maxsize=8)
def backdrop(place):
    from PIL import Image, ImageDraw
    image = Image.new('RGB',(540,960))
    d = ImageDraw.Draw(image)
    rng = random.Random(place)
    for y in range(960):
        v = max(0,1-abs(480-y)/470)**1.5
        d.line((0,y,540,y),(int(13+127*v),int(16+176*v),int(35+161*v)))
    if place in ('woods','house','sea','city'):
        d.ellipse((151,151,389,389),'#ffe7c8')
        for j in range(50):
            x,y = rng.randrange(540),rng.randrange(170,480)
            d.ellipse((x-140,y,x+120,y+rng.randrange(1,6)),'#7594a2')
        if place == 'city':
            for x in range(0,540,45):
                y = rng.randrange(260,560)
                d.rectangle((x,y,x+44,720),INK)
                for a in range(x+4,x+43,10):
                    for b in range(y+10,670,16):
                        if rng.random()<.3:
                            d.rectangle((a,b,a+3,b+7),BONE)
        if place in ('house','woods'):
            for depth,shade in enumerate(['#7895a0','#526c80','#293950']):
                for i in range(16):
                    x = rng.randrange(-20,560)
                    if abs(x-270)<80: continue
                    w = 3+depth*3
                    lean = rng.randrange(-55,56)
                    d.polygon([(x-w,710),(x+w,710),(x+lean,0)],shade)
                    for k in range(7):
                        y = rng.randrange(100,470)
                        a = x+lean*(710-y)/710
                        dx = rng.choice([-1,1])*rng.randrange(20,92)
                        d.line([(a,y),(a+dx,y-55),(a+dx*1.3,y-122)],shade,w//2)
                        d.line([(a+dx,y-55),(a+dx*1.7,y-78)],shade,2)
        if place == 'house':
            for x,y,w in [(307,365,96),(168,339,84),(254,423,69)]:
                d.rectangle((x-w,y,x+w,663),'#141523')
                d.polygon([(x-w-15,y),(x+12,y-152),(x+w+13,y)],INK)
                for a in range(x-w+20,x+w-19,38):
                    for b in (y+23,y+121):
                        d.rectangle((a,b,a+20,b+54),'#eb7848' if a%3 else '#423a49')
                        d.line((a+10,b,a+10,b+54),INK,3)
                        d.line((a,b+20,a+20,b+20),INK,3)
            d.rectangle((227,533,280,663),INK)
        if place != 'sea':
            d.polygon([(0,589),(250,653),(540,596),(540,960),(0,960)],'#131828')
            for _ in range(550):
                x=rng.randrange(540)
                y=653-abs(x-250)*.23
                d.line((x,y,x+rng.randrange(-12,13),y-rng.randrange(42)),INK,2)
    elif place == 'hall':
        for x in range(-540,1200,68):
            d.line((270,455,x,960),'#323047',3)
        for i in range(9):
            a=30*1.43**i
            d.rectangle((270-a,454-a*1.44,270+a,454+a*1.44),'#233042' if i==0 else None,'#101425',int(2+a/13))
            if i:
                d.rectangle((270-a*.3,454-a*1.44,270+a*.3,461-a*1.44),BONE)
    else:
        d.rectangle((0,0,540,960),'#251928')
        for x in range(0,540,18):
            d.line((x,0,x,960),'#3f2634',3)
        for a,c in [(0,INK),(8,'#a56343'),(14,'#382237'),(24,'#cd8f56'),(27,INK),(40,'#405367')]:
            d.rounded_rectangle((44+a,100+a,496-a,799-a),radius=225-a,fill=c)
        for i in range(64):
            angle = pi*i/32
            x,y = 270+207*cos(angle), (327 if i>=32 else 572)+207*sin(angle)
            d.ellipse((x-3,y-3,x+3,y+3),'#d69057')
        for x in range(101,424,74):
            d.line((x,320,x+28,256),'#526779',6)
    return image


def figure(d,x,y,s,role,coat,words,t,u):
    def p(a,b):
        return x+a*s,y+b*s
    def oval(a,b,w,h,c):
        d.ellipse((*p(a-w,b-h),*p(a+w,b+h)),c)
    def poly(c,*points):
        d.polygon([p(*point) for point in points],c)
    def line(c,w,*points):
        d.line([p(*point) for point in points],c,max(1,int(w*s)))
    if role=='cat':
        for side in [-1,1]:
            poly('#182235',(0,102),(125*side,227),(40*side,237))
        line(INK,11,*[(34+i*4,68-i*5+14*sin(t*3+i*.3)) for i in range(20)])
        oval(0,52,43,60,INK)
        poly(INK,(-48,-61),(0,-20),(48,-61),(40,16),(-40,16))
        oval(0,0,46,35,INK)
        for j in (-1,1):
            oval(j*19,-3,10,6,'#fdeb76')
            oval(j*19,-3,2,6,INK)
            for k in range(3): line('#a6c9c6',1,(j*23,13),(j*63,4+k*10))
        return
    if role=='ghost':
        poly('#dfecdd',(-55,0),(55,0),*[(a,132+16*sin(t*5+a)) for a in range(67,-70,-5)])
        oval(0,0,55,64,'#dfecdd')
        for j in (-1,1): oval(20*j,-4,9,19,INK)
        oval(0,32,11,19,INK)
        return
    child=role=='boy'
    if child: coat='#d1a142'
    walk = sin(t*6)*16 if words.intersection({'walked','followed','disappear','stepped','ran'}) else 0
    for j in (-1,1): line(INK,16,(j*14,129),(j*(19+walk),210))
    poly(INK,(-41,42),(44,42),(69,166),(-69,166))
    poly(coat,(-36,38),(36,38),(60,158),(-60,158))
    poly('#291527',(0,55),(4,153),(58,158),(34,47))
    for k in range(3): oval(-8,80+28*k,3,3,BONE)
    if role=='girl':
        oval(0,-11,60,73,coat)
        poly(coat,(-55,-41),(-68,53),(68,53),(53,-42))
    oval(0,-6,50,59,INK)
    oval(0,4,39,45,'#edc29e')
    poly('#b68277',(3,-35),(39,-12),(37,20),(18,42),(0,48),(9,13),(1,9))
    poly(INK,(-44,7),(-41,-44),(31,-54),(48,-12),(37,9),(14,-25),(18,-9),(-6,-23),(-33,4),(-37,27))
    if role=='stranger':
        poly(INK,(-39,-33),(-31,-81),(31,-81),(39,-33))
        oval(0,-34,69,8,INK)
    for j in (-1,1):
        oval(j*17,7,11,1 if t%3.6<.11 else 13,INK)
        oval(j*17+2*sin(t*2),7,2,2,BONE)
    grin = ease((u-.22)*3) if words.intersection({'smile','smiling','smiled','grinned'}) else 0
    if 'screamed' in words:
        oval(0,30,8,6+6*abs(sin(t*5)),INK)
    else:
        line(INK,3,*[(a,31-grin*(a/6)**2) for a in range(-9-int(grin*13),10+int(grin*13))])
    lift = ease((u-.48)*2.3) if words.intersection({'raise','raised','hand','screamed'}) else 0
    for j in (-1,1):
        q = lift if j==1 or 'screamed' in words else 0
        a,b = j*(46+32*q),134-152*q
        line(coat,19,(j*30,55),(j*(43+28*q),89-34*q),(a,b))
        oval(a,b,9,11,BONE)
        if q>.5:
            for k in range(-2,3): line(BONE,3,(a+k*3,b),(a+k*6,b-21+abs(k)*3))


def frame(shot,t,u):
    from PIL import ImageDraw, Image
    place,actor,color,words=shot
    img=backdrop(place).copy()
    d=ImageDraw.Draw(img)
    outside=place in ('woods','house','city','sea')
    if place=='sea':
        for y in range(542,960,14):
            d.polygon([(x,y+6*sin(.06*x+t*3+y)) for x in range(0,551,10)]+[(550,960),(0,960)],'#15384b', '#477583')
    move=ease(u)
    y=451+3*sin(t*3)
    if actor=='cat':
        figure(d,270,540,1.65+move,actor,color,words,t,u)
    elif 'girls' in words:
        for j in (-1,1):
            figure(d,270+j*(101-46*move),465+26*move,1.1-.63*move,actor,color,words,t+j,u)
    elif place=='mirror':
        scale=1.26+.42*move
        if words.intersection({'smile','smiling','screamed'}): scale=2.35+move*.39
        if 'stepped' in words: scale+=1.45*move
        reflected = next((w[11:] for w in words if w.startswith("reflection_")),actor)
        figure(d,270,y-58,scale,reflected,color,words,t,u)
        if "stepped" not in words:
            mask = Image.new("L",img.size,255)
            ImageDraw.Draw(mask).rounded_rectangle((84,140,456,759),185,fill=0)
            img.paste(backdrop(place),(0,0),mask)
        if 'beside' in words or actor=='boy':
            figure(d,114,537+move*28,1.36,actor,color,set(),t,u)
        if 'cracked' in words and u>.13:
            rng=random.Random(3)
            for _ in range(14):
                x,y=309,391
                a=rng.random()*6.28
                for k in range(8):
                    xx,yy=x+cos(a)*32+rng.randrange(-12,12),y+sin(a)*32+rng.randrange(-12,12)
                    d.line((x,y,xx,yy),'#edfaff',2)
                    x,y=xx,yy
    else:
        figure(d,270+55*sin(u*3) if place=='house' else 270,y+108 if place=='house' else y,
               .63 if place=='house' else .89+.61*move,actor,color,words,t,u)
    if outside:
        for j in (-1,1):
            a=270+j*(210+move*53)
            d.polygon([(a,960),(a+120*j,960),(a+31*j,0),(a-35*j,0)],INK)
            d.line([(a,0),(a-31*j,171),(a-130*j,235),(a-163*j,322)],INK,13)
        if 'window' in words:
            for x in (90,450): d.line((x,0,x,960),INK,24)
            d.line((0,308,540,308),INK,21)
    for k in range(120):
        x=(k*137+t*(30 if outside else 8))%540
        y=(k*271+t*(545 if outside else -18))%960
        if outside: d.line((x,y,x-2,y-17),'#739299')
        else: d.point((x,y),'#e6bc75')
    if 'dark' in words and u>.78:
        img=Image.blend(img,Image.new('RGB',img.size,INK),ease((u-.78)*5))
    return img


def soundtrack(times, path):
    import numpy as np
    import wave
    rate=22050
    t=np.arange(60*rate)/rate
    rng=np.random.default_rng(14)
    a=.037*np.sin(2*pi*55*t)+.021*np.sin(2*pi*55.7*t)+.012*np.sin(2*pi*110*t)
    a+=.006*rng.normal(size=len(t))
    for i,start in enumerate(times[:-1]):
        j=int(start*rate)
        s=t[j:]-start
        freq=[440,329.63,220,261.63,233.08][i%5]
        a[j:]+=.044*np.exp(-s*.85)*(np.sin(2*pi*freq*s)+.47*np.sin(2*pi*freq*2.013*s))
        a[j:]+=.11*np.sin(2*pi*(48*s-2*s*s))*np.exp(-5*s)
    a*=np.clip((60-t)*2,0,1)
    with wave.open(str(path),'wb') as out:
        out.setparams((1,2,rate,0,'NONE',''))
        out.writeframes((a*32767).astype('<i2').tobytes())


def encode(script,times,wav,output,ffmpeg):
    shots=plan(script)
    tempo=times[-1]/60
    if not .76<=tempo<=1.18:
        raise ValueError(f'Voice runs {times[-1]:.1f}s. Aim for 46–70 seconds before fitting to one minute.')
    times=[v/tempo for v in times]
    bed=output.with_suffix('.score.wav')
    soundtrack(times,bed)
    cmd=[ffmpeg,'-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r','24','-i','pipe:0',
         '-i',str(wav),'-i',str(bed),'-filter_complex',f'[1:a]atempo={tempo},apad[v];[v][2:a]amix=duration=shortest:normalize=0,alimiter=level=false[a]',
         '-map','0:v','-map','[a]','-t','60','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-crf','15','-c:a','aac',str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        i=0
        for n in range(1440):
            t=n/24
            while t>=times[i+1]: i+=1
            u=(t-times[i])/(times[i+1]-times[i])
            proc.stdin.write(frame(shots[i],t,u).tobytes())
    if proc.returncode:
        raise ValueError('Story animation encoding failed.')
