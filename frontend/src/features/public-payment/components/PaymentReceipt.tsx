import React from 'react';
import { Check, MessageCircle, X } from 'lucide-react';
import { PaymentSessionPublic } from '../../../types/public';
import { PaymentDetailRow } from './PaymentDetailRow';

interface PaymentReceiptProps {
  session: PaymentSessionPublic;
  formattedAmount: string;
  copiedField: 'ref' | 'upi' | null;
  onCopy: (text: string, field: 'ref' | 'upi') => void;
  onNavigate?: (path: string) => void;
}

/**
 * Minimal confirmation / verification receipt rendered for SUBMITTED,
 * REVIEW_REQUIRED, APPROVED, and REJECTED payment sessions.
 */
export const PaymentReceipt: React.FC<PaymentReceiptProps> = ({
  session,
  formattedAmount,
  copiedField,
  onCopy,
  onNavigate,
}) => {
  const isApproved = session.status === 'APPROVED';
  const isRejected = session.status === 'REJECTED';

  const title = isApproved
    ? 'Payment Verified'
    : isRejected
      ? 'Payment Not Verified'
      : 'Payment Recorded';

  const subtitle = isApproved
    ? 'Your payment has been verified and confirmed.'
    : isRejected
      ? 'This submission could not be verified. Please contact the coordinator.'
      : 'Pending bank statement verification.';

  const submittedTime = session.submitted_at
    ? new Date(session.submitted_at).toLocaleString('en-IN', {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
    : null;

  return (
    <div className="pay-section">
      <div className="pay-receipt-header">
        <span
          className={`pay-status-mark ${
            isRejected ? 'is-danger' : 'is-success'
          }`}
          aria-hidden="true"
        >
          {isRejected ? <X size={14} strokeWidth={2.25} /> : <Check size={14} strokeWidth={2.25} />}
        </span>
        <div>
          <h2 className="pay-receipt-title">{title}</h2>
          <p className="pay-receipt-subtitle">{subtitle}</p>
        </div>
      </div>

      <div className="pay-rows" style={{ marginTop: '18px' }}>
        <PaymentDetailRow label="Amount" value={formattedAmount} />
        <PaymentDetailRow
          label="Reference"
          value={session.reference_id}
          monospace
          copied={copiedField === 'ref'}
          onCopy={() => onCopy(session.reference_id, 'ref')}
        />
        {session.utr_masked && (
          <PaymentDetailRow label="UTR" value={session.utr_masked} monospace />
        )}
        {submittedTime && <PaymentDetailRow label="Submitted" value={submittedTime} />}
      </div>

      {!isApproved && !isRejected && session.whatsapp_url && (
        <div className="pay-actions" style={{ marginTop: '20px' }}>
          <a
            href={session.whatsapp_url}
            target="_blank"
            rel="noopener noreferrer"
            className="pay-btn-whatsapp"
          >
            <MessageCircle size={16} strokeWidth={2} />
            <span>Notify Coordinator on WhatsApp</span>
          </a>
        </div>
      )}

      {isRejected && onNavigate && (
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
  );
};
