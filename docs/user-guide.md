# User & Pilot Operator Guide

This guide walks through the end-to-end DEADLINE ZERO workflow for technology vendors and pilot teams.

---

## Step 1: Create Your Account & Organization (`/signup`, `/login`, `/team`)

1. Open `/signup` (`http://localhost:3000/signup`).
2. Enter your full name, work email, organization name (e.g., *Deccan EduTech Pvt Ltd*), and password (minimum 8 characters).
3. You are automatically assigned the **Organization Owner** (`owner`) role.
4. Visit `/team` to:
   - Create or switch between organizations.
   - Invite colleagues with specific roles (`owner`, `admin`, `bd_manager`, `tender_manager`, `viewer`).
   - Accept invitation tokens issued to your email address.

> **Note:** Users with the `viewer` role can inspect Company DNA, uploaded tenders, and reports, but cannot modify records, upload files, or change team roles.

---

## Step 2: Complete Your Company DNA (`/company-dna`)

1. Open `/company-dna`.
2. Fill in **Company Information**: registered legal name, GSTIN, PAN, incorporation year, employee strength, and registered office.
3. Add **Technical Capabilities** from the education-sector categories (`Campus ERP`, `LMS`, `Smart classrooms`, `Digital libraries`, `Cloud infrastructure`, `Cybersecurity`, `Networking`, `Software development`, `AI/ML`, `Institutional automation`).
4. Add **Financial Profile** turnover records for each financial year (e.g., `2023-24`, `2024-25`, `2025-26`) in INR and indicate whether audited statements are available.
5. Add **Project Experience** (client name, category, contract value, work order & completion certificate flags) and **Certifications** (`ISO 9001`, `ISO 27001`, `OEM Authorization`, etc.).

The summary header calculates your live **Profile Completeness (%)**, **3-Year Average Annual Turnover**, and counts of **Verified Evidence** vs. **Self-Declared Claims**.

---

## Step 3: Store Compliance Documents in the Credential Vault (`/vault`)

1. Open `/vault`.
2. Upload compliance files (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.docx`, `.xlsx`, up to 20 MB) with category and expiry date.
3. Credentials expiring within **30 days** are automatically flagged `EXPIRING SOON` and generate an in-app notification.
4. Uploading a new version preserves previous versions immutably (`v1`, `v2`, ...).

---

## Step 4: Upload & Analyze a Tender PDF (`/tenders`)

1. Open `/tenders`.
2. Upload a tender PDF (up to 20 MB) with an optional title and official portal URL.
3. The backend validates and stores the original PDF, extracts page-by-page text with PyMuPDF, and:
   - If the PDF is a **scanned image** with insufficient text layer, flags it as **`ocr_required`** and does **not** guess requirements.
   - Otherwise, extracts structured clauses (Tender ID, Issuing Authority, Deadline, Financial Turnover, Experience, Certifications, EMD, Security, Scope, Technical, Documents, Evaluation, Contract) with **exact page numbers** and **source excerpts**.
4. Review each extracted clause and mark it **Confirm** or **Reject**.

---

## Step 5: Run Eligibility Assessment & Bid-Readiness Report (`/eligibility`)

1. Open `/eligibility` and select an analyzed tender.
2. Click **Run eligibility assessment**.
3. Review:
   - **Relevance Score (0–100%)**: Weighted across Technical (30%), Experience (25%), Scope (20%), Financial (15%), and Geographic (10%).
   - **Clause-by-clause Mandatory Statuses**:
     - `PASS`: Verified/audited Company DNA evidence satisfies the clause.
     - `FAIL`: Recorded company evidence demonstrably falls below the threshold (e.g., average turnover or completed project count below minimum).
     - `UNKNOWN`: Required company evidence is missing or incomplete (for example, only 2 financial years recorded when 3 are required).
     - `REVIEW`: Self-declared claim needs verification, or the clause is conditional/procedural (such as EMD/PBG readiness).
   - **Human Override**: Click `PASS`, `FAIL`, `UNKNOWN`, or `REVIEW` on any assessment card to record a human review override.

> **Important:** DEADLINE ZERO provides advisory decision-support only. It does **not** issue legally binding eligibility certificates or guarantee tender awards. Always verify mandatory conditions against the original source PDF.

---

## Step 6: Track Verified Opportunities & Manage Bids (`/radar`, `/bids`, `/notifications`)

1. **Opportunity Radar (`/radar`)**: Register official procurement portal sources (`is_official = true`), record verified opportunities (duplicates by reference are rejected), filter by keyword/state/category/value, and track corrigenda.
2. **Bid Workspace (`/bids`)**: Create bid projects, record Bid / No-Bid decisions, track status (`new` → `under_review` → `qualified` → `in_preparation` → `submitted` → `won`/`lost`), and manage compliance task checklists.
3. **Notifications (`/notifications`)**: Review alerts for new opportunities, corrigenda, expiring credentials, and pending bid tasks.
4. **Overview Dashboard (`/`)**: Shows live counts and pipeline status calculated directly from your organization's PostgreSQL records.
