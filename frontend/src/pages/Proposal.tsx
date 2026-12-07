import {useState} from "react";
import {Link,useSearchParams} from "react-router-dom";
import {submitProposal} from "../api";
import {isLoggedIn} from "../auth";
import type {Decision,InsuredMember} from "../types";
import UwResult from "./UwResult";

const emptyMember = (relationship: InsuredMember["relationship"]): InsuredMember =>
  ({name:"",dob:"",relationship,condition:null,conditionSince:null});

export default function Proposal() {
  const [query]=useSearchParams();
  const [quoteId,setQuote]=useState(query.get("quoteId") ?? "");
  const [members,setMembers]=useState<InsuredMember[]>([emptyMember("SELF")]);
  const [decision,setDecision]=useState<Decision|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  function update(i:number,patch:Partial<InsuredMember>){
    setMembers(old=>old.map((m,j)=>j===i?{...m,...patch}:m));
  }
  if (!isLoggedIn()) return <Link to={`/login?returnTo=${encodeURIComponent("/proposal?"+query)}`}>Sign in to continue with your saved quote</Link>;
  return <><h1>Health declaration</h1><form className="card" onChange={()=>setDecision(null)} onSubmit={async e=>{
    e.preventDefault(); if(busy)return; const form=new FormData(e.currentTarget);
    setBusy(true);setError("");setDecision(null);
    try {setDecision(await submitProposal({quoteId:Number(quoteId),members,nomineeName:String(form.get("nominee")),nomineeRelationship:String(form.get("relation")),nomineeShare:100,address:String(form.get("address")),declarationAccepted:form.has("declare"),wordingRead:form.has("wording")}));}
    catch(err){setError(String(err))}finally{setBusy(false)}
  }}>
  <label>Saved quote ID<input type="number" min="1" required value={quoteId} onChange={e=>setQuote(e.target.value)}/></label>
  {members.map((m,i)=><fieldset key={i}><legend>Member {i+1}</legend>
    <label>Name<input required value={m.name} onChange={e=>update(i,{name:e.target.value})}/></label>
    <label>Date of birth<input type="date" required value={m.dob} onChange={e=>update(i,{dob:e.target.value})}/></label>
    <label>Relationship<select value={m.relationship} onChange={e=>update(i,{relationship:e.target.value as InsuredMember["relationship"]})}>{["SELF","SPOUSE","CHILD"].map(r=><option key={r}>{r}</option>)}</select></label>
    <label>Existing condition?<select value={m.condition===null?"no":"yes"} onChange={e=>update(i,{condition:e.target.value==="yes"?"":null,conditionSince:null})}><option value="no">No</option><option value="yes">Yes</option></select></label>
    {m.condition!==null&&<><label>Condition<input required value={m.condition} onChange={e=>update(i,{condition:e.target.value})}/></label><label>Since when<input required type="date" value={m.conditionSince??""} onChange={e=>update(i,{conditionSince:e.target.value})}/></label></>}
    {i>0&&<button type="button" onClick={()=>{setMembers(members.filter((_,j)=>i!==j));setDecision(null)}}>Remove member</button>}
  </fieldset>)}
  {members.length<4&&<button type="button" onClick={()=>{setMembers([...members,emptyMember(members.length===1?"SPOUSE":"CHILD")]);setDecision(null)}}>Add member</button>}
  <label>Nominee name (100% share)<input name="nominee" required/></label><label>Relationship to nominee<input name="relation" required/></label><label>Communication address<textarea name="address" required/></label>
  <label><input type="checkbox" required name="declare"/>My declarations are complete and accurate.</label>
  <label><input type="checkbox" required name="wording"/>I have read the wording, exclusions and waiting periods.</label>
  <button className="btn" disabled={busy}>{busy?"Checking…":"Check proposal"}</button></form>
  {error&&<p role="alert">{error}</p>}{decision&&<UwResult decision={decision}/>}</>;
}
