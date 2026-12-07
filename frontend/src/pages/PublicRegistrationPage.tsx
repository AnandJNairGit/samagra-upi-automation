/**
 * Public participant registration page for a shared batch link.
 * Route: /upi/register/:batchPublicId
 */

import React, { useEffect, useState } from 'react';
import { ArrowRight, Loader2 } from 'lucide-react';
import { createPaymentSession, fetchPublicBatch } from '../services/publicApi';
import { FormErrors, ParticipantFormData, PublicBatch } from '../types/public';

interface PublicRegistrationPageProps {
  batchPublicId: string;
  onNavigate?: (path: string) => void;
}

const INDIAN_PHONE_REGEX = /^[6-9]\d{9}$/;

const formatINR = (val: number): string =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(val);

const formatSchedule = (startsAt?: string | null, endsAt?: string | null): string | null => {
  if (!startsAt && !endsAt) return null;
  const fmt = (iso: string) =>
    new Date(iso).toLocaleDateString('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  if (startsAt && endsAt) return `${fmt(startsAt)} – ${fmt(endsAt)}`;
  if (startsAt) return `Starts ${fmt(startsAt)}`;
  return `Until ${fmt(endsAt!)}`;
};

export const PublicRegistrationPage: React.FC<PublicRegistrationPageProps> = ({
  batchPublicId,
  onNavigate,
}) => {
  const [loading, setLoading] = useState<boolean>(true);
  const [unavailableError, setUnavailableError] = useState<string | null>(null);
  const [batch, setBatch] = useState<PublicBatch | null>(null);

  const [formData, setFormData] = useState<ParticipantFormData>({
    fullName: '',
    phone: '',
    organization: '',
  });
  const [errors, setErrors] = useState<FormErrors>({});
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submissionError, setSubmissionError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function loadBatch() {
      setLoading(true);
      setUnavailableError(null);
      try {
        const data = await fetchPublicBatch(batchPublicId);
        if (isMounted) {
          setBatch(data);
        }
      } catch (err: unknown) {
        if (isMounted) {
          const message =
            err instanceof Error ? err.message : 'This registration link is no longer available.';
          setUnavailableError(message);
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    }

    if (batchPublicId) {
      loadBatch();
    } else {
      setUnavailableError('Invalid registration link.');
      setLoading(false);
    }

    return () => {
      isMounted = false;
    };
  }, [batchPublicId]);

  const validateField = (name: keyof ParticipantFormData, value: string): string | undefined => {
    if (name === 'fullName') {
      const clean = value.trim();
      if (!clean) return 'Please enter your full name.';
      if (clean.length < 2) return 'Full name must be at least 2 characters.';
      if (clean.length > 255) return 'Full name cannot exceed 255 characters.';
      return undefined;
    }

    if (name === 'organization') {
      const clean = value.trim();
      if (!clean) return 'Please enter your organization.';
      if (clean.length < 2) return 'Organization must be at least 2 characters.';
      if (clean.length > 200) return 'Organization cannot exceed 200 characters.';
      return undefined;
    }

    let clean = value.replace(/[\s\-()]/g, '');
    if (clean.startsWith('+91')) clean = clean.slice(3);
    else if (clean.startsWith('91') && clean.length === 12) clean = clean.slice(2);
    else if (clean.startsWith('0') && clean.length === 11) clean = clean.slice(1);

    if (!clean) return 'Please enter your mobile number.';
    if (!INDIAN_PHONE_REGEX.test(clean)) {
      return 'Enter a valid 10-digit Indian mobile number.';
    }
    return undefined;
  };

  const handleInputChange = (field: keyof ParticipantFormData, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: undefined }));
    }
    if (submissionError) {
      setSubmissionError(null);
    }
  };

  const handleBlur = (field: keyof ParticipantFormData) => {
    const errorMsg = validateField(field, formData[field]);
    setErrors((prev) => ({ ...prev, [field]: errorMsg }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!batch) return;

    const nameErr = validateField('fullName', formData.fullName);
    const phoneErr = validateField('phone', formData.phone);
    const orgErr = validateField('organization', formData.organization);

    if (nameErr || phoneErr || orgErr) {
      setErrors({
        fullName: nameErr,
        phone: phoneErr,
        organization: orgErr,
      });
      return;
    }

    setSubmitting(true);
    setSubmissionError(null);

    try {
      const session = await createPaymentSession(batch.public_id, formData);
      const targetPath = `/upi/payment/${session.public_id}`;
      if (onNavigate) {
        onNavigate(targetPath);
      } else {
        window.history.pushState({}, '', targetPath);
        window.location.pathname = targetPath;
      }
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : 'Unable to create payment session. Please try again.';
      setSubmissionError(message);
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
          <p className="pay-state-note">Loading registration…</p>
        </main>
      </div>
    );
  }

  // 2. Unavailable State (404 / Inactive / Archived)
  if (unavailableError || !batch) {
    return (
      <div className="pay-page">
        <main className="pay-sheet">
          <div className="pay-section">
            <h1 className="pay-state-title">Registration Unavailable</h1>
            <p className="pay-state-desc">
              {unavailableError || 'This registration link is no longer active.'}
            </p>
          </div>
        </main>
      </div>
    );
  }

  const scheduleText = formatSchedule(batch.starts_at, batch.ends_at);
  const formattedFee = formatINR(batch.amount_inr);

  // 3. Minimal Registration Form Sheet
  return (
    <div className="pay-page">
      <main className="pay-sheet">
        <header className="pay-header">
          <div className="pay-header-top">
            <span className="pay-org">Samagra Learning</span>
          </div>
          <div className="pay-reg-header-row">
            <div className="pay-reg-program">
              <h1 className="pay-course">{batch.course_name}</h1>
              <p className="pay-meta">
                {batch.batch_name}
                {scheduleText ? ` · ${scheduleText}` : ''}
              </p>
            </div>
            <span className="pay-reg-fee">{formattedFee}</span>
          </div>
        </header>

        <form onSubmit={handleSubmit} noValidate>
          <section className="pay-section pay-form-section">
            {submissionError && (
              <p className="pay-inline-error" role="alert">
                {submissionError}
              </p>
            )}

            <div className="pay-field">
              <label htmlFor="reg-fullname" className="pay-field-label">
                Full name
              </label>
              <input
                id="reg-fullname"
                type="text"
                placeholder="Anand J Nair"
                value={formData.fullName}
                onChange={(e) => handleInputChange('fullName', e.target.value)}
                onBlur={() => handleBlur('fullName')}
                className={`pay-input ${errors.fullName ? 'is-error' : ''}`}
                disabled={submitting}
                autoComplete="name"
                aria-invalid={Boolean(errors.fullName)}
                aria-describedby={errors.fullName ? 'reg-fullname-err' : undefined}
              />
              {errors.fullName && (
                <p id="reg-fullname-err" className="pay-field-error">
                  {errors.fullName}
                </p>
              )}
            </div>

            <div className="pay-field">
              <label htmlFor="reg-phone" className="pay-field-label">
                Mobile number
              </label>
              <div className={`pay-phone-group ${errors.phone ? 'is-error' : ''}`}>
                <span className="pay-phone-prefix" aria-hidden="true">
                  +91
                </span>
                <input
                  id="reg-phone"
                  type="tel"
                  inputMode="numeric"
                  placeholder="9876543210"
                  maxLength={10}
                  value={formData.phone}
                  onChange={(e) => {
                    const onlyNums = e.target.value.replace(/\D/g, '');
                    handleInputChange('phone', onlyNums);
                  }}
                  onBlur={() => handleBlur('phone')}
                  className="pay-phone-input"
                  disabled={submitting}
                  autoComplete="tel-national"
                  aria-invalid={Boolean(errors.phone)}
                  aria-describedby={errors.phone ? 'reg-phone-err' : undefined}
                />
              </div>
              {errors.phone && (
                <p id="reg-phone-err" className="pay-field-error">
                  {errors.phone}
                </p>
              )}
            </div>

            <div className="pay-field">
              <label htmlFor="reg-organization" className="pay-field-label">
                Organization
              </label>
              <input
                id="reg-organization"
                type="text"
                placeholder="Organization or institution name"
                value={formData.organization}
                onChange={(e) => handleInputChange('organization', e.target.value)}
                onBlur={() => handleBlur('organization')}
                className={`pay-input ${errors.organization ? 'is-error' : ''}`}
                disabled={submitting}
                maxLength={200}
                autoComplete="organization"
                aria-invalid={Boolean(errors.organization)}
                aria-describedby={errors.organization ? 'reg-organization-err' : undefined}
              />
              {errors.organization && (
                <p id="reg-organization-err" className="pay-field-error">
                  {errors.organization}
                </p>
              )}
            </div>
          </section>

          <footer className="pay-footer">
            <button
              type="submit"
              disabled={submitting}
              className="pay-btn-primary"
            >
              {submitting ? (
                <>
                  <Loader2 size={15} className="spinner" />
                  <span>Preparing checkout…</span>
                </>
              ) : (
                <>
                  <span>Continue to Pay {formattedFee}</span>
                  <ArrowRight size={15} strokeWidth={1.75} />
                </>
              )}
            </button>
          </footer>
        </form>
      </main>
    </div>
  );
};
