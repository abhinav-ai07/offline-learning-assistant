import { useEffect, useState } from "react";

type RecordItem = {id:string; author:string; author_name:string; kind:string; title:string; body:string; created:string; subject:string};

export function DeviceReports() {
  const [rows,setRows] = useState<RecordItem[]>([]);
  const [error,setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    async function refresh() {
      try {
        const r = await fetch("/api/teacher/device-records",{signal:controller.signal});
        if (!r.ok) throw Error("Unable to retrieve synchronized activity.");
        const records: RecordItem[] = await r.json();
        setRows(records.filter(item => ["activity","result"].includes(item.kind)).reverse());
        setError("");
      } catch (err) { if (!controller.signal.aborted) setError(String(err)); }
    }
    void refresh();
    const interval = window.setInterval(refresh,15000);
    return () => {controller.abort();window.clearInterval(interval)};
  },[]);
  const results = rows.filter(row => row.kind === "result");
  return <section><h2>Device learning activity</h2>
    {error && <p role="alert">{error}</p>}
    <p>{results.length} quiz results · {new Set(results.map(r=>r.author)).size} participating learners</p>
    <table><thead><tr><th>Learner</th><th>Subject</th><th>Activity</th><th>Result</th><th>Time</th></tr></thead>
      <tbody>{rows.map(r=><tr key={r.id}><td>{r.author_name}</td><td>{r.subject}</td><td>{r.title}</td><td>{r.body}</td><td>{new Date(r.created).toLocaleString()}</td></tr>)}</tbody></table>
  </section>;
}
