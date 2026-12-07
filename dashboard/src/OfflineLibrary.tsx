import { useEffect, useState } from "react";
import { getMe } from "./api";
import { readInbox, refreshInbox, type Inbox, downloads, enqueue, flush, pending, type Download } from "./offline";

import { MathMarkdown } from "./shared/components/MathMarkdown";

export function SyncStatus({owner}:{owner:string}) {
  const [status,setStatus] = useState("Checking school connection");
  const [count,setCount] = useState(0);
  useEffect(() => {
    let active = true, running = false;
    async function refresh() {
      if (running) return;
      running = true;
      try {
        const rows = await pending(owner);
        if (active) setCount(rows.length);
        const me = await getMe();
        if (me.user.id !== owner) throw Error("Sign in to sync this student's work");
        await flush(owner);
        await refreshInbox(owner);
        if (active) { setCount((await pending(owner)).length); setStatus("Connected to school"); }
      } catch (e) { if(active) setStatus(e instanceof TypeError ? "School server offline" : String(e)); }
      finally { running = false; }
    }
    void refresh();
    const timer = window.setInterval(refresh,15000);
    for (const event of ["online","focus","ila-queued"]) window.addEventListener(event,refresh);
    return () => { active=false; clearInterval(timer); for (const event of ["online","focus","ila-queued"]) window.removeEventListener(event,refresh); };
  },[owner]);
  return <p role="status">{status} · {count} pending</p>;
}

function Media({blob,name,audio}:{blob:Blob;name:string;audio?:boolean}) {
  const [url,setUrl] = useState("");
  useEffect(() => {const url=URL.createObjectURL(blob);setUrl(url);return () => URL.revokeObjectURL(url);},[blob]);
  if (audio) return <audio controls src={url}/>;
  return <p>{blob.type.startsWith("image/") && <img src={url} alt={name} style={{maxWidth:"100%"}}/>}<a href={url} download={name}>{name}</a></p>;
}

function Study({item,inbox}:{item:Download;inbox?:Inbox}) {
  const [message,setMessage]=useState("");
  const [busy,setBusy]=useState(false);
  const lesson=item.lesson;
  async function save(form:HTMLFormElement, quiz:boolean) {
    setBusy(true);
    try {
      const data=new FormData(form);
      if (quiz) await enqueue(item.owner,`/api/student/lessons/${lesson.id}/results`,{version:item.version,answers:item.questions.map((_,i)=>Number(data.get(String(i))))});
      else await enqueue(item.owner,"/api/student/doubts",{subject:lesson.subject,chapter_number:lesson.chapter_number,teacher_id:lesson.teacher_id,question:data.get("question")});
      form.reset(); setMessage("Saved on this device for synchronization.");
    } catch(e) { setMessage(String(e)); } finally { setBusy(false); }
  }
  return <article><h2>{lesson.title}</h2><MathMarkdown>{lesson.notes_markdown}</MathMarkdown>
    <details><summary>Transcript</summary><p style={{whiteSpace:"pre-wrap"}}>{lesson.transcript}</p></details>
    {item.recording && <Media blob={item.recording} name="Recording" audio/>}
    {item.attachments.map((f,i)=><Media key={i} {...f}/>)}
    <h3>Downloaded FAQs</h3>{(inbox ? inbox.faqs.filter(f=>f.subject===lesson.subject) : item.faqs).map(f=><details key={f.doubt_id}><summary>{f.question}</summary>{f.answer}</details>)}
    {inbox?.replies.filter(r=>r.reply && r.subject===lesson.subject).map(r=><p key={r.id}><strong>{r.question}</strong> {r.reply}</p>)}
    {item.questions.length>0 && <form onSubmit={e=>{e.preventDefault();void save(e.currentTarget,true);}}><h3>Practice quiz</h3>{item.questions.map((q,i)=><fieldset key={i}><legend>{q.prompt}</legend>{q.options.map((o,j)=><label key={j}><input required type="radio" name={String(i)} value={j}/>{o}</label>)}</fieldset>)}<button disabled={busy}>Save attempt</button></form>}
    {lesson.status==="published" && <form onSubmit={e=>{e.preventDefault();void save(e.currentTarget,false);}}><label>Ask your teacher<textarea required maxLength={8000} name="question"/></label><button disabled={busy}>Save doubt</button></form>}
    <p role="status">{message}</p></article>;
}

export function Library({owner}:{owner:string}) {
  const [inbox,setInbox]=useState<Inbox>();
  useEffect(()=>{
    const update=()=>{readInbox(owner).then(setInbox).catch(e=>setError(String(e)));};
    update(); window.addEventListener("ila-inbox",update);
    return ()=>window.removeEventListener("ila-inbox",update);
  },[owner]);
  const [items,setItems]=useState<Download[]>([]);
  const [id,select]=useState("");
  const [error,setError]=useState("");
  useEffect(()=>{downloads(owner).then(setItems).catch(e=>setError(String(e)));},[owner]);
  const item=items.find(x=>x.lesson.id===id);
  return <main className="tab-pane-card"><a href="/student/overview">School portal</a><h1>Downloaded lessons</h1><SyncStatus owner={owner}/>
    {error && <p role="alert">{error}</p>}{!items.length && <p>Open a lesson at school and choose Download for home.</p>}
    {items.map(x=><button key={x.lesson.id} onClick={()=>select(x.lesson.id)}>{x.lesson.title}</button>)}
    {item && <Study key={id} item={item} inbox={inbox}/>}</main>;
}
