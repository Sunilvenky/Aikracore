import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
    title: "AikraCore :: Nexus Terminal",
    description: "AI Agent Orchestration Dashboard",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
    return (
        <html lang="en">
            <head>
                <link
                    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;900&family=JetBrains+Mono:wght@400;500&display=swap"
                    rel="stylesheet"
                />
            </head>
            <body style={{ fontFamily: "'Inter', sans-serif" }}>{children}</body>
        </html>
    );
}
