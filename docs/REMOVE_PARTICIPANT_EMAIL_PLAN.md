# Implementation Plan: Complete Removal of Email from Participant Registration & QR Flow

## Executive Summary
This plan details the end-to-end architecture and step-by-step code modifications required to completely remove the `email` field from the participant onboarding and UPI QR generation process. 

Following this change:
- The public registration page will **only** collect `Full Name` and `Mobile Number (India)`.
- Email will **not** exist even as an optional field on the registration form or in the checkout initialization request.
- Pydantic models with `extra="forbid"` will actively reject any client request attempting to supply an `email` field.
- **Admin authentication** (`AdminUser.email`, `/v1/auth/login`) is strictly preserved and remains untouched.
- Existing historical payment sessions in PostgreSQL remain intact by altering `payment_sessions.email` to `nullable=True` via an Alembic migration.

---

## 1. Architectural Impact & Boundary Analysis

```
[ Public Participant ]
       │
       ▼
[ PublicRegistrationPage.tsx ]
   Inputs: Only Full Name + Phone (Email completely removed)
       │
       ▼
[ publicApi.ts ]
   Payload: { batch_public_id, full_name, phone }
       │
       ├───────────────────────────────────────────┐
       ▼                                           ▼
POST /v1/public/register/validate       POST /v1/public/payment-sessions
(PublicRegistrationValidateRequest)     (PaymentSessionCreateRequest)
  - extra="forbid"                        - extra="forbid"
  - full_name, phone                      - full_name, phone
  - Rejects if email is sent               - Rejects if email is sent
       │                                           │
       ▼                                           ▼
PublicRegistrationService               PaymentSessionService
  - Validates active batch                - Generates separator-free Ref ID
  - Derives authoritative amount          - Creates PaymentSession(email=None)
  - Returns Context (no email)            - Builds UPI Intent URI
                                                   │
                                                   ▼
                                         PostgreSQL (payment_sessions)
                                         email column: nullable=True
```

### Safety & Boundary Invariants
1. **Admin Auth Independence**:
   `AdminUser` in `backend/app/models/admin_user.py` and `AdminLoginRequest` in `backend/app/schemas/auth.py` are completely independent from `PaymentSession`. Admin login continues to require `email` and `password`.
2. **Backward Compatibility**:
   Historical payment sessions already recorded with email addresses in the database must not be corrupted or cause schema validation errors when inspected by administrators. `PaymentSession.email` will be `nullable=True`, and response schemas will type `email: Optional[str] = None`.
3. **Strict Validation (`extra="forbid"`)**:
   Both `PublicRegistrationValidateRequest` and `PaymentSessionCreateRequest` have `ConfigDict(extra="forbid")`. When the `email` field is removed from the Pydantic model, any client payload that includes an `email` key will fail immediately with HTTP 422 Unprocessable Entity.

---

## 2. File-by-File Changes

### Layer 1: Database Migration & Model

#### 1. Alembic Migration: `backend/alembic/versions/0006_make_payment_session_email_nullable.py`
- **Revises**: `0005_reconciliation_batch_id`
- **Upgrade**:
  ```python
  op.alter_column('payment_sessions', 'email', existing_type=sa.String(320), nullable=True)
  ```
- **Downgrade**:
  ```python
  op.alter_column('payment_sessions', 'email', existing_type=sa.String(320), nullable=False)
  ```

#### 2. Model: `backend/app/models/payment_session.py`
- Modify `email` column definition:
  ```python
  # Before:
  email: Mapped[str] = mapped_column(String(320), nullable=False)

  # After:
  email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
  ```

---

### Layer 2: Backend Pydantic Schemas

#### 3. Public Registration Schemas: `backend/app/schemas/public.py`
- In `PublicRegistrationValidateRequest`:
  - Remove `email: EmailStr = Field(...)`
  - Remove `normalize_email` validator
  - Remove unused `EmailStr` import
- In `PublicRegistrationValidateResponse`:
  - Remove `email: str`

#### 4. Payment Session Schemas: `backend/app/schemas/payment_session.py`
- In `PaymentSessionCreateRequest`:
  - Remove `email: EmailStr = Field(...)`
  - Remove `normalize_email` validator
  - Remove unused `EmailStr` import
- In `PaymentSessionPublicResponse`:
  - Change `email: str` to `email: Optional[str] = None`
  - In `from_orm_model`: `email=model.email` (evaluates to `None` for new sessions)

#### 5. Admin Payment Schemas: `backend/app/schemas/admin_payment.py`
- In `AdminPaymentListItem`:
  - Change `email: str` to `email: Optional[str] = Field(None, description="Participant email address (optional/historical)")`
- In `AdminPaymentDetailParticipant`:
  - Change `email: str` to `email: Optional[str] = None`

---

### Layer 3: Backend Services

#### 6. Public Registration Service: `backend/app/services/public_registration_service.py`
- In `validate_registration_context()`:
  - Remove `email=payload.email` from the `PublicRegistrationValidateResponse` constructor.

#### 7. Payment Session Service: `backend/app/services/payment_session_service.py`
- In `create_payment_session()`:
  - In the `PaymentSession(...)` instantiation, set `email=None`.

#### 8. WhatsApp Service: `backend/app/services/whatsapp_service.py`
- In `format_whatsapp_admin_message()`:
  - Change `email: str` to `email: Optional[str] = None`.
  - Format cleanly without the email line if not provided:
    ```python
    email_line = f"Email: {email}\n" if email else ""
    # Constructed message includes {email_line} only if email is present
    ```
