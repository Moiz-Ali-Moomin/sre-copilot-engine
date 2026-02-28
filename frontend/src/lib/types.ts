/**
 * AI DevOps Incident Copilot — TypeScript type definitions.
 * 
 * Mirrors the backend Pydantic schemas.
 */

export type SeverityLevel = 'Low' | 'Medium' | 'High' | 'Critical';

export interface IncidentAnalysis {
    root_cause: string;
    severity: SeverityLevel;
    confidence_score: number;
    explanation: string;
    remediation_steps: string[];
    suggested_slack_message: string;
}

export interface ChatResponse {
    session_id: string;
    message_id: string;
    analysis: IncidentAnalysis;
    raw_response?: string;
    timestamp: string;
}

export interface StreamChunk {
    type: 'token' | 'tool_start' | 'tool_end' | 'final' | 'error';
    content: string;
    tool_name?: string;
    analysis?: IncidentAnalysis;
}

export interface FileUploadResponse {
    filename: string;
    content_type: string;
    content: string;
    size_bytes: number;
    message: string;
}

export interface HealthResponse {
    status: string;
    version: string;
    openai_configured: boolean;
    chroma_status: string;
    timestamp: string;
}

export interface Message {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    timestamp: Date;
    analysis?: IncidentAnalysis;
    attachments?: FileAttachment[];
    toolSteps?: ToolStep[];
    isStreaming?: boolean;
}

export interface FileAttachment {
    name: string;
    content: string;
    size: number;
    type: string;
}

export interface ToolStep {
    name: string;
    displayName: string;
    status: 'running' | 'complete' | 'error';
    message: string;
}

export interface ChatSession {
    id: string;
    title: string;
    messages: Message[];
    createdAt: Date;
    updatedAt: Date;
}
