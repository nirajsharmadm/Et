export type Framework = {id:string; label:string; regulator:string; version:string; checks:number}
export type Status = "observed"|"not-detected"|"needs-review"|"manual-review"
export type Finding = {id:string; title:string; severity:string; status:Status; scope:string; clause:string; source:string; guidance:string; evidence:{url:string; phrase:string; excerpt:string; capture?:"static-html"|"rendered-dom"}[]}
export type Report = {website:string;framework:string;frameworkId:string;ruleVersion:string;sourceReviewed:string;scannedAt:string;checks:Finding[];pages:string[];unavailable:{url:string;reason:string}[];disclaimer:string;rendering?:{url:string;status:"not-requested"|"limited"|"unavailable";blockedRequests:number}[]}
export const labels: Record<Status,string> = {"observed":"Signal observed","not-detected":"Not detected","needs-review":"Flagged for review","manual-review":"Manual review"}
export function summarize(findings:Finding[]) { return findings.reduce((counts,item)=>{counts[item.status]++;return counts},{"observed":0,"not-detected":0,"needs-review":0,"manual-review":0} as Record<Status,number>) }