- In `build_whatsapp_admin_url()`:
  - Change `email: str` to `email: Optional[str] = None`.

---

### Layer 4: Frontend Public Onboarding & QR Generation

#### 9. Public TypeScript Interfaces: `frontend/src/types/public.ts`
- `ParticipantFormData`:
  ```typescript
  export interface ParticipantFormData {
    fullName: string;
    phone: string;
  }
  ```
- `FormErrors`:
  ```typescript
  export interface FormErrors {
    fullName?: string;
    phone?: string;
  }
  ```
- `PublicRegistrationContext`:
  - Remove `email: string` (or change to `email?: string | null`)
- `PaymentSessionPublic`:
  - Change `email: string` to `email?: string | null`

#### 10. Public API Client: `frontend/src/services/publicApi.ts`
- In `validateRegistration(batchPublicId, participant)`:
  - Remove `email: participant.email.trim()` from JSON payload.
- In `createPaymentSession(batchPublicId, participant)`:
  - Remove `email: participant.email.trim()` from JSON payload.

#### 11. Public Registration Page: `frontend/src/pages/PublicRegistrationPage.tsx`
- Remove `EMAIL_REGEX`.
- In `formData` initial state, remove `email: ''`.
- In `validateField`, remove `case 'email':`.
- In `handleSubmit`, remove `emailErr` validation and `errors.email`.
- In JSX:
  - Remove the entire `<div className="form-group">` block containing the Email input and `<Mail />` icon.
  - Remove `Mail` icon from `lucide-react` imports.
  - Update subtitle copy from:
    `"Please enter your contact details. Confirmations will be sent via Email & SMS."`
    to:
    `"Enter your name and mobile number to proceed with instant UPI checkout."`

---

### Layer 5: Frontend Admin Inspection Views

#### 12. Admin Payment Types: `frontend/src/types/adminPayment.ts`
- `AdminPaymentListItem.email`: `string | null`
- `AdminPaymentDetailParticipant.email`: `string | null`

#### 13. Admin Payment Table: `frontend/src/components/PaymentTable.tsx`
- Search placeholder updated to: `"Search participant name, phone, Ref ID, or UTR..."`
- Subtitle in participant column updated to:
  ```tsx
  <span className="course-desc-preview">{item.phone}{item.email ? ` • ${item.email}` : ''}</span>
  ```

#### 14. Admin Payment Detail Page: `frontend/src/pages/AdminPaymentDetailPage.tsx`
- In participant metadata table, update the Email row to handle null gracefully:
  ```tsx
  <tr>
    <td className="meta-key">Email Address</td>
    <td className="meta-val">{participant.email || '—'}</td>
  </tr>
  ```

#### 15. Batch Workspace Components:
- `frontend/src/features/batch-workspace/components/PaymentsTable.tsx`:
  Render `{p.email && <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{p.email}</div>}`
- `frontend/src/features/batch-workspace/components/BatchWorkspace.tsx`:
  In payment drawer details, conditionally render the email row only if `inspectionHook.selectedPayment.participant.email` is present.

---

### Layer 6: Automated Test Suites & Seeding

#### 16. Test Suite: `backend/tests/test_public_registration_api.py`
- Update all `payload` fixtures to omit `"email"`.
- In `test_public_validate_registration_success`: assert response contains `full_name` and `phone`, and does not have `email`.
- Replace `test_public_validation_invalid_email_rejected` with `test_public_validation_rejects_email_field`:
  - Assert that sending `"email": "test@example.com"` fails with status code `422 Unprocessable Entity` due to `extra="forbid"`.

#### 17. Test Suite: `backend/tests/test_phase6_payment_session_api.py`
- Update all session creation payloads to omit `"email"`.
- Assert `resp.status_code == 201`.
- Assert `resp.json()["email"] is None`.
- Add test: `test_payment_session_creation_rejects_email_field` to verify that passing `"email"` raises `422`.

#### 18. Seeding Scripts:
- `seed_live_test.py`: Update fallback `p_email = p.get("email", None)`.

---

## 3. Verification & Validation Steps

1. **Alembic Database Migration Verification**:
   - Run migration in Docker container:
     ```bash
     docker compose exec backend alembic upgrade head
     ```
   - Verify column attributes in PostgreSQL:
     ```sql
     SELECT column_name, is_nullable, data_type 
     FROM information_schema.columns 
     WHERE table_name = 'payment_sessions' AND column_name = 'email';
     ```
     Result: `is_nullable = 'YES'`.

2. **Automated Backend Test Suite**:
   - Run complete test suite:
     ```bash
     docker compose exec backend pytest tests/ -v
     ```
   - Expect: All tests passing, including strict 422 rejection when email is passed.

3. **Frontend Compilation & Type Checking**:
   - Run production build in `frontend/`:
     ```bash
     npm run build
     ```
   - Expect: Zero TypeScript errors, bundle generated cleanly.

4. **End-to-End Registration & QR Flow Check**:
   - Navigate to `/register/:batchPublicId`.
   - Verify UI displays only **Full Name** and **Mobile Number**. No email input exists.
   - Enter name & phone -> Click "Continue to UPI Payment".
   - Verify UPI QR code renders with correct reference ID (`NAME + PHONESUFFIX + 9_TOKEN`), amount, and UPI link.
   - Verify database row has `email = NULL`.
   - Submit UTR and verify WhatsApp link contains participant name and phone without empty email line.
   - Open Admin Dashboard -> Payments table shows participant name and phone without UI errors.
