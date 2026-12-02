"""Vector artwork rendered independently of the frozen board geometry."""
from math import sin, cos, pi
from random import Random
from django import template
from django.utils.safestring import mark_safe

register = template.Library()
# Existing theme keys retain their identity in frozen editions.
THEMES = {
 'snowy_chalet': ('#203d56','#85b6c5','chalet',0),
 'enchanted_forest': ('#092f29','#43876a','tree',1),
 'christmas_bells': ('#652331','#c58a57','bells',2),
 'winter_village': ('#182c50','#667eaa','village',3),
 'nutcracker': ('#29395d','#9b3943','soldier',4),
 'christmas_wreath': ('#3c5944','#9baf81','wreath',5),
 'christmas_embroidery': ('#743d36','#d2a06e','workshop',0),
 'christmas_ornaments': ('#37234e','#9477b1','baubles',2),
 'gingerbread_house': ('#633b28','#c28b5d','ginger',1),
 'christmas_sleigh': ('#122b53','#527ca4','sleigh',3),
 'winter_reindeer': ('#344b38','#9a9465','deer',4),
 'poinsettias': ('#591d37','#b95569','flowers',5),
 'starry_night': ('#20244e','#427f90','aurora',2),
 'christmas_clock': ('#50372b','#a88855','clock',2),
 'snowflakes': ('#24516b','#8ebdce','mountain',6),
 'candlelight': ('#572c26','#ba7650','fireplace',3),
 'holly_paper': ('#742b35','#b95b50','paper',7),
 'rocking_horse': ('#244a40','#a38a50','horse',0),
 'winter_botanical': ('#174b53','#6a9c96','lantern',3),
 'mistletoe': ('#315b78','#a4c8d0','skates',5),
 'pine_cones': ('#193b32','#64846a','woods',7),
 'striped_paper': ('#793039','#ce8c69','market',0),
 'star_paper': ('#304e79','#a0b9d0','globe',2),
 'tartan_paper': ('#502337','#a67849','feast',4),
}
GOLD='#edc57c'; SNOW='#f7f0df'; RED='#b73549'; GREEN='#24634d'
def path(d, fill, stroke='none', sw=1):
 return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"/>'
def rect(x,y,w,h,f,s='none',r=0):
 return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{s}"/>'
def circ(x,y,r,f,s='none'):
 return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}"/>'
def group(x,y,s,body,rot=0):
 return f'<g transform="translate({x} {y}) rotate({rot}) scale({s})">{body}</g>'
def star(x,y,r,f=GOLD):
 return path('M'+' L'.join(f'{x+sin(i*pi/4)*r*(1 if i%2==0 else .27):.2f} {y+cos(i*pi/4)*r*(1 if i%2==0 else .27):.2f}' for i in range(8))+'Z',f)
def tree():
 a=rect(-4,-8,8,15,'#69432c')
 for y,w in [(-12,37),(-32,29),(-52,21),(-69,13)]:
  a+=path(f'M0 {y-25} Q{-w/2} {y-8} {-w} {y} Q0 {y+12} {w} {y} Q{w/2} {y-8} 0 {y-25}Z',GREEN,'#12392e')
  a+=path(f'M{-w} {y} Q0 {y+9} {w} {y} L{w-8} {y-5} Q0 {y+1} {-w+8} {y-5}Z',SNOW)
 return a
def house(ginger=False):
 a=rect(-40,-49,80,53,'#b47b49' if ginger else '#8e5538','#593529',2)
 for y in range(-43,4,8): a+=path(f'M-39 {y}H39','none','#69412c',.8)
 a+=rect(22,-83,12,35,'#9b5343','#5b3028')+path('M-49 -48L0 -91L49 -48Z','#723344','#4a2730',2)+path('M-51 -49L0 -94L51 -49L40 -48L0 -81L-40 -48Z',SNOW)
 for x in [-25,25]:
  a+=rect(x-10,-38,20,23,'#ffd47d','#5b3928',2)+path(f'M{x} -38v23M{x-10} -27h20','none','#79502c',2)
 a+=rect(-9,-30,18,34,'#56372c',GOLD,3)+circ(5,-12,1.8,GOLD)
 a+=path('M-40 -46Q-20 -32 0 -46Q20 -32 40 -46','none',GREEN,4)
 for x in range(-36,40,9): a+=circ(x,-41+abs(x%18-9)*.5,2.5,RED if x%2 else GOLD)
 if ginger:
  for x in range(-35,40,10): a+=circ(x,0,3,SNOW)
 return a

