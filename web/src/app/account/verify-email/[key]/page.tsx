import type { Metadata } from "next";
import { Suspense } from "react";

import page from "@/components/page.module.css";

import { ConfirmEmail } from "./ConfirmEmail";

export const metadata: Metadata = { title: "Confirm your email", robots: { index: false } };

interface Props {
  params: Promise<{ key: string }>;
}

async function Confirmation({ params }: Props) {
  return <ConfirmEmail confirmationKey={decodeURIComponent((await params).key)} />;
}

export default function VerifyEmailPage({ params }: Props) {
  return (
    <Suspense fallback={<p className={page.loading}>Opening the link…</p>}>
      <Confirmation params={params} />
    </Suspense>
  );
}
