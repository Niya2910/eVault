import type { Metadata } from "next";
import dynamic from "next/dynamic";
import { Suspense } from "react";

import "bootstrap/dist/css/bootstrap.min.css";
import "bootstrap-icons/font/bootstrap-icons.css";
import "./globals.css";

const ThreeBackground = dynamic(() => import("../components/ThreeBackground"), {
  ssr: false,
});

export const metadata: Metadata = {
  title: "JusticeChain OS — State eVault",
  description: "Blockchain eVault for legal records · encrypted, integrity-anchored",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <Suspense fallback={null}>
          <ThreeBackground />
        </Suspense>
        {children}
      </body>
    </html>
  );
}