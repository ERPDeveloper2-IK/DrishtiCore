# DrishtiCore — Curated Schema

Database: `ERPIOT_02Dec25`. Schema: `dbo`. All table references must use two-part naming `[dbo].[TableName]`.

**Important — always include these filters when querying any business table** (these exclude soft-deleted/inactive records):

```sql
WHERE [Active] = 1 AND [RDiscard] = 0
```

---

## [dbo].[DispatchInstruction]

Description: One row per dispatch instruction (DI) — the document authorising goods to leave the warehouse. This is the primary table for dispatch analytics.

| Column | Type | Notes |
|---|---|---|
| `DINo` | varchar | Human-readable Dispatch Instruction number, e.g. `DIN/25-26/07006676`. Unique. |
| `MaxSrNo` | int | Internal serial number for the DI. |
| `Dt` | datetime | **Dispatch date** — the date the DI was raised. Use this for any date filter on dispatches. |
| `Yr` | varchar(5) | Indian **fiscal year** string in the form `YY-YY` (e.g. `25-26` = Apr 2025 to Mar 2026). |
| `BranchCode` | varchar | Branch that issued the dispatch (e.g. `07.153`). Use this for "by branch" grouping. |
| `CompanyCode` | varchar | Company code (e.g. `07`). |
| `QtytoDispatch` | int | Quantity to dispatch (typically 1 per DI; sum or count both work for volume). |
| `DispatchAmount` | money | Total monetary value of the dispatch. Use SUM for revenue-style questions. |
| `ConsigneeCode` | varchar | Consignee party code in dotted hierarchy (e.g. `03.01.01.03.29.0006`). |
| `IndentorCode` | varchar | Indentor party code. |
| `Octri` | numeric | Octroi (local tax) amount. |
| `OctriBy` | char(1) | Who pays octroi: `K` = consignee, etc. |
| `Transport` | numeric | Transport amount. |
| `TransportBy` | char(1) | Who pays transport. |
| `INVStatus` | char(1) | Invoice status: `C` = cleared, `P` = pending. |
| `PDIRStatus` | char(1) | PDI report status. |
| `BInvStatus` | char(1) | Branch invoice status. |
| `PSLStatus` | char(1) | PSL status. |
| `CrLimitAmt` | numeric | Credit limit amount at time of DI. |
| `ClosingAmt` | numeric | Closing balance amount. |
| `UnClearClosingAmt` | numeric | Uncleared closing balance. |
| `DIDoneInvPenAmt` | numeric | DI-done invoice pending amount. |
| `Auth1` | bit | Authorisation flag 1 (1 = authorised). |
| `Auth2` | bit | Authorisation flag 2. |
| `AuthChkWH` | bit | Warehouse-check authorisation flag. |
| `CrLimitAuth` | bit | Credit-limit authorisation flag. |
| `Active` | bit | **1 = active row, 0 = soft-deleted.** Always filter `[Active] = 1`. |
| `RDiscard` | bit | **0 = valid, 1 = discarded.** Always filter `[RDiscard] = 0`. |
| `Status` | bit | Workflow status flag. |
| `MOFCode` | varchar | FK to Material Order Form. Not commonly needed for analytics. |
| `WFDID` | varchar | Warehouse FD ID. |
| `PPWCode` | varchar | Product/PPW code. |
| `LCNo` | varchar | Letter of Credit number — only relevant for export DIs. |
| `LCDt` | datetime | LC date. |
| `LCExpiryDt` | datetime | LC expiry date. |
| `PortOfLoading` | varchar | Export DIs only. |
| `PortOfDischarge` | varchar | Export DIs only. |
| `Remark` | varchar | Free-text remarks. Do not aggregate. |

### Date semantics

- "this year" = same calendar year as today: `YEAR([Dt]) = YEAR(GETDATE())`.
- "this fiscal year" / "this FY" = current Indian fiscal year (April–March). Filter on `[Yr]` only when the user explicitly says "fiscal" or quotes a `YY-YY` string. Otherwise prefer `[Dt]`.
- "last N days": `[Dt] >= DATEADD(day, -N, GETDATE())`.
- "this month": `YEAR([Dt]) = YEAR(GETDATE()) AND MONTH([Dt]) = MONTH(GETDATE())`.

### Volume semantics — pick the metric based on user words

- "How many dispatches" / "count of dispatches" / "number of DIs" → `COUNT(*)`.
- "Total dispatch quantity" / "units dispatched" → `SUM([QtytoDispatch])`.
- "Total dispatch value" / "dispatch amount" / "₹ dispatched" → `SUM([DispatchAmount])`.

### Example questions

- **"How many dispatches this year by branch"** →
  `SELECT TOP (1000) [BranchCode], COUNT(*) AS DispatchCount FROM [dbo].[DispatchInstruction] WHERE YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 AND [RDiscard] = 1 GROUP BY [BranchCode] ORDER BY DispatchCount DESC`

