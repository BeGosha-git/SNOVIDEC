"""Exercise the offline atlas in a real local Chrome session. Requires Python 3.10+ and Chrome."""
import argparse
import base64
from collections import Counter
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import url2pathname

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'validation/browser.json'
STREETS={'A':'A_salt','B':'B_lantern','C':'C_glass'}
CLOSE={'A':'01','B':'02','C':'04'}
OLD='visual_trials/index.html';MATRIX='visual_trials/looks/index.html'
def JSON_JS(value):
    return json.dumps(value,ensure_ascii=False)

def require(value,label):
    if not value:raise AssertionError(label)

def relative_asset(url):
    u=urlsplit(url)
    if u.scheme!='file':return u.scheme+'://'+u.netloc
    full=Path(url2pathname(u.path)).resolve()
    return full.relative_to(ROOT).as_posix() if full.is_relative_to(ROOT) else full.name

def find_chrome(option):
    known=[option,os.environ.get('CHROME_PATH'),shutil.which('google-chrome'),shutil.which('chromium'),shutil.which('chrome')]
    for base in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA'):
        if os.environ.get(base):known.append(Path(os.environ[base])/'Google/Chrome/Application/chrome.exe')
    known.append('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    for candidate in known:
        if candidate and Path(candidate).is_file():return str(candidate)
    raise FileNotFoundError('Set --chrome or CHROME_PATH to the installed Chrome executable.')

def endpoint(port,path):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
    try:c.request('GET',path);return json.loads(c.getresponse().read())
    finally:c.close()

class CDP:
    """Small localhost-only RFC 6455 transport; records events even while the page is decoding."""
    def __init__(self,url):
        u=urlsplit(url)
        require(u.scheme=='ws' and u.hostname in ('127.0.0.1','localhost'),'CDP must stay on loopback')
        self.s=socket.create_connection((u.hostname,u.port),timeout=25);self.stream=self.s.makefile('rb')
        key=base64.b64encode(os.urandom(16)).decode()
        request=(f'GET {u.path} HTTP/1.1\r\nHost: {u.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                 f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n')
        self.s.sendall(request.encode('ascii'));require(b' 101 ' in self.stream.readline(),'WebSocket upgrade')
        headers={}
        while True:
            line=self.stream.readline()
            if line in (b'\r\n',b'\n',b''):break
            k,val=line.decode('latin1').split(':',1);headers[k.strip().lower()]=val.strip()
        expected=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
        require(headers.get('sec-websocket-accept')==expected,'handshake digest')
        self.serial=0;self.schemes=Counter();self.external=set();self.requests={};self.failures=[];self.exceptions=[]
    def send(self,opcode,data):
        n=len(data);mask=os.urandom(4)
        length=bytes([0x80|n]) if n<126 else b'\xfe'+struct.pack('!H',n) if n<=65535 else b'\xff'+struct.pack('!Q',n)
        self.s.sendall(bytes([0x80|opcode])+length+mask+bytes(v^mask[i%4] for i,v in enumerate(data)))
    def read(self,n):
        b=self.stream.read(n)
        if len(b)!=n:raise EOFError('Chrome disconnected')
        return b
    def message(self):
        pieces=[]
        while True:
            a,b=self.read(2);code=a&15;length=b&127
            if length==126:length=struct.unpack('!H',self.read(2))[0]
            elif length==127:length=struct.unpack('!Q',self.read(8))[0]
            mask=self.read(4) if b&128 else None;payload=self.read(length)
            if mask:payload=bytes(v^mask[i%4] for i,v in enumerate(payload))
            if code==8:raise EOFError('Chrome closed the page')
            if code==9:self.send(10,payload);continue
            if code==10:continue
            require(code in (0,1),'unexpected WebSocket opcode');pieces.append(payload)
            if a&128:return json.loads(b''.join(pieces))
    def note_url(self,url):
        u=urlsplit(url);self.schemes[u.scheme]+=1
        if u.scheme not in ('file','data','blob','about','chrome','chrome-extension'):
            self.external.add(f'{u.scheme}://{u.netloc}')
    def event(self,m):
        key=m.get('method','');p=m.get('params',{})
        if key=='Network.requestWillBeSent':
            url=p['request']['url'];self.requests[p['requestId']]=url;self.note_url(url)
        elif key=='Network.webSocketCreated':self.note_url(p['url'])
        elif key=='Network.webTransportCreated':self.note_url(p['url'])
        elif key=='Network.loadingFailed' and not p.get('canceled') and p.get('errorText')!='net::ERR_ABORTED':
            url=self.requests.get(p['requestId'],'')
            self.failures.append({'asset':relative_asset(url),'error':p.get('errorText')})
        elif key=='Runtime.exceptionThrown':
            e=p['exceptionDetails'];self.exceptions.append(e.get('exception',{}).get('description',e.get('text',''))[:300])
    def call(self,method,**params):
        self.serial+=1;target=self.serial;self.send(1,json.dumps({'id':target,'method':method,'params':params}).encode())
        while True:
            reply=self.message()
            if reply.get('id')!=target:self.event(reply);continue
            if 'error' in reply:raise RuntimeError(method+' '+str(reply['error']))
            return reply.get('result',{})
    def js(self,expr):
        answer=self.call('Runtime.evaluate',expression=expr,returnByValue=True,awaitPromise=True,userGesture=True)
        if 'exceptionDetails' in answer:
            e=answer['exceptionDetails'];raise RuntimeError(e.get('exception',{}).get('description',e.get('text','JS failed')))
        return answer.get('result',{}).get('value')
    def until(self,expr,note,seconds=18):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                result=self.js(expr)
                if result:return result
            except RuntimeError as exc:
                if 'context' not in str(exc).lower():raise
            time.sleep(.06)
        raise TimeoutError(note)
    def navigate(self,path,fragment='',fresh=False):
        if fresh:
            self.call('Page.navigate',url='about:blank')
            self.until("location.href==='about:blank' && document.readyState==='complete'",'reset page')
        url=(ROOT/path).as_uri()+fragment
        response=self.call('Page.navigate',url=url);require(not response.get('errorText'),str(response))
        self.until('location.pathname===new URL('+JSON_JS(url)+').pathname && document.readyState==="complete"','load '+path)
    def images(self,selectors,expected):
        expr='''(async()=>{let selectors=SEL;let list=selectors.map(s=>document.querySelector(s));if(list.some(x=>!x))throw Error("image missing");for(const img of list){if(img.loading==="lazy")img.scrollIntoView({block:"center"});await Promise.race([img.decode(),new Promise((_,rej)=>setTimeout(()=>rej(Error("decode timeout "+img.getAttribute("src"))),12000))]);}return list.map(i=>[i.currentSrc,i.naturalWidth,i.naturalHeight]);})()'''.replace('SEL',JSON_JS(selectors))
        try:actual=self.js(expr)
        except RuntimeError as exc:raise RuntimeError('decode '+', '.join(expected)+': '+str(exc)) from exc
        require(len(actual)==len(expected),'image set')
        for (url,width,height),relative in zip(actual,expected):
            uri=urlsplit(url);require(uri.scheme=='file','nonlocal picture '+relative)
            target=Path(url2pathname(uri.path)).resolve();file=(ROOT/relative).resolve();require(target==file,'expected '+relative+' got '+relative_asset(url))
            with file.open('rb') as stream: header=stream.read(24)
            require(header[:8]==b'\x89PNG\r\n\x1a\n' and tuple([width,height])==struct.unpack('>II',header[16:24]),'decode dimensions '+relative)
        return [list(row[1:]) for row in actual]
    def tap(self,selector):self.js('document.querySelector('+JSON_JS(selector)+').click()')
    def key(self,sel,key,code):
        self.js('document.querySelector('+JSON_JS(sel)+').focus()')
        for typ in ('keyDown','keyUp'):
            self.call('Input.dispatchKeyEvent',type=typ,key=key,code=key,windowsVirtualKeyCode=code,nativeVirtualKeyCode=code)
    def close(self):
        try:self.send(8,b'')
        except OSError:pass
        self.stream.close();self.s.close()

def atlas(c):
    c.navigate('index.html');c.js("const q=document.querySelector('#query');q.value='B00002';q.dispatchEvent(new Event('input',{bubbles:true}))")
    row=c.until("document.querySelectorAll('#list li').length===1 && document.querySelector('#list a').textContent",'one matching address')
    require('Клепальщиков, 2' in row and 'слесарная' in row,'address data')
    require(c.js("document.querySelector('#list a').getAttribute('href')")=='design/addresses/B00002.json','address destination')
    c.tap('#list a');c.until("location.pathname.endsWith('/B00002.json') && document.body && document.body.innerText.includes('слесарная мастерская')",'open actual address JSON')
    return {'building':'B00002','result':row,'opened':'design/addresses/B00002.json'}

def story(c):
    c.navigate('story/index.html',fresh=True);require(c.js("document.querySelectorAll('.node').length")==36,'36 story nodes')
    routes={}
    settings={'EndSeal':['Threshold','CopyWithoutPen','EngineStart'],'EndRelease':['Threshold','CoupledFlags','UncheckedGate'],'EndHold':['Threshold','IdentifyVera','SideExit','Lookout','ThirdBell'],'all':[]}
    for route,nodes in settings.items():
        c.tap('[data-end="'+route+'"]')
        alive=c.js("[...document.querySelectorAll('.node:not(.dim)')].map(n=>n.dataset.k)")
        require(c.js("document.querySelector('[data-end][aria-pressed=true]').dataset.end")==route,'pressed ending')
        if route=='all':require(len(alive)==36,'reset story')
        else:require(all(x in alive for x in nodes+[route]) and sum(x.startswith('End') for x in alive)==1,'ending prerequisites '+route)
        routes[route]=len(alive)
    c.js("document.querySelector('.node[data-k=EndHold]').dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window}))")
    c.until("location.hash==='#ev-EndHold' && Boolean(document.querySelector(location.hash))",'open narrative detail')
    return {'visible_nodes':routes,'detail_anchor':'#ev-EndHold'}

def original_gallery(c):
    c.navigate(OLD,fresh=True);checks=[]
    for mode in ('street','detail'):
        c.tap('[data-view="'+mode+'"]')
        selectors=[f'.cards section:nth-of-type({i}) img' for i in (1,2,3)]
        cards=[f'visual_trials/{d}/{mode}.png' for d in STREETS.values()]
        c.images(selectors,cards);c.tap('.cards section button')
        require(c.js("document.querySelector('#zoom').open"),'open image dialog')
        c.tap('#compare')
        require(c.js("document.querySelector('#pair').classList.contains('compare')"),'show original comparison')
        for label,d in STREETS.items():
            c.images(['#large','#priorImage'],[f'visual_trials/{d}/{mode}.png',f'visual_trials/{d}/before/{mode}.png'])
            c.key('#split','Home',36);c.key('#split','ArrowRight',39)
            require(c.js("document.querySelector('#pair').style.getPropertyValue('--split')")=='1%','original gallery slider')
            c.images(['#large'],[f'visual_trials/{d}/{mode}.png'])
            checks.append(label+'/'+mode)
            c.tap('#next')
        c.tap('#prev');c.images(['#large'],[cards[-1]])
        c.tap('#compare');c.tap('#close');require(not c.js("document.querySelector('#zoom').open"),'dialog closed')
    return {'checked_after_and_before':checks,'comparison_enabled_then_disabled':True,'keyboard_slider':'1%','next_previous_wrap':True}

def look_matrix(c):
    rows=[];details=[];missing=[]
    for si,(letter,folder) in enumerate(STREETS.items()):
        for idx in range(1,5):
            look=f'{idx:02}';code=letter+'-'+look
            c.navigate(MATRIX,'#'+code,fresh=True)
            c.until('location.hash==='+JSON_JS('#'+code)+' && document.querySelectorAll(".tile").length===12','direct deep link '+code)
            tile_index=si*4+idx-1
            require(c.js("Array.from(document.querySelectorAll('.tile')).findIndex(b=>b.getAttribute('aria-pressed')==='true')")==tile_index,'active item '+code)
            base=f'visual_trials/looks/{folder}/';after=base+look+'.png';prev=base+'previous/'+look+'.png';oldest=f'visual_trials/{folder}/before/street.png'
            before_size=c.images(['#after','#before'],[after,prev])
            links=c.js("Object.fromEntries(['full','original','oldest','blend','controlImage'].map(id=>[id,document.getElementById(id).getAttribute('href')]))")
            require((ROOT/MATRIX).parent.joinpath(links['blend']).is_file(),'scene link '+code)
            for lid,rel in [('full',after),('original',prev),('oldest',oldest)]:
                require(((ROOT/MATRIX).parent/links[lid]).resolve()==(ROOT/rel).resolve(),'full size link '+code)
            if idx==4:
                require(not c.js("document.querySelector('#controlImage').hidden") and ((ROOT/MATRIX).parent/links['controlImage']).is_file(),'memory control '+code)
            else:require(c.js("document.querySelector('#controlImage').hidden"),'only look four exposes memory control')
            c.js("let s=document.querySelector('#source');s.value='original';s.dispatchEvent(new Event('change',{bubbles:true}))")
            c.images(['#after','#before'],[after,oldest]);require(c.js("document.querySelector('#beforeLabel').textContent")=='Первый вид улицы','original before caption')
            c.key('#range','End',35);c.key('#range','ArrowLeft',37)
            require(c.js("document.querySelector('#frame').style.getPropertyValue('--cut')")=='99%','matrix slider '+code)
            require(not c.js("document.querySelector('#missing').textContent"),'image error status')
            rows.append({'hash':'#'+code,'after':after,'previous':prev,'original':oldest,'dimensions':before_size})
    # Exercise all twelve wide frames first, even when a batch is still rendering a detailed view.
    for si,(letter,folder) in enumerate(STREETS.items()):
        base=f'visual_trials/looks/{folder}/'
        c.js("document.querySelector('#source').value='original';document.querySelector('#source').dispatchEvent(new Event('change'))")
        c.js(f"document.querySelectorAll('.tile')[{si*4}].click()");c.tap('#close');selected=CLOSE[letter]
        c.until('location.hash==='+JSON_JS('#'+letter+'-'+selected+'-detail'),'detail deep link '+letter)
        if not (ROOT/base/'detail.png').is_file():
            missing.append(base+'detail.png');c.tap('#wide');continue
        c.images(['#after','#before'],[base+'detail.png',f'visual_trials/{folder}/before/detail.png'])
        c.js("document.querySelector('#source').value='previous';document.querySelector('#source').dispatchEvent(new Event('change'))")
        c.images(['#after','#before'],[base+'detail.png',base+'previous/detail.png'])
        require(c.js("document.querySelector('#close').getAttribute('aria-pressed')")== 'true','detail mode')
        details.append({'hash':'#'+letter+'-'+selected+'-detail','after':base+'detail.png','previous':base+'previous/detail.png','oldest':f'visual_trials/{folder}/before/detail.png'})
        c.navigate(MATRIX,'#'+letter+'-'+selected+'-detail',fresh=True)
        c.images(['#after','#before'],[base+'detail.png',base+'previous/detail.png'])
        c.tap('#wide');require(c.js("document.querySelector('#wide').getAttribute('aria-pressed')")=='true','return to wide')
    # Every tile must also work as a real button, independent of directly opening the deep link.
    for si,(letter,folder) in enumerate(STREETS.items()):
        for li in range(4):
            c.js(f"document.querySelectorAll('.tile')[{si*4+li}].click()")
            c.until('location.hash==='+JSON_JS(f'#{letter}-{li+1:02}'),'click library tile')
            c.images(['#after'],[f'visual_trials/looks/{folder}/{li+1:02}.png'])
    return {'deep_links':rows,'detail_links':details,'missing_details':missing,'library_buttons_clicked':12,'keyboard_slider':'99%','source_modes':['previous','original']}

def staircase(c):
    c.navigate('shader_study/index.html',fresh=True)
    require(c.js("document.querySelector('nav a').getAttribute('href')")=='../visual_trials/looks/index.html','link to primary comparison')
    sources=['01.png','02.png','03.png','04.png','puddle_current.png','puddle_memory.png']
    for f in sources:c.images(['img[src="'+f+'"]'],['shader_study/'+f])
    c.tap('nav a');c.until("location.pathname.endsWith('/visual_trials/looks/index.html') && document.querySelectorAll('.tile').length===12",'back from control')
    return {'four_frames_and_two_region_renders':sources,'returned_to_primary_matrix':True}

def run(executable):
    result={'browser':'','protocol':'','transport':'local CDP WebSocket; pages opened via file:','checks':{},'errors':[]}
    with tempfile.TemporaryDirectory(prefix='meridian-browser-qa-',ignore_cleanup_errors=True) as profile:
        args=[executable,'--headless=new','--no-first-run','--no-default-browser-check','--disable-gpu','--disable-extensions','--disable-sync','--disable-background-networking','--disable-component-update','--metrics-recording-only','--window-size=1280,900','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank']
        process=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        c=None
        try:
            deadline=time.monotonic()+18;port_file=Path(profile)/'DevToolsActivePort';port=None
            while time.monotonic()<deadline:
                if port_file.is_file():
                    lines=port_file.read_text(encoding='utf8').splitlines()
                    if lines:port=int(lines[0]);break
                if process.poll() is not None:raise RuntimeError('Chrome exited while opening its temporary profile')
                time.sleep(.06)
            if not port:raise TimeoutError('Chrome debugging socket')
            version=endpoint(port,'/json/version');result['browser']=version['Browser'];result['protocol']=version['Protocol-Version']
            target=next(t for t in endpoint(port,'/json/list') if t['type']=='page')
            c=CDP(target['webSocketDebuggerUrl'])
            for method in ('Runtime.enable','Network.enable','Page.enable'):c.call(method)
            c.call('Network.setCacheDisabled',cacheDisabled=True)
            for name,fn in [('address_atlas',atlas),('story_graph',story),('three_streets',original_gallery),('shader_matrix',look_matrix),('control_staircase',staircase)]:
                try:result['checks'][name]=fn(c)
                except Exception as exc:result['errors'].append(name+': '+str(exc));print(name,'FAILED',str(exc),flush=True)
            c.js('new Promise(resolve=>setTimeout(()=>resolve(true),200))')
            result['page_requests_by_scheme']=dict(sorted(c.schemes.items()))
            result['external_page_origins']=sorted(c.external);result['resource_failures']=c.failures;result['uncaught_page_exceptions']=c.exceptions
            if result['checks'].get('shader_matrix',{}).get('missing_details'):result['errors'].append('detailed renders missing')
            if c.external or c.failures or c.exceptions:result['errors'].append('runtime page/network errors')
        except Exception as exc:result['errors'].append(str(exc))
        finally:
            if c:c.close()
            process.terminate()
            try:process.wait(timeout=8)
            except subprocess.TimeoutExpired:process.kill();process.wait()
    result['passed']=not result['errors'];return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chrome',help='installed Chrome/Chromium executable');args=parser.parse_args()
    report=run(find_chrome(args.chrome));REPORT.parent.mkdir(exist_ok=True);REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    print('Browser checks:',list(report['checks']),'errors:',report['errors']);raise SystemExit(0 if report['passed'] else 1)

