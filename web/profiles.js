"use strict";

// Only hold private sources in this page's inputs. Never attach them to config.
let profileMode="";
const profileTypes = {
  qx:{ext:"conf", modes:["url","nodes"], key:"server_local", source:"支持直接返回 Quantumult X 原生节点行的 HTTPS 订阅。", tip:"在 Quantumult X 中导入 .conf，刷新节点及分流资源。若美国候选为空，请在美国节点组切换为自动选择。"},
  clash:{ext:"yaml", modes:["url","nodes"], key:"proxies", source:"使用能返回 Clash 节点列表的 HTTPS 订阅，内容需包含 proxies。", tip:"将 YAML 导入 Mihomo 客户端并启用规则模式。本地混合代理端口为 7890。"},
  loon:{ext:"conf", modes:["url","nodes"], key:"Proxy", source:"使用 Loon 原生节点订阅链接。", tip:"在 Loon 导入配置，更新远程节点和远程规则。"},
  surge:{ext:"conf", modes:["url","nodes"], key:"Proxy", source:"使用 Surge 支持的外部策略列表订阅。", tip:"在 Surge 导入配置文件后，更新策略组和远程规则集。"},
  shadowrocket:{ext:"conf", modes:["pool","nodes"], key:"Proxy", tip:"在 Shadowrocket 的配置页导入并选用 .conf。若美国候选为空，请切换为自动选择。"},
  stash:{ext:"yaml", modes:["url","nodes"], key:"proxies", source:"使用能返回 Stash 兼容 proxies 列表的 HTTPS 节点订阅。", tip:"在 Stash 中导入 YAML，更新节点提供器和远程规则集。"},
  egern:{ext:"yaml", modes:["url","nodes"], key:"proxies", source:"使用 Egern 可识别的 HTTPS 节点订阅。", tip:"在 Egern 中导入 YAML，然后检查节点选择与规则集更新。"},
  singbox:{ext:"json", modes:["nodes"], key:"outbounds", tip:"供 sing-box 1.12+ 使用。本机混合代理端口为 7890，分流规则通过远程 JSON 刷新。"},
  v2ray:{ext:"json", modes:["nodes"], key:"outbounds", tip:"供 V2Ray 核心使用。SOCKS 端口 10808，HTTP 端口 10809。规则已内嵌，无需 .dat 文件，规则变化后请重新导出。"}
};
const modeNames={url:"订阅链接",nodes:"原生节点",pool:"首页节点"};
function profilePage(){
  const opt=profileTypes[client];
  if(!opt.modes.includes(profileMode))profileMode=opt.modes[0];
  const selected=state.config.groups.filter(g=>g.enabled);
  const policies=[...new Set([...selected.map(g=>g.policy),state.config.final_policy||"全球加速"])].filter(p=>!["DIRECT","REJECT"].includes(p.toUpperCase()));
  const count=selected.reduce((n,g)=>n+(state.report.groups.find(r=>r.id===g.id)?.count||0),0);
  const modes=Object.fromEntries(opt.modes.map(m=>[m,modeNames[m]]));
  const section=opt.ext==="conf"?"["+opt.key+"]":opt.key;
  const address=`<label>节点订阅地址<input id="profile-source" type="password" maxlength="8192" autocomplete="off" spellcheck="false" placeholder="https://…"></label>
    <p class="hint">${opt.source} 由客户端拉取，工作台不会访问该链接。</p>`;
  const nodes=`<div class="stack node-source"><label class="file-pick row">${icon("profiles",16)}<span>选择本地文件</span><input id="profile-file" type="file" accept=".conf,.ini,.json,.yaml,.yml,.txt,text/plain"></label>
    <label>或粘贴原生节点<textarea id="profile-source" rows="5" spellcheck="false" autocomplete="off" placeholder="粘贴 ${section} 中的节点，或包含它的配置文本"></textarea></label></div>
    <p class="hint">只提取 ${section} 中的独立节点，忽略原配置的其他设置。支持 ${opt.ext==="conf"?"单行节点和 .conf 配置":opt.ext==="yaml"?"YAML 和 JSON":"JSON 数组和完整 JSON 配置"}。不转换其他客户端格式。</p>`;
  return heading("完整配置","选择客户端并提供节点来源，直接下载可导入的配置文件。")+
   `<div class="stack profiles">
    <div class="client-picker">${tabs("client",clients,client)}</div>
    ${changed()?note("有未保存的规则更改。下载会使用上次保存的版本。若要使用新设置，请先保存草稿。"):state.dirty?note("当前使用已保存的草稿。远程规则链接会在发布后更新。"):""}
    <div class="profile-layout">
    <section class="panel">
      <div class="spread panel-head"><h2>${esc(clients[client])}</h2><span class="tag mono">.${opt.ext}</span></div>
      <div class="pad stack">
        ${opt.modes.length>1?`<div class="input-modes">${tabs("input-mode",modes,profileMode)}</div>`:""}
        <div>${profileMode==="url"?address:profileMode==="nodes"?nodes:note("调用 Shadowrocket 首页已导入的节点。请确保首页已有可用节点，生成文件里不包含节点凭据。")}</div>
        <div id="profile-error" class="error" role="alert" hidden></div>
        <div class="row profile-actions">${btn("export-profile","下载完整配置","profiles","","primary",!selected.length)}
          ${profileMode==="pool"?"":btn("clear-source","清空输入",null,"","plain")}</div>
        <div id="profile-result" class="note" role="status" hidden></div>
        <p class="hint private-hint">${icon("lock",15)} 仅在本机生成。节点信息不保存到草稿或 GitHub。下载的文件请妥善保管。</p>
      </div>
    </section>
    <section class="panel profile-includes">
      <div class="panel-head"><h3>文件内容</h3></div>
      <div class="pad stack">
        <div><div class="row">${icon("network",16)}<strong>常规设置和 DNS</strong></div>
          <p class="hint">${profileMode==="url"?"远程节点订阅":profileMode==="nodes"?"内嵌代理节点":"首页节点池"} · ${client==="v2ray"?"内嵌分流":"远程分流"}</p></div>
        <div><div class="row">${icon("groups",16)}<strong>${client==="v2ray"?"出站分配":"策略组"}</strong></div>
          <div class="chip-row">${policies.map(policy).join("")||"<small>内置策略</small>"}</div></div>
        <div><div class="row">${icon("rules",16)}<strong>${selected.length} 个分流分类</strong></div>
          <p class="hint">${count.toLocaleString("zh-CN")} 条规则 · 兜底使用 ${esc(state.config.final_policy||"全球加速")}</p></div>
      </div>
    </section>
    </div>
    <section class="panel pad spread profile-after"><div><h3>导入与更新</h3><p class="hint">${opt.tip}</p></div>
    ${btn("route","只取分流片段","links","links","")}</section>
  </div>`;
}

