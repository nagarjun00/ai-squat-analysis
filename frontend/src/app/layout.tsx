import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SquatLab — Side-View Barbell Squat Biomechanics",
  description:
    "Side-view barbell squat movement tracking and structured coaching grounded in your reference standard.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased selection:bg-blue-100 selection:text-blue-900">
        {children}
      </body>
    </html>
  );
}
