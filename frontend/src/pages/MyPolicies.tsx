import {useEffect,useState} from "react";
import {Link} from "react-router-dom";
import {cancelPolicy,listPolicies} from "../api";
import type {Policy} from "../types";
import "./policies.css";

export default function MyPolicies(){
  const [page,setPage]=useState(1),[refresh,reload]=useState(0),[items,setItems]=useState<Policy[]>([]);
  const [next,setNext]=useState(false),[message,setMessage]=useState(""),[busy,setBusy]=useState(false);
  useEffect(()=>{let active=true;setBusy(true);
    listPolicies(page).then(r=>{if(active){setItems(r.items);setNext(r.hasNext)}})
      .catch(e=>{if(active){setMessage(String(e));setItems([])}})
      .finally(()=>{if(active)setBusy(false)});return()=>{active=false}
  },[page,refresh]);
  return <><h1>My policies</h1><p role="status">{message|| (busy?"Loading…":"")}</p>
    {!busy&&!items.length&&<p>No policies on this page.</p>}
    {items.map(p=><article className="card issued-policy" key={p.id}>
      <h2>{p.plan}</h2><p>{p.policyNo} · {p.status} · {p.insurer}</p>
      <dl>{Object.entries({"Cover":"₹"+p.sumInsured.toLocaleString("en-IN"),"Premium paid":"₹"+Number(p.premiumPaid).toLocaleString("en-IN"),"Coverage period":p.startDate+" to "+p.endDate,"Free-look end":p.freeLookEnd,"Insured members":p.members.join(", "),"Nominee":p.nominee??"See original policy","Wording version":p.wordingVersion,"Renewal":p.renewalDays>=0?`Due in ${p.renewalDays} days`:"Past expiry","Grace period ends":p.graceEnd}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <section><h3>Digital health cards</h3>{p.members.map((m,i)=><p key={i}>{m} · {p.insurer} · {p.policyNo}</p>)}</section>
      <div className="policy-actions"><button onClick={e=>{const node=e.currentTarget.closest("article");node?.classList.add("print-policy");window.print();node?.classList.remove("print-policy")}}>Print policy and cards</button>{" "}
      {p.status!=="CANCELLED"&&p.renewalDays>=-29&&<Link to={`/plans?renewPolicyId=${p.id}&planId=${p.planId}`}>Get renewal quote</Link>}{" "}
      {p.canCancel&&<button disabled={busy} onClick={async()=>{if(!window.confirm("Cancel this policy and calculate the free-look refund?"))return;setBusy(true);
        try{const r=await cancelPolicy(p.id);setMessage("Cancelled. Sandbox refund ₹"+Number(r.refund).toLocaleString("en-IN"));reload(n=>n+1)}
        catch(e){setMessage(String(e));setBusy(false)}}}>Cancel in free-look</button>}</div>
    </article>)}<div className="policy-actions"><button disabled={page===1||busy} onClick={()=>setPage(page-1)}>Previous</button> Page {page} <button disabled={!next||busy} onClick={()=>setPage(page+1)}>Next</button></div></>;
}
