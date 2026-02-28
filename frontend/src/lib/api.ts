/**
 * AI DevOps Incident Copilot — API Client.
 * 
 * Functions for communicating with the FastAPI backend.
 */

import type { FileUploadResponse, HealthResponse, StreamChunk } from './types';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

/**
 * Stream chat messages via Server-Sent Events.
 */
export async function streamChat(
    message: string,
    sessionId: string | null,
    fileContent?: string,
    fileName?: string,
    onChunk?: (chunk: StreamChunk) => void,
): Promise<void> {
    const response = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            message,
            session_id: sessionId,
            file_content: fileContent || null,
            file_name: fileName || null,
        }),
    });

    if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`API error (${response.status}): ${errorText}`);
    }

    const reader = response.body?.getReader();
    if (!reader) throw new Error('No response body');

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
            if (line.startsWith('data: ')) {
                try {
                    const data = JSON.parse(line.slice(6));
                    onChunk?.(data as StreamChunk);
                } catch {
                    // Skip malformed chunks
                }
            }
        }
    }
}

/**
 * Upload a file for analysis.
 */
export async function uploadFile(file: File): Promise<FileUploadResponse> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_BASE}/api/upload`, {
        method: 'POST',
        body: formData,
    });

    if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Upload failed (${response.status}): ${errorText}`);
    }

    return response.json();
}

/**
 * Check backend health status.
 */
export async function checkHealth(): Promise<HealthResponse> {
    const response = await fetch(`${API_BASE}/api/health`);
    if (!response.ok) throw new Error('Health check failed');
    return response.json();
}

/**
 * Trigger runbook re-indexing.
 */
export async function reindexRunbooks(force: boolean = false): Promise<void> {
    const response = await fetch(`${API_BASE}/api/index`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ force }),
    });

    if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Indexing failed (${response.status}): ${errorText}`);
    }
}
