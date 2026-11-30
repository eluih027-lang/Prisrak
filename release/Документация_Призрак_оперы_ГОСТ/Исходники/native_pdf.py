"""Native macOS PDF writing, text layout and QA rendering without dependencies."""
import ctypes as C
from pathlib import Path

P=C.c_void_p;D=C.c_double;L=C.c_long;Z=C.c_size_t
class Point(C.Structure):_fields_=[('x',D),('y',D)]
class Size(C.Structure):_fields_=[('width',D),('height',D)]
class Rect(C.Structure):_fields_=[('origin',Point),('size',Size)]
class Range(C.Structure):_fields_=[('location',L),('length',L)]
class Transform(C.Structure):_fields_=[('a',D),('b',D),('c',D),('d',D),('tx',D),('ty',D)]

def framework(name):return C.CDLL('/System/Library/Frameworks/'+name+'.framework/'+name)
CF=framework('CoreFoundation');CG=framework('CoreGraphics');CT=framework('CoreText');IO=framework('ImageIO')
def f(lib,name,ret,args):
 fn=getattr(lib,name);fn.restype=ret;fn.argtypes=args;return fn
cs=f(CF,'CFStringCreateWithCString',P,[P,C.c_char_p,C.c_uint32])
release=f(CF,'CFRelease',None,[P])
url_create=f(CF,'CFURLCreateWithFileSystemPath',P,[P,P,L,C.c_bool])
dict_create=f(CF,'CFDictionaryCreate',P,[P,P,P,L,P,P])
attr_create=f(CF,'CFAttributedStringCreate',P,[P,P,P])
font_create=f(CT,'CTFontCreateWithName',P,[P,D,P])
line_create=f(CT,'CTLineCreateWithAttributedString',P,[P])
line_width=f(CT,'CTLineGetTypographicBounds',D,[P,P,P,P])
line_draw=f(CT,'CTLineDraw',None,[P,P])
typesetter_create=f(CT,'CTTypesetterCreateWithAttributedString',P,[P])
suggest=f(CT,'CTTypesetterSuggestLineBreak',L,[P,L,D])
line_range=f(CT,'CTTypesetterCreateLine',P,[P,Range])
justify=f(CT,'CTLineCreateJustifiedLine',P,[P,D,D])
pdf_create=f(CG,'CGPDFContextCreateWithURL',P,[P,C.POINTER(Rect),P])
begin_page=f(CG,'CGPDFContextBeginPage',None,[P,P]);end_page=f(CG,'CGPDFContextEndPage',None,[P])
close_pdf=f(CG,'CGPDFContextClose',None,[P]);ctx_release=f(CG,'CGContextRelease',None,[P])
text_pos=f(CG,'CGContextSetTextPosition',None,[P,D,D]);text_matrix=f(CG,'CGContextSetTextMatrix',None,[P,Transform])
set_fill=f(CG,'CGContextSetRGBFillColor',None,[P,D,D,D,D]);set_stroke=f(CG,'CGContextSetRGBStrokeColor',None,[P,D,D,D,D]);set_width=f(CG,'CGContextSetLineWidth',None,[P,D])
rect_stroke=f(CG,'CGContextStrokeRect',None,[P,Rect]);rect_fill=f(CG,'CGContextFillRect',None,[P,Rect])
move_to=f(CG,'CGContextMoveToPoint',None,[P,D,D]);line_to=f(CG,'CGContextAddLineToPoint',None,[P,D,D]);stroke=f(CG,'CGContextStrokePath',None,[P])
save=f(CG,'CGContextSaveGState',None,[P]);restore=f(CG,'CGContextRestoreGState',None,[P]);translate=f(CG,'CGContextTranslateCTM',None,[P,D,D]);rotate=f(CG,'CGContextRotateCTM',None,[P,D]);scale=f(CG,'CGContextScaleCTM',None,[P,D,D])

MM=72/25.4;W=210*MM;H=297*MM
FONTS={};ATTRS={}
def string(s):return cs(None,s.encode('utf-8'),0x08000100)
def url(path):
 s=string(str(Path(path).resolve()));u=url_create(None,s,0,False);release(s);return u

def attrs(size=14,bold=False):
 key=(size,bold)
 if key not in ATTRS:
  name=string('TimesNewRomanPS-BoldMT' if bold else 'TimesNewRomanPSMT');font=font_create(name,size,None);release(name)
  k=C.c_void_p.in_dll(CT,'kCTFontAttributeName').value
  keys=(P*1)(k);values=(P*1)(font)
  kc=C.addressof(C.c_byte.in_dll(CF,'kCFTypeDictionaryKeyCallBacks'));vc=C.addressof(C.c_byte.in_dll(CF,'kCFTypeDictionaryValueCallBacks'))
  ATTRS[key]=dict_create(None,keys,values,1,kc,vc);FONTS[key]=font
 return ATTRS[key]

def attributed(text,size=14,bold=False):
 s=string(text);a=attr_create(None,s,attrs(size,bold));release(s);return a

def measure(text,size=14,bold=False):
 a=attributed(text,size,bold);line=line_create(a);width=line_width(line,None,None,None);release(line);release(a);return width

def wrap(text,width,size=14,bold=False,indent=0):
 if not text:return ['']
 a=attributed(text,size,bold);ts=typesetter_create(a);out=[];pos=0
 while pos<len(text):
  length=suggest(ts,pos,width-(indent if not out else 0))
  if length<=0:raise ValueError('Cannot wrap '+text[:80])
  out.append(text[pos:pos+length].rstrip());pos+=length
 release(ts);release(a);return out

