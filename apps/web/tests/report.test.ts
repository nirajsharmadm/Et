import {describe,it,expect} from "vitest"
import {summarize,type Finding} from "../lib/report"
describe("report totals",()=>{it("separates observed, missing and manual flags",()=>{const rows=["observed","not-detected","needs-review","manual-review","manual-review"].map(status=>({status}) as Finding);expect(summarize(rows)).toEqual({observed:1,"not-detected":1,"needs-review":1,"manual-review":2})})})
