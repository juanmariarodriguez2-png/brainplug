import base64,functools,http.server,json,threading,time,subprocess
from pathlib import Path
from selenium import webdriver
out=Path("look");out.mkdir()
html=Path("docs/demo.html").read_text()
hook="""<script>window.LOG=[];window.FR=0;for(const k of['error','warn']){const o=console[k];console[k]=(...a)=>{LOG.push(k+': '+a.map(String).join(' ').slice(0,900));o(...a)}}
addEventListener('error',e=>LOG.push('ERR '+e.message));(function f(){FR++;requestAnimationFrame(f)})();
const gc=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,o){const c=gc.call(this,t,o);if(/webgl/.test(t)&&c){window.GL=c;window.GLC=this;LOG.push('ctx '+t+' '+JSON.stringify(o))}return c}</script>"""
Path("docs/tmp.html").write_text(html.replace("<head>","<head>"+hook,1))
H=functools.partial(http.server.SimpleHTTPRequestHandler,directory="docs")
s=http.server.ThreadingHTTPServer(("127.0.0.1",8123),H);threading.Thread(target=s.serve_forever,daemon=True).start()
d=webdriver.Safari();d.set_window_size(1000,700);d.set_script_timeout(60)
print(d.capabilities.get("browserVersion"))
d.get("http://127.0.0.1:8123/tmp.html")
READ="""const done=arguments[arguments.length-1];requestAnimationFrame(()=>requestAnimationFrame(()=>{
 const g=GL,w=g.drawingBufferWidth,h=g.drawingBufferHeight,b=new Uint8Array(w*h*4);const e=g.getError();g.bindFramebuffer(g.FRAMEBUFFER,null);g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,b);
 let n=0;for(let i=0;i<b.length;i+=4)if(b[i]+b[i+1]+b[i+2]>40)n++;
 const x=g.getExtension('WEBGL_debug_renderer_info');
 done(JSON.stringify({fr:FR,t:Math.round(performance.now()),lit:n/(w*h),w,h,e,lost:g.isContextLost(),pt:Array.from(g.getParameter(g.ALIASED_POINT_SIZE_RANGE)),r:x&&g.getParameter(x.UNMASKED_RENDERER_WEBGL),dust:typeof DUST!='undefined'&&DUST,share:typeof dustShare!='undefined'&&dustShare,log:LOG,url:GLC.toDataURL('image/png').length}))}))"""
for t in range(6):
    time.sleep(8)
    try: print(d.execute_async_script(READ)[:3000])
    except Exception as e: print("X",str(e)[:300])
    d.save_screenshot(f"look/{t}.png")
subprocess.run(["screencapture","-x","look/screen.png"])
d.quit()
