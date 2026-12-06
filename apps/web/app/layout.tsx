import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CareAudit | Ask better questions about a medical bill",
  description: "A public-interest tool for evidence-backed questions about redacted U.S. medical bills.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}

