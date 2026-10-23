"use client";
import Link from "next/link";
import {usePathname, useRouter} from "next/navigation";
import {Activity, ClipboardCheck, FileText, Gauge, LogOut, Settings, ShieldPlus, UploadCloud, Users} from "lucide-react";
import {useQuery} from "@tanstack/react-query";
import {api} from "@/lib/api";
import type {User} from "@/lib/types";

const items=[
  ["/dashboard","Dashboard",Gauge], ["/upload","Upload image",UploadCloud], ["/history","Analysis history",Activity], ["/reports","Reports",FileText], ["/review","Clinical review",ClipboardCheck], ["/users","User management",Users], ["/settings","Settings",Settings]
] as const;
const titles:Record<string,string>={dashboard:"Overview",upload:"New analysis",history:"Analysis history",reports:"Preliminary reports",review:"Clinical review",users:"User management",settings:"System settings",analysis:"Analysis workspace"};
export function AppShell({children}:{children:React.ReactNode}){
  const path=usePathname(), router=useRouter();
  const {data:user,error}=useQuery({queryKey:["me"],queryFn:()=>api<User>("/auth/me"),retry:false});
  if ((error as any)?.status===401 && typeof window!=="undefined") router.replace("/login");
  const section=path.split("/")[1]||"dashboard";
  return <div className="app"><aside className="sidebar"><div className="brand"><div className="brand-mark"><ShieldPlus size={21}/></div><div><b>Clinical Insights</b><small>Decision support</small></div></div><nav className="nav">{items.filter(([url])=>url!=="/users"||user?.role==="admin").filter(([url])=>url!=="/review"||user?.role==="doctor").map(([url,label,Icon])=><Link key={url} href={url} className={path.startsWith(url)?"active":""}><Icon size={18}/>{label}</Link>)}</nav><div className="sidebar-bottom"><p>{user?.full_name||"Loading…"}</p><small>{user?.role||""}</small><button className="button secondary" style={{marginTop:14,width:"100%",background:"transparent",color:"#c4d5d3",borderColor:"#365253"}} onClick={async()=>{await api("/auth/logout",{method:"POST"});router.push("/login")}}><LogOut size={16}/> Sign out</button></div></aside><main className="main"><header className="topbar"><h2>{titles[section]}</h2><span className="disclaimer">Research prototype · Not a confirmed diagnosis</span></header><div className="content">{children}</div></main></div>
}

