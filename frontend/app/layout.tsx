import "./globals.css";
import type { Metadata } from "next";
import { Providers } from "./providers";
export const metadata: Metadata = { title: "Ewunet AI", description: "AI-assisted authenticity checks for images, video and receipts." };
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en" suppressHydrationWarning><body><Providers>{children}</Providers></body></html>;
}
