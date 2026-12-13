"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { validateContact, type ContactFields } from "@/lib/validation";

const initial: ContactFields = { name: "", email: "", subject: "", message: "" };

export function ContactForm() {
  const [values, setValues] = useState<ContactFields>(initial);
  const [errors, setErrors] = useState<string[]>([]);
  const [checked, setChecked] = useState(false);

  function update(field: keyof ContactFields, value: string) {
    setValues((current) => ({ ...current, [field]: value }));
    setChecked(false);
    setErrors([]);
  }

  function check(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problems = validateContact(values);
    setErrors(problems);
    setChecked(problems.length === 0);
  }

  return <form className="contact-form" onSubmit={check} noValidate>
    <label className="field"><span>Name</span><input value={values.name} onChange={(event) => update("name", event.target.value)} maxLength={100} autoComplete="name" /></label>
    <label className="field"><span>Email</span><input type="email" value={values.email} onChange={(event) => update("email", event.target.value)} maxLength={254} autoComplete="email" /></label>
    <label className="field"><span>Subject</span><input value={values.subject} onChange={(event) => update("subject", event.target.value)} maxLength={120} /></label>
    <label className="field"><span>Message</span><textarea value={values.message} onChange={(event) => update("message", event.target.value)} maxLength={2000} rows={7} /></label>
    {errors.length > 0 && <div role="alert" className="form-errors"><strong>Please fix:</strong><ul>{errors.map((error) => <li key={error}>{error}</li>)}</ul></div>}
    {checked && <p className="contact-unavailable" role="status">Your message is valid, but delivery is not configured. Nothing was sent or saved.</p>}
    <Button type="submit" variant="outline">Check message</Button>
    <p className="form-footnote">Delivery is disabled until the owner configures a contact channel. This check runs only in your browser.</p>
  </form>;
}
