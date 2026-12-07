import type { FAQ, LessonDetail } from "./types";
import { request } from "./api";

interface FileInfo {id: string; name: string; mime: string}
interface Bundle {
  owner: string; lesson: LessonDetail; faqs: FAQ[]; version: string;
  files: FileInfo[];
  questions: {prompt: string; options: string[]}[];
}
export interface Download extends Bundle {
  attachments: {name: string; blob: Blob}[];
  recording?: Blob;
}
export interface Pending {
  owner: string; event_id: string; path: string; body: object;
}
const ownerKey = "ila.library.owner";
export const activeOwner = () => localStorage.getItem(ownerKey);
export function selectOwner(id: string | null) {
  if (id) localStorage.setItem(ownerKey, id);
  else localStorage.removeItem(ownerKey);
}
let connection: Promise<IDBDatabase> | undefined;
function open() {
  return connection ??= new Promise((resolve, reject) => {
    const req = indexedDB.open("ila-school", 2);
    req.onupgradeneeded = () => {
      if (!req.result.objectStoreNames.contains("downloads")) req.result.createObjectStore("downloads", {keyPath:["owner","lesson.id"]}).createIndex("owner","owner");
      req.result.createObjectStore("inbox", {keyPath:"owner"});
      if (!req.result.objectStoreNames.contains("pending")) req.result.createObjectStore("pending", {keyPath:"event_id"}).createIndex("owner","owner");
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => { connection = undefined; reject(req.error); };
  });
}
async function transaction<T>(store: string, mode: IDBTransactionMode, op: (s: IDBObjectStore) => IDBRequest<T>) {
  const db = await open();
  return new Promise<T>((resolve, reject) => {
    const tx = db.transaction(store, mode);
    const req = op(tx.objectStore(store));
    tx.oncomplete = () => resolve(req.result);
    tx.onabort = () => reject(tx.error || Error("Local storage unavailable"));
  });
}
export const downloads = (owner: string): Promise<Download[]> =>
  transaction("downloads","readonly",s => s.index("owner").getAll(owner));
export const pending = (owner: string): Promise<Pending[]> =>
  transaction("pending","readonly",s => s.index("owner").getAll(owner));
async function blob(path: string) {
  const response = await fetch(path);
  if (!response.ok) throw Error("Could not download " + path);
  return response.blob();
}
export async function downloadLesson(owner: string, id: string) {
  if (!navigator.serviceWorker || !window.isSecureContext) throw Error("Open the school HTTPS address to enable downloads.");
  const registration = await navigator.serviceWorker.register("/sw.js");
  const worker = registration.installing || registration.waiting;
  if (!registration.active && worker) await new Promise<void>((resolve,reject) => {
    const changed = () => {
      if (worker.state === "activated") resolve();
      if (worker.state === "redundant") reject(Error("Application download failed. Retry at school."));
    };
    worker.addEventListener("statechange",changed);
    changed();
  });
  await navigator.serviceWorker.ready;
  const base = "/api/student/lessons/" + encodeURIComponent(id);
  const bundle = await request<Bundle>(base + "/download");
  if (bundle.owner !== owner) throw Error("Sign in again.");
  const attachments: Download["attachments"] = [];
  for (const file of bundle.files) attachments.push({name:file.name,blob:await blob(base + "/files/" + file.id)});
  const recording = bundle.lesson.audio_path ? await blob(base + "/recording") : undefined;
  await transaction("downloads","readwrite",s => s.put({...bundle, attachments, recording}));
  if (activeOwner() !== owner) throw Error("The active account changed during download.");
  await navigator.storage?.persist?.().catch(() => false);
}
export async function enqueue(owner: string, path: string, body: object) {
  await transaction("pending","readwrite",s => s.add({owner, event_id:crypto.randomUUID(), path, body}));
  window.dispatchEvent(new Event("ila-queued"));
}
export async function flush(owner: string) {
  let problem: unknown;
  for (const row of await pending(owner)) {
    try {
      await request(row.path,{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...row.body, owner, event_id:row.event_id})});
      await transaction("pending","readwrite",s => s.delete(row.event_id));
    } catch (error) {
      if (error instanceof TypeError) throw error;
      problem = error;
    }
  }
  if (problem) throw problem;
}

export interface Inbox {
  owner:string; faqs: FAQ[]; replies: {id:string; question:string; reply:string|null; subject:string}[];
}
export const readInbox = (owner:string):Promise<Inbox|undefined> =>
  transaction("inbox","readonly",s => s.get(owner));
export async function refreshInbox(owner:string) {
  const inbox = await request<Inbox>("/api/student/offline-inbox");
  if (inbox.owner !== owner) throw Error("Sign in as the owner of the downloads");
  await transaction("inbox","readwrite",s => s.put(inbox));
  window.dispatchEvent(new Event("ila-inbox"));
}
