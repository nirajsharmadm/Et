# ET — Website Regulatory Compliance Review
Run with Node.js >=20: `npm start`. Open http://localhost:3000.

First release supports preliminary public website content checks for **AMFI/SEBI Mutual Fund Distributors** and **SEBI Investment Advisers**. It fetches up to seven public HTML pages, does not run JavaScript, identifies regulatory text signals, lists evidence URLs, suggests manual verification, and exports a JSON report.

**Not a compliance certificate.** Missing keywords are not proof of violations; found keywords are not proof of compliance. Check licensing, contextual use of text, effective rule dates, and applicability manually. The scanner is not approved or endorsed by regulators.

Security: HTTP(S) public-host validation, DNS checks, bounded response sizes and timeouts, redirect checks, concurrent scan cap. **Before public deployment**, add outbound network egress blocking of internal IP ranges to close DNS rebinding risk, user rate limits, and a job queue. Do not deploy this scanner to an unrestricted public server without those controls.

Regulatory starting points:
- https://www.amfiindia.com/Themes/Theme1/downloads/FAQsonRoleofMFDsAdvts.pdf
- https://www.amfiindia.com/uploads/AMFI_Master_Cicular_for_MF_Ds_3c7f5ee44f.pdf
- https://www.sebi.gov.in/sebi_data/faqfiles/aug-2025/1755174193178.pdf
- https://www.sebi.gov.in/legal/circulars/dec-2021/publishing-of-investor-charter-and-disclosure-of-investor-complaints-by-investment-advisers-on-their-websites-mobile-applications_54585.html
