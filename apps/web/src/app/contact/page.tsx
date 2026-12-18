import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";
import { ContactForm } from "@/components/contact-form";

export const metadata: Metadata = { title: "Contact" };

export default function ContactPage() {
  return <ContentPage title="Contact" intro="A contact form is drafted here so its fields and validation can be reviewed before a delivery channel is configured." note="Delivery is disabled. Checking this form does not send or store a message." illustration="/illustrations/feedback-submitted-success.svg">
    <ContactForm />
  </ContentPage>;
}
