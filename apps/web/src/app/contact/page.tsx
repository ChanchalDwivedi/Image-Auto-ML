import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";
import Link from "next/link";
import { Mail, Phone } from "lucide-react";

export const metadata: Metadata = { title: "Contact Us", description: "Contact CLASVIORA AI." };

export default function ContactPage() {
  return <ContentPage title="Let's Connect." intro="Have questions, feedback or need assistance? Get in touch with us directly." illustration="/illustrations/feedback-submitted-success.svg">
    <div className="contact-cards"><article><Mail aria-hidden="true" /><h2>Email Us</h2><p><a href="mailto:dwivedichanchal1@gmail.com">dwivedichanchal1@gmail.com</a></p><Link className="ui-button ui-button-outline" href="mailto:dwivedichanchal1@gmail.com">Send Email</Link></article><article><Phone aria-hidden="true" /><h2>Call Us</h2><p><a href="tel:+918691936252">+91 86919 36252</a></p><Link className="ui-button ui-button-outline" href="tel:+918691936252">Make a Call</Link></article></div>
  </ContentPage>;
}
