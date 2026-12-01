"""Deterministic Ngam prop choreography, independent of AI, TTS and publishing."""
from PIL import Image, ImageDraw

def smooth(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)

def mix(a,b,k):
    return tuple(a[i]+(b[i]-a[i])*k for i in range(2))

def bowl_handoff(progress):
    """Coordinates in the 1080 x 1000 scene. progress < 0 holds, > 1 settles."""
    t = max(0., min(1., progress))
    start, meet, end = (493, 686), (552, 657), (636, 700)
    bowl = mix(start, meet, smooth(t/.48)) if t < .48 else mix(meet, end, smooth((t-.60)/.40))
    old_contact = (bowl[0]-24,bowl[1])
    boy_contact = (bowl[0]+24,bowl[1])
    old = old_contact if t <= .60 else mix((meet[0]-24,meet[1]),(463,749),smooth((t-.60)/.35))
    boy = boy_contact if t >= .48 else mix((650,760),(meet[0]+24,meet[1]),smooth((t-.10)/.38))
    return {'bowl':bowl, 'ong':old, 'be':boy}

def local_palm(point, center, height, origin_y, flipped=False):
    """Inverse of SVG viewBox 0 40 420 670 with matching intrinsic aspect."""
    s = height / 670.
    x = 210 + (point[0]-center)/s
    return [round(420-x if flipped else x), round(40+(point[1]-origin_y)/s)]

def bowl_image():
    """A chipped ceramic bowl, bottom exactly 4px above the palm center."""
    scale=3
    im=Image.new('RGBA',(126*scale,76*scale))
    d=ImageDraw.Draw(im)
    def pts(p): return [(round(x*scale),round(y*scale)) for x,y in p]
    def ellipse(box,fill,outline=None,width=1):
        d.ellipse(tuple(round(v*scale) for v in box),fill=fill,outline=outline,width=width*scale)
    ink='#503f31'
    d.polygon(pts([(9,23),(15,43),(28,57),(47,66),(79,66),(98,56),(112,40),(117,23)]),fill='#e9e4cc',outline=ink,width=2*scale)
    d.polygon(pts([(95,28),(113,27),(106,44),(96,55),(79,65),(63,65),(83,54)]),fill='#c8cbb5')
    ellipse((8,8,118,36),'#fbf6e4',ink,2)
    ellipse((15,13,111,30),'#a9bfae','#66796b',1)
    # Rice and rim chip, with a short hairline mark.
    ellipse((26,14,94,28),'#faf4dc')
    for x,y in [(34,20),(43,17),(56,23),(69,17),(79,21),(89,18)]:
        ellipse((x,y,x+6,y+2),'#ded6ba')
    d.polygon(pts([(88,8),(100,11),(94,17),(89,13),(85,13)]),fill='#b4a48c',outline=ink,width=1*scale)
    d.line(pts([(94,17),(91,26),(96,34),(92,43)]),fill='#857364',width=2*scale)
    d.arc(tuple(v*scale for v in (24,27,103,61)),0,180,fill='#729188',width=2*scale)
    d.rounded_rectangle(tuple(v*scale for v in (45,64,81,71)),radius=3*scale,fill='#d9d9c5',outline=ink,width=2*scale)
    return im.resize((126,76),Image.Resampling.LANCZOS)
