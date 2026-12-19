import type { Metadata } from "next";
import { Vollkorn } from "next/font/google";
import type { ReactNode } from "react";

import "./globals.css";

// A variable font: one file has every weight. The other alphabets load on their own when a title needs them.
const vollkorn = Vollkorn({
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--font-vollkorn",
});

export const metadata: Metadata = {
  title: { default: "La planta de Shiva", template: "%s · La planta de Shiva" },
  description: "Find any book and download the free ones. We search the legal libraries for you.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className={vollkorn.variable}>
      <body>{children}</body>
    </html>
  );
}