def ornament():
 return path('M0 -50V-27','none',GOLD,1.5)+rect(-7,-29,14,8,GOLD)+circ(0,0,25,RED,GOLD)+path('M-22 -10Q0 4 22 -10M-22 10Q0 24 22 10','none',GOLD,3)+star(0,0,9)+circ(-9,-10,5,'#f8b4a4')
def flower():
 a=''
 for i in range(8): a+=group(0,0,1,path('M0 0Q-20 -20 0 -43Q20 -20 0 0Z',RED,GOLD,.6)+path('M0 -4V-36','none','#f29b89',1),i*45)
 return a+circ(0,0,8,GOLD)+''.join(circ(sin(i)*5,cos(i)*5,1.5,'#8d502e') for i in range(8))
def gift():
 return rect(-22,-28,44,30,RED,GOLD,2)+rect(-25,-33,50,8,'#dc6a63',GOLD,2)+rect(-4,-33,8,35,GOLD)+path('M0 -33Q-35 -53 -20 -57Q-7 -58 0 -33Q35 -53 20 -57Q7 -58 0 -33','none',GOLD,3)
def scene(kind):
 if kind in ('chalet','ginger','village','market','workshop'):
  a=group(-56,20,.62,house(kind=='ginger'))+group(56,20,.62,house(kind=='ginger')) if kind in ('village','market') else ''
  a+=group(0,32,1.15,house(kind=='ginger'))
  if kind in ('market','workshop'): a+=group(-45,38,.55,gift())+group(45,38,.55,gift())
  return a
 if kind in ('tree','woods'):
  a=group(-46,35,.65,tree())+group(46,35,.65,tree())+group(0,42,1.35,tree())
  return a+star(0,-83,12)+''.join(circ(x,y,3,RED if i%2 else GOLD) for i,(x,y) in enumerate([(-12,-46),(10,-32),(-22,-13),(20,4),(0,17)]))+group(-30,45,.5,gift())+group(32,45,.5,gift())
 if kind=='bells':
  b=path('M-27 24Q-17 11 -17 -13Q-17 -37 0 -37Q17 -37 17 -13Q17 11 27 24Z',GOLD,'#805125',2)+path('M-17 16Q0 5 17 16M-12 -15Q0 -25 12 -15','none','#a87839',2)+circ(0,29,6,'#b77d35')+star(0,-3,9,'#fff1c2')
  return group(-23,-8,1,b,-20)+group(23,-8,1,b,20)+path('M0 -44Q-58 -78 -42 -39L0 -44Q58 -78 42 -39Z',RED,GOLD,2)
 if kind in ('wreath','flowers','paper'):
  a=''.join(group(0,0,1,group(0,-40,.48,flower() if kind=='flowers' else tree()),i*30) for i in range(12))
  return a+group(0,12,.7,flower() if kind=='flowers' else gift())
 if kind=='baubles': return group(-37,-5,.8,ornament())+group(37,5,.8,ornament())+group(0,17,1.2,ornament())
 if kind=='soldier':
  return rect(-26,-58,52,35,'#23344c',GOLD,4)+rect(-22,-24,44,30,'#e5b38a',GOLD,3)+rect(-30,6,60,38,RED,GOLD,4)+rect(-22,44,16,30,'#26364d',GOLD)+rect(6,44,16,30,'#26364d',GOLD)+path('M-28 9H28M-26 22H26M-26 35H26','none',GOLD,3)+circ(-9,-13,3,'#28313a')+circ(9,-13,3,'#28313a')+path('M-15 -3Q-8 -12 0 -4Q8 -12 15 -3','none','#53322b',4)+star(0,-42,10)
 if kind=='clock':
  hours=''.join(f'<text x="{sin(i*pi/6)*36:.2f}" y="{-cos(i*pi/6)*36:.2f}" font-size="7" text-anchor="middle" dominant-baseline="central" fill="#55362a">{label}</text>' for i,label in enumerate(('XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI')))
  return circ(0,0,58,GOLD,'#80552c')+circ(0,0,49,'#f4dfae','#936332')+''.join(group(0,0,1,rect(-1,-45,2,8,'#70452a'),i*30) for i in range(12))+path('M0 -37V0L23 -19','none','#55362a',4)+circ(0,0,5,RED)+hours
 if kind in ('aurora','mountain'):
  return path('M-85 40L-38 -35L-10 0L25 -67L85 40Z','#7eabc0',SNOW,1)+path('M-58 -3L-38 -35L-20 -10L-38 -16ZM0 -18L25 -67L52 -18L25 -34Z',SNOW)+path('M-85 -30Q-20 -100 85 -48Q15 -50 -85 -15Z','#74d7bb')+star(45,-55,10)
 if kind=='deer':
  return path('M-53 12Q-55 -12 -25 -15L14 -12L27 -46L46 -50L55 -35L36 -25L24 15L15 48H8L10 16H-28L-38 48H-45L-40 12Z','#b98252',GOLD,1.5)+path('M30 -44L20 -70L7 -78M20 -70L24 -84M43 -48L54 -72L68 -80M54 -72L50 -85','none',GOLD,3)+circ(44,-40,2,'#39271f')+circ(55,-35,4,RED)
 if kind=='sleigh':
  return path('M-65 12Q-40 35 45 27Q70 25 72 0L55 0Q54 16 36 16H-45L-55 -15H-70Z',GOLD,'#86562e',2)+path('M-48 12L-60 -35H-30L-20 -10H43L55 12Z',RED,GOLD,3)+group(0,-10,.8,gift())+group(28,-8,.55,gift())
 if kind=='fireplace':
  return rect(-60,-53,120,102,'#a66c50',GOLD,3)+path('M-39 48V-9Q0 -53 39 -9V48Z','#38272b',GOLD,3)+path('M-24 40Q-40 12 -9 -5Q-16 17 0 20Q20 -18 25 13Q40 38 0 43Z','#f8ae4b',RED,2)+rect(-68,-58,136,12,GOLD)+group(-40,-47,.4,ornament())+group(40,-47,.4,ornament())
 if kind=='horse':
  return path('M-65 48Q0 85 65 48M-55 45L-42 30M55 45L42 30','none',GOLD,7)+path('M-49 3Q-63 -20 -69 -5Q-72 20 -45 25L-35 42H-24L-20 12H24L35 42H46L39 4L30 -30L48 -43L38 -58L15 -46L4 -17Q-30 -29 -49 3Z','#c78b51',GOLD,2)+path('M-24 -13Q0 -30 18 -12L10 6H-22Z',RED,GOLD,3)+circ(34,-44,3,'#39271f')+path('M15 -46Q-5 -35 4 -17','none','#663d2b',6)
 if kind=='train':
  return rect(-65,-5,130,28,'#b27a3c',GOLD,3)+rect(-55,-42,42,40,GREEN,GOLD,3)+rect(-48,-35,25,22,'#ffd47d',GOLD)+rect(-12,-26,62,28,RED,GOLD,10)+rect(27,-49,12,25,GOLD)+''.join(circ(x,27,13,'#3b3330',GOLD)+circ(x,27,5,GOLD) for x in [-43,-9,31])
 if kind=='lantern':
  return path('M-32 -40L0 -66L32 -40Z',GOLD)+rect(-32,-40,64,83,'#bb8145',GOLD,4)+rect(-24,-30,48,64,'#ffcf78',GOLD,4)+path('M0 -30V34M-24 -30L24 34M24 -30L-24 34','none','#80552e',3)+path('M-8 25Q-20 8 0 -12Q20 8 8 25Z','#fff3b7')
 if kind=='skates':
  b=path('M-22 -43H10V-4Q42 0 37 22H-24Z',SNOW,GOLD,2)+path('M-20 25V34H32Q44 34 44 26','none','#c9e3e8',5)+path('M-14 -34L8 -24L-14 -14L8 -4','none',RED,2)
  return group(-24,0,.9,b,-17)+group(24,8,.9,b,15)
 if kind=='globe':
  return circ(0,-10,58,'#9bc5d2',GOLD)+group(0,20,.65,house())+path('M-47 22Q0 12 47 22Q0 55 -47 22Z',SNOW)+rect(-52,45,104,19,'#815137',GOLD,5)+path('M-42 -30Q-30 -55 -5 -57','none',SNOW,4)
 return group(-38,30,.9,gift())+group(35,30,.9,gift())+group(0,-10,.75,tree())+group(0,40,.65,ornament())

