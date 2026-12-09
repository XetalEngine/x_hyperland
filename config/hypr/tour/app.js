/* Local, dependency-free guide. No requests, telemetry, or desktop commands. */
(() => {
  'use strict';
  const data = window.FUSION_TOUR;
  const translations = window.FUSION_TOUR_TEXT || {};
  const t = (source, ...values) => (translations[source] || source).replace(/\{(\d+)\}/g, (field, index) => values[index] ?? field);
  const main = document.querySelector('main');
  const search = document.querySelector('#search');
  const chapters = new Map(data.chapters.map(c => [c.id, c]));
  const lessons = new Map(data.lessons.map(l => [l.id, l]));
  const storage = {get(k) {try {return localStorage.getItem(k);} catch (_) {return null;}}, set(k,v) {try {localStorage.setItem(k,v);return true;} catch (_) {return false;}}};
  let saved; try {saved = JSON.parse(storage.get('fusion-tour-progress') || '[]');} catch (_) {saved = [];}
  const completed = new Set(Array.isArray(saved) ? saved.filter(x => lessons.has(x)) : []);
  // The guide always starts with the fresh-install palette. Its optional
  // reading mode is local to this browser, independent of the desktop theme.
  let mode = storage.get('fusion-tour-mode') || 'dark';
  function setMode(value) {
    mode = value === 'light' ? 'light' : 'dark';
    const p = data.readingPalettes[mode];
    const roles = {bg:'Window',panel:'Base',raised:'AlternateBase',line:'Midlight',
      text:'Text',muted:'PlaceholderText',accent:'Accent',glow:'Accent',gold:'Link'};
    Object.entries(roles).forEach(([key,role]) => document.documentElement.style.setProperty('--'+key,p[role]));
    document.documentElement.style.setProperty('--ink',mode==='light' ? p.HighlightedText : p.Base);
    document.body.classList.toggle('light',mode==='light');
    document.querySelector('#mode-toggle').setAttribute('aria-label',t("Switch to {0} reading mode", mode==='light'?t('dark'):t('light')));
  }
  setMode(mode);
  document.querySelector('#mode-toggle').onclick = () => {setMode(mode==='light'?'dark':'light');storage.set('fusion-tour-mode',mode);};
  const el = (tag, cls, text) => {const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  const append=(parent,...children)=>{children.filter(Boolean).forEach(c=>parent.append(c));return parent;};
  const link=(text,href,cls)=>{const n=el('a',cls,text);n.href=href;return n;};
  const button=(text,fn,cls='button')=>{const n=el('button',cls,text);n.type='button';n.onclick=fn;return n;};
  const image=(path,alt,lazy=true)=>{const n=el('img');n.src='media/'+path;n.alt=alt;n.loading=lazy?'lazy':'eager';n.decoding='async';return n;};
  const label=(text)=>el('span','overline',text);
  const go=(hash)=>{if(location.hash===hash)render();else location.hash=hash;};
  const lessonURL=(id,route=false)=>'#lesson/'+encodeURIComponent(id)+(route?'?route=first':'');
  function toast(text) {const n=document.querySelector('#toast');n.textContent=text;n.classList.add('visible');clearTimeout(toast.timer);toast.timer=setTimeout(()=>n.classList.remove('visible'),3200);}
  function announce(text) {document.querySelector('#announcement').textContent=text;}
  function progress() {document.querySelector('#progress-count').textContent=`${completed.size} / ${lessons.size}`;const p=document.querySelector('#progress');p.max=lessons.size;p.value=completed.size;}
  function mark(id) {if(completed.has(id))completed.delete(id);else completed.add(id);storage.set('fusion-tour-progress',JSON.stringify([...completed]));progress();document.querySelectorAll('[data-complete]').forEach(b=>{if(b.dataset.complete===id){b.textContent=completed.has(id)?t('✓ Discovered'):t('Mark as discovered');b.setAttribute('aria-pressed',String(completed.has(id)));}});toast(completed.has(id)?t('One more discovery. Nicely done.'):t('Lesson marked unread.'));}
  document.querySelector('#reset-progress').onclick=()=>{if(!completed.size)return;if(confirm(t('Reset your reading progress in this browser?'))){completed.clear();storage.set('fusion-tour-progress','[]');progress();render();}};
  function completionButton(id) {const b=button(completed.has(id)?t('✓ Discovered'):t('Mark as discovered'),()=>mark(id),'button primary');b.dataset.complete=id;b.setAttribute('aria-pressed',String(completed.has(id)));return b;}
  const nav=document.querySelector('#chapter-nav');
  data.chapters.forEach(c=>{const a=link('','#chapter/'+c.id,'chapter-link');a.dataset.chapter=c.id;append(a,el('b','',c.number),el('span','',c.title));nav.append(a);});
  const toggle=document.querySelector('#menu-toggle'),sidebar=document.querySelector('#sidebar');
  toggle.onclick=()=>{const open=sidebar.classList.toggle('open');toggle.setAttribute('aria-expanded',String(open));};
  function closeNav(){sidebar.classList.remove('open');toggle.setAttribute('aria-expanded','false');}
  sidebar.addEventListener('click',e=>{if(e.target.closest('a'))closeNav();});
  document.addEventListener('keydown',e=>{const typing=/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)||document.activeElement.isContentEditable;if(e.key==='/'&&!typing&&!e.ctrlKey&&!e.metaKey&&!e.altKey){e.preventDefault();search.focus();search.select();}if(e.key==='Escape'){closeNav();if(document.activeElement===search){search.value='';search.blur();}}});
  document.querySelector('.skip').onclick=e=>{e.preventDefault();main.focus();};
  document.querySelector('#search-form').onsubmit=e=>{e.preventDefault();go('#search?q='+encodeURIComponent(search.value.trim()));};
  search.addEventListener('input',()=>{clearTimeout(search.timer);search.timer=setTimeout(()=>{const hash='#search?q='+encodeURIComponent(search.value.trim());history.replaceState(null,'',hash);render(false);},140);});
  function footer(){return append(el('footer','footer'),el('span','',t("HYPER FUSION · {0} lessons · A guide by Xetal", lessons.size)),link(t('Something unclear? Send feedback ↗'),'#feedback'));}
  function heading(title,sub,href,text){const h=el('div','section-head');append(h,append(el('div'),el('h2','',title),sub?el('p','',sub):null),href?link(text,href):null);return h;}
  function card(l){const a=link('',lessonURL(l.id),'lesson-card');const cover=append(el('div','lesson-cover'),image(l.image,l.title));if(l.clip)cover.append(el('span','play-badge',t('▶ Short demonstration')));if(completed.has(l.id))cover.append(el('span','done-badge','✓'));const body=el('div','lesson-body');append(body,append(el('div','lesson-meta'),el('span','',t(l.level)),el('span','',t('{0} min read',l.minutes))),el('h3','',l.title),el('p','',l.summary),append(el('div','lesson-footer'),el('span','',chapters.get(l.chapter).title),el('span','','↗')));return append(a,cover,body);}
  function home(){
    const hero=el('section','hero');const copy=el('div','hero-copy');
    append(copy,el('div','edition',t('HYPER FUSION · FIRST STEPS')),append(el('h1'),document.createTextNode(t('Make yourself')),el('br'),el('em','',t('at home.'))),el('p','',t('Start the guided tour in Fusion Files. Click Next after each lesson.')),append(el('div','actions'),link(t('Start the tour  →'),lessonURL(data.route[0],true),'button primary'),link(t('Explore the chapters'),'#library','button ghost')));
    const stats=el('div','stats');[[String(lessons.size),t('practical lessons')],[String(new Set(data.lessons.map(l=>l.clip).filter(Boolean)).size),t('short demonstrations')],['100%',t('available offline')]].forEach(([n,t])=>stats.append(append(el('div'),el('b','',n),document.createTextNode(t))));copy.append(stats);
    const art=el('div','hero-art');const frame=append(el('div','desktop-frame'),image('files-this-pc.webp',t('This PC'),false));append(frame,append(el('div','frame-label'),el('b','','✧'),append(el('span'),document.createTextNode(t('Click. Try. Learn.')),el('small','',t('Short steps. One thing at a time.')))));append(art,frame,el('span','orbital-note',t('EXPLORE / EXPERIMENT / MAKE IT YOURS')));append(hero,copy,art);main.append(hero);
    const quick=el('section','section');quick.append(heading(t('Start with these.'),t('Small actions you can try right now.')));const qg=el('div','quick-grid');
    [['file-browser','▤',t('This PC'),t('Fusion Files'),t('Find your way around Fusion Files')],['window-modes','▦',t('Window mode'),t('Choose one of four window modes.'),t('KDE, Individual, Force tiling, or Force floating.')],['minimize','−',t('TUCK IT AWAY'),t('Meet the minimize dock.'),t('Minimize an app. Click its dock icon to bring it back.')],['recording','◉',t('RECORD YOUR SCREEN'),t('Start and stop with Alt + F9.'),t('Choose sound and quality. Record, save, and play.')]].forEach(([id,g,tag,title,desc])=>{qg.append(append(link('',lessonURL(id),'quick'),el('span','glyph',g),el('span','tag',tag),el('h3','',title),el('p','',desc)));});quick.append(qg);main.append(quick);
    main.append(append(el('section','section route-banner'),el('div','route-number',String(data.route.length)),append(el('div'),label(t('SHORT, GUIDED LESSONS')),el('h3','',t('One step at a time.')),el('p','',t('Follow the steps in order. Use Next to keep going, or return whenever you like.'))),link(t('Begin the guided route  →'),lessonURL(data.route[0],true),'button')));
    const next=el('section','section');next.append(heading(t('Choose your next discovery.'),t('Follow your curiosity, one lesson at a time.'),'#library',t('All lessons →')));const grid=el('div','lesson-grid');['file-browser','theme-presets','workspace-force','minimize','icons','vm-start'].forEach(id=>grid.append(card(lessons.get(id))));next.append(grid);main.append(next);
    main.append(append(el('section','section route-banner'),el('div','route-number','↗'),append(el('div'),label(t('BUILT WITH ITS COMMUNITY')),el('h3','',t('Have an idea? Found a rough edge?')),el('p','',t('Add Xetal in Echo. A screenshot and a few words can make the desktop better.'))),link(t('Send feedback'),'#feedback','button')));
  }
  function filters(update,chapter){let level='All levels',media='Everything';const wrap=el('div','filters');['All levels','Beginner','Intermediate','Advanced'].forEach(value=>{const b=button(t(value),()=>{level=value;for(const x of wrap.querySelectorAll('[data-level]')){x.classList.toggle('active',x.dataset.level===value);x.setAttribute('aria-pressed',String(x.dataset.level===value));}update(level,media);},'chip'+(value===level?' active':''));b.dataset.level=value;b.setAttribute('aria-pressed',String(value===level));wrap.append(b);});const videos=button(t('With video'),()=>{media=media==='Everything'?'video':'Everything';videos.classList.toggle('active',media==='video');videos.setAttribute('aria-pressed',String(media==='video'));update(level,media);},'chip');videos.setAttribute('aria-pressed','false');wrap.append(videos);return wrap;}
  function library(chapter){const c=chapters.get(chapter);main.append(label(c?t('CHAPTER {0}',c.number):t('THE COMPLETE FIELD GUIDE')),el('h1','page-title',c?c.title:t('A world of little discoveries.')),el('p','page-intro',c?c.summary:t('Browse every lesson, or type a question into search. The level labels help you choose a comfortable starting point.')));const section=el('section','section'),count=el('div','results-heading'),grid=el('div','lesson-grid');function update(level,media){grid.replaceChildren();const items=data.lessons.filter(l=>(!c||l.chapter===chapter)&&(level==='All levels'||l.level===level)&&(media==='Everything'||l.clip));count.textContent=items.length===1?t('1 lesson'):t('{0} lessons',items.length);if(items.length)items.forEach(l=>grid.append(card(l)));else grid.append(append(el('div','empty'),el('h2','',t('A different path?')),el('p','',t('Try another level or turn off the video filter.'))));announce(count.textContent);}append(section,filters(update,chapter),count,grid);main.append(section);update('All levels','Everything');}
  function media(l){const figure=el('figure','media');if(l.clip){const v=el('video');v.controls=true;v.preload='none';v.playsInline=true;v.poster='media/'+l.image;v.setAttribute('aria-label',t('Demonstration of {0}',l.title));const s=el('source');s.src='media/'+l.clip+'.mp4';s.type='video/mp4';v.append(s);const fallback=el('source');fallback.src='media/'+l.clip+'.webm';fallback.type='video/webm';v.append(fallback);const track=el('track');track.kind='captions';track.srclang=document.documentElement.lang;track.label=document.documentElement.dataset.languageName;track.src='media/'+l.clip+(track.srclang==='en'?'':'.'+track.srclang.replace(/-/g,'_'))+'.vtt';v.append(track);v.append(document.createTextNode(t('Your browser cannot play this clip. The steps and transcript below cover the same actions.')));figure.append(v);}else{const b=button('',()=>lightbox(l),'image-button');b.setAttribute('aria-label',t('Enlarge screenshot: {0}',l.title));b.append(image(l.image,l.title,false));figure.append(b);}append(figure,append(el('figcaption'),el('strong','',l.clip?t('▶ Watch the short demonstration'):t('↗ Click to inspect the screenshot')),el('span','',l.clip?t('Example desktop · captions available · play at your own pace'):t('Example appearance; your chosen theme may look different.'))));if(l.clip){const d=append(el('details','transcript'),el('summary','',t('Text walkthrough / video alternative')),el('p','',l.steps.join(' ')));figure.append(d);}return figure;}
  function lightbox(l){const dlg=document.querySelector('#lightbox');document.querySelector('#lightbox-image').src='media/'+l.image;document.querySelector('#lightbox-image').alt=l.title;document.querySelector('#lightbox-caption').textContent=t('{0} · Example appearance',l.title);dlg.showModal();}
  function styleGallery(items) {
    const section=append(el('section','style-gallery'),el('h2','',t('Every minimize style')),el('p','',t('Compare the pictures, then choose your style in Fusion Settings. Click a picture to enlarge it.')));
    const grid=el('div','style-gallery-grid');
    items.forEach(item=>{
      const preview=button('',()=>lightbox(item),'image-button');
      preview.setAttribute('aria-label',t('Enlarge screenshot: {0}',item.title));preview.append(image(item.image,item.title));
      grid.append(append(el('figure','style-gallery-card'),preview,append(el('figcaption'),el('h3','',item.title),el('p','',item.caption))));
    });
    section.append(grid);return section;
  }
  document.querySelector('#close-lightbox').onclick=()=>document.querySelector('#lightbox').close();document.querySelector('#lightbox').addEventListener('click',e=>{if(e.target===e.currentTarget)e.currentTarget.close();});
  function article(id,route) {
    const l=lessons.get(id); if(!l){notFound();return;}
    const sequence=route?data.route:data.lessons.filter(x=>x.chapter===l.chapter).map(x=>x.id);
    const idx=sequence.indexOf(id), c=chapters.get(l.chapter);
    document.title=t('{0} · Hyper Fusion Tour',l.title);
    main.append(append(el('div','breadcrumb'),link(t('Tour home'),'#home'),document.createTextNode('/'),link(c.title,'#chapter/'+c.id)));
    const header=el('header','article-header');
    append(header,append(el('div','lesson-heading-row'),label(route?t("GUIDED TOUR · STEP {0} OF {1}", idx+1, sequence.length):t(l.level).toUpperCase()+' / '+t('{0} min read',l.minutes).toUpperCase()),button(t('Print lesson'),()=>window.print(),'text-button print-button')),el('h1','',l.title),el('p','lead',l.summary));
    if(l.keys.length){const row=el('div','key-row');l.keys.forEach(k=>row.append(el('kbd','',k)));header.append(row);}
    main.append(header);
    const layout=el('div','lesson-layout'),body=el('article','article-main'),aside=el('aside','lesson-aside');
    if(!route && id!=='window-modes') body.append(media(l));
    body.append(el('h2','',t('Try it step by step')));
    const steps=el('ol','steps');l.steps.forEach(s=>steps.append(el('li','',s)));body.append(steps);
    if(l.note)body.append(append(el('div','callout'),el('strong','',t('Remember')),document.createTextNode(l.note)));
    if(l.tryit)body.append(append(el('div','callout try-it'),el('strong','',t('Your turn')),document.createTextNode(l.tryit)));
    if(id==='window-modes'){const practice=el('details','lesson-example');append(practice,el('summary','',t('Try the four modes in a practice picture')),modeDemo());body.append(practice);}
    if(id==='workspace-force')body.append(modeDemo());
    if(id==='workspaces')body.append(cubeDemo());
    if(route && id!=='window-modes') {
      const example=el('details','lesson-example');
      append(example,el('summary','',l.clip?t('Watch the short demonstration'):t('See an example')),media(l));body.append(example);
    }
    if(l.gallery)body.append(styleGallery(l.gallery));
    append(aside,label(t('WHERE TO START')),el('p','',l.where));
    if (l.guide) {
      const [page, anchor] = l.guide.split('#');
      const language = document.documentElement.lang;
      const edition = language === 'en' ? '' : '.' + language.replace(/-/g, '_');
      aside.append(link(t('Read guide'), 'first-steps/' + page + edition + '.html' + (anchor ? '#' + anchor : ''), 'button'));
    }
    if(!route)append(aside,completionButton(id),el('hr'));
    const related=append(el('div','aside-related'),label(t('LEARN MORE')));
    l.related.filter(x=>lessons.has(x)).forEach(x=>related.append(link(lessons.get(x).title,lessonURL(x))));
    aside.append(related);
    const action=el('nav','article-actions');action.setAttribute('aria-label',t('Lesson navigation'));
    if(route && idx>0)action.append(link(t('← Previous'),lessonURL(sequence[idx-1],true),'button'));
    if(!route)action.append(completionButton(id));
    const next=idx+1<sequence.length?link(t('Next: {0} →',lessons.get(sequence[idx+1]).title),lessonURL(sequence[idx+1],route),'button primary'):link(route?t('Finish tour →'):t('Explore another chapter →'),'#library','button primary');
    if(route)next.onclick=()=>{if(!completed.has(id))mark(id);};
    action.append(next);body.append(action);append(layout,body,aside);main.append(layout);
  }
  function modeDemo() {
    const modes=[
      ['KDE','kde',t('Windows overlap, with a title bar and buttons above each app.')],
      [t('Individual'),'individual',t('Each app keeps its own tiled or floating behavior.')],
      [t('Force tiling'),'tiled',t('Windows fit beside each other in one shared layout.')],
      [t('Force floating'),'floating',t('Windows overlap. Hold Super and drag to place them.')]
    ];
    const root=append(el('section','demo mode-demo'),label(t('PRACTICE PICTURE · YOUR DESKTOP DOES NOT CHANGE')));
    const bar=el('div','mode-bar'),controls=el('div','demo-controls'),stage=el('div','demo-stage'),output=el('p','demo-output');
    let selected=0;const cycle=button('KDE',()=>update((selected+1)%modes.length),'chip active');
    cycle.setAttribute('aria-label',t('Cycle practice window mode'));
    append(bar,el('span','','1   2   3   4   +'),cycle,el('span','',t('Open apps')));
    const choices=modes.map(([name,id],i)=>{
      const item=button(name,()=>update(i),'chip');item.dataset.mode=id;controls.append(item);return item;
    });
    [t('Files'),t('Notes')].forEach((name,i)=>stage.append(append(el('div','demo-window'+(i?' second':'')),el('span','demo-title',name),el('span','mini-buttons','− □ ×'))));
    output.setAttribute('aria-live','polite');
    function update(index){
      selected=index;const [name,id,description]=modes[index];
      cycle.textContent=name;stage.className='demo-stage mode-'+id;
      choices.forEach((item,i)=>{item.classList.toggle('active',i===index);item.setAttribute('aria-pressed',String(i===index));});
      output.textContent=name+' — '+description;
    }
    append(root,bar,controls,stage,output);update(0);return root;
  }
  function cubeDemo(){const root=append(el('section','demo'),label(t('TRY IT HERE · THE FOUR-FACE RULE')),el('p','page-intro',t('A model of the taskbar. This does not change your actual Cube setting.')));const bar=el('div','demo-bar'),out=el('p','demo-output');let enabled=true,count=4;const toggle=button('',()=>{enabled=!enabled;count=4;update();},'chip');function update(){toggle.textContent=enabled?t('Cube enabled · click to disable'):t('Cube disabled · click to enable');toggle.setAttribute('aria-pressed',String(enabled));bar.replaceChildren(el('span','',enabled?t('Four faces, per monitor'):t('Flexible workspaces')));for(let i=1;i<=count;i++)bar.append(button(String(i),e=>{},'selected'));const plus=button('+',()=>{count++;update();},'');plus.disabled=enabled;plus.setAttribute('aria-label',enabled?t('Add workspace unavailable while Cube is enabled'):t('Add a practice workspace'));bar.append(plus);out.textContent=enabled?t('The + button is unavailable. Disable Cube to add workspaces.'):t('The + button is available. Try adding another workspace here.');}append(root,toggle,bar,out);update();return root;}
  function normalize(text){return text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/\+/g,t(' plus ')).replace(/[^a-z0-9]+/g,' ').trim();}
  const aliases={wobly:'wobbly',minimizer:'minimize',minimise:'minimize',minimising:'minimize',screencast:'record',fps:'fps',qemu:'vm',bios:'firmware',screenshot:'capture',esp:'escape',guilded:'gilded',super:'super',virtualization:'vm',nitro:'nos',ark:'archive'};
  function tokens(q){return normalize(q).split(/\s+/).filter(Boolean).filter(x=>!['how','do','i','the','a','an','to','is','my','can','why','it'].includes(x)).map(x=>aliases[x]||x);}
  const index=data.lessons.map(l=>({kind:'lesson',id:l.id,title:l.title,summary:l.summary,chapter:l.chapter,image:l.image,text:normalize([l.title,l.summary,l.where,l.tags,...l.steps,...l.keys,l.note,...(l.gallery||[]).map(i=>i.title)].join(' ')),titleText:normalize(l.title+' '+l.tags)}));
  data.tools.forEach(g=>g.tools.forEach(t=>index.push({kind:'tool',id:t.id,title:t.title,summary:t.description,chapter:g.title,text:normalize([t.title,t.description,t.keywords||'',g.title,'control panel system tool'].join(' ')),titleText:normalize(t.title)})));
  index.push({kind:'feedback',id:'feedback',title:t('Send feedback to Xetal in Echo'),summary:t('Add Xetal as a friend, send a request, and share a clear bug report.'),chapter:t('Community'),text:normalize(t('feedback bug bugs report echo xetal friend request add friends username help support contact')),titleText:normalize(t('Send feedback to Xetal in Echo'))});
  function results(query){main.append(label(t('SEARCH THE WHOLE DESKTOP')),el('h1','page-title',query?t('Let’s find your answer.'):t('What would you like to discover?')));let level='All levels',video='Everything';const count=el('div','results-heading'),list=el('div');function update(l,m){level=l;video=m;const tt=tokens(query);const found=index.map(x=>({...x,score:tt.reduce((n,t)=>n+(x.titleText.includes(t)?6:x.text.includes(t)?1:0),0),match:tt.every(t=>x.text.includes(t)||x.titleText.includes(t))})).filter(x=>x.match&&(level==='All levels'||(x.kind==='lesson'&&lessons.get(x.id).level===level))&&(video==='Everything'||(x.kind==='lesson'&&lessons.get(x.id).clip))).sort((a,b)=>b.score-a.score);list.replaceChildren();count.textContent=query?(found.length===1?t('1 result for “{0}”',query):t('{0} results for “{1}”',found.length,query)):(found.length===1?t('1 result'):t('{0} results',found.length));announce(count.textContent);found.forEach(x=>{const a=link('',x.kind==='lesson'?lessonURL(x.id):x.kind==='tool'?'#tool/'+x.id:'#feedback','search-result');const thumb=x.image?image(x.image,''):el('span','glyph',x.kind==='tool'?'▦':'↗');append(a,thumb,append(el('div'),label(x.kind==='lesson'?chapters.get(x.chapter).title:x.kind==='tool'?t('Control Panel')+' · '+x.chapter:t('Community')),el('h3','',x.title),el('p','',x.summary)),el('span','','→'));list.append(a);});if(!found.length)list.append(append(el('div','empty'),el('h2','',t('Try a different trail.')),el('p','',t('Use a shorter phrase such as “cube”, “record”, “force floating”, “icons”, or “VM”.')),link(t('Browse every lesson'),'#library','button')));}append(main,filters(update),count,list);update(level,video);}
  function shortcutPage(){append(main,label(t('KEEP THE GOOD ONES CLOSE')),el('h1','page-title',t('Small keys. Big possibilities.')),el('p','page-intro',t('These are the shipped defaults. Super is the Windows/Command-style modifier. Your saved choices in Fusion Settings → Hotkeys take precedence.')),append(el('div','callout'),el('strong','',t('Cube changes the number keys')),document.createTextNode(t('With Cube enabled, use faces 1–4 on the pointer’s monitor. Number keys 5–0 and the taskbar + control are unavailable.'))),button(t('Print shortcut reference'),()=>window.print(),'button'));const groups=new Map();data.shortcuts.forEach(s=>{if(!groups.has(s.category))groups.set(s.category,[]);groups.get(s.category).push(s);});groups.forEach((items,category)=>{main.append(heading(category));const table=el('table','reference');table.append(append(el('thead'),append(el('tr'),el('th','',t('Keys')),el('th','',t('Action')))));const body=el('tbody');items.forEach(s=>body.append(append(el('tr'),append(el('td'),el('kbd','',s.keys)),el('td','',s.title))));table.append(body);main.append(table);});}
  function toolPage(id){append(main,label(t('A PLACE FOR EVERY JOB')),el('h1','page-title',t('Inside Control Panel.')),el('p','page-intro',t('Open Control Panel from Apps and search for a tool by name. This inventory comes from the bundled Control Panel. Availability and package tools depend on your distribution and installed dependencies.')));let chosen=null;data.tools.forEach(group=>{const section=el('section','section');section.append(heading(group.title));const grid=el('div','tool-grid');group.tools.forEach(tool=>{const n=el('article','tool');n.id='tool-'+tool.id;append(n,el('small','',t('Control Panel').toUpperCase()+' / '+group.title.toUpperCase()),el('h3','',tool.title),el('p','',tool.description));if(id===tool.id){n.style.borderColor='var(--accent)';chosen=n;}grid.append(n);});section.append(grid);main.append(section);});if(chosen)setTimeout(()=>chosen.scrollIntoView({block:'center'}),0);}
  const reportText=t('Hyper Fusion feedback\n\nType: bug / idea / usability\nSummary:\n\nSteps to reproduce:\n1.\n2.\n3.\n\nExpected:\nActual:\nHow often:\n\nDesktop version / update:\nDistribution:\nAffected app or tool:\nTheme and mixed components:\nMonitor setup / scale:\nCube enabled? Workspace layout/buttons overrides?\nVM edition and launch mode (if relevant):\n\nScreenshot / short recording:\nRelevant error message:\n');
  async function copy(text,fallback){try {if(navigator.clipboard){await navigator.clipboard.writeText(text);toast(t('Copied. Paste it into your Echo conversation.'));return;}}catch(_){}const field=fallback||el('textarea');if(!fallback){field.value=text;field.style.position='fixed';field.style.opacity='0';document.body.append(field);}field.focus();field.select();const ok=document.execCommand('copy');if(!fallback)field.remove();toast(ok?t('Copied. Paste it into Echo.'):t('Select the text and use your browser’s Copy command.'));}
  function feedback(){document.title=t('Send Feedback · Hyper Fusion Tour');append(main,label(t('GOOD DESKTOPS GROW THROUGH CONVERSATION')),el('h1','page-title',t('Let’s make it better, together.')),el('p','page-intro',t('Found a bug, have an idea, or want to share your setup? Add Xetal in Echo and start a conversation. The steps below guide you; nothing is sent automatically.')));const grid=el('div','feedback-grid'),friend=el('section','friend-card');append(friend,append(el('div','echo-avatar'),image('echo.webp','Echo',false)),el('h2','',t('Say hello to Xetal.')),append(el('div','handle'),el('span','','@xetal'),button(t('Copy username'),()=>copy(data.feedback.username))));const ol=el('ol','friend-steps');[t('Download and open Echo, then create an account or sign in.'),t('In the Friends area, choose Add friend (the + person control).'),t('Search for Xetal. Check the account username xetal in the results, then select Send request.'),t('Wait for the friend request to be accepted. Open Xetal from Friends / Direct messages to start your conversation.'),t('Send your feedback, screenshot, or short clip. Include enough detail to reproduce a bug.')].forEach(t=>ol.append(el('li','',t)));friend.append(ol);const dl=link(t('Download Echo  ↗'),data.feedback.download,'button primary');dl.target='_blank';dl.rel='noopener noreferrer';friend.append(dl);const report=el('section','report');append(report,el('h2','',t('A useful report starts here.')),el('p','',t('Fill in what you know. Short and specific is better than a wall of logs.')));const labelEl=el('label','sr-only',t('Feedback message template'));labelEl.htmlFor='report-template';const text=el('textarea');text.id='report-template';text.value=reportText;append(report,labelEl,text,button(t('Copy my report'),()=>copy(text.value,text),'button primary'),el('p','feedback-foot',t('The form stays in this page. It is not uploaded or saved as you type. Review attachments for personal details, passwords, or account tokens before sending.')));append(grid,friend,report);main.append(grid);main.append(append(el('section','section route-banner'),el('div','route-number','◉'),append(el('div'),el('h3','',t('Show it in a few seconds.')),el('p','',t('Print captures a region. Alt + F9 starts and stops a screen recording.'))),link(t('Learn to record →'),lessonURL('recording'),'button')));}
  function notFound(){append(main,label(t('A SMALL DETOUR')),el('h1','page-title',t('This page isn’t on the map.')),el('p','page-intro',t('The lesson may have moved with an update. Search for its topic or return to the guide.')),link(t('Back to the tour'),'#home','button primary'));}
  function render(scroll=true){document.querySelectorAll('video').forEach(v=>v.pause());main.replaceChildren();const raw=(location.hash||'#home').slice(1);const [path,query='']=raw.split('?');const [type,id]=path.split('/');const qp=new URLSearchParams(query);document.title=t('Discover Hyper Fusion · Desktop Tour');let active=type==='chapter'?id:type==='lesson'?lessons.get(id)?.chapter:null;document.querySelectorAll('[data-chapter]').forEach(a=>{a.classList.toggle('active',a.dataset.chapter===active);if(a.dataset.chapter===active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});if(type!=='search')search.value='';if(type==='home'||!type)home();else if(type==='chapter')chapters.has(id)?library(id):notFound();else if(type==='library')library();else if(type==='lesson')article(id,qp.get('route')==='first');else if(type==='search'){const q=qp.get('q')||'';if(document.activeElement!==search)search.value=q;results(q);}else if(type==='shortcuts')shortcutPage();else if(type==='feedback')feedback();else if(type==='tools'||type==='tool')toolPage(id);else notFound();main.append(footer());progress();if(scroll){window.scrollTo({top:0,behavior:'instant'});if(document.activeElement!==search)main.focus({preventScroll:true});}closeNav();}
  window.addEventListener('hashchange',()=>render());render();
})();
