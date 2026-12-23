import type { Metadata } from "next"
import "./globals.css"
export const metadata: Metadata = {title:"ET — Regulatory website review",description:"Evidence-led review of public websites against Indian regulatory checklists."}
export default function Layout({children}:{children:React.ReactNode}) {
 return <html lang="en"><body className="min-h-screen bg-paper text-ink antialiased">{children}</body></html>
}