@register.simple_tag
def studio_face(cell):
 theme=cell.get('theme'); spec=THEMES.get(theme)
 if not spec: return ''
 dark,light,kind,shape=spec
 w,h=float(cell['width']),float(cell['height']); day=int(cell['day_number']); u=min(w,h)
 rng=Random(theme)
 a=rect(0,0,w,h,dark)
 # Layered color bands avoid global SVG identifiers entirely.
 for i in range(64):
  t=i/63
  color='#'+''.join(f'{round(int(dark[j:j+2],16)*(1-t)+int(light[j:j+2],16)*t):02x}' for j in (1,3,5))
  a+=rect(0,h*i/64,w,h/64+.15,color)
 for _ in range(int(w*h/u**2*35)):
  x,y=rng.uniform(5,w-5),rng.uniform(5,h-5); a+=star(x,y,rng.uniform(.008,.025)*u,SNOW if rng.random()<.7 else GOLD)
 # Repeat peripheral foliage in the extra space, never stretch the central artwork.
 for i in range(max(2,int(w/u*4))):
  x=(i+.5)*w/max(2,int(w/u*4)); a+=group(x,h*.96,u/230,tree())
 a+=path(f'M0 {h*.94}Q{w*.25} {h*.88} {w*.5} {h*.94}T{w} {h*.92}V{h}H0Z',SNOW)
 a+=group(w*.5,h*.55,u/190,scene(kind))
 # Decorative garland and warm lights across the actual width.
 a+=path(f'M0 {u*.045}Q{w*.25} {u*.20} {w*.5} {u*.045}T{w} {u*.045}','none',GREEN,u*.035)
 for i in range(max(5,int(w/u*10))):
  x=(i+.5)*w/max(5,int(w/u*10)); y=u*(.045+.075*abs(sin(2*pi*x/w))); a+=circ(x,y,u*.012,GOLD if i%2 else RED)
 if kind!='paper':
  a+=rect(u*.025,u*.025,w-u*.05,h-u*.05,'none',GOLD,u*.025)+rect(u*.045,u*.045,w-u*.09,h-u*.09,'none',SNOW,u*.015)
  for x in [u*.065,w-u*.065]:
   for y in [u*.065,h-u*.065]: a+=star(x,y,u*.028)
 # Number cartouche, independent of theme assignment and board geometry.
 shapes=['M-29 -20H29V20H-29Z','M0 -32L32 23H-32Z','M0 -28A28 28 0 1 0 0 28A28 28 0 1 0 0 -28Z','M-30 23V-5Q0 -43 30 -5V23Z','M-30 -22H30V5Q20 25 0 32Q-20 25 -30 5Z','M-33 0A33 24 0 1 0 33 0A33 24 0 1 0 -33 0Z','M-28 -17L0 -32L28 -17V17L0 32L-28 17Z','M0 -31L34 0L0 31L-34 0Z']
 d=shapes[shape]; badge=path(d,dark,GOLD,3)+group(0,0,.83,path(d,'none',SNOW,.8))
 badge+=f'<text class="studio-day-number" x="0" y="{6 if shape==1 else 2}" text-anchor="middle" dominant-baseline="central" font-family="Georgia,serif" font-size="31" font-weight="bold" fill="{SNOW}">{day}</text>'
 a+=group(w*.78 if w>=h else w*.5,h*.20,u/150,badge)
 return mark_safe(f'<svg xmlns="http://www.w3.org/2000/svg" class="studio-new-svg" viewBox="0 0 {w} {h}" role="img" aria-label="Case {day}">{a}</svg>')
