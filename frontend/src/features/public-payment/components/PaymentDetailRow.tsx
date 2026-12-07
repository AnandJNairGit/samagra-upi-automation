import React from 'react';
import { Check, Copy } from 'lucide-react';

interface PaymentDetailRowProps {
  label: string;
  value: string;
  monospace?: boolean;
  copied?: boolean;
  onCopy?: () => void;
}

/**
 * Compact hairline-separated key-value row for payment identifiers and receipt metadata.
 */
export const PaymentDetailRow: React.FC<PaymentDetailRowProps> = ({
  label,
  value,
  monospace = false,
  copied = false,
  onCopy,
}) => {
  return (
    <div className="pay-row">
      <div className="pay-row-content">
        <span className="pay-row-label">{label}</span>
        <span className={`pay-row-value ${monospace ? 'pay-mono' : ''}`}>{value}</span>
      </div>
      {onCopy && (
        <button
          type="button"
          onClick={onCopy}
          className={`pay-copy-btn ${copied ? 'is-copied' : ''}`}
          aria-label={`Copy ${label}`}
        >
          {copied ? (
            <>
              <Check size={12} strokeWidth={2.25} />
              <span>Copied</span>
            </>
          ) : (
            <>
              <Copy size={12} strokeWidth={1.75} />
              <span>Copy</span>
            </>
          )}
        </button>
      )}
    </div>
  );
};
