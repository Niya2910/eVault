import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "JusticeChain OS",
  description: "Blockchain eVault for legal records",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body style={{ margin: 0, fontFamily: "system-ui, sans-serif" }}>
        {children}
      </body>
    </html>
  );
}