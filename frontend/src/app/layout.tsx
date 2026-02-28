import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
    title: 'AI DevOps Incident Copilot',
    description: 'RAG-based multi-agent AI system for diagnosing Kubernetes and infrastructure incidents',
    keywords: ['DevOps', 'Kubernetes', 'incident response', 'AI', 'RAG', 'SRE'],
};

export default function RootLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <html lang="en">
            <body>{children}</body>
        </html>
    );
}
