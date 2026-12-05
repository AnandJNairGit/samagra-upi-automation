# Canonical Reference Matching & Generation Enhancement — Implementation Plan

**Objective**: Resolve UPI client and banking switch delimiter mutations (stripped underscores `SUBIN0830ZK2V`, space replacements `VISHNU 0830 389M`, case variations) by establishing a delimiter-agnostic canonical reference resolution engine across generation, ingestion, matching, and search.  
**Architecture Standard**: Adheres strictly to the modular monolith pattern established across Phases 1–10.  
**Schema Impact**: Zero database migrations required (fully backward-compatible with all existing records).  

---

## 1. Problem Definition & Ecosystem Context

### 1.1 The Production Reality
In India, National Payments Corporation of India (NPCI) specifies the Transaction Note (`tn`) and Transaction Reference (`tr`) parameters in UPI Intent URIs:
```text
upi://pay?pa=samagralearning@ibl&pn=Samagra%20Training&am=2500&cu=INR&tn=ANAND_0830_4Z8R&tr=ANAND_0830_4Z8R
```
However, real-world UPI client applications (Google Pay, PhonePe, Paytm, BHIM, Cred, bank-specific apps) and intermediary Core Banking Systems (CBS - Finacle, TCS BaNCS) sanitize transaction remarks before writing them to the bank ledger:
1. **Punctuation Stripping**: PhonePe and many bank switches strip non-alphanumeric characters, writing `SUBIN0830ZK2V` instead of `SUBIN_0830_ZK2V`.
2. **Whitespace Substitution**: Some switches replace punctuation (`_`, `-`) with spaces, writing `VISHNU 0830 389M` instead of `VISHNU_0830_389M`.
3. **Punctuation Preservation**: Some clients preserve underscores verbatim (`ANAND_0830_4Z8R`).
4. **Embedded Narration**: Some bank statements wrap the reference inside broader narration (e.g., `UPI/CR/123456/SUBIN0830ZK2V/GooglePay`).

### 1.2 Root Cause of Current Failure
`ReconciliationService.run_reconciliation` currently relies on exact SQL string equality:
```sql
SELECT ... FROM payment_sessions WHERE reference_id IN ('SUBIN0830ZK2V', 'VISHNU 0830 389M')
```
Because the database stored `SUBIN_0830_ZK2V` and `VISHNU_0830_389M`, the query returns zero rows, classifying the bank transaction as `UNKNOWN_REFERENCE` even though the participant paid the exact amount.

---

## 2. Architectural Design: The 3-Pillar Solution

```text
 ┌────────────────────────────────────────────────────────┐
 │                   INCOMING DATA FLOW                   │
 └───────────────────────────┬────────────────────────────┘
                             │
       ┌─────────────────────┴─────────────────────┐
       ▼                                           ▼
[ Bank Statement Remarks ]               [ Database PaymentSession ]
  - "SUBIN0830ZK2V"                        - "SUBIN_0830_ZK2V"
  - "VISHNU 0830 389M"                     - "VISHNU_0830_389M"
  - "ANAND_0830_4Z8R"                      - "ANAND_0830_4Z8R"
  - "UPI/CR/ARUN08302AF2/..."              - "ARUN_0830_2AF2"
       │                                           │
       ▼                                           ▼
 ┌────────────────────────────────────────────────────────┐
 │           canonicalize_reference_id() Helper           │
 │  re.sub(r"[^A-Za-z0-9]", "", str(ref)).upper()        │
 └───────────────────────────┬────────────────────────────┘
                             │
                             ▼
 ┌────────────────────────────────────────────────────────┐
 │              CANONICAL DETERMINISTIC KEYS              │
 │  - "SUBIN0830ZK2V"                                     │
 │  - "VISHNU0830389M"                                    │
 │  - "ANAND08304Z8R"                                     │
 │  - "ARUN08302AF2"                                      │
 └───────────────────────────┬────────────────────────────┘
                             │
                             ▼
 ┌────────────────────────────────────────────────────────┐
 │         Reconciliation Engine Matching Pipeline         │
 │  1. Exact Match Check (Raw String)                     │
 │  2. Canonical Match Check (Stripped Alphanumeric)      │
 │  3. Embedded Narration Substring Fallback              │
 │  4. Canonical Duplicate Count Validation               │
 └────────────────────────────────────────────────────────┘
```

