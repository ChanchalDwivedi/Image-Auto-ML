"use client";

import { useState, type ComponentPropsWithRef } from "react";
import { Eye, EyeOff } from "lucide-react";

type Props = ComponentPropsWithRef<"input"> & { label: string; error?: string };

export function PasswordInput({ id, label, error, ...props }: Props) {
  const [visible, setVisible] = useState(false);
  return <div className="auth-field">
    <label htmlFor={id}>{label}</label>
    <div className="password-box">
      <input {...props} id={id} type={visible ? "text" : "password"} aria-invalid={!!error} aria-describedby={error ? `${id}-error` : undefined} />
      <button type="button" onClick={() => setVisible((current) => !current)} aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`} aria-pressed={visible}>
        {visible ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
      </button>
    </div>
    {error && <p id={`${id}-error`} className="auth-field-error" role="alert">{error}</p>}
  </div>;
}