class PDF:
 def __init__(self,path):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);u=url(self.path);rect=Rect(Point(0,0),Size(W,H));self.ctx=pdf_create(u,C.byref(rect),None);release(u)
  if not self.ctx:raise RuntimeError('PDF creation failed')
  self.pages=0;self.text_log=[]
 def begin(self):
  begin_page(self.ctx,None);self.pages+=1;text_matrix(self.ctx,Transform(1,0,0,1,0,0));set_fill(self.ctx,0,0,0,1);set_stroke(self.ctx,0,0,0,1);set_width(self.ctx,.5)
 def end(self):end_page(self.ctx)
 def close(self):close_pdf(self.ctx);ctx_release(self.ctx)
 def text(self,text,x,y,size=14,bold=False,align='left',width=None,justified=False):
  a=attributed(text,size,bold);line=line_create(a)
  if justified and width:
   j=justify(line,1,width)
   if j:release(line);line=j
  length=line_width(line,None,None,None)
  if align=='center':x-=length/2
  elif align=='right':x-=length
  text_pos(self.ctx,x,y);line_draw(line,self.ctx);self.text_log.append((self.pages,text,x,y,length,size));release(line);release(a)
 def line(self,x1,y1,x2,y2):move_to(self.ctx,x1,y1);line_to(self.ctx,x2,y2);stroke(self.ctx)
 def rect(self,x,y,w,h,fill=False):
  r=Rect(Point(x,y),Size(w,h));(rect_fill if fill else rect_stroke)(self.ctx,r)

def render(path,out_dir,scale_factor=1.2):
 doc_open=f(CG,'CGPDFDocumentCreateWithURL',P,[P]);count=f(CG,'CGPDFDocumentGetNumberOfPages',Z,[P]);get_page=f(CG,'CGPDFDocumentGetPage',P,[P,Z]);doc_release=f(CG,'CGPDFDocumentRelease',None,[P])
 colorspace_create=f(CG,'CGColorSpaceCreateDeviceRGB',P,[]);colorspace_release=f(CG,'CGColorSpaceRelease',None,[P])
 bitmap_create=f(CG,'CGBitmapContextCreate',P,[P,Z,Z,Z,Z,P,C.c_uint32]);bitmap_image=f(CG,'CGBitmapContextCreateImage',P,[P]);draw=f(CG,'CGContextDrawPDFPage',None,[P,P]);image_release=f(CG,'CGImageRelease',None,[P])
 destination=f(IO,'CGImageDestinationCreateWithURL',P,[P,P,Z,P]);add=f(IO,'CGImageDestinationAddImage',None,[P,P,P]);finish=f(IO,'CGImageDestinationFinalize',C.c_bool,[P])
 u=url(path);doc=doc_open(u);release(u)
 if not doc:raise RuntimeError('Cannot read generated PDF')
 out_dir=Path(out_dir);out_dir.mkdir(parents=True,exist_ok=True);paths=[]
 for i in range(1,count(doc)+1):
  w=int(W*scale_factor);h=int(H*scale_factor);space=colorspace_create();ctx=bitmap_create(None,w,h,8,w*4,space,1);colorspace_release(space);set_fill(ctx,1,1,1,1);rect_fill(ctx,Rect(Point(0,0),Size(w,h)));scale(ctx,scale_factor,scale_factor);draw(ctx,get_page(doc,i));image=bitmap_image(ctx)
  path=out_dir/f'page-{i:02d}.png';u=url(path);typ=string('public.png');dest=destination(u,typ,1,None);add(dest,image,None);assert finish(dest);release(dest);release(typ);release(u);image_release(image);ctx_release(ctx);paths.append(str(path))
 doc_release(doc);return paths

if __name__=='__main__':
 import sys
 if len(sys.argv)==3:print(render(sys.argv[1],sys.argv[2]))

def contact_sheet(paths,target,cols=2,rows=2):
 source_create=f(IO,'CGImageSourceCreateWithURL',P,[P,P]);source_image=f(IO,'CGImageSourceCreateImageAtIndex',P,[P,Z,P]);draw_image=f(CG,'CGContextDrawImage',None,[P,Rect,P])
 space_create=f(CG,'CGColorSpaceCreateDeviceRGB',P,[]);space_release=f(CG,'CGColorSpaceRelease',None,[P]);bitmap_create=f(CG,'CGBitmapContextCreate',P,[P,Z,Z,Z,Z,P,C.c_uint32]);bitmap_image=f(CG,'CGBitmapContextCreateImage',P,[P]);image_release=f(CG,'CGImageRelease',None,[P]);destination=f(IO,'CGImageDestinationCreateWithURL',P,[P,P,Z,P]);add=f(IO,'CGImageDestinationAddImage',None,[P,P,P]);finish=f(IO,'CGImageDestinationFinalize',C.c_bool,[P])
 cellw=596;cellh=842;width=cols*cellw;height=rows*cellh;space=space_create();ctx=bitmap_create(None,width,height,8,width*4,space,1);space_release(space);set_fill(ctx,.85,.85,.85,1);rect_fill(ctx,Rect(Point(0,0),Size(width,height)))
 for i,path in enumerate(paths):
  u=url(path);source=source_create(u,None);image=source_image(source,0,None);release(source);release(u);draw_image(ctx,Rect(Point((i%cols)*cellw,height-(i//cols+1)*cellh),Size(cellw,cellh)),image);image_release(image)
 image=bitmap_image(ctx);u=url(target);typ=string('public.png');dest=destination(u,typ,1,None);add(dest,image,None);assert finish(dest);release(dest);release(typ);release(u);image_release(image);ctx_release(ctx)
 return str(target)
