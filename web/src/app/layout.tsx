import type { Metadata } from "next";
import { IM_Fell_Double_Pica, Libre_Caslon_Text } from "next/font/google";
import type { ReactNode } from "react";

import "./globals.css";

const imFell = IM_Fell_Double_Pica({
  weight: "400",
  subsets: ["latin"],
  variable: "--font-im-fell",
});

const caslon = Libre_Caslon_Text({
  weight: ["400", "700"],
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--font-caslon",
});

export const metadata: Metadata = {
  title: { default: "La planta de Shiva", template: "%s · La planta de Shiva" },
  description: "Find any book and download the free ones. We search the legal libraries for you.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className={`${imFell.variable} ${caslon.variable}`}>
      <body>{children}</body>
    </html>
  );
}
