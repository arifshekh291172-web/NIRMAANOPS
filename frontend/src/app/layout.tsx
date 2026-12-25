import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { Toaster } from "sonner";
import { AuthProvider } from "@/lib/auth";
import { FilterProvider } from "@/lib/filters";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: "NIRMAANOPS — Construction Operations",
  description:
    "Manage construction projects, active sites, crew scheduling, attendance, material stock, budgets, and approvals in one workspace.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={`${inter.variable} ${mono.variable} font-sans bg-bg-canvas text-text-primary`}>
        <AuthProvider>
          <FilterProvider>
            {children}
            <Toaster
              theme="dark"
              position="bottom-right"
              toastOptions={{
                style: {
                  background: "#17171C",
                  border: "1px solid #32323D",
                  color: "#F4F4F5",
                },
              }}
            />
          </FilterProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
