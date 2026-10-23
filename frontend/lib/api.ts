const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export class ApiError extends Error { constructor(public status:number, message:string){ super(message); } }

export async function api<T>(path:string, init:RequestInit = {}):Promise<T>{
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const res = await fetch(`${BASE}${path}`, {...init, headers, credentials:"include", cache:"no-store"});
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try { const body = await res.json(); message = body.detail || message; } catch {}
    throw new ApiError(res.status, message);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export function mediaUrl(studyId:string, kind:"original"|"heatmap"|"overlay") { return `${BASE}/studies/${studyId}/media/${kind}`; }
export const reportPdfUrl = (studyId:string) => `${BASE}/studies/${studyId}/report/pdf`;

