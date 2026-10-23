export function Status({value}:{value:string}){return <span className={`status ${value}`}>{value.replaceAll("_"," ")}</span>}

