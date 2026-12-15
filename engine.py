"""Local OCR for code and Russian prose, with optional syntax warnings."""
import io, string, re
import os
import statistics
import subprocess
import sys
from PIL import Image, ImageOps

def prepare(im, scale=1):
    g = im.convert('L')
    if g.width*g.height > 10000000:
        raise ValueError('Selection too large')
    bg = g.resize((1,1)).getpixel((0,0))
    if bg < 128:
        g = ImageOps.invert(g)
        bg = 255-bg
    if scale != 1:
        g = g.resize((g.width*scale,g.height*scale), Image.Resampling.LANCZOS)
    limit = bg - 54
    g = g.point(lambda v: 255 if v >= limit else 0)
    # Remove full-height editor rules, never replace punctuation.
    pix = g.load()
    if g.height > 80:
        for x in range(g.width):
            if all(pix[x,y]==0 for y in range(3,g.height-3,3)):
                g.paste(255,(x,0,x+1,g.height))
    return ImageOps.expand(g,12,255)

def tess(im, fmt='tsv', lang='eng'):
    letters = ''.join(map(chr,range(1040,1104)))+'ёЁ' if 'rus' in lang else ''
    data = io.BytesIO()
    im.save(data,'PNG')
    return subprocess.run(['tesseract','stdin','stdout','-l',lang,'--psm','6','-c','tessedit_char_whitelist='+string.printable[:95]+' '+letters,fmt],
        input=data.getvalue(),stdout=subprocess.PIPE,check=True,timeout=10,
        env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout.decode().rstrip('\n')

def parse(tsv):
    lines = {}
    for row in tsv.splitlines():
        p = row.split('\t',11)
        if len(p)==12 and p[0]=='5' and p[11]:
            lines.setdefault(tuple(p[1:5]),[]).append((*map(int,p[6:10]),p[11]))
    return list(lines.values())

def layout(lines, image=None):
    if not lines:
        return ''
    words = [w for line in lines for w in line]
    widths = sorted(((len(s),w/(len(s)-0.32)) for x,y,w,h,s in words
                     if len(s)>=3), reverse=True)
    pitch = statistics.median([v for n,v in widths if n>=widths[0][0]*0.55]) if widths else max(1,statistics.median(w/len(s) for x,y,w,h,s in words))
    if image is not None and widths and widths[0][0]>=8:
        for line in lines:
            for j,(x,y,w,h,s) in enumerate(line):
                if not s.endswith('_') or s.endswith('__') or abs(w/pitch-len(s)-1)>.25:
                    continue
                # Check the ink spans two cells on the baseline, independently of syntax.
                span=round(1.82*pitch)
                if any(all(image.getpixel((u,v))==0 for u in range(x+w-span,x+w))
                       for v in range(y+int(.78*h),y+h)):
                    line[j]=(x,y,w,h,s+'_')
    def left(word):
        x,y,w,h,s = word
        return x+max(-.22*pitch,min(.22*pitch,(w-pitch*len(s))/2))
    origin = min(left(line[0]) for line in lines)
    tops = [min(w[1] for w in line) for line in lines]
    gaps = sorted(b-a for a,b in zip(tops,tops[1:]) if b>a)
    step = statistics.median(gaps[:len(gaps)//2+1]) if len(gaps)>=2 else None
    if len(gaps)==2 and gaps[1]>=1.8*gaps[0]:
        step=gaps[0]
    result = []
    for i,line in enumerate(lines):
        if i and step:
            result.extend(['']*min(30,round((tops[i]-tops[i-1])/step)-1))
        out = ''
        for j,word in enumerate(line):
            gap = left(word)-origin if not j else left(word)-left(line[j-1])-pitch*len(line[j-1][-1])
            out += ' '*max(0,min(1000,round(gap/pitch)))+word[-1]
        result.append(out)
    return '\n'.join(result)

def dense(im, threshold):
    g=im.convert('L')
    if g.resize((1,1)).getpixel((0,0)) < 128:
        g=ImageOps.invert(g)
    g=g.resize((3*g.width,3*g.height),Image.Resampling.LANCZOS)
    return ImageOps.expand(g.point(lambda v:255 if v>=255-threshold else 0),12,255)

def leading_marks(lines,g):
    for line in lines:
        x,y,w,h,t=line[0]
        if t.startswith('-') and len(t)>3:
            # A dot is low and narrow, a minus is near the middle.
            pitch=w/len(t)
            ink=ImageOps.invert(g.crop((x,y,x+round(.6*pitch),y+h))).getbbox()
            if ink and ink[1]>.5*h and ink[2]<.51*pitch and ink[3]-ink[1]<.35*h:
                line[0]=(x,y,w,h,'.'+t[1:])

        # Split dot followed by OCR capital L. Monospace lowercase l
        # can have an upper-left flag projecting past the vertical stem.
        if line[0][-1]=='.' and len(line)>1:
            x,y,w,h,t=line[1]
            if t.startswith('L') and len(t)>3:
                pitch=w/len(t)
                cell=ImageOps.invert(g.crop((x,y,x+round(.85*pitch),y+h)))
                top=cell.crop((0,0,cell.width,round(.23*h))).getbbox()
                mid=cell.crop((0,round(.32*h),cell.width,round(.58*h))).getbbox()
                if top and mid and mid[0]-top[0]>.2*pitch and top[2]-top[0]>.38*pitch:
                    line[1]=(x,y,w,h,'l'+t[1:])

def marks(lines,g):
    for line in lines:
        for i,(x,y,w,h,t) in enumerate(line):
            if t==');':
                right=ImageOps.invert(g.crop((x+w//2,y,x+w,y+h))).getbbox()
                if right and right[1]>.55*h:
                    line[i]=(x,y,w,h,'),')
            if t.startswith('L') and len(t)>5 and t[1].islower():
                cell=ImageOps.invert(g.crop((x,y,x+round(.85*w/len(t)),y+h)))
                top=cell.crop((0,0,cell.width,round(.23*h))).getbbox()
                mid=cell.crop((0,round(.32*h),cell.width,round(.58*h))).getbbox()
                if top and mid and mid[0]-top[0]>.2*w/len(t):
                    line[i]=(x,y,w,h,'l'+t[1:])
            if 't' in t and len(t)>12:
                # A lowercase i has a detached dot. Confirm with a second threshold.
                for j,c in enumerate(t):
                    if c!='t' or not j: continue
                    a=x+round((j+.2)*w/len(t))
                    b=x+round((j+.8)*w/len(t))
                    patch=ImageOps.invert(g.crop((a,y,b,y+round(h*.4))))
                    ink=[patch.crop((0,k,b-a,k+1)).getbbox() is not None for k in range(patch.height)]
                    if '101' in re.sub('0+','0',''.join(str(int(v)) for v in ink)):
                        yield (line,i,j)

def prose(im,g):
    data=io.BytesIO()
    g.save(data,'PNG')
    out=subprocess.check_output(['tesseract','stdin','stdout','-l','rus+eng','--psm','6'],
        input=data.getvalue(),timeout=10,env=dict(os.environ,OMP_THREAD_LIMIT='1')).decode()
    rows=[s for s in out.splitlines() if s.strip()]
    if not rows or len(re.findall('[а-яА-Я]',out))<60: return None
    # Compare mixed-script hyphenated words with a lower threshold.
    low=dense(im,74)
    data=io.BytesIO()
    low.save(data,'PNG')
    alt=subprocess.check_output(['tesseract','stdin','stdout','-l','rus+eng','--psm','6'],
        input=data.getvalue(),timeout=10,env=dict(os.environ,OMP_THREAD_LIMIT='1')).decode()
    other=[s for s in alt.splitlines() if s.strip()]
    if len(other)==len(rows):
        for i,s in enumerate(rows):
            words=s.split()
            options=other[i].split()
            if len(words)==len(options):
                for j,(a,b) in enumerate(zip(words,options)):
                    if re.fullmatch('[a-zA-Z]+-[a-zA-Z]+[.,]?',a) and re.fullmatch('[^-]+-[а-яё]+[.,]?',b) and len(a)==len(b):
                        words[j]=a.split('-')[0]+'-'+b.split('-')[1]
                rows[i]=' '.join(words)
    # Detect a separate final band of six narrow quote strokes.
    if '"""' in rows[0] and '"""' not in rows[-1]:
        inv=ImageOps.invert(g)
        box=inv.getbbox()
        if box:
            x,y,r,b=box
            tail=inv.crop((x,b-17,r,b))
            spans=re.findall('1+',''.join('1' if tail.crop((u,0,u+1,17)).getbbox() else '0' for u in range(min(110,tail.width))))
            if len(spans)==6 and tail.getbbox()[2]<100 and not inv.crop((x,b-24,r,b-17)).getbbox():
                rows.append('"""')
    return '\n'.join(rows)

def gutter(im,lines):
    # Repeated, narrow line-number labels separated by a wide gap.
    if len(lines)<7: return None
    starts=[l[0] for l in lines if l[0][0]<65 and l[0][2]<55 and len(l[0][-1])<=2 and (len(l)==1 or l[1][0]-l[0][0]-l[0][2]>42)]
    if len(starts)<.75*len(lines) or sum(t.isdigit() for *_,t in starts)<4: return None
    edge=max(x+w for x,y,w,h,t in starts)
    clean=im.copy()
    clean.paste(im.getpixel((im.width-1,0)),(0,0,round((edge+12)/3),im.height))
    g=dense(clean,80)
    lines=parse(tess(g))
    alt=parse(tess(dense(clean,84)))
    for group in (lines,alt):
        for row in group:
            if len(row)>1 and row[0][-1]=='|' and row[0][2]*12<row[0][3]:
                row.pop(0)
    output=[]
    removed=0
    for j,line in enumerate(lines):
        if [a[-1] for a in line]==['Run','Service'] and max(a[3] for a in line)<34 and not any(abs(y-line[0][1])<20 for _,y,_,_,_ in starts):
            removed+=1
            continue
        if len(alt)==len(lines) and len(line)==len(alt[j])==1 and line[0][-1].endswith(':') and line[0][-1].replace('q','g')==alt[j][0][-1]:
            x,y,w,h,t=line[0]
            if 'q' in t:
                pitch=w/(len(t)-.35)
                a=round(x+pitch*t.index('q'))
                # A curved descender reaches left of the upright.
                desc=ImageOps.invert(g.crop((a,y+h-5,a+round(pitch),y+h))).getbbox()
                if desc and desc[0]<pitch*.35 and desc[2]-desc[0]>pitch*.35:
                    line=alt[j]
        for k in range(len(line)-1):
            x,y,w,h,t=line[k]
            nx=line[k+1][0]
            if t.isupper() and line[k+1][-1].isupper() and 8<=nx-x-25*len(t)<=45:
                a=nx-27
                if any(sum(g.getpixel((u,v))==0 for u in range(a,nx))>=18 for v in range(y+29,min(y+45,g.height))):
                    line[k]=(x,y,nx-x,h,t+'_')
        if removed:
            line=[(x,y-removed*72,w,h,t) for x,y,w,h,t in line]
        output.append(line)
    return layout(output,g)

def bands(im):
    """Independent row segmentation, in original screen coordinates."""
    gray=im.convert('L')
    if gray.resize((1,1)).getpixel((0,0))>128:
        gray=ImageOps.invert(gray)
    ink=gray.point(lambda p:255 if p>105 else 0)
    from PIL import ImageChops
    ink=ImageChops.multiply(ink,ImageChops.offset(ink,3,0))
    return [m.span() for m in re.finditer('1+(?:0{1,2}1+)*',''.join(map(str,ink.getprojection()[1])))]

def filter_hints(im,lines):
    # Require repeated orange diagnostics, a large gap and a code prefix.
    candidates=[]
    rgb=im.convert('RGB')
    for row in lines:
        for i in range(1,len(row)-3):
            x,y,w,h,t=row[i]
            prior=row[i-1]
            if x-prior[0]-prior[2]<2.5*h or t!='Use': continue
            prefix=' '.join(z[-1] for z in row[:i])
            tail=' '.join(z[-1] for z in row[i:])
            if '#' in prefix or '=' not in prefix or 'annotations' not in tail or 'Convert' not in tail: continue
            if any(prefix.count(q)%2 for q in ["'",'"']): continue
            region=rgb.crop(((x-12)//3,(y-12)//3,(x+w-12)//3,(y+h-12)//3))
            bright=[(r,g,b) for r,g,b in getattr(region,'get_flattened_data',region.getdata)() if r>155]
            if bright and sum(r>g+25 and g>b+20 for r,g,b in bright)>.65*len(bright):
                candidates.append((row,i))
                break
    if len(candidates)>=2:
        for row,i in candidates: del row[i:]

def recover_rows(im,g,lines,spans):
    tops=[min(w[1] for w in row) for row in lines]
    steps=[b-a for a,b in zip(tops,tops[1:]) if b>a]
    if len(steps)<3: return
    step=statistics.median(steps)
    widths=[w/(len(t)-.32) for row in lines for x,y,w,h,t in row if len(t)>=9]
    if not widths: return
    pitch=statistics.median(widths)
    # Retry only geometrically inconsistent tokens. Require agreement
    # at two different thresholds and the same surrounding text.
    retries=0
    for row in lines:
        if retries>=3: break
        raw=''.join(w[-1] for w in row)
        if not any(len(t)>=9 and 'L' in t and len(t)-w/pitch>.94 for x,y,w,h,t in row): continue
        top=min(w[1] for w in row)
        cut=im.crop((0,max(0,round((top-12-.17*step)/3)),im.width,min(im.height,round((top-12+.79*step)/3))))
        retries+=1
        results=[parse(tess(dense(cut,q))) for q in (85,90)]
        if any(len(r)!=1 for r in results): continue
        a,b=[''.join(w[-1] for w in r[0]) for r in results]
        if a==b and a[:5]==raw[:5] and a[-4:]==raw[-4:] and abs(len(a)-len(raw))==1 and all(b[0]-a[0]-a[2]<.8*pitch for a,b in zip(row,row[1:])):
            x,y,w,h,_=row[0]
            row[:]=[(x,y,row[-1][0]+row[-1][2]-x,h,a)]
    # Only insert triple double quotes if six individual strokes are visible.
    extra=[]
    for lo,hi in spans:
        if not 2<=hi-lo<step*.105: continue
        top=lo*3+12
        if min(abs(y-top) for y in tops)<step*.52: continue
        r=ImageOps.invert(g.crop((0,top-4,g.width,hi*3+16)))
        strokes=[m.span() for m in re.finditer('1+',''.join(map(str,r.getprojection()[0]))) if m.end()-m.start()>.13*pitch]
        if len(strokes)!=6: continue
        centers=[(a+b)/2 for a,b in strokes]
        if not all(.25*pitch<centers[i+1]-centers[i]<.59*pitch for i in (0,2,4)): continue
        if not all(.85*pitch<centers[i+2]-centers[i]<1.15*pitch for i in range(4)): continue
        x=strokes[0][0]
        if not any(abs(row[0][0]-x)<.35*pitch and row[0][-1].startswith('"""') for row in lines): continue
        extra.append([(x,top,strokes[-1][1]-x,(hi-lo)*3,'"""')])
    lines.extend(extra)
    lines.sort(key=lambda row:row[0][1])

def warning(text):
    import ast
    if not re.search(r'(?m)^\s*(?:async +def |def |class |from \S+ import |import |@\w+|\w+\s*=)',text):
        return ''
    try:
        ast.parse(text)
    except SyntaxError as exc:
        return f'Строка {exc.lineno}. Проверьте синтаксис Python или границу выделения.'
    except (ValueError,RecursionError):
        return 'Не удалось проверить синтаксис Python.'
    return ''

def russian_text(im, initial):
    """Retry prose without the code alphabet or monospaced layout assumptions."""
    if re.search(r'(?m)^\s*(?:class |def |async |import |from |@|#|\w+\s*=|[{}])', initial):
        return None
    data = io.BytesIO()
    im.convert('RGB').save(data, 'PNG')
    try:
        raw = subprocess.run(
            ['tesseract', 'stdin', 'stdout', '-l', 'rus+eng', '--psm', '6', 'tsv'],
            input=data.getvalue(), stdout=subprocess.PIPE, check=True, timeout=10,
            env=dict(os.environ, OMP_THREAD_LIMIT='1')
        ).stdout.decode()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    rows = parse(raw)
    words = [word[-1] for row in rows for word in row]
    text = ' '.join(words)
    count = len(re.findall('[А-Яа-яЁё]', text))
    if count < 4 or count < .55 * sum(c.isalpha() for c in text):
        return None
    if re.search(r'(?m)^\s*(?:def |class |import |from |@|#)|[{}=]', '\n'.join(' '.join(t[-1] for t in row) for row in rows)):
        return None

    # A bullet must recur at the same margin and be small and filled.
    gray = im.convert('L')
    markers = []
    for i, row in enumerate(rows):
        x, y, w, h, char = row[0]
        if (len(row) < 2 or len(char) != 1 or char not in '+©®•еe*'
                or abs(w-h)>1 or h > .65*statistics.median(t[3] for t in row[1:])):
            continue
        patch = gray.crop((x,y,x+w,y+h))
        bg = gray.getpixel((max(0,x-2),y))
        if sum(n for v,n in enumerate(patch.histogram()) if abs(v-bg)>65) >= .58*w*h:
            markers.append((i,x))
    bullets = {i for i,x in markers if sum(abs(x-z)<=2 for _,z in markers)>=2}
    result = []
    for i,row in enumerate(rows):
        tokens = [w[-1] for w in row]
        if i in bullets:
            tokens[0] = '•'
        if i and i not in bullets and row[0][1] - rows[i-1][0][1] > 2.8*max(t[3] for t in row):
            result.append('')
        result.append(' '.join(tokens))
    return '\n'.join(result)


def recognize(im, scale=2):
    initial = recognize_code(im, scale)
    if re.search('[А-Яа-яЁё]', initial):
        return initial
    return russian_text(im, initial) or initial


def lower_ell(g, x, y, pitch):
    """Check for a left flag and a right-only foot on a vertical stem."""
    p = round(pitch)
    cell = ImageOps.invert(g.crop((x, y, x+p, y+round(1.55*p))))
    def bounds(start, end):
        return cell.crop((0, round(start*p), p, round(end*p))).getbbox()
    top, mid, foot = bounds(0,.35), bounds(.43,1), bounds(1.15,1.52)
    return bool(top and mid and foot and mid[2]-mid[0]<.35*p
                and mid[0]-top[0]>.18*p and foot[2]-mid[2]>.18*p
                and foot[0]>=mid[0]-.06*p and top[2]<=mid[2]+.1*p)


def code_details(base, lines, g):
    indexes = [i for i,s in enumerate(base) if s.strip()]
    if len(indexes)!=len(lines):
        return
    widths = [w/(len(t)-.32) for line in lines for x,y,w,h,t in line if len(t)>=10]
    if not widths:
        return
    pitch = statistics.median(widths)
    for i,line in zip(indexes,lines):
        s = base[i].lstrip()
        pad = base[i][:-len(s)]
        x,y,w,h,t = line[0]
        if len(line)>1 and t=='.' and max(w,h)<.2*pitch and y>line[1][1]+line[1][3]:
            x,y,w,h,t = line[1]
            pad = ' '*round((x-line[0][0])/pitch)
            s = s[1:].lstrip()
        origin = x+max(-.22*pitch,min(.22*pitch,(w-pitch*len(t))/2))
        top = min(a[1] for a in line)
        def pos(j):
            return round(origin+j*pitch)
        for match in re.finditer(r'[1lLIU][1lLI](?=[a-z])',s):
            j=match.start()
            if any(all(lower_ell(g,pos(k)+delta,top,pitch) for k in (j,j+1)) for delta in (0,-2,2,4)):
                s=s[:j]+'ll'+s[j+2:]
        for match in re.finditer(r'(?<=\w) (?=\w)',s):
            j=match.start()
            region=ImageOps.invert(g.crop((pos(j),top,pos(j+1),top+round(1.95*pitch))))
            ink=region.getbbox()
            if ink and ink[1]>1.47*pitch and ink[2]-ink[0]>.76*pitch and ink[3]-ink[1]<.32*pitch:
                s=s[:j]+'_'+s[j+1:]
        # Confirm a one-cell gap when a bracketed value has a separate box.
        for a,b in zip(line,line[1:]):
            if a[-1].endswith(':') and b[-1].startswith('[') and .8*pitch<b[0]-a[0]-a[2]<1.75*pitch:
                s=s.replace(a[-1]+'  [',a[-1]+' [',1)
        for literal in re.finditer(r'"([^"\\\n]{5,100})"',s):
            payload=literal[1]
            if ' ' not in payload or not re.search(r'[a-z][A-Z]|[0-9][A-Za-z]|[A-Za-z][0-9]',payload):
                continue
            start,end=literal.span(1)
            patch=g.crop((pos(start),top-7,pos(end),top+round(pitch*1.9)))
            data=io.BytesIO()
            ImageOps.expand(patch,15,255).save(data,'PNG')
            try:
                value=subprocess.check_output(
                    ['tesseract','stdin','stdout','--psm','7','-l','rus+eng'],
                    input=data.getvalue(),timeout=4,env=dict(os.environ,OMP_THREAD_LIMIT='1')
                ).decode().strip()
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
                continue
            if len(value)==len(payload) and re.fullmatch(r'[А-ЯЁа-яё]+(?: [А-ЯЁа-яё]+)+[!?.]?',value):
                s=s[:start]+value+s[end:]
        base[i]=pad+s


def recognize_code(im, scale=2):
    if im.width*im.height>2000000 or im.height<100 or scale!=2:
        g=prepare(im,scale)
        return layout(parse(tess(g)),g)
    spans=bands(im)
    g=dense(im,80)
    lines=parse(tess(g))
    heights=[max(w[3] for w in line) for line in lines]
    if not heights or statistics.median(heights)>55 or len(lines)<6:
        g=prepare(im,scale)
        return layout(parse(tess(g)),g)
    numbered=gutter(im,lines)
    if numbered is not None: return numbered
    filter_hints(im,lines)
    recover_rows(im,g,lines,spans)
    leading_marks(lines,g)
    checks=list(marks(lines,g))
    if checks:
        other=parse(tess(dense(im,78)))
        for line,i,j in checks:
            x,y,w,h,t=line[i]
            candidate=t[:j]+'i'+t[j+1:]
            if any(abs(a-x)<8 and abs(b-y)<8 and z==candidate for row in other for a,b,_,_,z in row):
                line[i]=(x,y,w,h,candidate)
    base=layout(lines,g).split(chr(10))
    if base and '"""' in base[0] and len(base)>=5 and sum(len(s)>40 for s in base)>=4:
        mixed=prose(im,g)
        if mixed: return mixed
    if any(re.search(r'[0-9]{3,}',s) for s in base):
        alt=dense(im,88)
        rows=layout(parse(tess(alt)),alt).split(chr(10))
        if len(rows)==len(base):
            for i,s in enumerate(base):
                if re.search(r'[0-9]{3,}',s) and len(rows[i])==len(s):
                    base[i]=rows[i]
    if any(re.search(r'"[^"]+ [^"]+"',s) or '"""' in s for s in base):
        alt=dense(im,82)
        try:
            rows=layout(parse(tess(alt,lang='eng+rus')),alt).split(chr(10))
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            rows=[]
        if len(rows)==len(base):
            for i,s in enumerate(rows):
                if re.search(r'[А-Яа-яЁё]{2,} [А-Яа-яЁё]{2,}',s) and '"' in base[i]:
                    # Replace only a quoted span with matching boundaries.
                    a,b=s.find('"'),s.rfind('"')
                    if a>=0 and b>a and base[i].startswith(s[:a+1]) and base[i].endswith(s[b:]) and s.count('"') in (2,6):
                        base[i]=s
    code_details(base,lines,g)
    return chr(10).join(base)

if __name__ == '__main__':
    with Image.open(sys.argv[1] if len(sys.argv)>1 else sys.stdin.buffer) as im:
        text=recognize(im)
        sys.stdout.write(text)
        if len(sys.argv)==1 and (msg:=warning(text)):
            try:
                subprocess.run(['/usr/bin/notify-send','-u','normal','CodeSnap • проверка',msg],
                    timeout=1,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except (OSError,subprocess.TimeoutExpired):
                pass
