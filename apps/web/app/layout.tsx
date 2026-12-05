import type { Metadata } from "next";

export const metadata: Metadata = { title: "CareAudit", description: "A public-interest medical bill review tool" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}