- **"Total dispatch value this year by branch"** →
  `SELECT TOP (1000) [BranchCode], SUM([DispatchAmount]) AS TotalAmount FROM [dbo].[DispatchInstruction] WHERE YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 AND [RDiscard] = 0 GROUP BY [BranchCode] ORDER BY TotalAmount DESC`

- **"Monthly dispatch trend for fiscal year 25-26"** →
  `SELECT YEAR([Dt]) AS Yr, MONTH([Dt]) AS MonthNumber, COUNT(*) AS DispatchCount FROM [dbo].[DispatchInstruction] WHERE [Yr] = '25-26' AND [Active] = 1 AND [RDiscard] = 0 GROUP BY YEAR([Dt]), MONTH([Dt]) ORDER BY Yr, MonthNumber`

- **"Top 5 branches by dispatch count this year"** →
  `SELECT TOP (5) [BranchCode], COUNT(*) AS DispatchCount FROM [dbo].[DispatchInstruction] WHERE YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 AND [RDiscard] = 0 GROUP BY [BranchCode] ORDER BY DispatchCount DESC`

- **"Total uncleared closing amount in fiscal year 25-26"** →
  `SELECT SUM([UnClearClosingAmt]) AS TotalUncleared FROM [dbo].[DispatchInstruction] WHERE [Yr] = '25-26' AND [Active] = 1 AND [RDiscard] = 0`

Joins: this table is the central fact for dispatches. `BranchCode`, `ConsigneeCode`, `IndentorCode`, `MOFCode` are foreign keys into master tables, but those masters are not yet curated here — for now, group/filter by code values directly.

---

# Genset Enquiry Management

Three tables track the genset enquiry lifecycle — header, line items, and follow-up history. Apply the same `[Active] = 1 AND [RDiscard] = 0` rule on all three.

## Lifecycle stages

| Stage | Meaning | Source |
|---|---|---|
| C1 | Hot — next follow-up is 0–14 days away | Derived from `NextFDate` vs `GETDATE()` |
| C2 | Warm — next follow-up is 14–24 days away | Derived |
| C3 | Cool — next follow-up is 24–30 days away | Derived |
| C4 | In active negotiation / processing | Stored in `FLWStatus` / `OrderStatus` |
| WON | Order confirmed | `OrderStatus` = WON |
| LOST | Order lost to competitor | `OrderStatus` = LOST; reason captured in `EnquiryFollowupDetails.Remark` and `LOSTPrice` |

The canonical SQL expression for status — use this whenever the user asks for enquiries by stage / status / pipeline:

```sql
CASE
  WHEN UPPER([OrderStatus]) = 'WON' THEN 'WON'
  WHEN UPPER([OrderStatus]) = 'LOST' THEN 'LOST'
  WHEN UPPER([FLWStatus])   = 'C4'  THEN 'C4'
  WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 0  AND 14 THEN 'C1'
  WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 15 AND 24 THEN 'C2'
  WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 25 AND 30 THEN 'C3'
  ELSE 'C4'
END AS Stage
```

## [dbo].[Enquiry]

Description: One row per genset enquiry. Header record — captures customer, marketing executive, and current status.

| Column | Type | Notes |
|---|---|---|
| `EnqNo` | varchar | Primary key. Format `ENQ/YY-YY/NNNNNNN`, e.g. `ENQ/25-26/07029837`. |
| `Dt` | datetime | Enquiry creation date. Use this for "this month / this year" filters. |
| `EnqChangeDt` | datetime | Last modification date of the enquiry. |
| `CustName` | varchar | Customer name. |
| `Address` | varchar | Customer address. |
| `City` | varchar | Customer city — group by this for geographic analytics. |
| `State` | varchar | Customer state. |
| `MobileNo` | varchar | Mobile number (10-digit). |
| `EmailID` | varchar | Customer email. |
| `MktExName` | varchar | Marketing Executive name — group by this for sales-rep performance. |
| `ENQStatus` | char(1) | Header-level status: `P` = pending, `A` = approved/active, etc. |
| `FLWStatus` | varchar | Follow-up status code. Holds `C4` when in active negotiation. |
| `OrderStatus` | varchar | Final outcome: `WON`, `LOST`, or NULL/empty while open. |
| `NextEFDate` | datetime | **Next follow-up date.** Drives the C1/C2/C3 derivation above. |
| `AssignToEmpID` | varchar | Employee assigned to handle this enquiry. |
| `Remark` | varchar | Free-text remarks. Do not aggregate. |
| `Active` | bit | 1 = active row. |
| `Status` | bit | Workflow status flag. |

## [dbo].[EnquiryDetails]

Description: Line items of an enquiry — one row per genset model + quantity combo.

