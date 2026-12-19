import type { Metadata } from "next";
import { Suspense } from "react";

import page from "@/components/page.module.css";

import { NewPassword } from "./NewPassword";

export const metadata: Metadata = { title: "Change your password", robots: { index: false } };

interface Props {
  params: Promise<{ key: string }>;
}

async function PasswordForm({ params }: Props) {
  return <NewPassword resetKey={decodeURIComponent((await params).key)} />;
}

export default function ResetPasswordPage({ params }: Props) {
  return (
    <Suspense fallback={<p className={page.loading}>Opening the link…</p>}>
      <PasswordForm params={params} />
    </Suspense>
  );
}
