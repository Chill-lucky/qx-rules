"use strict";

const $ = selector => document.querySelector(selector);
const el = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);
const types = {
  "DOMAIN-SUFFIX":"域名后缀", DOMAIN:"完整域名", "DOMAIN-KEYWORD":"关键词",
  "DOMAIN-WILDCARD":"通配域名", "IP-CIDR":"IPv4 网段", "IP-CIDR6":"IPv6 网段"
};
const clients = {
  qx:"Quantumult X", clash:"Clash / Mihomo", loon:"Loon",
  surge:"Surge", shadowrocket:"Shadowrocket", stash:"Stash",
  egern:"Egern", singbox:"sing-box", v2ray:"V2Ray"
};
const clientHelp = {
  qx:"订阅合并到 [filter_remote]，如有兜底条目，将它放在 [filter_local] 末尾。已有的 force-policy 会覆盖清单策略。",
  clash:"合并 rule-providers 和 rules，放在兜底规则 MATCH 之前。通配符建议使用 Mihomo 1.19.13 或更新版本。",
  loon:"订阅合并到 [Remote Rule] 并开启资源自动更新。如有兜底条目，将它放在 [Rule] 末尾。通配符需要 Loon build 1008 或更新版本。",
  surge:"合并到 [Rule]，放在 FINAL 前。远程清单每 24 小时刷新。",
  shadowrocket:"合并到 [Rule]，放在 FINAL 前。请在客户端开启规则集自动更新。",
  stash:"把 rule-providers 和 rules 合并进当前配置，保留 classical 和 text 设置，规则放在 MATCH 前。",
  egern:"把 rule_set 条目合并进 rules，放在兜底规则前。远程清单每 24 小时刷新。",
  singbox:"适用于 sing-box 1.11 及以上。合并 route.rule_set 和 route.rules，并核对 direct 及自定义出站标签。远程 JSON 每 24 小时刷新。",
  v2ray:"下载所选分类的 .dat 文件到 V2Ray 资源目录，合并 routing.rules 并核对出站标签。更新文件后重新加载内核，自动下载取决于客户端。"
};
const legacy = new Set(["ibkr-trading"]);
const telegramSource = "https://core.telegram.org/resources/cidr.txt";
const paths = {
  lock:"M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
  profiles:"M12 3v12m-5-5 5 5 5-5M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3",
  mark:"M6 19V6m0 13c0-8 12-3 12-13 M3 8l3-3 3 3m6 0 3-3 3 3",
  rules:"M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1",
  groups:"M3 4h7l2 3h9v13H3ZM3 10h18",
  sources:"M2 12a10 10 0 1 1 20 0 10 10 0 1 1-20 0M2 12h20M12 2c6 5 6 15 0 20-6-5-6-15 0-20Z",
  network:"M9 3h6v5H9ZM2 16h6v5H2Zm14 0h6v5h-6ZM5 16v-4h14v4m-7-8v4",
  check:"M12 2 3 6v6q0 6 9 10 9-4 9-10V6ZM8 12l3 3 5-6",
  links:"M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2",
  history:"M3 12a9 9 0 1 0 2-6L3 9M3 3v6h6m3-2v6l3 2",
  add:"M12 5v14M5 12h14", close:"m6 6 12 12M6 18 18 6", up:"m6 15 6-6 6 6",down:"m6 9 6 6 6-6",
  prev:"m15 6-6 6 6 6",next:"m9 6 6 6-6 6",menu:"M3 6h18M3 12h18M3 18h18",
  cloud:"M6 18a5 5 0 0 1-1-10 7 7 0 0 1 13 1 4.5 4.5 0 1 1 0 9M12 21V11m-4 4 4-4 4 4",
  sync:"M21 4v6h-6m6 0A9 9 0 0 0 4 8M3 20v-6h6m-6 0a9 9 0 0 0 17 2",
  repo:"M6 3h14v18H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3M4 16h16M8 7h7",
  edit:"m4 16 12-12a2.8 2.8 0 0 1 4 4L8 20l-5 1ZM14 6l4 4",
  delete:"M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7",
  copy:"M8 8h13v13H8V8ZM15 5V3H3v12h2", search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6",
  info:"M2 12a10 10 0 1 1 20 0 10 10 0 1 1-20 0M12 11v5M12 7v.5",
  external:"M9 5H4v15h15v-5M13 4h7v7M20 4 10 14",
};
function icon(name, size=17) {
  return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${paths[name]}"/></svg>`;
}
function btn(action, label, symbol, key="", cls="plain", disabled=false) {
  return `<button type="button" class="${cls}" data-action="${action}" data-key="${esc(key)}" title="${esc(label)}" aria-label="${esc(label)}" ${disabled?"disabled":""}>${symbol?icon(symbol):""}${cls.includes("icon")?"":esc(label)}</button>`;
}
const tool = (action,label,symbol,key="",disabled=false) => btn(action,label,symbol,key,
  symbol==="delete"?"icon remove":"icon", disabled);