---

## 3. Detailed File Modification Specification

Following the project's standard file architecture:

```
backend/
├── app/
│   ├── services/
│   │   ├── upi_service.py              # Pillar 1 & Pillar 3: Canonical helper & alphanumeric generator
│   │   ├── reconciliation_service.py   # Pillar 2: Delimiter-agnostic matching pipeline & duplicate counter
│   │   ├── statement_parser_service.py # Fingerprint deduplication canonicalization
│   │   └── admin_payment_service.py    # Admin search canonical normalization
│   └── repositories/
│       └── payment_session_repository.py # Batch session loader & SQL canonical filtering
└── tests/
    └── test_canonical_reference_matching.py # Dedicated test suite covering all permutations
```

---

## 4. Step-by-Step Implementation Sequence

### Step 1: Implement `canonicalize_reference_id` & Update `generate_reference_id`
**Target File**: `backend/app/services/upi_service.py`

1. **Add `canonicalize_reference_id(ref: Optional[str]) -> str`**:
   - Strips all whitespace, underscores, hyphens, and non-alphanumeric characters using `re.sub(r"[^A-Za-z0-9]", "", str(ref)).upper()`.
   - Returns empty string `""` for `None` or empty input.
2. **Update `generate_reference_id(full_name: str, phone: str) -> str`**:
   - Produce pure uppercase alphanumeric reference codes without underscores:
     `f"{clean_name}{phone_suffix}{random_suffix}"` (e.g., `ANAND08304Z8R`).
   - Retains length between 10 and 16 characters (within database `VARCHAR(40)` limit).
   - Guarantees future QR codes contain zero punctuation for UPI clients to strip or mutate.

---

### Step 2: Update Repository Layer for Batch Sessions & Canonical Queries
**Target File**: `backend/app/repositories/payment_session_repository.py`

1. **Add `list_with_submissions_for_batch(session: AsyncSession, batch_id: int)`**:
   - Queries all `PaymentSession` rows for `batch_id` outer-joined with their current `PaymentSubmission` (`is_current = True`).
   - Single fast, indexed query (`ix_payment_sessions_batch_status`) executed in 2–5ms.
2. **Upgrade `get_by_reference_ids_bulk`**:
   - Accepts both raw and canonical keys.
   - When `batch_id` is supplied, leverages the batch-scoped loader and indexes records by both raw `ps.reference_id` and `canonicalize_reference_id(ps.reference_id)`.
3. **Upgrade `list_admin_payments` (Admin Search)**:
   - When filtering by `reference_id` or query `search`:
     Add SQL expression:
     ```python
     canonical_ref_col = func.regexp_replace(func.upper(PaymentSession.reference_id), '[^A-Z0-9]', '', 'g')
     ```
     Enables an admin searching `SUBIN0830ZK2V` to locate `SUBIN_0830_ZK2V` and vice-versa.

---

### Step 3: Upgrade Reconciliation Engine Matching Pipeline
**Target File**: `backend/app/services/reconciliation_service.py`

1. **Canonical Duplicate Counter**:
   - Replace raw string counter:
     ```python
     canon_ref_counts = Counter(
         canonicalize_reference_id(tx.reference_id)
         for tx in credit_txs
         if tx.reference_id and canonicalize_reference_id(tx.reference_id)
     )
     ```
   - Accurately detects duplicates even if one bank entry is `ANAND_0830_4Z8R` and another is `ANAND08304Z8R`.
