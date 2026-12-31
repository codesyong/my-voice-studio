from PIL import Image, ImageDraw
import sys
S=2048; m=S*100//1024
g=Image.new("RGB",(1,S))
for y in range(S):
    t=y/S; g.putpixel((0,y),tuple(int(a+(b-a)*t) for a,b in zip((22,150,124),(6,78,66))))
g=g.resize((S,S)); mask=Image.new("L",(S,S)); ImageDraw.Draw(mask).rounded_rectangle((m,m,S-m,S-m),370,fill=255)
im=Image.new("RGBA",(S,S)); im.paste(g,(0,0),mask); d=ImageDraw.Draw(im)
w=104; gap=84; hs=[260,560,900,680,1040,480,240]; x=(S-(len(hs)*w+(len(hs)-1)*gap))//2
for i,h in enumerate(hs):
    d.rounded_rectangle((x,(S-h)//2,x+w,(S+h)//2),w//2,fill=(255,205,112) if i==4 else (255,255,255)); x+=w+gap
im.resize((1024,1024),Image.LANCZOS).save(sys.argv[1])