function options(map, selected) {
  return Object.entries(map).map(([id,name]) => `<option value="${esc(id)}" ${id===selected?"selected":""}>${esc(name)}</option>`).join("");
}
function external(url,label) {
  return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ${icon("external",14)}</a>`;
}
const empty = label => `<div class="empty">${icon("rules",26)}${esc(label)}</div>`;
const note = label => `<div class="note">${icon("info")}<div>${esc(label)}</div></div>`;
const policy = name => `<span class="tag ${["DIRECT","REJECT"].includes(name.toUpperCase())?name.toLowerCase():""}">${esc(name)}</span>`;
function heading(title, description="", action="") {
  return `<div class="spread heading"><div><h1>${esc(title)}</h1><p class="hint">${esc(description)}</p></div>${action}</div>`;
}
function tabs(action,map,current) {
  return `<div class="tabs">${Object.entries(map).map(([id,name])=>btn(action,name,null,id,"plain"+(id===current?" selected":""))).join("")}</div>`;
}
const screens = {rules:"分流规则", groups:"分类与策略", profiles:"完整配置", sources:"上游与排除",check:"规则检查",history:"变更记录", links:"分流片段"};
const pageSize=20;
let state, config, preview, toastTimer, loginTimer;
let screen="rules", category="", query="", kind="", page=1, client="qx", view="manual";
if (location.hash==="#profiles") screen="profiles";
let busy=false, error="", stale=false;
const groups = () => config.groups;
const group = id => groups().find(g => g.id===id);
const choices = () => Object.fromEntries(groups().map(g => [g.id,g.name]));
const changed = () => !!state && JSON.stringify(state.config)!==JSON.stringify(config);
const color = id => "c"+[...id].reduce((sum,c)=>sum+c.charCodeAt(0),0)%6;
const label = id => `<span class="row"><i class="dot ${color(id)}"></i>${esc(group(id)?.name||id)}</span>`;
const latest = () => preview||state;
const count = id => latest().report.groups.find(g=>g.id===id)?.count||0;
const mergeLabel = () => !preview&&changed()?"上次合并":"合并后";
const activeOverlap = c => c.groups.filter(id=>group(id)?.enabled).length>1;
const conflict = c => !c.ordered && activeOverlap(c);

function toast(text) {
  clearTimeout(toastTimer);
  el("toast").textContent=text;
  toastTimer=setTimeout(()=>el("toast").textContent="", 3300);
}
async function request(path, body) {
  const init=body?{method:"POST",headers:{"Content-Type":"application/json","X-Rule-Console":"1"},body:JSON.stringify(body)}:{};
  const response=await fetch("/api/"+path, {...init,cache:"no-store"});
  const data=await response.json();
  if (!response.ok) {
    if (response.status===409) stale=true;
    throw new Error(data.error || "请求失败，请重试");
  }
  return data;
}
function displayMessage() {
  const msg = error || state?.notice;
  el("message").innerHTML = msg ? `<div class="${error?"error":"note"}" role="alert">${icon("info")}<div class="grow">${esc(msg)}
    ${!state?btn("retry","重新加载","sync"):stale||(!state.online&&state.dirty)?`<div class="notice-actions">${btn("download","导出当前草稿",null,"","")}${btn("reload","读取最新工作区","sync","","")}${btn("sync","重新载入 GitHub 版本","cloud","","")}</div>`:""}</div>${state?tool("dismiss","关闭提示","close"):""}</div>`:"";
}
async function run(task, message="处理中…") {
  if (busy) return;
  busy=true;
  document.body.classList.add("busy");
  if (state) el("status").textContent=message;
  if (dialog.open && el("form")) {
    const submit=el("form").querySelector("button[type=submit]");
    if (submit) {
      submit.dataset.initial=submit.textContent;
      submit.textContent=message;
    }
  }
  try {
    error="";
    await task();
  } catch (e) {
    const dialogError=el("dialog-error");
    if (el("dialog").open && dialogError && !stale) {
      dialogError.hidden=false;
      dialogError.textContent=e.message;
    } else {
      el("dialog").close();
      document.body.classList.remove("show-nav");
      error=e.message==="Failed to fetch"?"管理后台未响应，请重新启动后再试。":e.message;
      displayMessage();
      window.scrollTo(0,0);
    }
  } finally {
    busy=false;
    document.body.classList.remove("busy");
    if (state) header();
    const submit=dialog.querySelector("button[data-initial]");
    if (submit) submit.textContent=submit.dataset.initial;
  }
}
function load(data) {
  state=data;
  config=structuredClone(data.config);
  if (!group(category)) category="";
  preview=null;
  stale=false;
  error="";
  render();
}
function update() {
  preview=null;
  view="manual";
  page=1;
  error="";
  render();
}
function header() {
  const unsaved=changed(), draft=unsaved||state.dirty;
  const status=unsaved?"未保存":state.dirty?"本地草稿":state.online?"已同步":"本地版本";
  el("top").innerHTML=`${btn("menu","打开导航","menu","","icon mobile")}
    <span class="grow status"><i class="dot ${draft?"pending":state.online?"ok":""}"></i><span id="status">${status}</span></span>
    ${screen==="profiles"?
      (unsaved?btn("save","保存规则草稿",null,"",""):"")+'<span class="private-badge row">'+icon("lock",15)+'仅本机生成</span>':
      tool("sync","从 GitHub 重新载入","sync")+btn("save","保存草稿",null,"","",!unsaved)+
      btn("publish","发布到 GitHub","cloud","","publish"+(draft?" ready":""))}`;
}
function sidebar() {
  const route=(key,title,marker,n="",isActive=false)=>`<button type="button" class="plain ${isActive?"active":""}" data-action="route" data-key="${esc(key)}" title="${esc(title)}" ${isActive?'aria-current="page"':""}>${marker}<span class="grow ellipsis">${esc(title)}</span><span class="count">${n}</span></button>`;
  const pos=el("side-scroll")?.scrollTop||0;
  const opened=new Set([...el("sidebar").querySelectorAll(".ai-services[open] button")].map(b=>b.dataset.key));
  const groupRoute=g=>route("g:"+g.id,g.name,`<i class="dot ${color(g.id)}"></i>`,count(g.id),screen==="rules"&&category===g.id);
  // Keep priority visible if a non-AI category is moved between two companies.
  const items=groups(), links=[];
  for (let i=0;i<items.length;) {
    if (!items[i].id.startsWith("ai-")) {
      links.push(groupRoute(items[i++]));
      continue;
    }
    const companies=[];
    while (items[i]?.id.startsWith("ai-")) companies.push(items[i++]);
    const active=screen==="rules"&&companies.find(g=>g.id===category);
    const expanded=active||companies.some(g=>opened.has("g:"+g.id));
    links.push(`<details class="ai-services" ${expanded?"open":""}>
      <summary class="row ${active?"active":""}">${icon("next",15)}
        <span class="grow ellipsis">AI 服务${active?`<small class="ellipsis">${esc(active.name)}</small>`:""}</span>
        <span class="count">${companies.length} 家</span></summary>
      <div class="ai-companies">${companies.map(groupRoute).join("")}</div>
    </details>`);
  }
  el("sidebar").innerHTML=`<div class="brand row"><div class="mark">${icon("mark",24)}</div>分流管理</div>
    <div class="side-scroll" id="side-scroll"><nav class="nav">${Object.entries(screens).map(([id,name])=>route(id,name,icon(id,18),id==="rules"?groups().reduce((n,g)=>n+count(g.id),0):"",screen===id&&(screen!=="rules"||!category))).join("")}</nav>
    <div class="side-title spread">规则分类 · ${mergeLabel()} ${tool("new-group","添加分类","add")}</div>
    <nav class="nav" aria-label="规则分类">${links.join("")}</nav></div>
    <div class="side-bottom">${state.canPublish?"":btn("login","连接 GitHub","cloud","","fill")}
    <a href="https://github.com/${esc(state.repo)}" target="_blank" rel="noopener noreferrer">${icon("repo",15)}<span class="ellipsis grow">${esc(state.repo)}</span>${icon("external",13)}</a>
    <div class="row muted"><i class="dot ${state.workflow?"ok":""}"></i>${state.workflow?"已配置自动构建":"自动构建待连接"}</div></div>`;
  el("side-scroll").scrollTop=pos;
  el("sidebar").querySelector('[aria-current="page"]')?.scrollIntoView({block:"nearest",inline:"nearest"});
}
function render() {
  header();
  sidebar();
  displayMessage();
  el("page").innerHTML=({rules:rulesPage,groups:groupsPage,profiles:profilePage,sources:sourcesPage,links:linksPage,check:checkPage,history:historyPage})[screen]();
  if (screen==="profiles") bindProfile();
  if (screen==="rules") {
    el("query").oninput=e=>{query=e.target.value;page=1;table()};
    el("kind").onchange=e=>{kind=e.target.value;page=1;table()};
    table();
  }
}
function rulesPage() {
  const selected=group(category);
  const total=selected?count(category):groups().reduce((n,g)=>n+count(g.id),0);
  const manual=selected?selected.rules.length:groups().reduce((n,g)=>n+g.rules.length,0);
  const sub=`自定义 ${manual} 条 · ${mergeLabel()} ${total} 条 · ${selected?"策略 "+selected.policy+(selected.enabled?"":" · 未纳入配置片段"):groups().length+" 个分类"}`;
  return heading(selected?.name||"分流规则",sub,btn("new-rule","添加规则","add","","primary"))+`
    <div class="toolbar">
      <label class="search">${icon("search")}<input id="query" type="search" placeholder="搜索域名、IP、分类或策略" aria-label="搜索规则" value="${esc(query)}"><kbd>⌘ K</kbd></label>
      <select id="kind" aria-label="规则类型">${options({"":"全部类型",...types},kind)}</select>
      ${tabs("view",{manual:"自定义",merged:"合并预览"},view)}
    </div><div id="table"></div>`;
}
function table() {
  const needle=query.trim().toLowerCase();
  const rows=[];
  for (const g of groups()) {
    if (category && g.id!==category) continue;
    const rules=view==="manual"?g.rules:latest().report.groups.find(r=>r.id===g.id)?.rules||[];
    rules.forEach((rule,i)=>{
      const [type,value]=rule.split(",");
      if (kind && kind!==type) return;
      if (needle && ![rule,g.policy,g.name,g.id,types[type]].join(" ").toLowerCase().includes(needle)) return;
      rows.push({id:g.id,type,value,i});
    });
  }
  const pages=Math.max(1,Math.ceil(rows.length/pageSize));
  page=Math.min(page,pages);
  const start=(page-1)*pageSize;
  const lines=rows.slice(start,start+pageSize).map(({id,type,value,i})=>{
    const key=id+":"+i;
    const actions=view==="manual"?tool("edit-rule","编辑或移动规则","edit",key)+tool("delete-rule","删除规则","delete",key):btn("exclude-rule","排除",null,key);
    return `<tr><td><div class="row target">${icon(type.startsWith("IP-")?"network":"sources",15)}<span>${esc(value)}</span></div></td>
      <td class="rule-type">${esc(types[type]||type)}</td><td>${label(id)}</td><td>${policy(group(id).policy)}</td>
      <td><div class="actions">${actions}</div></td></tr>`;
  }).join("");
  el("table").innerHTML=`<div class="panel">${lines?`<table class="rules"><thead><tr><th>匹配内容</th><th>规则类型</th><th>分类</th><th>策略</th><th class="right">操作</th></tr></thead><tbody>${lines}</tbody></table>
    <div class="pager"><span>${start+1}–${Math.min(start+pageSize,rows.length)} / ${rows.length} 条</span><div class="row">
    ${tool("prev","上一页","prev","",page===1)}${page} / ${pages}${tool("next","下一页","next","",page===pages)}</div></div>`:empty(query||kind?"没有匹配的规则":category&&view==="manual"&&count(category)?"暂无自定义规则，请点「合并预览」查看上游规则":"当前分类还没有规则")}</div>`;
}
function groupsPage() {
  return heading("分类与策略","配置片段按下方顺序生成。取消勾选后，单独的订阅链接仍然可用。",btn("new-group","添加分类","add","","primary"))+`
    <div class="panel">${groups().map((g,i)=>`<div class="spread list-item">
      <div class="grow"><strong>${label(g.id)}</strong><div class="hint mono">${esc(g.id)} · 自定义 ${g.rules.length} 条 · ${mergeLabel()} ${count(g.id)} 条</div></div>
      ${policy(g.policy)}
      <label class="row"><input type="checkbox" data-group="${esc(g.id)}" ${g.enabled?"checked":""}>纳入配置</label>
      <div class="actions">${tool("up","上移","up",g.id,!i)}${tool("down","下移","down",g.id,i===groups().length-1)}${tool("edit-group","编辑分类","edit",g.id)}${legacy.has(g.id)?"":tool("delete-group","删除分类","delete",g.id)}</div>
    </div>`).join("")}
    <div class="spread list-item">
      <div class="grow"><strong>兜底策略</strong><p class="hint">以上规则都未匹配时使用。留空可沿用客户端原有的最终规则。</p></div>
      ${config.final_policy?policy(config.final_policy):"<small>沿用客户端</small>"}
      ${tool("edit-final","编辑兜底策略","edit")}
    </div></div>`;
}
function sourcesPage() {
  return heading("上游与排除","上游规则与自定义规则合并后，再按排除清单过滤。")+`<div class="stack">${groups().map(g=>
    `<section class="panel"><div class="spread panel-head"><h3>${label(g.id)}</h3><div class="actions">
    ${btn("new-exclude","添加排除","add",g.id)}${btn("new-source","添加上游","add",g.id,"")}</div></div>
    ${g.sources.map((src,i)=>`<div class="row list-item"><label class="row"><input type="checkbox" data-source="${esc(g.id)}:${i}" ${src.enabled?"checked":""}>${src.enabled?"已启用":"未启用"}</label><code class="grow">${esc(src.url)}</code><div class="actions">${tool("edit-source","编辑上游","edit",g.id+":"+i)}${tool("delete-source","移除上游","delete",g.id+":"+i)}</div></div>`).join("")}
    ${g.exclude.map((s,i)=>`<div class="row list-item"><span class="tag reject">排除</span><code class="grow">${esc(s)}</code>${tool("delete-exclude","撤销排除","delete",g.id+":"+i)}</div>`).join("")}
    ${g.sources.length+g.exclude.length?"":'<p class="pad muted small">仅使用自定义规则</p>'}</section>`).join("")}</div>`;
}
function v2rayAssets(data) {
  const rows = data.report.groups.map(g => {
    const textUrl = data.links.v2ray[g.id];
    const files = (g.v2ray_files || []).map(file => {
      const href = new URL(encodeURIComponent(file), textUrl).href;
      return `<div class="row asset"><a href="${esc(href)}" download="${esc(file)}" target="_blank" rel="noopener noreferrer">${esc(file)} ${icon("external",13)}</a>
        ${tool("copy-asset","复制文件地址","copy",g.id+":"+file)}</div>`;
    });
    return `<div class="list-item spread"><div class="chip-row">${label(g.id)}${group(g.id).enabled?"":"<small>未纳入片段</small>"}</div>
      <div class="asset-list">${files.join("")}</div></div>`;
  });
  return `<section class="panel"><div class="panel-head"><h3>V2Ray 数据文件</h3></div>${rows.join("")}</section>`;
}

function linksPage() {
  const data=latest();
  const draft=changed()||state.dirty;
  const available=Object.fromEntries(Object.entries(clients).filter(([key])=>data.links[key]));
  return heading("分流片段","用于合并到已有配置。初次接入请下载完整配置，其中已包含节点来源、DNS 和策略组。",btn("route","生成完整配置","profiles","profiles","primary"))+`
    <div class="stack"><div class="client-picker">${tabs("client",available,client)}</div>
    ${draft?note("当前显示草稿配置，发布成功后远程链接才会返回新版规则。"):""}
    ${note(config.final_policy?`兜底策略为 ${config.final_policy}。请替换已有兜底规则，确保末尾只保留一条最终规则。`:"此片段未指定兜底策略。请保留客户端原有的最终规则，并将其放在末尾。")}
    <section class="panel"><div class="spread panel-head"><div class="grow"><h3>${esc(clients[client])} 配置片段</h3><p class="hint">${esc(clientHelp[client])}</p></div>${btn("copy-snippet","复制片段","copy","","primary",!data.snippets[client])}</div><pre>${esc(data.snippets[client]||"请先将分类纳入配置")}</pre></section>
    ${client==="v2ray"?v2rayAssets(data):""}
    <section class="panel"><div class="panel-head"><h3>${client==="v2ray"?"规则源文本":"单独订阅"}</h3></div>${groups().map(g=>{
      const url=data.links[client][g.id];
      return `<div class="list-item row"><div class="grow"><div class="chip-row">${label(g.id)} ${policy(g.policy)} ${g.enabled?"":"<small>未纳入片段</small>"}</div><div class="mono">${esc(url||"尚未生成")}</div></div>${btn("copy-link","复制链接","copy",g.id,"",!url)}</div>`;
    }).join("")}</section></div>`;
}


function checkPage() {
  const {groups:stats,warnings,conflicts}=latest().report;
  const active=conflicts.filter(conflict);
  const ordered=conflicts.filter(c=>c.ordered&&activeOverlap(c));
  const ignored=conflicts.filter(c=>!activeOverlap(c));
  const results=(title,items,open)=>`<details class="panel pad" ${open?"open":""}><summary>${title} · ${items.length} 条</summary>
    ${items.length?`<div class="scroll"><table><thead><tr><th>匹配范围重叠的规则</th><th>涉及分类</th></tr></thead><tbody>
      ${items.map(c=>`<tr><td><code>${esc(c.rule)}</code></td><td>${c.groups.map(id=>esc(group(id)?.name||id)).join("、")}</td></tr>`).join("")}
    </tbody></table></div>`:empty("没有需要处理的跨分类重叠")}</details>`;
  return heading("规则检查","检查跨分类的相同规则、上级域名后缀和重叠网段。",btn("refresh","重新检查","sync","",""))+
    `<div class="stack">${warnings.map(note).join("")}<section class="panel scroll"><table>
    <thead><tr><th>分类</th><th>合并后</th><th>已去重</th><th>已排除</th></tr></thead><tbody>
    ${stats.map(g=>`<tr><td>${label(g.id)}</td><td>${g.count}</td><td>${g.duplicates}</td><td>${g.excluded}</td></tr>`).join("")}
    </tbody></table></section>${results("需要核对的重叠",active,true)}${ordered.length?results("按顺序优先匹配的例外",ordered,false):""}${ignored.length?results("涉及未纳入片段的分类",ignored,false):""}</div>`;
}
function diff(report) {
  const deleted=Object.entries(report.deleted||{}).map(([id,rules])=>({id,removed:rules,added:[],count:0}));
  return [...report.groups,...deleted].map(g=>{
    const summary=`${esc(group(g.id)?.name||g.id)}　<span class="good">+${g.added.length}</span>　<span class="bad">−${g.removed.length}</span>`;
    if (!g.added.length && !g.removed.length) return `<div class="row">${summary}</div>`;
    const added=g.added.slice(0,100);
    const removed=g.removed.slice(0,100-added.length);
    return `<details><summary>${summary}</summary><div class="diff mono">
      ${added.length+removed.length<g.added.length+g.removed.length?"<small>仅展示前 100 条变更，统计包含全部条目。</small>":""}
      ${added.map(rule=>`<div class="good">+ ${esc(rule)}</div>`).join("")}
      ${removed.map(rule=>`<div class="bad">− ${esc(rule)}</div>`).join("")}
      </div></details>`;
  }).join("");
}
function historyPage() {
  const report=latest().report;
  const time=report.time?new Date(report.time).toLocaleString("zh-CN",{hour12:false}):"";
  return heading("变更记录",preview||state.dirty?"当前草稿与已发布规则的差异":"最近一次构建中的增删明细",btn("refresh","预览变更","sync","",""))+
    `<div class="stack"><section class="panel pad stack"><div class="spread"><h3>${preview||state.dirty?"变更预览":"构建记录"}</h3><small>${esc(time)}</small></div>
    ${diff(report)}</section><div class="spread">${external("https://github.com/"+state.repo+"/commits/main/","GitHub 历史版本")}${external("https://github.com/"+state.repo+"/actions","自动构建记录")}</div></div>`;
}
const dialog=el("dialog");
function modal(title, body, submit="确定", action, cls="primary") {
  dialog.innerHTML=`<form id="form"><div class="dialog-head spread"><h2 id="dialog-title">${esc(title)}</h2>${tool("close","关闭","close")}</div>
    <div class="dialog-body stack">${body}<div id="dialog-error" class="error" role="alert" hidden></div></div>
    <div class="dialog-actions">${btn("close",submit?"取消":"关闭",null,"","")}${submit?`<button type="submit" class="${cls}">${esc(submit)}</button>`:""}</div></form>`;
  dialog.setAttribute("aria-labelledby","dialog-title");
  el("form").onsubmit=event=>{
    event.preventDefault();
    if (!busy && action) run(async()=>{
      el("dialog-error").hidden=true;
      await action(Object.fromEntries(new FormData(event.target)));
    });
  };
  if (!dialog.open) dialog.showModal();
  else dialog.querySelector("[autofocus]")?.focus();
}
dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault()});
dialog.addEventListener("close",()=>clearTimeout(loginTimer));
function confirmAction(title, description, label, callback, destructive=false) {
  modal(title,`<p>${esc(description)}</p>`,label,async()=>{dialog.close();await callback()},destructive?"danger":"primary");
}
function editRule(id,index,isExclude=false) {
  const current=group(id)?.rules[index];
  const [type,value]=(current||"DOMAIN-SUFFIX,").split(",");
  const title=isExclude?"添加排除":current?"编辑规则":"添加规则";
  modal(title,`<label>规则分类<select name="id" required>
      <option value="" disabled ${id?"":"selected"}>请选择分类</option>${options(choices(),id)}</select></label>
    <label>规则类型<select name="type" id="rule-type">${options(types,type)}</select></label>
    <label>匹配内容<input required type="text" id="value" name="value" value="${esc(value)}" maxlength="506" spellcheck="false" autofocus>
    <small>${isExclude?"按类型和内容精确排除，适用于上游与自定义规则。":"网址请仅填写域名，不含协议和路径。"}</small></label>`,
    current?"保存修改":"添加",fields=>{
      const target=group(fields.id);
      if (!target) throw Error("请选择分类");
      const list=isExclude?target.exclude:target.rules;
      const value=fields.value.trim().toLowerCase();
      if (!value||value.includes(",")||/\s/.test(value)) throw Error("请填写一条有效的匹配内容");
      if (fields.type.startsWith("IP-")&&!value.includes("/")) throw Error("请输入带前缀长度的网段，例如 192.0.2.0/24");
      if (fields.type.startsWith("DOMAIN")&&/[:/]/.test(value)) throw Error("请仅填写域名，去掉协议和路径");
      const rule=fields.type+","+value;
      const same=current&&fields.id===id;
      if (list.includes(rule)&&!(same&&current===rule)) throw Error("该分类中已存在相同条目");
      if (same) list[index]=rule;
      else {
        list.unshift(rule);
        if (current) group(id).rules.splice(index,1);
      }
      dialog.close();
      if (!isExclude) {
        if (category||!current||fields.id!==id) category=fields.id;
        query=kind="";
        screen="rules";
      }
      update();
    });
  const example={"DOMAIN-SUFFIX":"example.com",DOMAIN:"app.example.com","DOMAIN-KEYWORD":"example","DOMAIN-WILDCARD":"*.example.com","IP-CIDR":"192.0.2.0/24","IP-CIDR6":"2001:db8::/32"};
  el("rule-type").onchange=()=>{el("value").placeholder=example[el("rule-type").value]};
  el("rule-type").onchange();
}
function policyOptions() {
  const names=new Set(["DIRECT","REJECT",...groups().map(g=>g.policy)]);
  if (config.final_policy) names.add(config.final_policy);
  return `<datalist id="policies">${[...names].map(p=>`<option value="${esc(p)}"></option>`).join("")}</datalist>`;
}
function editFinal() {
  modal("编辑兜底策略",`<label>兜底策略<input name="final_policy" list="policies" maxlength="64" value="${esc(config.final_policy)}" placeholder="留空沿用客户端设置" autofocus>
    ${policyOptions()}<small>可选 DIRECT、REJECT 或客户端已有的策略组。留空时配置片段不生成最终规则。</small></label>`,
    "保存修改",values=>{
      const value=values.final_policy.trim();
      config.final_policy=/^(DIRECT|REJECT)$/i.test(value)?value.toUpperCase():value;
      dialog.close();
      update();
    });
}
function editGroup(g) {
  modal(g?"编辑分类":"添加分类",`<label>分类名称<input name="name" required maxlength="64" value="${esc(g?.name)}" placeholder="例如，流媒体" autofocus></label>
    <label>订阅标识<input name="id" required pattern="[0-9a-z][a-z0-9_\\-]{0,47}" maxlength="48" value="${esc(g?.id)}" placeholder="media" ${g?"readonly":""}>
    <small>${g?"标识用于生成固定订阅地址。":"用小写字母或数字开头，可用短横线和下划线。创建后标识固定。"}</small></label>
    <label>客户端策略组<input name="policy" required maxlength="64" list="policies" value="${esc(g?.policy)}" placeholder="选择或输入策略组名称">
    ${policyOptions()}</label>
    <label class="row"><input name="enabled" type="checkbox" ${!g||g.enabled?"checked":""}>纳入配置片段</label>`,
    g?"保存修改":"创建分类",values=>{
      if (!g && group(values.id)) throw Error("订阅标识已被使用");
      const fields={name:values.name.trim(),policy:values.policy.trim(),enabled:!!values.enabled};
      if (!fields.name||!fields.policy) throw Error("请填写分类名和策略组");
      if (g) Object.assign(g,fields);
      else {
        groups().push({id:values.id,...fields,rules:[],exclude:[],sources:[]});
        screen="rules";
        category=values.id;
        query=kind="";
        toast("请为新分类添加规则或启用上游");
      }
      dialog.close();
      update();
    });
}
function editSource(id,index) {
  const sources=group(id).sources;
  const src=sources[index];
  modal(src?"编辑上游":"添加上游",`<label>上游规则文件<input name="url" type="url" required value="${esc(src?.url)}" autofocus maxlength="1024" placeholder="https://raw.githubusercontent.com/…">
    <small class="wrap">支持公开 GitHub Raw 清单及 Telegram 官方网段文件 ${telegramSource}。链接将公开，请勿包含密钥。</small></label>
    <label class="row"><input type="checkbox" name="enabled" ${!src||src.enabled?"checked":""}>启用该上游</label>`,
    src?"保存修改":"添加",fields=>{
      const url=fields.url.trim();
      if (url!==telegramSource&&!/^https:\/\/raw\.githubusercontent\.com\/[\w.-]+\/[\w.-]+\/[\w.-]+\/[\w.!+@/-]+$/.test(url)) throw Error("请填写公开的 GitHub Raw HTTPS 文件地址或 Telegram 官方网段文件地址");
      if (sources.some((s,i)=>i!==index&&s.url===url)) throw Error("此上游已存在");
      const edited={url,enabled:!!fields.enabled};
      if(src) sources[index]=edited;
      else sources.push(edited);
      dialog.close();
      update();
    });
}
async function copy(value) {
  try {
    await navigator.clipboard.writeText(value);
    toast("已复制到剪贴板");
  } catch {
    modal("手动复制",`<textarea rows="8" id="copy-text" readonly>${esc(value)}</textarea>`,"");
    el("copy-text").select();
  }
}
async function compile() {
  preview=await request("preview",{config,revision:state.revision});
}
async function navigate(key) {
  const selected=key.startsWith("g:");
  const next=selected?"rules":key;
  if (["history","check","links"].includes(next)&&changed()&&!preview) await compile();
  screen=next;
  if (location.hash==="#profiles" || next==="profiles") history.replaceState(null,"",next==="profiles"?"#profiles":location.pathname);
  category=selected?key.slice(2):"";
  page=1;
  query=kind="";
  view="manual";
  document.body.classList.remove("show-nav");
  render();
  window.scrollTo(0,0);
}
async function persist(method) {
  const data=await request(method,{config,revision:state.revision});
  dialog.close();
  load(data);
  toast(method==="save"?"已保存本地草稿":"已提交到 GitHub");
}
async function publish() {
  await compile();
  const conflicts=preview.report.conflicts.filter(conflict);
  const warnings=[...preview.report.warnings];
  if (conflicts.length) warnings.unshift(`有 ${conflicts.length} 条规则涉及多个已启用分类，可在「规则检查」中查看。`);
  modal("发布到 GitHub",`<p>本次将更新公开仓库 <strong>${esc(state.repo)}</strong>。规则和上游链接均可公开访问。</p>
    <div class="stack">${diff(preview.report)}</div>
    <div><h3>配置片段顺序</h3>${groups().filter(g=>g.enabled).map(g=>`<div class="spread hint">${label(g.id)}${policy(g.policy)}</div>`).join("")||'<p class="hint">没有启用的分类</p>'}</div>
    ${config.final_policy?`<div class="spread hint">兜底策略 ${policy(config.final_policy)}</div>`:""}
    ${warnings.map(note).join("")}`,state.canPublish?"确认发布":"连接 GitHub",state.canPublish?()=>persist("publish"):login);
}
async function login() {
  const data=await request("login",{});
  const url=new URL(data.url);
  if (url.origin!=="https://github.com") throw Error("授权页面地址无效");
  modal("连接 GitHub",`<p>在 GitHub 的设备授权页面输入下方验证码，完成后回到这里。</p>
    <div class="spread"><span class="code" id="auth-code">${esc(data.code)}</span>${tool("copy-code","复制验证码","copy")}</div>
    <a class="button primary" target="_blank" rel="noopener noreferrer" href="${esc(url.href)}">打开 GitHub 授权页面 ${icon("external",15)}</a><small>正在等待授权…</small>`,"");
  const start=Date.now();
  async function poll() {
    if (!dialog.open||!el("auth-code")) return;
    try {
      const status=await request("auth");
      if (!dialog.open||!el("auth-code")) return;
      if (status.status==="ok") {
        const fresh=await request("state");
        state.canPublish=fresh.canPublish;
        state.notice=fresh.notice;
        state.online=fresh.online;
        dialog.close();
        render();
        toast("已连接 GitHub，请检查并发布");
      } else if (status.status==="error" || Date.now()-start>600000) {
        throw Error(status.error||"验证码已过期，请重新连接");
      } else loginTimer=setTimeout(poll,3500);
    } catch (e) {
      if (!el("auth-code")) return;
      el("dialog-error").hidden=false;
      el("dialog-error").textContent=e.message;
    }
  }
  loginTimer=setTimeout(poll,3000);
}
function download() {
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([JSON.stringify(config,null,2)],{type:"application/json"}));
  link.download="rules-draft.json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}


async function act(action,key) {
  const [id,indexText]=key.split(":");
  const index=Number(indexText);
  const g=group(id);
  switch(action) {
    case "menu": document.body.classList.toggle("show-nav"); break;
    case "retry": load(await request("state")); break;
    case "dismiss": error=""; state.notice=""; displayMessage(); break;
    case "route": await navigate(key); break;
    case "close": dialog.close(); break;
    case "save": await persist("save"); break;
    case "publish": await publish(); break;
    case "login": document.body.classList.remove("show-nav"); await login(); break;
    case "download": download(); break;
    case "reload":
      confirmAction("读取最新工作区","将重新读取本机最近保存的版本，并放弃当前窗口中未保存的编辑。","确认读取",async()=>load(await request("state")),true);
      break;
    case "sync": {
      const sync=async()=>{
        load(await request("sync",{revision:state.revision}));
        toast("已重新载入 GitHub 版本");
      };
      if (changed()||state.dirty||stale) {
        confirmAction("重新载入 GitHub 版本","这会用远程规则替换当前编辑内容及本地草稿。","确认重新载入",sync,true);
      } else await sync();
      break;
    }
    case "refresh": await compile(); render(); break;
    case "client": if(client!==key){client=key; profileMode=""; render();} break;
    case "input-mode": if(profileMode!==key){ profileMode=key; render(); } break;
    case "clear-source": render(); el("profile-source")?.focus(); break;
    case "export-profile": await exportProfile(); break;
    case "copy-link": await copy(latest().links[client][id]); break;
    case "copy-asset": await copy(new URL(encodeURIComponent(indexText),latest().links.v2ray[id]).href); break;
    case "copy-snippet": await copy(latest().snippets[client]); break;
    case "copy-code": {
      await navigator.clipboard.writeText(el("auth-code").textContent);
      dialog.querySelector("small").textContent="验证码已复制，等待授权…";
      break;
    }
    case "view":
      if (key==="merged"&&changed()&&!preview) await compile();
      view=key; page=1; render(); break;
    case "next":
    case "prev":
      page+=action==="next"?1:-1;
      table();
      window.scrollTo(0,0);
      break;
    case "edit-rule": editRule(id,index); break;
    case "new-rule": editRule(category); break;
    case "new-exclude": editRule(id,undefined,true); break;
    case "exclude-rule": {
      const rule=latest().report.groups.find(r=>r.id===id).rules[index];
      confirmAction("排除规则",`在「${g.name}」中排除 ${rule}？`,"添加排除",()=>{
        if (!g.exclude.includes(rule)) g.exclude.unshift(rule);
        screen="sources";
        update();
      });
      break;
    }
    case "new-group": document.body.classList.remove("show-nav"); editGroup(); break;
    case "edit-group": editGroup(g); break;
    case "edit-final": editFinal(); break;
    case "up":
    case "down": {
      const target=groups().indexOf(g);
      groups().splice(target,1);
      groups().splice(target+(action==="up"?-1:1),0,g);
      update();
      break;
    }
    case "delete-group":
      if (legacy.has(id)) throw Error("该分类有兼容订阅地址，可在配置中停用");
      confirmAction("删除分类",`删除「${g.name}」和其中的规则？发布后此分类的链接将失效。`,"删除",()=>{
        config.groups=groups().filter(item=>item.id!==id);
        update();
      },true);
      break;
    case "new-source": editSource(id); break;
    case "edit-source": editSource(id,index); break;
    case "delete-rule":
    case "delete-source":
    case "delete-exclude": {
      const [list,title]={
        "delete-rule":[g.rules,"删除规则"],
        "delete-source":[g.sources,"移除上游"],
        "delete-exclude":[g.exclude,"撤销排除"],
      }[action];
      confirmAction(title,`确认从「${g.name}」移除 ${list[index].url||list[index]}？`,title,()=>{
        list.splice(index,1);
        update();
      },true);
      break;
    }
  }
}
document.addEventListener("click",event=>{
  const button=event.target.closest("button[data-action]");
  if (!button || button.disabled) return;
  const {action,key=""}=button.dataset;
  run(()=>act(action,key),action==="login"?"正在连接…":action==="sync"?"正在同步…":action==="export-profile"?"正在生成…":"正在处理…");
});
document.addEventListener("change",event=>{
  const {group:id,source}=event.target.dataset;
  if (id) group(id).enabled=event.target.checked;
  else if (source) {
    const [slug,index]=source.split(":");
    group(slug).sources[index].enabled=event.target.checked;
  } else return;
  update();
});
document.addEventListener("keydown",event=>{
  if (dialog.open) return;
  if (event.key==="Escape") document.body.classList.remove("show-nav");
  if ((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==="k") {
    event.preventDefault();
    if (!el("query")) navigate("rules");
    el("query").focus();
  }
});
window.addEventListener("hashchange",()=>{
  if(location.hash==="#profiles" && state && screen!=="profiles")run(()=>navigate("profiles"));
});
window.addEventListener("beforeunload",event=>{
  if (changed()) {event.preventDefault();event.returnValue=true}
});
run(async()=>load(await request("state")));