| Column | Type | Notes |
|---|---|---|
| `EnqNo` | varchar | FK to `[Enquiry].[EnqNo]`. |
| `SrNo` | int | Line number within the enquiry. |
| `PartCode` | varchar | Genset model code (e.g. `1014501314050001000`). Group by this for product-mix analytics. |
| `Qty` | int | Quantity quoted on this line. |
| `EnqRate` | money | Rate quoted to the customer. |
| `FID` | int | FK to `[EnquiryFollowupDetails].[FID]` of the latest follow-up for this line. |
| `SureYOrN` | char(1) | `Y` / `N` — customer's stated certainty. |
| `Active` | bit | 1 = active row. |

## [dbo].[EnquiryFollowupDetails]

Description: Append-only log of follow-up events. Each row is one phone call / email / visit.

| Column | Type | Notes |
|---|---|---|
| `FID` | int | Primary key, surrogate. |
| `EnqNo` | varchar | FK to `[Enquiry].[EnqNo]`. |
| `PartCode` | varchar | Which line item the follow-up was about. |
| `EmpID` | varchar | Employee who made the follow-up. |
| `NextFDate` | datetime | Date of the next planned follow-up. **For pending pipeline questions, use this column rather than `Enquiry.NextEFDate` if you want the most recent commitment.** |
| `FStatusID` | int | Coded follow-up outcome. |
| `QtnStatus` | varchar | Quotation status: `Pending`, `Sent`, `Accepted`, `Rejected`. |
| `OrderStatus` | varchar | Per-followup order outcome: `WON`, `LOST`, or NULL. |
| `Remark` | varchar | Free-text follow-up notes — for LOST, this captures the reason. Do not aggregate. |
| `LOSTPrice` | money | Competitor's winning price (only populated when `OrderStatus = 'LOST'`). |
| `FollowupFeedbackfrom` | varchar | Source of the feedback (e.g. customer name, channel partner). |
| `Active` | bit | 1 = active row. |

### Date semantics for enquiries

- "this month / this year": apply to `Enquiry.[Dt]`, the creation date.
- "follow-ups due this week": `EnquiryFollowupDetails.[NextFDate] BETWEEN GETDATE() AND DATEADD(day, 7, GETDATE())`.
- "overdue follow-ups": `[NextFDate] < CAST(GETDATE() AS date)` AND status not in (`WON`, `LOST`).

### Volume semantics

- "How many enquiries" → `COUNT(DISTINCT [Enquiry].[EnqNo])`.
- "Pipeline value" → `SUM([EnquiryDetails].[Qty] * [EnquiryDetails].[EnqRate])` joined to active enquiries.
- "Conversion rate" → `100.0 * SUM(CASE WHEN [OrderStatus] = 'WON' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)`.

### Example questions

- **"How many enquiries this year by stage"** →
  `SELECT TOP (1000) CASE WHEN UPPER([OrderStatus]) = 'WON' THEN 'WON' WHEN UPPER([OrderStatus]) = 'LOST' THEN 'LOST' WHEN UPPER([FLWStatus]) = 'C4' THEN 'C4' WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 0 AND 14 THEN 'C1' WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 15 AND 24 THEN 'C2' WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 25 AND 30 THEN 'C3' ELSE 'C4' END AS Stage, COUNT(*) AS EnquiryCount FROM [dbo].[Enquiry] WHERE YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 GROUP BY CASE WHEN UPPER([OrderStatus]) = 'WON' THEN 'WON' WHEN UPPER([OrderStatus]) = 'LOST' THEN 'LOST' WHEN UPPER([FLWStatus]) = 'C4' THEN 'C4' WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 0 AND 14 THEN 'C1' WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 15 AND 24 THEN 'C2' WHEN DATEDIFF(day, GETDATE(), [NextEFDate]) BETWEEN 25 AND 30 THEN 'C3' ELSE 'C4' END ORDER BY EnquiryCount DESC`

- **"Top 5 marketing executives by won enquiries this fiscal year"** →
  `SELECT TOP (5) [MktExName], COUNT(*) AS WonCount FROM [dbo].[Enquiry] WHERE UPPER([OrderStatus]) = 'WON' AND YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 GROUP BY [MktExName] ORDER BY WonCount DESC`

- **"Conversion rate by city this year"** →
  `SELECT TOP (1000) [City], 100.0 * SUM(CASE WHEN UPPER([OrderStatus]) = 'WON' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS ConversionPct, COUNT(*) AS Enquiries FROM [dbo].[Enquiry] WHERE YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 GROUP BY [City] ORDER BY ConversionPct DESC`

