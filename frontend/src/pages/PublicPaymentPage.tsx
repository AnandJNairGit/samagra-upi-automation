/**
 * Public UPI Payment Page (Phases 6 & 7).
 * Route: /upi/payment/:paymentSessionPublicId
 */

import React, { useEffect, useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { ArrowUpRight, Loader2 } from 'lucide-react';
import { fetchPaymentSession, submitPaymentSessionUTR } from '../services/publicApi';
import { PaymentSessionPublic } from '../types/public';
import { PaymentDetailRow } from '../features/public-payment/components/PaymentDetailRow';
import { PaymentReceipt } from '../features/public-payment/components/PaymentReceipt';

interface PublicPaymentPageProps {
  paymentSessionPublicId: string;
  onNavigate?: (path: string) => void;
}

const formatINR = (val: number): string =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(val);

export const PublicPaymentPage: React.FC<PublicPaymentPageProps> = ({
  paymentSessionPublicId,
  onNavigate,
}) => {
  const [loading, setLoading] = useState<boolean>(true);
  const [session, setSession] = useState<PaymentSessionPublic | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedField, setCopiedField] = useState<'ref' | 'upi' | null>(null);
  const [copyError, setCopyError] = useState<string | null>(null);

  // Optional UTR Disclosure & Submission state
  const [showUtrInput, setShowUtrInput] = useState<boolean>(false);
  const [utrInput, setUtrInput] = useState<string>('');
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function loadPaymentSession() {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchPaymentSession(paymentSessionPublicId);
        if (isMounted) {
          setSession(data);
        }
      } catch (err: unknown) {
        if (isMounted) {
          const message =
            err instanceof Error ? err.message : 'This payment session is no longer available.';
          setError(message);
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    }

    if (paymentSessionPublicId) {
      loadPaymentSession();
    } else {
      setError('Invalid payment session identifier.');
      setLoading(false);
    }

    return () => {
      isMounted = false;
    };
  }, [paymentSessionPublicId]);

  const copyToClipboard = async (text: string, field: 'ref' | 'upi') => {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
      }
      setCopiedField(field);
      setCopyError(null);
      setTimeout(() => setCopiedField(null), 2500);
    } catch {
      setCopyError(`Copy manually: ${text}`);
      setTimeout(() => setCopyError(null), 4000);
    }
  };

  const handleConfirmPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!session) return;

    const cleanUTR = utrInput.trim() || null;
    setSubmitting(true);
    setSubmitError(null);

    try {
      const response = await submitPaymentSessionUTR(session.public_id, cleanUTR);

      setSession((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          status: response.status || 'SUBMITTED',
          utr_masked: response.utr_masked,
          submitted_at: response.submitted_at,
          whatsapp_url: response.whatsapp_url,
          submission_public_id: response.submission_public_id,
        };
      });

      if (response.whatsapp_url) {
        try {
          window.open(response.whatsapp_url, '_blank', 'noopener,noreferrer');
        } catch {
          // Graceful fallback: WhatsApp button remains rendered on the receipt view
        }
      }
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : 'Unable to record payment. Please try again.';
      setSubmitError(message);
    } finally {
      setSubmitting(false);
    }
  };

  // 1. Loading State
  if (loading) {
    return (
      <div className="pay-page">
        <main className="pay-sheet pay-state-centered">
          <Loader2 size={20} className="spinner pay-muted-icon" />
          <p className="pay-state-note">Loading checkout…</p>
        </main>
      </div>
    );
  }

  // 2. Unavailable / Not Found State
  if (error || !session) {
    return (
      <div className="pay-page">
        <main className="pay-sheet">
          <div className="pay-section">
            <h1 className="pay-state-title">Session Unavailable</h1>
            <p className="pay-state-desc">
              {error || 'This payment session could not be found or is no longer active.'}
            </p>
            {onNavigate && (
              <div className="pay-actions" style={{ marginTop: '20px' }}>
                <button
                  type="button"
                  onClick={() => onNavigate('/')}
                  className="pay-btn-secondary"
                >
                  Back to Home
                </button>
              </div>
            )}
          </div>
        </main>
      </div>
    );
  }

  // 3. Expired State
  if (session.is_expired || session.status === 'EXPIRED') {
    return (
      <div className="pay-page">
        <main className="pay-sheet">
          <div className="pay-section">
            <h1 className="pay-state-title">Session Expired</h1>
            <p className="pay-state-desc">
              This payment link has expired. Start a new registration to generate a fresh QR.
            </p>
            <div className="pay-rows" style={{ marginTop: '18px' }}>
              <PaymentDetailRow label="Course" value={session.course_name} />
              <PaymentDetailRow label="Batch" value={session.batch_name} />
              <PaymentDetailRow label="Participant" value={session.full_name} />
              <PaymentDetailRow label="Amount" value={formatINR(session.amount_inr)} />
            </div>
            {onNavigate && (
              <div className="pay-actions" style={{ marginTop: '20px' }}>
                <button
                  type="button"
                  onClick={() => onNavigate('/')}
                  className="pay-btn-primary"
                >
                  Register Again
                </button>
              </div>
            )}
          </div>
        </main>
      </div>
    );
  }

  const formattedAmount = formatINR(session.amount_inr);
  const isPostPayment =
    session.status === 'SUBMITTED' ||
    session.status === 'REVIEW_REQUIRED' ||
    session.status === 'APPROVED' ||
    session.status === 'REJECTED';

  const expiresTime = session.expires_at
    ? new Date(session.expires_at).toLocaleTimeString('en-IN', {
        hour: 'numeric',
        minute: '2-digit',
      })
    : null;

  return (
    <div className="pay-page">
      <main className="pay-sheet">
        {/* Top Context Header */}
        <header className="pay-header">
          <div className="pay-header-top">
            <span className="pay-org">Samagra Learning</span>
            {!isPostPayment && expiresTime && (
              <span className="pay-expiry">Valid until {expiresTime}</span>
            )}
          </div>
          <h1 className="pay-course">{session.course_name}</h1>
          <p className="pay-meta">
            {session.batch_name} · {session.full_name}
            {session.organization ? ` · ${session.organization}` : ''}
          </p>
        </header>

        {/* Live polite announcement for clipboard copy */}
        <div className="pay-sr-only" aria-live="polite">
          {copiedField === 'upi' && 'UPI ID copied to clipboard.'}
          {copiedField === 'ref' && 'Reference ID copied to clipboard.'}
        </div>

        {isPostPayment ? (
          <PaymentReceipt
            session={session}
            formattedAmount={formattedAmount}
            copiedField={copiedField}
            onCopy={copyToClipboard}
            onNavigate={onNavigate}
          />
        ) : (
          <>
            {/* Payment Instrument Section */}
            <section className="pay-section">
              <div className="pay-amount-block">
                <span className="pay-amount">{formattedAmount}</span>
                <span className="pay-payee">To {session.payee_name}</span>
              </div>

              {/* Mobile-first UPI Intent trigger */}
              <div className="pay-mobile-intent">
                <a
                  href={session.upi_uri}
                  className="pay-btn-secondary pay-btn-intent"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <span>Open UPI App</span>
                  <ArrowUpRight size={15} strokeWidth={1.75} />
                </a>
                <div className="pay-divider-text" aria-hidden="true">
                  <span>or scan QR</span>
                </div>
              </div>

              {/* Dynamic QR */}
              <div className="pay-qr-block">
                <div className="pay-qr-frame">
                  <QRCodeSVG
                    value={session.upi_uri}
                    size={180}
                    level="M"
                    includeMargin={false}
                    bgColor="#ffffff"
                    fgColor="#181615"
                    className="pay-qr-svg"
                  />
                </div>
                <p className="pay-qr-caption">Scan with any UPI app</p>
              </div>

              {copyError && (
                <p className="pay-inline-error" role="alert">
                  {copyError}
                </p>
              )}

              {/* Compact Hairline Key Rows */}
              <div className="pay-rows">
                <PaymentDetailRow
                  label="UPI ID"
                  value={session.upi_id}
                  monospace
                  copied={copiedField === 'upi'}
                  onCopy={() => copyToClipboard(session.upi_id, 'upi')}
                />
                <PaymentDetailRow
                  label="Reference"
                  value={session.reference_id}
                  monospace
                  copied={copiedField === 'ref'}
                  onCopy={() => copyToClipboard(session.reference_id, 'ref')}
                />
              </div>

              <div className="pay-desktop-intent">
                <a
                  href={session.upi_uri}
                  className="pay-text-link"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <span>Open in UPI app</span>
                  <ArrowUpRight size={13} strokeWidth={1.75} />
                </a>
              </div>
            </section>

            {/* Confirmation Footer */}
            <section className="pay-footer">
              {submitError && (
                <p className="pay-inline-error" role="alert" style={{ marginBottom: '12px' }}>
                  {submitError}
                </p>
              )}

              <form onSubmit={handleConfirmPayment}>
                {showUtrInput && (
                  <div className="pay-utr-field">
                    <div className="pay-utr-label-row">
                      <label htmlFor="utrInput" className="pay-utr-label">
                        UTR / Reference Number (optional)
                      </label>
                      {!utrInput.trim() && (
                        <button
                          type="button"
                          className="pay-text-toggle"
                          onClick={() => setShowUtrInput(false)}
                        >
                          Hide
                        </button>
                      )}
                    </div>
                    <input
                      id="utrInput"
                      type="text"
                      inputMode="numeric"
                      className={`pay-input pay-mono ${submitError ? 'is-error' : ''}`}
                      placeholder="12-digit UTR from payment receipt"
                      value={utrInput}
                      onChange={(e) => {
                        setUtrInput(e.target.value);
                        if (submitError) setSubmitError(null);
                      }}
                      disabled={submitting}
                      maxLength={100}
                      autoComplete="off"
                      spellCheck={false}
                      autoFocus
                    />
                  </div>
                )}

                <button
                  type="submit"
                  className="pay-btn-primary"
                  disabled={submitting}
                >
                  {submitting ? (
                    <>
                      <Loader2 size={15} className="spinner" />
                      <span>Confirming…</span>
                    </>
                  ) : utrInput.trim() ? (
                    'Submit Payment & UTR'
                  ) : (
                    "I've Completed Payment"
                  )}
                </button>

                {!showUtrInput && (
                  <div className="pay-utr-toggle-wrap">
                    <button
                      type="button"
                      className="pay-text-toggle"
                      aria-expanded={showUtrInput}
                      onClick={() => setShowUtrInput(true)}
                    >
                      Have a 12-digit UTR? Add it (optional)
                    </button>
                  </div>
                )}
              </form>
            </section>
          </>
        )}
      </main>
    </div>
  );
};
