const $ = selector => document.querySelector(selector)
const paths = {
 plus:'M12 5v14M5 12h14', Chat:'M5 18l-2 3 1-6a9 9 0 1 1 4 5z',
 Tasks:'M9 6h12M9 12h12M9 18h12M2 5l2 2 3-4M2 11l2 2 3-4M2 17l2 2 3-4',
 Schedules:'M3 6q0-2 2-2h14q2 0 2 2v13q0 2-2 2H5q-2 0-2-2zM7 2v5m10-5v5M3 10h18M7 14h2m4 0h2M7 17h2',
 Memory:'M12 5C10 0 5 2 5 6 1 7 1 12 4 13 1 17 5 20 7 19 8 23 12 22 12 19zM12 5C14 0 19 2 19 6 23 7 23 12 20 13 23 17 19 20 17 19 16 23 12 22 12 19M5 6l2 2m12-2-2 2m-9 5q4 0 4 4m4-4q-4 0-4 4',
 Integrations:'M8 3H4v7h6V3zM20 3h-6v7h6zM4 14h6v7H4zM17 14v7m-3-3.5h6',
 Activity:'M2 12h5l3-9 5 18 3-9h4',up:'M12 20V4m-7 7 7-7 7 7',
 tools:'M4 7h5m4 0h7M4 17h10m4 0h2M13 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 settings:'M12 3a9 9 0 1 0 .01 0M12 9a3 3 0 1 0 .01 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
 menu:'M3 6h18M3 12h18M3 18h18', x:'M5 5l14 14M19 5 5 19',
 trash:'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7m4-7v7',
 pc:'M3 4h18v13H3zM12 17v3m-5 1h10',file:'M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h6',
 mail:'M2 5h20v14H2zM2 6l10 8L22 6', down:'M6 9l6 6 6-6'
}
const icon = k => '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>'
for(const el of document.querySelectorAll('[data-i]')) el.innerHTML=icon(el.dataset.i)
$('.mark').innerHTML='<svg viewBox="0 0 40 40" fill="currentColor">'+Array.from({length:10},(_,n)=>'<ellipse cx="20" cy="10" rx="3.25" ry="9.6" transform="rotate('+n*36+' 20 20)"/>').join('')+'</svg>'
const escapeHTML = v => String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const e=escapeHTML, stamp = t=>new Date(t*1000).toLocaleString()
const pages=['Chat','Tasks','Schedules','Memory','Integrations','Activity']
const compose=$('#compose'), input=$('textarea'), view=$('#view'), dialog=$('dialog')
let chat='',page='Chat',data,last='',serial=0,timer,writing=false
// A chat's routing choice is fixed when its first message is stored.
let selected = null
dialog.addEventListener("close",()=>{if(!dialog.open)$("#popup").replaceChildren()})
function routeLabel(d){
 const r = chat ? d.route : selected
 return r ? 'FreeLLMAPI · '+r.id+(r.tools?'':' · Chat only') : d.model+' · '+(d.local?'Local':'Remote')
}
function showModels(){
 const d=data,g=d.gateway
 $('#popup').innerHTML='<h2>Choose a model</h2>'+
  (chat?'<p>Choosing a model starts a new chat. This conversation stays on its current route.</p>':'')+
  '<button class="tool" data-action="default-model"><b>'+e(d.model)+'</b><small>'+e(d.host)+' · '+(d.local?'Local default':'Configured remote default')+'</small></button>'+
  '<div id="gateway"><h3>FreeLLMAPI</h3><p>'+e(g.host)+' · '+(g.configured?'Key configured':'Setup required')+'</p>'+
  (g.configured?'<label>Routing strategy or model<select id="routes"></select></label>'+
   '<div class="row"><button class="light" data-action="load-models">Load ready models</button><span id="gateway-status" role="status"></span></div>'+
   '<small>Dashboard chain follows your provider order. Other strategies rank all enabled models. Chat-only models cannot request tools.</small>'+
   (g.fallback?'<small>Temporary failures can switch this run to your local model.</small>':'')+
   '<label class="consent"><input type="checkbox" id="allow-gateway">I agree to send this new chat, saved memories and tool results through FreeLLMAPI to its providers.</label>'+
   '<button class="primary" data-action="use-model" disabled>Use for new chat</button>':
   '<p>Start FreeLLMAPI and connect a provider in its dashboard. Run the setup helper from the Relay folder, then restart Relay.</p><pre>python connect_freellmapi.py</pre>')+'</div>'
 if(g.configured){
  for(const [id,label] of Object.entries(g.modes))$('#routes').add(new Option(label+' · '+id,id))
  $('#allow-gateway').onchange=ev=>{ $('[data-action=use-model]').disabled=!ev.target.checked }
 }
 dialog.showModal()
}
async function loadModels(button){
 const routes=$('#routes'),status=$('#gateway-status')
 button.disabled=true
 status.textContent='Checking…'
 try{
  const {models}=await api('models',{refresh:true})
  for(const opt of [...routes.options])if(opt.dataset.loaded)opt.remove()
  for(const m of models){
   const opt=new Option(m.id+(m.profile?' · Profile':m.tools?' · Tools':' · Chat only'),m.id)
   opt.dataset.loaded='yes'
   opt.dataset.tools=String(m.tools)
   routes.add(opt)
  }
  status.textContent=models.length?models.length+' available':'No ready models. Check provider keys and quotas.'
 }catch(err){status.textContent=err.message}
 finally{button.disabled=false}
}
function chooseModel(gateway){
 if(gateway&&!$('#allow-gateway').checked)return
 const opt=gateway?$('#routes').selectedOptions[0]:null
 dialog.close()
 if(chat||page!=='Chat')navigate('Chat')
 selected=opt?{id:opt.value,tools:opt.dataset.tools!=='false'}:null
 $('#model span').textContent=routeLabel(data)
 input.focus()
}

