import React, {useEffect, useRef, useState} from "react"
import {createRoot} from "react-dom/client"
import {Atom, ArrowUp, ArrowUpRight, PanelLeft, Plus, X, FlaskConical, RotateCw, MessageSquare, CheckCircle2, Sparkles, Quote, ArrowRight} from "lucide-react"
import {Button} from "./ui/button"
import {Card} from "./ui/card"
import {Textarea} from "./ui/textarea"
import {Separator} from "./ui/separator"
import "./theme.css"
import "./assistant.css"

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
function Study({doc,run,verify,busy}) {
  const r = doc.result, base="/files/"+doc.id+"/"
  const files = {"完整报告":"report.md","实验笔记":"notebook.json","研究记录":"ledger.jsonl","基准数据":"baseline/result.json","扫描数据":"curve.csv"}
  if(r) for(const [title,file] of Object.entries({"Agent 提案":"proposal","求解结果":"result","最优性证书":"certificate","证明":"proof","验证回执":"receipts"})) files[title]=r.trial+"/"+file+".json"
  return <>
    <div className="line"><h1>{doc.title}</h1><Button variant="outline" size="sm" disabled={busy} onClick={run}><RotateCw/>重新实验</Button></div>
    {!r ? <><p>{doc.question}</p>{["incomplete","rejected"].includes(doc.status) && <Button disabled={busy} onClick={verify}>重新复查</Button>}</> :
    <>
      <div className="context"><Status item={doc} running={doc.action==="verify"}/></div>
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
      <details><summary>Agent 为什么调整配比？</summary><p>{doc.question}</p><p>{r.revision}</p></details>
      <details><summary>证明和证书能说明什么？</summary><p>Prolog 检查了杠杆定律和本轮数值约束。八个候选相都参与了模型计算。按一摩尔原子计，模型内的吉布斯能与全局最优值相差至多 {Number(r.gap).toFixed(6)} J。该界限只约束能量，相分数仍有数值误差。两种 BCC 相的证书要求占位率至少为 0.5。实际材料还需实测。</p></details>
      <details><summary>报告与原始证据</summary><div className="links">{Object.entries(files).map(([title,file])=><a key={file} href={base+file} target="_blank" rel="noopener">{title} ↗</a>)}</div></details>
    </>}
  </>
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
  const {doc,latest,projects} = data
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
        const item=project || last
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
    scroll.current.scrollTop=doc?.messages.length && (doc.kind==="ask" || doc.action==="ask" || scroll.current.dataset.pending==="ask") ? scroll.current.scrollHeight : 0
    scroll.current.dataset.pending=doc?.action || ""
  },[doc?.id,doc?.action,doc?.messages.length])
  async function submit(action,question=""){
    if(busy) return
    send(true);fail("")
    try{
      const result=await api("/api",{action,question,id:doc?.id===id?id:""})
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
      <div id="scroll" ref={scroll}><div className="wrap">
        {doc ? doc.kind==="study" && <Study doc={doc} run={run} verify={()=>submit("verify")} busy={busy}/> :
          <>
            <h1>{id==="new"?"新建研究讨论":"想研究什么？"}</h1>
            <div className="chips">
              <Button variant="outline" size="sm" onClick={()=>compose(draft+"请解释这段内容，哪些是前提，哪些是结论？")}><Quote/>{panel?"解释选文":"解释一段文字"}</Button>
              <Button variant="outline" size="sm" onClick={()=>compose(draft+"有哪些可能的解释？下一次观测怎样区分它们？")}><Sparkles/>设计验证方案</Button>
            </div>
            {id!=="new" && <Card className="result panel">
              <div className="line"><span className="label"><FlaskConical size={16}/>{result ? (isExample(latest)?"内置示例":"实验记录 · "+latest.id.slice(1,7)) : "可运行的实验"}</span>{result && <Status item={latest} running={latest.action==="verify"}/>}</div>
              <h2>镍铝合金的平衡配比</h2>
              <p>{result?"在 1200 K 下，模型预测铝占 "+pct(result.al,4)+" 时，γ′ 占 "+pct(result.primary)+"。":"在 1200 K 下寻找让两相各占一半的配比。"}</p>
              {!panel && result && <img src={"/files/"+latest.id+"/curve.png"} alt="镍铝合金相分数曲线"/>}
              <div className="line"><Button size="sm" variant={result?"outline":"default"} onClick={run} disabled={busy}><FlaskConical/>{result?"重新实验":"运行实验"}</Button>
                {result && <Button asChild size="sm"><a href={"#"+latest.id}>查看结果<ArrowRight/></a></Button>}</div>
            </Card>}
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