2. **Build Dual-Index Lookup Table**:
   - Load all batch payment sessions into memory:
     - `exact_map: dict[str, tuple[PaymentSession, Optional[PaymentSubmission]]]`
     - `canonical_map: dict[str, tuple[PaymentSession, Optional[PaymentSubmission]]]`
3. **3-Tier Matching Strategy for Each Transaction**:
   - **Tier 1 (Exact Match)**: `exact_map.get(raw_ref)`
   - **Tier 2 (Canonical Match)**: `canonical_map.get(canonicalize_reference_id(raw_ref))`
   - **Tier 3 (Embedded Substring Match)**: If bank description contains extra text (e.g., `UPI/CR/123/SUBIN0830ZK2V/GooglePay`), search if any session's `canonical_reference` is a continuous substring of the cleaned transaction remarks.
4. **Duplicate Classification**:
   - If `canon_ref_counts[canon_ref] > 1`, set status to `DUPLICATE_TRANSACTION`.

---

### Step 4: Statement Import Deduplication Normalization
**Target File**: `backend/app/services/statement_parser_service.py`

1. In `compute_source_transaction_key`:
   - Compute fingerprint with canonical reference:
     ```python
     canon_ref = canonicalize_reference_id(reference_id)
     if canon_ref:
         return f"{source}_REF_{canon_ref}"
     ```
   - Prevents duplicate transaction insertion if one monthly statement exported with spaces and another without.

---

### Step 5: Frontend Table Compatibility
**Target File**: `frontend/src/features/batch-workspace/components/PaymentsTable.tsx`

1. Update `reconResultsBySession` lookup:
   - Primary: Lookup by `payment_session_public_id`.
   - Secondary Fallback: Lookup by `p.reference_id`.
   - Tertiary Fallback: Lookup by canonicalized reference code (`p.reference_id.replace(/[^A-Za-z0-9]/g, '').toUpperCase()`).
   - Guarantees the green **Matched** badge displays regardless of whether the bank statement or database retained delimiters.

---

## 5. Verification & Testing Matrix

Create a dedicated automated test suite: `backend/tests/test_canonical_reference_matching.py`

| Test Case | Database `reference_id` | Bank Statement `reference_id` | Expected Result |
| :--- | :--- | :--- | :--- |
| **Case 1: Standard Underscore** | `ANAND_0830_4Z8R` | `ANAND_0830_4Z8R` | `MATCHED` |
| **Case 2: Stripped Underscores** | `SUBIN_0830_ZK2V` | `SUBIN0830ZK2V` | `MATCHED` |
| **Case 3: Space Replacements** | `VISHNU_0830_389M` | `VISHNU 0830 389M` | `MATCHED` |
| **Case 4: Mixed Case & Hyphens** | `ARUN_0830_2AF2` | `arun-0830-2af2` | `MATCHED` |
| **Case 5: New Pure Alphanumeric** | `SAYOOJ0830GBQ6` | `SAYOOJ0830GBQ6` | `MATCHED` |
| **Case 6: Reverse Matching** | `RINTU0830VAQH` (no `_`) | `RINTU_0830_VAQH` (with `_`) | `MATCHED` |
| **Case 7: Embedded Narration** | `ANAND_0830_JZ83` | `UPI/CR/9986347069/ANAND0830JZ83/Settled` | `MATCHED` |
| **Case 8: Duplicate Across Formats** | `ANAND_0830_4Z8R` | Row 1: `ANAND_0830_4Z8R`<br>Row 2: `ANAND08304Z8R` | `DUPLICATE_TRANSACTION` |
| **Case 9: Amount Mismatch with Spaces** | `VISHNU_0830_389M` (₹2500) | `VISHNU 0830 389M` (₹2000) | `AMOUNT_MISMATCH` |
| **Case 10: Regression Check** | All existing tests | Unmodified fixtures | **100% PASS** |