- **"Lost enquiries this fiscal year by competitor price band"** →
  `SELECT CASE WHEN [LOSTPrice] < 100000 THEN '< 1L' WHEN [LOSTPrice] < 500000 THEN '1L-5L' WHEN [LOSTPrice] < 1000000 THEN '5L-10L' ELSE '10L+' END AS PriceBand, COUNT(*) AS LostCount FROM [dbo].[EnquiryFollowupDetails] f JOIN [dbo].[Enquiry] e ON e.[EnqNo] = f.[EnqNo] WHERE UPPER(f.[OrderStatus]) = 'LOST' AND e.[Yr] = '25-26' AND e.[Active] = 1 AND f.[Active] = 1 GROUP BY CASE WHEN [LOSTPrice] < 100000 THEN '< 1L' WHEN [LOSTPrice] < 500000 THEN '1L-5L' WHEN [LOSTPrice] < 1000000 THEN '5L-10L' ELSE '10L+' END ORDER BY LostCount DESC`

- **"Overdue follow-ups by employee"** →
  `SELECT TOP (50) [EmpID], COUNT(*) AS OverdueCount FROM [dbo].[EnquiryFollowupDetails] WHERE [NextFDate] < CAST(GETDATE() AS date) AND ([OrderStatus] IS NULL OR UPPER([OrderStatus]) NOT IN ('WON', 'LOST')) AND [Active] = 1 GROUP BY [EmpID] ORDER BY OverdueCount DESC`

- **"Pending follow-ups due in next 7 days"** →
  `SELECT TOP (200) f.[EnqNo], e.[CustName], e.[MktExName], f.[NextFDate], f.[Remark] FROM [dbo].[EnquiryFollowupDetails] f JOIN [dbo].[Enquiry] e ON e.[EnqNo] = f.[EnqNo] WHERE f.[NextFDate] BETWEEN CAST(GETDATE() AS date) AND DATEADD(day, 7, GETDATE()) AND UPPER(f.[QtnStatus]) = 'PENDING' AND f.[Active] = 1 AND e.[Active] = 1 ORDER BY f.[NextFDate]`

### Querying by assigned employee (`AssignToEmpID`)

`AssignToEmpID` is the employee that owns the enquiry. Two patterns:

- **Group by assignee** — when the user says "by assigned employee" / "by AssignToEmpID" / "per employee" / "workload by employee".
- **Filter by a specific assignee** — when the user names or quotes an employee ID, e.g. "enquiries assigned to EMP123" or "how many enquiries placed for EMP123".

Examples:

- **"How many enquiries this year by assigned employee"** (group by) →
  `SELECT TOP (1000) [AssignToEmpID], COUNT(*) AS EnquiryCount FROM [dbo].[Enquiry] WHERE YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1 GROUP BY [AssignToEmpID] ORDER BY EnquiryCount DESC`

- **"How many enquiries assigned to EMP123 this year"** (filter — substitute the actual ID the user gives) →
  `SELECT COUNT(*) AS EnquiryCount FROM [dbo].[Enquiry] WHERE [AssignToEmpID] = 'EMP123' AND YEAR([Dt]) = YEAR(GETDATE()) AND [Active] = 1`

- **"Won vs lost vs open enquiries by assigned employee this fiscal year"** →
  `SELECT TOP (1000) [AssignToEmpID], SUM(CASE WHEN UPPER([OrderStatus]) = 'WON' THEN 1 ELSE 0 END) AS Won, SUM(CASE WHEN UPPER([OrderStatus]) = 'LOST' THEN 1 ELSE 0 END) AS Lost, SUM(CASE WHEN [OrderStatus] IS NULL OR UPPER([OrderStatus]) NOT IN ('WON','LOST') THEN 1 ELSE 0 END) AS Open FROM [dbo].[Enquiry] WHERE [Yr] = '25-26' AND [Active] = 1 GROUP BY [AssignToEmpID] ORDER BY Won DESC`

When the user asks "for this AssignToEmpID" / "for this employee" without quoting an ID, ask them to provide the ID — do not invent one. In that case return a TextResponse explaining that an employee ID is required.

Joins: `Enquiry.EnqNo` is the spine. `EnquiryDetails` and `EnquiryFollowupDetails` both join via `EnqNo`. `EnquiryDetails.FID` references the *latest* follow-up for that line; for full history, query `EnquiryFollowupDetails` directly.

Things to verify in your real DB before relying on the schema (some of these I inferred from the sample data — please confirm and edit if any are wrong):
- The exact code values stored in `ENQStatus`, `FLWStatus`, `OrderStatus`, `QtnStatus`. I assumed `WON` / `LOST` / `Pending` / `C4` are stored verbatim.
- Whether `Enquiry.NextEFDate` is a `datetime` (assumed) or stored as a "days from now" integer (the sample says "15 days" — if that's literal, the C1–C4 derivation needs a column rename).
- Whether `EnquiryDetails`, `EnquiryFollowupDetails`, and `Enquiry` all have `Active` and `RDiscard` columns. If not, drop the missing one from the example WHERE clauses.
