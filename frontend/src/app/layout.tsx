import type { Metadata } from "next";
// Fonts are bundled from the @fontsource packages (latin subset), so the build
// does not download anything. The --font-* variables are defined in globals.css.
import "@fontsource/outfit/latin-600.css";
import "@fontsource/outfit/latin-700.css";
import "@fontsource/outfit/latin-800.css";
import "@fontsource/cinzel/latin-600.css";
import "@fontsource/cinzel/latin-700.css";
import "@fontsource/space-grotesk/latin-500.css";
import "@fontsource/space-grotesk/latin-600.css";
import "@fontsource/cormorant-garamond/latin-600.css";
import "@fontsource/cormorant-garamond/latin-700.css";
import "@fontsource/plus-jakarta-sans/latin-400.css";
import "@fontsource/plus-jakarta-sans/latin-500.css";
import "@fontsource/plus-jakarta-sans/latin-600.css";
import "@fontsource/plus-jakarta-sans/latin-700.css";
import "@fontsource/jetbrains-mono/latin-500.css";
import "@fontsource/jetbrains-mono/latin-600.css";
import "./globals.css";
import { Sidebar } from "@/components/layout/Sidebar";
import { DemoBanner } from "@/components/layout/DemoBanner";
import { AppProvider } from "@/lib/store";

export const metadata: Metadata = {
  title: "PISTA — Transaction Intelligence",
  description:
    "Every transaction leaves clues. Real-time fraud risk intelligence and transaction decisioning powered by production machine learning.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body className={`font-sans antialiased bg-[#07080a] text-white selection:bg-[#C7F36B]/30 selection:text-white`}>
        <AppProvider>
          <DemoBanner />
          <Sidebar />
          <main className="ml-[60px] min-h-screen relative">{children}</main>
        </AppProvider>
      </body>
    </html>
  );
}