function toast(s){
 clearTimeout(timer)
 $('#toast').textContent=s
 $('#toast').hidden=false
 timer=setTimeout(()=>$('#toast').hidden=true,4800)
}
async function api(route,args={}){
 const response=await fetch('/api/'+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({chat,...args})})
 const x=await response.json()
 if(!response.ok)throw Error(x.error)
 return x
}
function art(){
 const ctx=$('canvas').getContext('2d')
 ctx.scale(3,3)
 ctx.translate(123,84)
 for(let i=0;i<154;i++){
  let a=i*Math.PI*2/154
  ctx.beginPath()
  for(let j=0;j<=120;j++){
   let t=j*Math.PI*2/120,r=60+29*Math.cos(t+0.65*Math.sin(3*a))
   let x=r*Math.cos(a), y=r*Math.sin(a), z=28*Math.sin(t)+18*Math.sin(3*a+0.4)
   ctx.lineTo(x*1.12,y*0.58+z*0.94)
  }
  ctx.closePath()
  ctx.strokeStyle='hsla('+(155+22*Math.sin(a))+',69%,'+(33+15*Math.cos(a))+'%,.49)'
  ctx.lineWidth=.78
  ctx.stroke()
 }
}
function navigate(p,id=''){
 page=p
 if(!id){selected=null;if($('#model span')&&data)$('#model span').textContent=data.model}
 if(p==='Chat'){chat=id;input.value='';input.style.height=''}
 document.body.classList.remove('open')
 last=''
 refresh()
}
async function refresh(){
 const n=++serial
 try{
  const d=await api('state')
  if(n!==serial)return
  data=d
  const key=JSON.stringify([page,d])
  if(key===last)return
  last=key
  render()
 }catch(err){toast(err.message)}
}
function render(){
 const d=data,home=page==='Chat'&&!chat,busy=d.busy.includes(chat)
 $('nav').innerHTML=pages.map(p=>'<button data-page="'+p+'" class="'+(page===p?'selected':'')+'">'+icon(p)+p+'</button>').join('')
 $('#chats').innerHTML=d.chats.map(c=>'<button data-chat="'+c.id+'" class="'+(c.id===chat?'selected':'')+'">'+(c.review?'◉ ':d.busy.includes(c.id)?'… ':'')+e(c.title)+'</button>').join('')||'<small>No conversations yet</small>'
 $('#page').textContent=page
 $('#model').innerHTML=icon('pc')+'<span>'+e(routeLabel(d))+'</span>'+icon('down')
 $('#trash').hidden=page!=='Chat'||!chat
 $('main').className=home?'home':''
 compose.hidden=page!=='Chat'
 $('#suggest').hidden=!home
 view.className=!home&&page==='Chat'?'thread':''
 input.disabled=$('.send').disabled=!!(busy||d.pending||writing)
 if(home){
  view.innerHTML='<canvas width="738" height="504" aria-hidden="true"></canvas><h1>What’s on your mind?</h1>'
  art()
  $('#suggest').innerHTML=[['Tasks','Plan my day','Help me plan my day using my current tasks.'],['mail','Draft an email','Draft an email to '],['file','Review a file','List my workspace files and ask which one to review.'],['tools','Explore tools','/help']].map(([i,t,v])=>'<button data-fill="'+v+'">'+icon(i)+t+'</button>').join('')
 }else if(page==='Chat'){
  const p=d.pending
  view.innerHTML=d.history.map(m=>'<div class="msg '+m.role+'">'+e(m.content)+'</div>').join('')+
   (busy?'<small>Working…</small>':p?'<div class="card review"><h3>'+e(p.label)+'</h3><small>Tool · '+e(p.name)+'</small><pre>'+e(JSON.stringify(p.args,null,2))+'</pre><p>Results are saved in this chat and may be sent to '+(d.route?'external providers through FreeLLMAPI':e(d.host))+'.</p><button class="primary" data-review="'+p.id+'">Approve once</button> <button data-deny="'+p.id+'">Decline</button></div>':'')
  view.scrollTop=view.scrollHeight
 }else renderPage(d)
}
function renderPage(d){
 let html='<h1>'+page+'</h1>'
 if(page==='Tasks'||page==='Memory'){
  const task=page==='Tasks',items=task?d.tasks:d.memory
  html+=(task?'':'<p>Recent memories are included in future AI conversations. Keep credentials out of memory.</p>')+
  '<form id="add" class="row"><input required name="text" maxlength="2000" placeholder="'+(task?'Add a task':'What should Relay remember?')+'"><button class="primary">Add</button></form><div class="list">'+items.map(item=>
   '<div class="card row">'+(task?'<input aria-label="Toggle task" type="checkbox" data-toggle="'+item.id+'" '+(item.done?'checked':'')+'>':'')+'<span class="'+(item.done?'done':'')+'">'+e(item.text)+'</span><button aria-label="Remove" data-remove="'+item.id+'">'+icon('trash')+'</button></div>').join('')+'</div>'
 }else if(page==='Schedules'){
  html+='<p>Keep Relay running. Each run opens a new chat. Actions still need your approval.</p><form id="schedule" class="card"><label>Prompt or command<input required name="prompt" maxlength="4000" placeholder="Summarize my outstanding tasks"></label><label>First run · local time<input required type="datetime-local" name="when"></label><select aria-label="Repeat" name="repeat"><option>once</option><option>daily</option><option>weekly</option></select><button class="primary">Schedule</button></form>'+
   d.jobs.map(j=>'<div class="card row"><span>'+e(j.prompt)+'<br><small>'+stamp(j.due)+' · '+j.repeat+'</small></span><button data-cancel="'+j.id+'">Cancel</button></div>').join('')
 }else if(page==='Activity'){
  html+=d.audit.map(r=>'<div class="card row"><span>'+e(r.tool)+'<br><small>'+stamp(r.created)+'</small></span>'+e(r.status)+(d.chats.some(c=>c.id===r.chat)?'<button data-chat="'+r.chat+'">View chat</button>':'')+'</div>').join('')||'<p>Tool calls and your decisions will appear here.</p>'
 }else if(page==='Setup'){
  html+='<div class="card"><h3>FreeLLMAPI</h3><p>'+e(d.gateway.host)+' · '+(d.gateway.configured?'Key configured':'Setup required')+'</p><button class="primary" data-action="models">Choose a model</button></div>'
  html+='<div class="card"><h3>Model configuration</h3><p>'+e(d.model)+' at '+e(d.host)+' · '+(d.local?'Local endpoint':'Remote endpoint receives chat, memory and tool results')+'</p><p>Install Ollama and run the following command for the default model.</p><pre>ollama pull qwen3:4b</pre>To change models, copy config.example.toml to config.toml and set the model name and API base. Restart Relay after editing.</div><div class="card"><h3>Local data</h3>Keep text files in workspace/. Chat history, schedules and memories live in data/. Use /help for commands that work without AI.</div>'
 }else{
  html+='<p>Copy .env.example to .env, add credentials locally and restart Relay. Configured tools may still need account permissions.</p>'+
   [['GitHub','issue','GITHUB_TOKEN · Public issue lookup works without a token.'],['Google Calendar','agenda','Google OAuth · Calendar events scope'],['Gmail','email','Google OAuth · Gmail read and send scopes'],['Brave Search','search','BRAVE_API_KEY'],['Telegram','telegram','TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID']].map(([t,k,h])=>'<div class="card"><div class="row"><span><b>'+t+'</b></span><small class="tag">'+(d.tools[k]?'Configured':'Setup required')+'</small></div><small>'+h+'</small></div>').join('')+
   '<p>Define additional APIs and fixed commands in config.toml.</p><button class="primary" data-action="tools">All available tools</button>'
 }
 view.innerHTML=html
}
function tools(){
 $('#popup').innerHTML='<h2>Available tools</h2><p>Choose a command to fill in its fields.</p>'+Object.entries(data.tools).map(([k,t])=>'<button class="tool" data-tool="'+e(k)+'"><b>/'+e(k)+'</b><small>'+e(t.description)+(data.review[k]?' · Approval required':'')+'</small></button>').join('')
 dialog.showModal()
}
async function mutate(route,args){
 if(writing)return
 writing=true
 serial++
 try{
  const r=await api(route,args)
  if(r.chat){chat=r.chat;selected=null;page='Chat';input.value='';input.style.height=''}
  if(route==='delete')chat=''
  last=''
 }catch(err){toast(err.message)}
 finally{writing=false;await refresh()}
}
document.addEventListener('click',ev=>{
 const b=ev.target.closest('button')
 if(!b||!data)return
 const x=b.dataset
 if(x.page)navigate(x.page,chat)
 if(x.chat)navigate('Chat',x.chat)
 if(x.action==='new')navigate('Chat')
 if(x.action==='models')showModels()
 if(x.action==='load-models')loadModels(b)
 if(x.action==='default-model')chooseModel(false)
 if(x.action==='use-model')chooseModel(true)
 if(x.action==='menu')document.body.classList.toggle('open')
 if(x.action==='tools')tools()
 if(x.action==='close')dialog.close()
 if(x.action==='delete'&&confirm('Delete this conversation and any pending approval?'))mutate('delete')
 if(x.review||x.deny)mutate('review',{id:x.review||x.deny,allow:!!x.review})
 if(x.remove&&confirm('Remove this entry?'))mutate('remove',{id:x.remove})
 if(x.cancel)mutate('cancel',{id:x.cancel})
 if(x.tool||x.fill){
  dialog.close()
  if(page!=='Chat'||data.pending||data.busy.includes(chat))navigate('Chat')
  if(x.tool){
   const fields=data.tools[x.tool].parameters.required
   input.value='/'+x.tool+(fields.length===1?' ':fields.length?' '+JSON.stringify(Object.fromEntries(fields.map(f=>[f,'']))):'')
  }else input.value=x.fill
  input.focus()
 }
})
document.addEventListener('change',ev=>{
 if(ev.target.dataset.toggle)mutate('toggle',{id:ev.target.dataset.toggle})
})
document.addEventListener('submit',ev=>{
 ev.preventDefault()
 const form=ev.target, values=Object.fromEntries(new FormData(form))
 if(form===compose&&input.value.trim())mutate('chat',{text:input.value,model:chat?'':selected?.id||''})
 if(form.id==='add')mutate('add',{kind:page==='Tasks'?'task':'memory',...values})
 if(form.id==='schedule')mutate('schedule',{...values,when:new Date(values.when).toISOString()})
})
input.onkeydown=ev=>{
 if(ev.key==='Enter'&&!ev.shiftKey&&!ev.isComposing){ev.preventDefault();compose.requestSubmit()}
}
input.oninput=()=>{input.style.height='';input.style.height=input.scrollHeight+'px'}
refresh()
setInterval(()=>{
 if(!writing&&!dialog.open&&!view.contains(document.activeElement)&&!['INPUT','SELECT'].includes(document.activeElement.tagName))refresh()
},1600)
