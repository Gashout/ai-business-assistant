import type { Metadata } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";

// LEARN: next/font downloads the fonts at build time and serves them from our
// own site, so visitors' browsers never contact Google (faster + more private).
const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const spaceGrotesk = Space_Grotesk({ variable: "--font-space-grotesk", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Pearl · AI assistant for shops in Malaysia",
  description:
    "Pearl answers your customers on WhatsApp, your website and by phone, 24/7, in English, Bahasa Melayu, Chinese and Tamil.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // LEARN: suppressHydrationWarning only ignores ATTRIBUTE changes on these two tags,
    // like the ones browser extensions (e.g. Grammarly) add. It does not hide real bugs inside the page.
    <html
      lang="en"
      className={`${inter.variable} ${spaceGrotesk.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="min-h-full flex flex-col font-sans" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
