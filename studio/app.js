const el = id => document.getElementById(id);
const panel = new URLSearchParams(location.search).has("panel");
if (panel) {
  document.body.classList.add("panel-mode");
  document.querySelector("header a").textContent = "科研 Agent";
  el("menu").textContent = "☰";
  el("menu").title = "课题列表";
  el("tip").textContent = "发送后，问题和相关上下文将交给 Codex。";
  window.addQuote = text => {
    const input = el("question");
    const draft = (input.value ? input.value+"\n" : "") + text.replace(/^/gm, "> ") + "\n";
    if (draft.length > input.maxLength) return false;
    input.value = draft;
    input.focus();
    input.setSelectionRange(draft.length,draft.length);
    input.scrollTop = input.scrollHeight;
    return true;
  };
}
const demo = "ni-al-1200k";
const drafts = new Map();
let current = "", request = 0, timer, sending = false, catalog;
const pct = (x, digits=2) => (x * 100).toFixed(digits) + "%";
function escapeText(str) {
  return String(str).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
}
function formatted(str) {
  return escapeText(str).replace(/^#{1,5} (.+)$/gm, "<strong>$1</strong>")
    .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a target="_blank" rel="noopener noreferrer" href="$2">$1 ↗</a>');
}
async function api(path="/api", data) {
  const options = data ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)} : {};
  const response = await fetch(path,options);
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "工作台连接失败。");
  return result;
}
function sidebar() {
  el("projects").innerHTML = catalog.projects.map(p=>{
    const when = p.id === demo ? "内置案例" : new Date(p.updated*1000).toLocaleString("zh-CN",{
      month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"});
    return '<a href="#'+p.id+'" class="'+(current===p.id ? "active" : "")+'">'+escapeText(p.title)+
      '<small>'+(p.id===catalog.busy ? "进行中 · " : "")+when+'</small></a>';
  }).join("");
  el("job").hidden = !catalog.busy || catalog.busy===current;
  el("job").textContent = "查看进行中的任务 →";
  el("job").onclick = ()=> location.hash = catalog.busy;
}
function home(data) {
  const latest = catalog.projects.find(p=> p.kind==="study" && ["verified","saved","complete"].includes(p.status));
  const r = data?.result;
  if (panel) return '<div class="welcome"><h1>想讨论什么？</h1><p>选中笔记里的文字，点「引用选文」，或直接在下方提问。</p></div>'+
    '<div class="chips"><button data-prompt="请用通俗的话解释这段内容，哪些是前提，哪些是结论？">解释选文</button><button data-prompt="有哪些不同的解释？下一步做什么观测能区分它们？">设计验证方案</button></div>'+
    '<div class="panel"><div><h2>镍铝合金的平衡配比</h2>'+
    (r ? '<p>上次计算中，铝占 '+pct(r.al,4)+'，γ′ 占 '+pct(r.primary,5)+'。</p>' : '<p>在 1200 K 下寻找让两相各占一半的配比。</p>')+
    '<div class="row"><button class="primary" data-run>运行实验</button>'+
    (r ? '<a class="caption" href="#'+latest.id+'">查看结果 →</a>' : '')+'</div></div></div>';
  return '<div class="welcome"><h1>你想研究什么？</h1><p>把问题交给科研 Agent，一起梳理可能的解释，设计能检验它们的实验。</p></div>'+
    '<div class="chips"><button data-prompt="我观察到一颗恒星的亮度周期性下降。有哪些可能的解释？怎样用下一次观测区分它们？">分析天文观测</button>'+
    '<button data-prompt="怎样设计一次实验，判断温度变化会不会改变镍铝合金的两相比例？">设计材料实验</button></div>'+
    '<div class="panel"><div><span class="caption">可运行的实验</span><h2>镍铝合金的平衡配比</h2>'+
    '<p>在 1200 K 下，加入多少铝，能让 γ 和 γ′ 两种结构各占一半？</p>'+
    '<div class="row"><button class="primary" data-run>运行实验</button>'+
    (r ? '<a class="caption" href="#'+latest.id+'">查看已有结果 →</a>' : '')+
    '</div></div>'+(r ? '<a href="#'+latest.id+'"><img alt="已有实验的铝含量与相分数曲线" src="/files/'+latest.id+'/curve.png"></a>' : '')+'</div>';
}
function study(doc) {
  const r = doc.result, base="/files/"+doc.id+"/";
  const links = {"完整报告":"report.md","实验笔记":"notebook.json","研究记录":"ledger.jsonl","基准数据":"baseline/result.json","扫描数据":"curve.csv"};
  if (r) for (const [title,name] of Object.entries({"Agent 提案":"proposal.json","求解结果":"result.json","最优性证书":"certificate.json","证明":"proof.json","验证回执":"receipts.json"})) links[title]=r.trial+"/"+name;
  const artifacts = Object.entries(links).map(([name,file])=>'<a target="_blank" rel="noopener" href="'+base+file+'">'+name+' ↗</a>').join("");
  const heading = '<div class="row"><h1>'+escapeText(doc.title)+'</h1><button class="secondary" data-run>重新实验</button></div>';
  if (!r) return heading+'<p>'+escapeText(doc.question)+'</p>'+
    (["incomplete","rejected"].includes(doc.status)?'<button class="secondary" id="verify">重新复查</button>':'');
  return heading+'<div class="muted">1200 K　·　101325 Pa　·　alni_dupin</div>'+
    '<div class="panel"><div><span class="caption">计算得到的候选配比</span><h2>铝占 '+pct(r.al,4)+'，其余为镍</h2>'+
    '<p>按原子数计算，γ′ 占 '+pct(r.primary,5)+'。另一套求解器独立复算为 '+pct(r.independent,5)+'。</p>'+
    '<button id="verify" class="secondary">复查证据</button></div>'+
    '<a href="'+base+'curve.png" target="_blank" rel="noopener"><img src="'+base+'curve.png" alt="查看大图"></a></div>'+
    '<details><summary>Agent 为什么调整配比？</summary><p>'+escapeText(doc.question)+'</p><p>'+escapeText(r.revision)+'</p></details>'+
    '<details><summary>证明和证书能说明什么？</summary><p>Prolog 检查了杠杆定律和本轮数值约束。八个候选相都参与了模型计算。按一摩尔原子计，模型内的吉布斯能与全局最优值相差至多 '+Number(r.gap).toFixed(6)+' J。该数值约束能量，相分数仍有数值误差。两种 BCC 相的证书要求占位率至少为 0.5。实际材料还需实测。</p></details>'+
    '<details><summary>报告与原始证据</summary><div class="links">'+artifacts+'</div></details>'+
    (doc.messages.length ? "" : '<div class="chips"><button data-prompt="用日常语言讲讲基准配比为什么没通过，Agent 根据什么选择了新配比？">解释实验过程</button><button data-prompt="这次计算还不能说明什么？下一步该做什么实测？">讨论下一步实验</button></div>');
}
function render(doc, navigate) {
  el("crumb").textContent = doc ? " /　"+doc.title : "";
  el("content").innerHTML = doc ? (doc.kind==="study" ? study(doc) : '') : home(catalog.latest);
  el("conversation").innerHTML=(doc?.messages || []).map(m=>m.role==="user"
    ? '<div class="user">'+escapeText(m.text)+'</div>'
    : '<div class="agent">✳　科研 Agent</div><div class="answer">'+formatted(m.text)+'</div>').join("");
  const status = doc?.action;
  const message = {ask:"Agent 正在分析你的问题…",study:doc?.progress,verify:"正在读取原始数据并重新检查证明…"}[status];
  let feedback="";
  if (doc?.checks) feedback = doc.status==="verified"
    ? '<p class="ok">证据复查通过 · '+new Date(doc.checkedAt*1000).toLocaleString("zh-CN")+'</p>'
    : '<p class="error">证据复查未通过。'+escapeText(JSON.stringify(doc.checks.errors))+'</p>';
  if (doc?.error) feedback+='<p class="error">'+escapeText(doc.error)+'</p>';
  if (message) feedback+='<p>'+escapeText(message)+'</p>';
  el("feedback").innerHTML=feedback;
  el("question").placeholder=doc?.result ? "问问 Agent，为什么这个配比能通过？" : doc ? "继续追问，或补充观测数据…" : "描述你观察到的现象，或提出研究问题…";
  document.querySelectorAll("[data-run],#send,#verify").forEach(button=>button.disabled=!!catalog.busy || sending);
  if (navigate) el("scroll").scrollTop=doc?.messages.length ? el("scroll").scrollHeight : 0;
}
async function refresh(navigate=false) {
  clearTimeout(timer);
  const turn=++request;
  const key=location.hash.slice(1);
  if (current!==key) {
    drafts.set(current,el("question").value);
    current=key;
    el("question").value=drafts.get(key)||"";
    el("content").innerHTML=el("conversation").innerHTML=el("feedback").innerHTML="";
  }
  try {
    const list=await api();
    const project=list.projects.find(item=>item.id===key);
    const latest=list.projects.find(item=>item.kind==="study" && ["verified","saved","complete"].includes(item.status));
    const doc=project ? await api("/api/"+key) : null;
    if (!project && latest) list.latest=await api("/api/"+latest.id);
    if (turn!==request) return;
    const finished = !!catalog?.busy && !list.busy;
    const activeHere = catalog?.busy===key;
    catalog=list;
    sidebar();
    if (navigate || finished) render(doc,navigate || activeHere);
    else if (doc?.progress) el("feedback").textContent=doc.progress;
    if (catalog.busy || doc?.action) timer=setTimeout(()=>refresh(),2000);
  } catch(error) {
    el("feedback").textContent="工作台暂时无法读取记录，正在重新连接。";
    timer=setTimeout(()=>refresh(true),4000);
  }
}
async function submit(action,question="") {
  if (sending || !catalog || catalog.busy) return;
  sending=true;
  const key=current;
  try {
    const id=catalog.projects.some(p=>p.id===key) ? key : "";
    const data=await api("/api",{action,question,id});
    if (action==="ask") el("question").value="";
    if (data.id!==current) location.hash=data.id;
    else await refresh(true);
  } catch(e) { el("feedback").textContent=e.message; }
  finally {
    sending=false;
    document.querySelectorAll("[data-run],#send,#verify").forEach(button=>button.disabled=!!catalog.busy);
  }
}
el("chat").onsubmit=e=>{e.preventDefault();submit("ask",el("question").value.trim())};
el("question").onkeydown=e=>{
  if (e.key==="Enter" && !e.shiftKey && !e.isComposing) {e.preventDefault();el("chat").requestSubmit()}
};
el("study").onsubmit=e=>{e.preventDefault();el("experiment").close();submit("study",el("task").value.trim())};
el("close").onclick=()=>el("experiment").close();
document.addEventListener("click",e=>{
  const button=e.target.closest("button,a");
  if (button?.id==="menu") {document.body.classList.toggle("drawer");return}
  document.body.classList.remove("drawer");
  if (button?.hasAttribute("data-run")) {
    el("task").value=catalog.topic;
    el("experiment").showModal();
  }
  if (button?.id==="verify") submit("verify");
  if (button?.dataset.prompt) {
    el("question").value=(panel ? el("question").value : "")+button.dataset.prompt;
    el("question").focus();
  }
});
window.onhashchange=()=>refresh(true);
refresh(true);
