"""Interface: quadro de oficina (pegboard) com cartões pendurados por pinos."""

PAGINA = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 618 · Ponte GitHub — quadro da oficina</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:"Courier New",ui-monospace,monospace;color:#2e1c0d;
 background:#6e4525;background-image:radial-gradient(circle,#4a2c14 3px,transparent 3.6px);
 background-size:26px 26px}
.placa{margin:18px auto 6px;max-width:1180px;background:linear-gradient(#a9743f,#8a5a33);
 border:4px solid #54341a;border-radius:8px;box-shadow:0 6px 0 #3c2510, inset 0 0 0 2px #c99a63;
 padding:12px 20px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
.placa h1{margin:0;font-size:26px;letter-spacing:2px;color:#fff3d6;text-shadow:2px 2px 0 #54341a}
.placa .sub{color:#ffe9bd;font-size:13px}
.parafuso{width:14px;height:14px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#e8e8e8,#777);
 box-shadow:inset 0 0 0 2px #555;position:relative;flex:none}
.parafuso:after{content:"";position:absolute;left:1px;right:1px;top:6px;height:2px;background:#444;transform:rotate(38deg)}
.bancada{max-width:1180px;margin:12px auto;padding:0 14px}
.ferramentas{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:#f3e2c2;
 border:3px solid #54341a;border-radius:6px;padding:10px 12px;box-shadow:0 4px 0 #3c2510}
.ferramentas b{letter-spacing:1px}
button.etq{font:inherit;font-size:12px;cursor:pointer;border:2px dashed #8a5a33;background:#fff8e7;
 border-radius:3px;padding:3px 9px;transform:rotate(-1deg)}
button.etq.ativa{background:#c0392b;color:#fff;border-color:#7b241c;transform:rotate(1deg)}
input[type=search]{font:inherit;padding:5px 9px;border:2px solid #8a5a33;border-radius:3px;background:#fffdf4;min-width:190px}
.contadores{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.chapa{background:#37474f;color:#eceff1;border:2px solid #102027;border-radius:4px;padding:7px 12px;
 font-size:13px;box-shadow:inset 0 1px 0 #78909c,0 3px 0 #102027}
.chapa b{color:#ffd54f;font-size:17px}
.quadro{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;align-items:start}
@media(max-width:900px){.quadro{grid-template-columns:repeat(2,1fr)}}
@media(max-width:540px){.quadro{grid-template-columns:1fr}}
.trilho{background:rgba(247,234,210,.94);border:3px solid #54341a;border-radius:6px;
 box-shadow:0 5px 0 #3c2510;padding:26px 9px 12px;position:relative;min-height:180px}
.trilho:before{content:"";position:absolute;top:8px;left:10px;right:10px;height:7px;border-radius:4px;
 background:linear-gradient(#cfd8dc,#78909c);box-shadow:0 2px 2px rgba(0,0,0,.35)}
.trilho h2{margin:2px 0 10px;font-size:15px;text-transform:uppercase;letter-spacing:2px;text-align:center}
.trilho h2 .n{background:#c0392b;color:#fff;border-radius:50%;padding:1px 8px;font-size:13px}
.cartao{background:#fffdf4;border:1px solid #c9b18a;border-radius:3px;
 padding:16px 10px 9px;margin:0 0 12px;position:relative;cursor:pointer;
 box-shadow:2px 3px 5px rgba(60,37,16,.35)}
.cartao:nth-child(odd){transform:rotate(-.7deg)} .cartao:nth-child(even){transform:rotate(.6deg)}
.cartao:hover{transform:rotate(0) translateY(-2px)}
.pino{position:absolute;top:-7px;left:50%;width:15px;height:15px;margin-left:-7px;border-radius:50%;
 background:radial-gradient(circle at 35% 30%,#ff8a75,#c0392b 65%);box-shadow:0 3px 3px rgba(0,0,0,.4)}
.cartao.pr .pino{background:radial-gradient(circle at 35% 30%,#b39ddb,#5e35b1 65%)}
.cartao.release .pino{background:radial-gradient(circle at 35% 30%,#ffe082,#b8860b 65%)}
.num{font-size:11px;color:#8a5a33;font-weight:bold;letter-spacing:1px}
.tit{font-size:13.5px;font-weight:bold;line-height:1.3;margin:2px 0 7px}
.meta{font-size:11px;color:#6b4a2a}
.tags{display:flex;flex-wrap:wrap;gap:4px;margin-top:7px}
.tag{font-size:10.5px;padding:1px 7px;border-radius:9px;color:#fff;background:#607d8b}
.tag.bug{background:#c0392b}.tag.prioridade-alta{background:#7b241c}.tag.docs{background:#2e7d5b}
.tag.enhancement{background:#1565c0}.tag.a11y{background:#6a1b9a}.tag.prerelease{background:#b8860b}
.parado{color:#c0392b;font-weight:bold}
.prancheta{max-width:1180px;margin:14px auto 26px;padding:0 14px}
.prancheta .folha{background:#fffdf4;border:3px solid #54341a;border-radius:6px;padding:16px 20px;
 box-shadow:0 5px 0 #3c2510;position:relative}
.prancheta .folha:before{content:"";position:absolute;top:-13px;left:50%;width:130px;height:24px;margin-left:-65px;
 background:linear-gradient(#cfd8dc,#90a4ae);border:2px solid #546e7a;border-radius:5px}
.prancheta h3{margin:6px 0 8px;letter-spacing:1px}
.prancheta li{font-size:13px;margin:4px 0}
.rodape{text-align:center;color:#ffe9bd;font-size:12px;padding:0 14px 24px}
.vazio{font-size:12px;color:#8a5a33;text-align:center;padding:14px 4px;border:2px dashed #c9b18a;border-radius:4px}
</style></head><body>
<div class="placa"><span class="parafuso"></span>
 <div><h1>🔧 OFICINA · PONTE GITHUB</h1>
 <div class="sub" id="sub">pendurando os cartões…</div></div>
 <span class="parafuso"></span></div>

<div class="bancada">
 <div class="ferramentas"><b>Filtrar na bancada:</b>
  <span id="filtros-tipo"></span><span id="filtros-etq"></span>
  <input type="search" id="busca" placeholder="buscar no título…">
 </div>
 <div class="contadores" id="contadores"></div>
 <div class="quadro" id="quadro"></div>
</div>

<div class="prancheta"><div class="folha" id="detalhe">
 <h3>📋 Prancheta do mestre de oficina</h3>
 <div id="detalhe-corpo">Clique num cartão para ver os detalhes, ou confira a fila de prioridade abaixo.</div>
 <ol id="fila"></ol>
</div></div>
<p class="rodape">Simulação local com export de exemplo — nenhuma conexão viva com o GitHub.
Sincronização real só pelo comando <b>sincronizar --url … --token-env …</b>, indicado por você.</p>

<script>
const COLUNAS=[["triagem","Triagem"],["fazendo","Fazendo"],["revisao","Revisão"],
 ["pronto","Pronto"],["concluido","Concluído"]];
let tipo="",etiqueta="",busca="",dados=null;
const $=id=>document.getElementById(id);
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function botoes(){
  const tipos=[["","todos"],["issue","issues"],["pr","PRs"],["release","releases"]];
  $("filtros-tipo").innerHTML=tipos.map(([v,r])=>
    `<button class="etq ${tipo===v?'ativa':''}" data-tipo="${v}">${r}</button>`).join(" ");
  const etqs=Object.keys(dados.etiquetas_abertas);
  $("filtros-etq").innerHTML=etqs.map(e=>
    `<button class="etq ${etiqueta===e?'ativa':''}" data-etq="${esc(e)}">${esc(e)}</button>`).join(" ");
  document.querySelectorAll("[data-tipo]").forEach(b=>b.onclick=()=>{tipo=b.dataset.tipo;carregar();});
  document.querySelectorAll("[data-etq]").forEach(b=>b.onclick=()=>{
    etiqueta=etiqueta===b.dataset.etq?"":b.dataset.etq;carregar();});
}
function cartao(c){
  const num=c.tipo==="release"?esc(c.tag):"#"+c.numero;
  const parado=c.estado==="open"&&c.parado_dias>30
    ?` · <span class="parado">parado há ${c.parado_dias}d</span>`:"";
  const quem=c.responsaveis.length?" · 🔧 "+esc(c.responsaveis.join(", "))
    :c.revisores.length?" · 👀 "+esc(c.revisores.join(", ")):"";
  return `<article class="cartao ${c.tipo}" data-num="${c.numero??""}" data-tag="${esc(c.tag||"")}">
   <span class="pino"></span><div class="num">${c.tipo.toUpperCase()} ${num}</div>
   <div class="tit">${esc(c.titulo)}</div>
   <div class="meta">@${esc(c.autor)}${quem}${parado}</div>
   <div class="tags">${c.etiquetas.map(e=>`<span class="tag ${esc(e)}">${esc(e)}</span>`).join("")}</div>
  </article>`;
}
async function carregar(){
  const q=new URLSearchParams();
  if(tipo)q.set("tipo",tipo); if(etiqueta)q.set("etiqueta",etiqueta); if(busca)q.set("busca",busca);
  const r=await fetch("/api/fluxo?"+q); const fluxo=await r.json();
  botoes();
  $("quadro").innerHTML=COLUNAS.map(([col,rot])=>{
    const cs=fluxo.cartoes.filter(c=>c.coluna===col);
    return `<section class="trilho"><h2>${rot} <span class="n">${cs.length}</span></h2>${
      cs.length?cs.map(cartao).join(""):'<div class="vazio">trilho vazio</div>'}</section>`;
  }).join("");
  document.querySelectorAll(".cartao").forEach(el=>el.onclick=()=>{
    const c=dados.cartoes.find(x=>String(x.numero??"")===el.dataset.num&&(x.tag||"")===el.dataset.tag);
    if(!c)return;
    $("detalhe-corpo").innerHTML=
     `<b>${c.tipo.toUpperCase()} ${c.tipo==="release"?esc(c.tag):"#"+c.numero} — ${esc(c.titulo)}</b><br>`+
     `coluna: ${esc(c.coluna)} · estado: ${esc(c.estado)} · autor: @${esc(c.autor)}<br>`+
     `criado: ${esc(c.criado_em)} · atualizado: ${esc(c.atualizado_em)} · comentários: ${c.comentarios}`+
     (c.tipo==="pr"?`<br>diff: +${c.adicoes} −${c.remocoes} em ${c.arquivos} arquivos`:"");
    $("detalhe").scrollIntoView({behavior:"smooth",block:"nearest"});
  });
}
async function iniciar(){
  dados=await (await fetch("/api/demo")).json();
  const t=dados.totais;
  $("sub").textContent=`${dados.repo} · referência ${dados.referencia} · ${t.cartoes} cartões no quadro`;
  $("contadores").innerHTML=[
    ["issues abertas",t.issues_abertas],["PRs abertos",t.prs_abertos],
    ["aguardando revisão",dados.revisoes.prs_aguardando],
    ["parados >30d",dados.parados.total],
    ["última release",dados.releases.ultima_tag],
    ["cadência média",dados.releases.cadencia_media_dias+"d"],
  ].map(([r,v])=>`<span class="chapa">${r} <b>${esc(v)}</b></span>`).join("");
  $("fila").innerHTML=dados.fila_prioridade.slice(0,5).map(f=>
    `<li><b>${f.tipo} #${f.numero}</b> ${esc(f.titulo)} — <b>${f.pontos} pts</b>
     <span class="meta">(${esc(f.motivos.join("; "))})</span></li>`).join("");
  await carregar();
}
$("busca").addEventListener("input",e=>{busca=e.target.value.trim();carregar();});
iniciar();
</script></body></html>
"""
