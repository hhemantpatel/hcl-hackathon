import {useRef,useState} from "react";
import {Link,useLocation,useSearchParams} from "react-router-dom";
import {payProposal} from "../api";
import type {Receipt} from "../types";

export default function Pay(){
  const [params]=useSearchParams(), location=useLocation();
  const proposalId=Number(params.get("proposalId"));
  const [method,setMethod]=useState("UPI"),[token,setToken]=useState("neha.kulkarni@okbank");
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[receipt,setReceipt]=useState<Receipt|null>(null);
  const sending=useRef(false);
  if(!proposalId)return <p>Select an accepted proposal to pay. <Link to="/proposal">Open proposal</Link></p>;
  const storageKey=`payment:${proposalId}:${method}`;
  return <><h1>Sandbox payment</h1><form className="card" onSubmit={async e=>{
    e.preventDefault();if(sending.current)return;sending.current=true;setBusy(true);setError("");
    const key=sessionStorage.getItem(storageKey)??crypto.randomUUID();sessionStorage.setItem(storageKey,key);
    try{const result=await payProposal({proposalId,method,sandboxToken:token,idempotencyKey:key});setReceipt(result);
      if(result.status==="FAILED")sessionStorage.removeItem(storageKey);
    }catch(err){setError(String(err))}finally{sending.current=false;setBusy(false)}
  }}><p>Proposal #{proposalId}{location.state?.total&&` · ₹${Number(location.state.total).toLocaleString("en-IN")}`}</p>
    <label>Payment method<select value={method} onChange={e=>setMethod(e.target.value)}><option>UPI</option><option>CARD</option><option>NETBANKING</option></select></label>
    <label>Sandbox token<input required value={token} onChange={e=>setToken(e.target.value)}/></label><p>Use a synthetic token ending in @okbank for success or @fail for rejection.</p>
    <button className="btn" disabled={busy||receipt?.status==="SUCCESS"}>{busy?"Processing…":"Pay"}</button></form>
    {error&&<p role="alert">{error}</p>}{receipt&&<section aria-live="polite" className="card">{receipt.status==="SUCCESS"?<><h2>Policy issued</h2><p>{receipt.policyNo} · ₹{Number(receipt.amount).toLocaleString("en-IN")}</p><Link to="/policies">View my policies</Link></>:<p>Payment failed. Change the sandbox token and retry.</p>}</section>}</>;
}
