import React, {useEffect, useRef, useState} from "react"
import {createRoot} from "react-dom/client"
import {Atom, ArrowUp, ArrowUpRight, PanelLeft, Plus, X, FlaskConical, RotateCw, MessageSquare, CheckCircle2, Sparkles, Quote} from "lucide-react"
import {Button} from "./ui/button"
import {Card} from "./ui/card"
import {Textarea} from "./ui/textarea"
import {Separator} from "./ui/separator"
import "./theme.css"
import "./assistant.css"

const desk = new URLSearchParams(location.search).has("record")
const bridge = window.webkit?.messageHandlers?.workspace
const panel = new URLSearchParams(location.search).has("panel")
const pct = (value,n=5)=>(100*value).toFixed(n)+"%"
const current = ()=>location.hash.slice(1)
const drafts = new Map()
async function api(path="/api", body) {
  const response = await fetch(path,body && {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
  const data = await response.json()
  if (!response.ok) throw Error(data.error || "未能读取课题")
  return data
}
function Answer({text}) {
  return text.split(/(\[[^\]\n]+\]\(https?:\/\/[^\s)]+\)|\*\*[^*\n]+\*\*|^#{1,5} .+$)/gm).map((part,i)=>{
    const link = part.match(/^\[(.+)\]\((https?:\/\/.+)\)$/)
    if (link) return <a key={i} href={link[2]} target="_blank" rel="noopener noreferrer">{link[1]} ↗</a>
    if (part.startsWith("**") || /^#+ /.test(part)) return <strong key={i}>{part.replace(/^#+ |^\*\*|\*\*$/g,"")}</strong>
    return part
  })
}
const isExample = item => item.id==="ni-al-1200k"
const recordName = item => isExample(item) ? "内置示例" : "实验 "+item.id.slice(1,7)
function Status({item,running=false}) {
  const [tone,label] = running ? ["active","进行中"] : ({
    verified:["ok","证据复查通过"], complete:["neutral","计算完成"], saved:["neutral","待复查"],
    rejected:["error","复查未通过"], incomplete:["warn","证据不完整"], stopped:["warn","实验中断"],
    pending:["active","准备中"]
  }[item.status] || ["neutral","讨论"])
  return <span className={"status "+tone}>{label}</span>
}
function RecordLink({item,id,busy,close}) {
  const study=item.kind==="study"
  return <a className="record" href={"#"+item.id} aria-current={id===item.id?"page":undefined} onClick={close}>
    {study?<FlaskConical/>:<MessageSquare/>}
    <span><span className="subject">{item.title}</span>
      <small>{study?recordName(item)+" · ":""}{busy===item.id?"进行中":item.updated?new Date(item.updated*1000).toLocaleString("zh-CN",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"}):"查看记录"}</small>
    </span>
  </a>
}
function Experiment({doc,verify,busy}) {
  const [page,change] = useState("计算结果")
  const [preview,view] = useState(null)
  const [content,display] = useState("")
  const r = doc.result, base="/files/"+doc.id+"/"
  const files = {"完整报告":"report.md","实验笔记":"notebook.json","研究记录":"ledger.jsonl","基准数据":"baseline/result.json","扫描数据":"curve.csv"}
  if(r) for(const [title,file] of Object.entries({"Agent 提案":"proposal","求解结果":"result","最优性证书":"certificate","证明":"proof","验证回执":"receipts"})) files[title]=r.trial+"/"+file+".json"
  useEffect(()=>{
    if(!preview) return
    const controller=new AbortController()
    fetch(base+preview,{signal:controller.signal}).then(async response=>{
      if(!response.ok) throw Error()
      const text=await response.text()
      if(!controller.signal.aborted) display(preview.endsWith(".json") && text.length<500000 ? JSON.stringify(JSON.parse(text),null,2) : text)
    }).catch(()=>{if(!controller.signal.aborted) display("文件缺失或无法读取，请复查证据。")})
    return ()=>controller.abort()
  },[preview,base])
  return <>
    <div className="line"><h1>{doc.title}</h1><Status item={doc} running={!!doc.action && doc.action!=="ask"}/></div>
    <div className="tabs">{["计算结果","研究过程","文件与证据"].map(name=>
      <button key={name} aria-pressed={name===page} onClick={()=>change(name)}>{name}</button>)}</div>
    {page==="计算结果" && (r ? <>
      <Card className="result">
        <div className="label">模型预测 · 1200 K · 101325 Pa · alni_dupin</div>
        <h2>铝占 {pct(r.al,4)}，其余为镍</h2>
        <p>目标是让 γ′ 占 40%–60%，尽量接近一半。</p>
        <dl className="metrics">
          <div><dt>基准配比 · 铝占 22%</dt><dd>γ′ 占 {pct(r.baseline,2)}</dd></div>
          <div><dt>调整后 · DiscOpt</dt><dd>γ′ 占 {pct(r.primary)}</dd></div>
          <div><dt>独立复算 · pycalphad</dt><dd>γ′ 占 {pct(r.independent)}</dd></div>
        </dl>
        <a href={base+"curve.png"} target="_blank" rel="noopener"><img src={base+"curve.png"} alt="查看大图"/></a>
        <Button id="verify" variant="outline" size="sm" disabled={busy} onClick={verify}><CheckCircle2/>复查证据</Button>
        {doc.checks && <small className={doc.status==="verified"?"ok":"error"}>{doc.status==="verified" ? "上次复查 "+new Date(doc.checkedAt*1000).toLocaleString("zh-CN") : "证据复查未通过。"+JSON.stringify(doc.checks.errors)}</small>}
      </Card>
        <p className="note">两套程序使用同一数据库。复查通过说明推导和数值符合模型条件，真实合金的相分数仍需实测。</p>
      </> : <><p>{doc.question}</p>{["incomplete","rejected"].includes(doc.status) && <Button disabled={busy} onClick={verify}>重新复查</Button>}</>)}
    {page==="研究过程" && <article>
      <h2>研究问题</h2><p>{doc.question}</p>
      {r && <>
        <h2>基准计算</h2><p>铝占 22% 时，γ′ 占 {pct(r.baseline,2)}。目标范围为 40%–60%。</p>
        <h2>Agent 的调整依据</h2><p>{r.revision}</p>
        <h2>验证范围</h2><p>Prolog 检查了杠杆定律和本轮数值约束。八个候选相都参与计算。按一摩尔原子计，模型内吉布斯能与全局最优值相差至多 {Number(r.gap).toFixed(6)} J。这个界限约束能量，相分数仍有数值误差。两种 BCC 相的证书要求占位率至少为 0.5。</p>
      </>}
    </article>}
    {page==="文件与证据" && <>
      <div className="file-grid">{Object.entries(files).map(([title,file])=>
        <Button key={file} size="sm" variant={preview===file?"secondary":"outline"} onClick={()=>{if(preview!==file){display("");view(file)}}}>{title}</Button>)}</div>
      {preview && <><a className="origin-file" href={base+preview} target="_blank" rel="noopener">{preview} ↗</a>
        <pre className="raw">{content || "正在读取…"}</pre></>}
    </>}
  </>
}
function Discussion({doc,run,busy,compose}){
  const r=doc.result
  const link="/?record#"+doc.id
  return <section className="task-context">
    <div className="line"><strong>{doc.title}</strong><Status item={doc} running={!!doc.action && doc.action!=="ask"}/></div>
    {r && <p>调整后，模型预测 γ′ 占 {pct(r.primary,2)}。真实材料还需实测。</p>}
    <div className="line">
      <Button asChild variant="outline" size="sm"><a href={link} target="_blank" rel="noopener"
        onClick={e=>{if(bridge){e.preventDefault();bridge.postMessage({action:"open",id:doc.id})}}}>查看实验记录<ArrowUpRight/></a></Button>
      <Button variant="ghost" size="sm" disabled={busy} onClick={run}><RotateCw/>重新实验</Button>
    </div>
    {!doc.messages.length && r && <div className="chips">
      <Button size="sm" variant="outline" onClick={()=>compose("为什么要调整配比？")}>为什么调整配比？</Button>
      <Button size="sm" variant="outline" onClick={()=>compose("下一步要实测什么才能检验模型预测？")}>下一步测什么？</Button>
    </div>}
  </section>
}
function Assistant() {
  const [id,select] = useState(current)
  const [data,show] = useState({projects:[]})
  const [draft,write] = useState("")
  const [drawer,toggle] = useState(false)
  const [error,fail] = useState("")
  const [sending,send] = useState(false)
  const [epoch,reload] = useState(0)
  const dialog=useRef(), scroll=useRef()
  const {latest,projects} = data
  const doc=data.doc?.id===id ? data.doc : undefined
  useEffect(()=>{
    if(!desk) bridge?.postMessage({action:"select",id})
    const channel=new BroadcastChannel("f-scientist-activity")
    channel.onmessage=()=>reload(n=>n+1)
    return ()=>channel.close()
  },[id])
  const busy=!!data.busy || sending || !data.topic
  useEffect(()=>{
    const change=()=>{select(current());toggle(false);write(drafts.get(current()) || "");fail("")}
    window.addEventListener("hashchange",change)
    return ()=>window.removeEventListener("hashchange",change)
  },[])
  useEffect(()=>{
    drafts.set(id,draft)
    window.addQuote=text=>{
      const next=(draft?draft+"\n":"")+text.replace(/^/gm,"> ")+"\n"
      if(next.length>5000) return false
      compose(next)
      return true
    }
  },[id,draft])
  useEffect(()=>{
    let active=true,timer
    async function refresh(){
      try {
        const list=await api()
        const project=list.projects.find(p=>p.id===id)
        const last=list.projects.find(p=>p.kind==="study" && ["verified","saved","complete"].includes(p.status))
        const item=project || (!desk && last)
        const detail=item && await api("/api/"+item.id)
        if(!active) return
        show({...list,doc:project && detail,latest:!project && detail})
        fail("")
        if(list.busy || detail?.action) timer=setTimeout(refresh,1600)
      } catch {
        if(active){fail("暂时无法读取课题，正在重新连接。");timer=setTimeout(refresh,3500)}
      }
    }
    refresh()
    return ()=>{active=false;clearTimeout(timer)}
  },[id,epoch])
  useEffect(()=>{
    if(desk) return
    scroll.current.scrollTop=doc?.messages.length ? scroll.current.scrollHeight : 0

  },[doc?.id,doc?.action,doc?.messages.length])
  async function submit(action,question=""){
    if(busy) return
    send(true);fail("")
    try{
      const result=await api("/api",{action,question,id:doc?.id===id?id:""})
      const channel=new BroadcastChannel("f-scientist-activity")
      channel.postMessage("refresh")
      channel.close()
      if(action==="ask"){drafts.delete(id);if(current()===id) write("")}
      if(current()===id && result.id!==id) location.hash=result.id
      else reload(n=>n+1)
    }catch(err){fail(err.message)}finally{send(false)}
  }
  function compose(text){
    write(text)
    requestAnimationFrame(()=>{const input=document.getElementById("question");input.focus();input.setSelectionRange(text.length,text.length);input.scrollTop=input.scrollHeight})
  }
  function run(){toggle(false);document.getElementById("task").value=data.topic;dialog.current.showModal()}
  if(desk) return <main className="desk">
    <header>{bridge ? <Button size="sm" variant="ghost" onClick={()=>bridge.postMessage({action:"close"})}>← 返回笔记本</Button> :
      <a href={"/#"+id}>返回讨论</a>}
      {doc && <span className="current" title={doc.id}>{recordName(doc)}</span>}
    </header>
    <div id="scroll" ref={scroll}><div className="wrap">
      {doc?.kind==="study" ? <Experiment key={doc.id} doc={doc} verify={()=>submit("verify")} busy={busy}/> :
        <p>{data.topic?"未找到这份实验记录。":"正在读取实验记录…"}</p>}
      {doc?.action && doc.action!=="ask" && <p role="status">{doc.action==="verify"?"正在复查证据…":doc.progress}</p>}
      {(error || doc?.error) && <p className="error">{error||doc.error}</p>}
    </div></div>
  </main>
  const result=latest?.result
  const groups=[["研究讨论",projects.filter(p=>p.kind==="ask")],["实验记录",projects.filter(p=>p.kind==="study"&&!isExample(p))],["示例",projects.filter(isExample)]]
  const recent=projects.filter(p=>!isExample(p) && p.id!==latest?.id).slice(0,3)
  return <>
    {drawer && <button className="veil" aria-label="收起讨论与实验记录" onClick={()=>toggle(false)}/>}
    <aside className={drawer?"visible":""}>
      {!panel && <div className="brand">F-Scientist</div>}
      <Button asChild variant="outline"><a href="#new" onClick={()=>toggle(false)}><Plus/>新建讨论</a></Button>
      <Button variant="ghost" onClick={run} disabled={busy}><FlaskConical/>运行镍铝实验</Button>
      <Separator/>
      <nav>{groups.map(([name,items])=>items.length>0 &&
        <section key={name}><small>{name}</small>{items.map(item=>
          <RecordLink key={item.id} item={item} id={id} busy={data.busy} close={()=>toggle(false)}/>)}</section>)}</nav>
      {!panel && <Button variant="outline" asChild><a href="http://127.0.0.1:18189/notebooks/" target="_blank" rel="noopener">打开笔记本<ArrowUpRight/></a></Button>}
    </aside>
    <main>
      <header><Button id="menu" variant="ghost" size="icon-sm" aria-label="讨论与实验记录" onClick={()=>toggle(true)}><PanelLeft/></Button>
        <a href="#home">科研 Agent</a>
        {doc && <span className="current" title={doc.kind==="study"?doc.id:doc.title}>{doc.kind==="study"?recordName(doc):doc.title}</span>}
        {data.busy && data.busy!==id ? <a href={"#"+data.busy}>查看进行中的任务 →</a> : <Button asChild variant="ghost" size="icon-sm"><a href="#new" title="新建讨论" aria-label="新建讨论"><Plus/></a></Button>}
      </header>
      {doc?.kind==="study" && <Discussion doc={doc} run={run} busy={busy} compose={text=>compose(draft+text)}/>}
      <div id="scroll" ref={scroll}><div className="wrap">
        {!doc &&
          <>
            <h1>{id==="new"?"新建研究讨论":"想研究什么？"}</h1>
            <div className="chips">
              <Button variant="outline" size="sm" onClick={()=>compose(draft+"请解释这段内容，哪些是前提，哪些是结论？")}><Quote/>{panel?"解释选文":"解释一段文字"}</Button>
              <Button variant="outline" size="sm" onClick={()=>compose(draft+"有哪些可能的解释？下一次观测怎样区分它们？")}><Sparkles/>设计验证方案</Button>
            </div>
            {id!=="new" && result && <section className="recent"><small>最近的实验</small>
              <RecordLink item={latest} id={id} busy={data.busy}/></section>}
            {id!=="new" && <Button size="sm" variant="outline" disabled={busy} onClick={run}><FlaskConical/>运行镍铝实验</Button>}
            {id!=="new" && recent.length>0 && <section className="recent"><small>继续研究</small>
              {recent.map(item=><RecordLink key={item.id} item={item} id={id} busy={data.busy}/>)}
            </section>}
          </>}
        <section aria-live="polite">{doc?.messages.map((m,i)=>m.role==="user"?<div className="user" key={i}>{m.text}</div>:
          <div key={i} className="reply"><div className="label"><Atom size={16}/>科研 Agent</div><Answer text={m.text}/></div>)}</section>
        <div role="status">{doc?.action && <p className="dim">{{ask:"Agent 正在分析你的问题…",study:doc.progress,verify:"正在复查原始证据和证明…"}[doc.action]}</p>}
        {(error || doc?.error) && <p className="error">{error || doc.error}</p>}</div>
      </div></div>
      <footer>
        <form id="chat" onSubmit={e=>{e.preventDefault();submit("ask",draft.trim())}}>
          <Textarea id="question" aria-label="给科研 Agent 的问题" placeholder={doc?.kind==="study"?"追问这次实验…":doc?"继续讨论…":panel?"提问，或按 ⌘K 引用选文…":"描述你观察到的现象…"} value={draft} onChange={e=>write(e.target.value)} maxLength={5000} required onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();if(draft.trim()) e.target.form.requestSubmit()}}}/>
          <div className="line"><span className="label"><Atom size={16}/>Codex</span><Button size="icon-sm" disabled={busy || !draft.trim() || draft.length>5000} aria-label="发送" title="发送"><ArrowUp/></Button></div>
        </form>
        <small>问题和相关上下文将发送给 Codex</small>
      </footer>
    </main>
    <dialog ref={dialog} aria-label="运行镍铝实验">
      <form onSubmit={e=>{e.preventDefault();dialog.current.close();submit("study",document.getElementById("task").value.trim())}}>
        <div className="line"><h2>运行镍铝实验</h2><Button type="button" variant="ghost" size="icon-sm" aria-label="关闭" onClick={()=>dialog.current.close()}><X/></Button></div>
        <p>从铝占 22% 的样本出发，由 Agent 选择下一次配比。两套求解器分别计算，Prolog 检查推导和数值约束。</p>
        <label htmlFor="task">研究问题</label><Textarea id="task" maxLength={5000} rows={6} required/>
        <p className="dim">固定条件为 1200 K、101325 Pa，目标为 γ′ 占 40% 至 60%，尽量接近 50%。</p>
        <Button disabled={busy}>开始计算</Button>
      </form>
    </dialog>
  </>
}
createRoot(document.getElementById("root")).render(<Assistant/>)