function profileNotice(id, text="") {
  const box=el(id);
  if(box){box.textContent=text;box.hidden=!text;}
}

function bindProfile(){
  const entry=el("profile-source");
  const picker=el("profile-file");
  const reset=()=>{profileNotice("profile-error");profileNotice("profile-result");};
  if(entry)entry.oninput=()=>{reset();if(picker)picker.value="";};
  if(picker)picker.onchange=()=>{
    reset();
    if(picker.files.length)entry.value="";
  };
}

function nativeNodes(spec, raw) {
  const text=raw.replace(/^\uFEFF/,"").trim();
  if(!text)throw Error("请粘贴节点内容或选择本地文件。");
  if(spec.ext==="conf"){
    const lines=text.split(/\r?\n/);
    const header=/^\s*\[([a-z0-9_ .-]+)\]\s*(?:[#;].*)?$/i;
    let active=!lines.some(s=>header.test(s));
    const nodes=[];
    for(let row of lines){
      const section=row.match(header);
      if(section){active=section[1].trim().toLowerCase()===spec.key.toLowerCase();continue;}
      row=row.trim();
      if(active && row && !/^(#|;|\/\/)/.test(row))nodes.push(row);
    }
    if(!nodes.length)throw Error("文件中没有 ["+spec.key+"] 节点，请改用订阅地址或提供原生节点。");
    return nodes;
  }
  let parsed;
  try{
    parsed=spec.ext==="json"?JSON.parse(text):jsyaml.load(text,{schema:jsyaml.JSON_SCHEMA,maxDepth:32});
  }catch{
    throw Error("无法解析 "+spec.ext.toUpperCase()+"，请检查文本格式、缩进和引号。");
  }
  const nodes=Array.isArray(parsed)?parsed:parsed?.[spec.key];
  if(!Array.isArray(nodes)||!nodes.length)throw Error("未找到 "+spec.key+" 节点列表，请检查客户端和文件格式。");
  // Cap expanded aliases and reject cycles before JSON encoding the request.
  let budget=100000,chars=2*1024*1024;
  function validate(value,depth) {
    if(typeof value==="string")chars-=value.length;
    if(--budget<0||depth>30||chars<0)throw Error("节点列表嵌套过深或过大，请只导入需要的节点。");
    if(value && typeof value==="object")for(const [key,child] of Object.entries(value)){
      chars-=key.length;
      validate(child,depth+1);
    }
  }
  validate(nodes,0);
  return nodes;
}

async function exportProfile(){
  const entry=el("profile-source"), picker=el("profile-file");
  const page=el("profile-result");
  const spec=profileTypes[client];
  const payload={revision:state.revision,client,mode:profileMode};
  const limit=2*1024*1024;
  profileNotice("profile-error");profileNotice("profile-result");
  try{
    if(profileMode==="url"){
      payload.subscription=entry.value.trim();
      if(!payload.subscription)throw Error("请填写节点订阅地址，或切换到原生节点。");
    }else if(profileMode==="nodes"){
      const file=picker.files[0];
      if(file?.size>limit||entry.value.length>limit)throw Error("输入超过 2 MiB，请只保留需要的节点。");
      payload.nodes=nativeNodes(spec,file?await file.text():entry.value);
    }
    if(new Blob([JSON.stringify(payload)]).size>limit)throw Error("节点列表超过 2 MiB，请缩小后重试。");
    const data=await request("profile",payload);
    if(page!==el("profile-result"))return;
    const blob=new Blob([data.content],{type:"application/octet-stream"});
    const link=document.createElement("a"),url=URL.createObjectURL(blob);
    link.href=url; link.download=data.filename;
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),10000);
    if(entry)entry.value="";
    if(picker)picker.value="";
    profileNotice("profile-result","已生成 "+data.filename+"，请在客户端导入下载的文件。");
  }catch(e){
    if(page===el("profile-result"))profileNotice("profile-error",e.message==="Failed to fetch"?"本机工作台未响应，请重新启动。":e.message);
  }
}
