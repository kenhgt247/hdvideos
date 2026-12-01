"""Offline voice and subtitles; no API credentials required."""
import os, sys, wave, subprocess, array, math
out=sys.argv[1]
rate=22050; total=10
mix=array.array('h',[0])*(rate*total)
lines=[(.4,2.7,'Bin: Bát mẻ rồi, ông bỏ đi nhé?', 'Bát mẻ rồi, ông bỏ đi nhé?',63),(3.05,5.75,'Ông: Cháu cầm thử. Nó vẫn đựng được cơm.', 'Cháu cầm thử. Nó vẫn đựng được cơm.',36),(6.55,9.75,'Một vết mẻ đâu kể hết chuyện chiếc bát.', 'Một vết mẻ đâu kể hết chuyện chiếc bát.',36)]
def stamp(t):
    m=int(round(t*1000));return '%02d:%02d:%02d,%03d'%(m//3600000,m//60000%60,m//1000%60,m%1000)
with open(os.path.join(out,'subs.srt'),'w',encoding='utf8') as s:
    for i,(a,b,sub,txt,p) in enumerate(lines):
        w=os.path.join(out,f'voice{i}.wav')
        subprocess.run(['espeak-ng','-v','vi','-s','183','-p',str(p),'-w',w,txt],check=True)
        with wave.open(w,'rb') as r:
            assert r.getframerate()==rate and r.getnchannels()==1
            data=array.array('h',r.readframes(r.getnframes()))
        for j,v in enumerate(data[:int((b-a)*rate)]):
            mix[int(a*rate)+j]=int(v*.78)
        s.write(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{sub}\n\n')
# Original quiet sustained tones, not a copyrighted music track.
for j in range(len(mix)):
    t=j/rate
    fade=min(1,t/.6,(10-t)/.7)
    a=sum(math.sin(2*math.pi*f*t) for f in (130.81,164.81,196.0))*140*max(0,fade)
    mix[j]=max(-32767,min(32767,int(mix[j]+a)))
with wave.open(os.path.join(out,'mix.wav'),'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(mix.tobytes())
