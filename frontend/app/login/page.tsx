"use client";
import {useState} from "react";
import {useRouter} from "next/navigation";
import {z} from "zod";
import {useForm} from "react-hook-form";
import {zodResolver} from "@hookform/resolvers/zod";
import {ArrowRight, ScanLine, ShieldCheck} from "lucide-react";
import {api} from "@/lib/api";
import type {User} from "@/lib/types";
const schema=z.object({email:z.string().email("Enter a valid email"),password:z.string().min(8,"Password must contain at least 8 characters")});
type Form=z.infer<typeof schema>;
export default function Login(){
 const router=useRouter(),[serverError,setServerError]=useState(""); const {register,handleSubmit,formState:{errors,isSubmitting}}=useForm<Form>({resolver:zodResolver(schema)});
 const submit=async(values:Form)=>{setServerError("");try{const user=await api<User>("/auth/login",{method:"POST",body:JSON.stringify(values)});router.push(user.role==="admin"?"/dashboard":user.role==="doctor"?"/review":"/dashboard");}catch(e:any){setServerError(e.message)}};
 return <div className="hero-login"><section className="login-art"><div className="brand" style={{padding:0}}><div className="brand-mark"><ShieldCheck size={21}/></div><div><b>Clinical Insights</b><small>Academic decision support</small></div></div><div><span className="eyebrow" style={{color:"#76d3c7"}}>From image to insight</span><h1>Make every radiograph easier to review.</h1><p>A focused workspace for preliminary AI signals, explainability overlays, structured reports, and clinician review.</p></div><div className="flow"><span>Upload</span><ArrowRight size={14}/><span>Analyze</span><ArrowRight size={14}/><span>Review</span></div></section><section className="login-panel"><div className="login-box"><div className="iconbox" style={{marginBottom:18}}><ScanLine size={20}/></div><h2>Welcome back</h2><p>Sign in to your secure workspace.</p><form className="login-form" onSubmit={handleSubmit(submit)}><div className="field"><label>Email address</label><input className="input" type="email" autoComplete="email" placeholder="name@institution.edu" {...register("email")}/>{errors.email&&<small className="finding">{errors.email.message}</small>}</div><div className="field"><label>Password</label><input className="input" type="password" autoComplete="current-password" placeholder="••••••••••" {...register("password")}/>{errors.password&&<small className="finding">{errors.password.message}</small>}</div>{serverError&&<div className="notice error">{serverError}</div>}<button className="button" disabled={isSubmitting}>{isSubmitting?"Signing in…":"Sign in securely"}<ArrowRight size={17}/></button></form><p className="legal"><b>Not a confirmed diagnosis.</b> Authorized educational use only. Uploaded radiographs must be de-identified. AI output is preliminary and requires qualified clinical review.</p></div></section></div>
}

