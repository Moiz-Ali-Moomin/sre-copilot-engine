/**
 * AI DevOps Incident Copilot — useChat Hook.
 * 
 * Custom hook encapsulating all chat state: messages, sessions,
 * streaming, file attachments, and send/receive logic.
 */

'use client';

import { useCallback, useRef, useState } from 'react';
import { streamChat, uploadFile } from '@/lib/api';
import type {
    ChatSession,
    FileAttachment,
    Message,
    StreamChunk,
    ToolStep,
} from '@/lib/types';

function generateId(): string {
    return Math.random().toString(36).substring(2) + Date.now().toString(36);
}

export function useChat() {
    const [sessions, setSessions] = useState<ChatSession[]>([]);
    const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
    const [messages, setMessages] = useState<Message[]>([]);
    const [isStreaming, setIsStreaming] = useState(false);
    const [attachments, setAttachments] = useState<FileAttachment[]>([]);
    const [error, setError] = useState<string | null>(null);
    const abortRef = useRef<AbortController | null>(null);

    const activeSession = sessions.find(s => s.id === activeSessionId) || null;

    /** Create a new chat session. */
    const createSession = useCallback(() => {
        const session: ChatSession = {
            id: generateId(),
            title: 'New Incident',
            messages: [],
            createdAt: new Date(),
            updatedAt: new Date(),
        };
        setSessions(prev => [session, ...prev]);
        setActiveSessionId(session.id);
        setMessages([]);
        setAttachments([]);
        setError(null);
    }, []);

    /** Switch to a different session. */
    const switchSession = useCallback((sessionId: string) => {
        const session = sessions.find(s => s.id === sessionId);
        if (session) {
            setActiveSessionId(sessionId);
            setMessages(session.messages);
            setAttachments([]);
            setError(null);
        }
    }, [sessions]);

    /** Handle file upload. */
    const handleFileUpload = useCallback(async (file: File) => {
        try {
            const result = await uploadFile(file);
            const attachment: FileAttachment = {
                name: result.filename,
                content: result.content,
                size: result.size_bytes,
                type: result.content_type,
            };
            setAttachments(prev => [...prev, attachment]);
            return attachment;
        } catch (err) {
            const msg = err instanceof Error ? err.message : 'File upload failed';
            setError(msg);
            throw err;
        }
    }, []);

    /** Remove a file attachment. */
    const removeAttachment = useCallback((index: number) => {
        setAttachments(prev => prev.filter((_, i) => i !== index));
    }, []);

    /** Send a message and process the streaming response. */
    const sendMessage = useCallback(async (content: string) => {
        if (!content.trim() || isStreaming) return;

        setError(null);

        // Ensure we have an active session
        let sessionId = activeSessionId;
        if (!sessionId) {
            const session: ChatSession = {
                id: generateId(),
                title: content.substring(0, 50),
                messages: [],
                createdAt: new Date(),
                updatedAt: new Date(),
            };
            setSessions(prev => [session, ...prev]);
            sessionId = session.id;
            setActiveSessionId(session.id);
        }

        // Add user message
        const userMessage: Message = {
            id: generateId(),
            role: 'user',
            content,
            timestamp: new Date(),
            attachments: [...attachments],
        };

        // Add placeholder assistant message
        const assistantMessage: Message = {
            id: generateId(),
            role: 'assistant',
            content: '',
            timestamp: new Date(),
            toolSteps: [],
            isStreaming: true,
        };

        const updatedMessages = [...messages, userMessage, assistantMessage];
        setMessages(updatedMessages);
        setIsStreaming(true);
        setAttachments([]);

        // Combine file content
        const fileContent = attachments.map(a => a.content).join('\n\n---\n\n') || undefined;
        const fileName = attachments.map(a => a.name).join(', ') || undefined;

        try {
            await streamChat(
                content,
                sessionId,
                fileContent,
                fileName,
                (chunk: StreamChunk) => {
                    setMessages(prev => {
                        const msgs = [...prev];
                        const lastMsg = msgs[msgs.length - 1];
                        if (lastMsg.role !== 'assistant') return msgs;

                        const updated = { ...lastMsg };

                        switch (chunk.type) {
                            case 'token':
                                updated.content += chunk.content;
                                break;
                            case 'tool_start': {
                                const step: ToolStep = {
                                    name: chunk.tool_name || 'unknown',
                                    displayName: chunk.content,
                                    status: 'running',
                                    message: chunk.content,
                                };
                                updated.toolSteps = [...(updated.toolSteps || []), step];
                                updated.content += chunk.content + '\n';
                                break;
                            }
                            case 'tool_end': {
                                const steps = [...(updated.toolSteps || [])];
                                const idx = steps.findLastIndex(
                                    s => s.name === chunk.tool_name && s.status === 'running'
                                );
                                if (idx >= 0) {
                                    steps[idx] = { ...steps[idx], status: 'complete', message: chunk.content };
                                }
                                updated.toolSteps = steps;
                                updated.content += chunk.content + '\n';
                                break;
                            }
                            case 'final':
                                updated.analysis = chunk.analysis || undefined;
                                updated.isStreaming = false;
                                break;
                            case 'error':
                                updated.content += `\n\n❌ ${chunk.content}`;
                                updated.isStreaming = false;
                                break;
                        }

                        msgs[msgs.length - 1] = updated;
                        return msgs;
                    });
                }
            );
        } catch (err) {
            const msg = err instanceof Error ? err.message : 'An error occurred';
            setError(msg);
            setMessages(prev => {
                const msgs = [...prev];
                const lastMsg = msgs[msgs.length - 1];
                if (lastMsg.role === 'assistant') {
                    msgs[msgs.length - 1] = {
                        ...lastMsg,
                        content: `❌ Error: ${msg}`,
                        isStreaming: false,
                    };
                }
                return msgs;
            });
        } finally {
            setIsStreaming(false);
            // Update session
            setSessions(prev =>
                prev.map(s =>
                    s.id === sessionId
                        ? { ...s, messages: messages, updatedAt: new Date(), title: s.title === 'New Incident' ? content.substring(0, 50) : s.title }
                        : s
                )
            );
        }
    }, [activeSessionId, attachments, isStreaming, messages]);

    return {
        // State
        sessions,
        activeSession,
        activeSessionId,
        messages,
        isStreaming,
        attachments,
        error,
        // Actions
        createSession,
        switchSession,
        sendMessage,
        handleFileUpload,
        removeAttachment,
        setError,
    };
}
