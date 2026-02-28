'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import type { FileAttachment, Message, StreamChunk, ToolStep, ChatSession } from '@/lib/types';
import { streamChat, uploadFile } from '@/lib/api';
import ChatSidebar from '@/components/ChatSidebar';
import Header from '@/components/Header';
import MessageBubble from '@/components/MessageBubble';
import FileUpload from '@/components/FileUpload';

function generateId(): string {
    return Math.random().toString(36).substring(2) + Date.now().toString(36);
}

const HINT_QUERIES = [
    { emoji: '💥', text: 'My pods are in CrashLoopBackOff after the last deployment' },
    { emoji: '🐏', text: 'Getting OOMKilled errors on the payment service' },
    { emoji: '🖼️', text: 'ImagePullBackOff on staging — can\'t pull our private registry images' },
    { emoji: '⏱️', text: 'API latency spiked to 5s on the user-service endpoints' },
];

export default function Home() {
    const [sessions, setSessions] = useState<ChatSession[]>([]);
    const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
    const [messages, setMessages] = useState<Message[]>([]);
    const [isStreaming, setIsStreaming] = useState(false);
    const [attachments, setAttachments] = useState<FileAttachment[]>([]);
    const [error, setError] = useState<string | null>(null);
    const [input, setInput] = useState('');
    const [isDragging, setIsDragging] = useState(false);

    const messagesEndRef = useRef<HTMLDivElement>(null);
    const textareaRef = useRef<HTMLTextAreaElement>(null);

    // Auto-scroll to bottom
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    // Auto-resize textarea
    useEffect(() => {
        if (textareaRef.current) {
            textareaRef.current.style.height = '48px';
            textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 200)}px`;
        }
    }, [input]);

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
        setInput('');
    }, []);

    const switchSession = useCallback((sessionId: string) => {
        const session = sessions.find(s => s.id === sessionId);
        if (session) {
            setActiveSessionId(sessionId);
            setMessages(session.messages);
            setAttachments([]);
            setError(null);
        }
    }, [sessions]);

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
        } catch (err) {
            setError(err instanceof Error ? err.message : 'File upload failed');
        }
    }, []);

    const removeAttachment = useCallback((index: number) => {
        setAttachments(prev => prev.filter((_, i) => i !== index));
    }, []);

    const sendMessage = useCallback(async (content: string) => {
        if (!content.trim() || isStreaming) return;
        setError(null);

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
        } else {
            // Update session title if still default
            setSessions(prev =>
                prev.map(s =>
                    s.id === sessionId && s.title === 'New Incident'
                        ? { ...s, title: content.substring(0, 50), updatedAt: new Date() }
                        : s
                )
            );
        }

        const currentAttachments = [...attachments];

        const userMessage: Message = {
            id: generateId(),
            role: 'user',
            content,
            timestamp: new Date(),
            attachments: currentAttachments.length > 0 ? currentAttachments : undefined,
        };

        const assistantMessage: Message = {
            id: generateId(),
            role: 'assistant',
            content: '',
            timestamp: new Date(),
            toolSteps: [],
            isStreaming: true,
        };

        setMessages(prev => [...prev, userMessage, assistantMessage]);
        setIsStreaming(true);
        setAttachments([]);

        const fileContent = currentAttachments.map(a => a.content).join('\n\n---\n\n') || undefined;
        const fileName = currentAttachments.map(a => a.name).join(', ') || undefined;

        const finalSessionId = sessionId;

        try {
            await streamChat(
                content,
                finalSessionId,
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
                        content: lastMsg.content + `\n\n❌ Error: ${msg}`,
                        isStreaming: false,
                    };
                }
                return msgs;
            });
        } finally {
            setIsStreaming(false);
        }
    }, [activeSessionId, attachments, isStreaming]);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!input.trim() || isStreaming) return;
        const msg = input;
        setInput('');
        await sendMessage(msg);
    };

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSubmit(e);
        }
    };

    const handleHintClick = async (query: string) => {
        setInput('');
        await sendMessage(query);
    };

    const onFileSelect = useCallback(async (file: File) => {
        await handleFileUpload(file);
    }, [handleFileUpload]);

    const handleDragOver = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(true);
    }, []);

    const handleDragLeave = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        if (e.currentTarget === e.target) {
            setIsDragging(false);
        }
    }, []);

    const handleDrop = useCallback(async (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        const file = e.dataTransfer.files?.[0];
        if (file) {
            await onFileSelect(file);
        }
    }, [onFileSelect]);

    return (
        <div className="app-layout" id="app-layout">
            <ChatSidebar
                sessions={sessions}
                activeSessionId={activeSessionId}
                onNewChat={createSession}
                onSelectSession={switchSession}
            />
            <div className="main-content">
                <Header />
                <div
                    className="chat-container"
                    id="chat-container"
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                >
                    {/* Messages */}
                    <div className="messages-area" id="messages-area">
                        {messages.length === 0 ? (
                            <div className="empty-state">
                                <div className="empty-state-icon">🚨</div>
                                <h2>AI DevOps Incident Copilot</h2>
                                <p>
                                    Describe your Kubernetes or infrastructure incident, and I&apos;ll analyze it
                                    using log parsing, YAML validation, runbook retrieval, and root cause analysis.
                                </p>
                                <div className="empty-state-hints">
                                    {HINT_QUERIES.map((hint, i) => (
                                        <button
                                            key={i}
                                            className="hint-card"
                                            onClick={() => handleHintClick(hint.text)}
                                            id={`hint-card-${i}`}
                                        >
                                            <span className="hint-card-emoji">{hint.emoji}</span>
                                            {hint.text}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        ) : (
                            <div className="messages-list">
                                {messages.map(msg => (
                                    <MessageBubble key={msg.id} message={msg} />
                                ))}
                                <div ref={messagesEndRef} />
                            </div>
                        )}
                    </div>

                    {/* Input Area */}
                    <div className="input-area" id="input-area">
                        <div className="input-wrapper">
                            {error && (
                                <div className="error-banner">
                                    <span>⚠️ {error}</span>
                                    <button className="error-dismiss" onClick={() => setError(null)}>✕</button>
                                </div>
                            )}

                            {attachments.length > 0 && (
                                <div className="attachments-preview">
                                    {attachments.map((att, i) => (
                                        <span key={i} className="attachment-chip">
                                            📎 {att.name}
                                            <button className="attachment-remove" onClick={() => removeAttachment(i)}>✕</button>
                                        </span>
                                    ))}
                                </div>
                            )}

                            <form className="input-form" onSubmit={handleSubmit}>
                                <div className="input-field-wrapper">
                                    <textarea
                                        ref={textareaRef}
                                        className="input-field"
                                        value={input}
                                        onChange={e => setInput(e.target.value)}
                                        onKeyDown={handleKeyDown}
                                        placeholder="Describe your incident or paste logs..."
                                        disabled={isStreaming}
                                        rows={1}
                                        id="chat-input"
                                    />
                                    <FileUpload onFileSelect={onFileSelect} disabled={isStreaming} />
                                </div>
                                <button
                                    type="submit"
                                    className="send-btn"
                                    disabled={!input.trim() || isStreaming}
                                    id="send-btn"
                                >
                                    {isStreaming ? '⏳' : '➤'}
                                </button>
                            </form>

                            <div className="input-hint">
                                Press Enter to send · Shift+Enter for new line · Upload .log, .yaml, .txt, .md files
                            </div>
                        </div>
                    </div>

                    {isDragging && (
                        <div className="file-drop-overlay">
                            <div className="file-drop-content">
                                <div className="file-drop-content-icon">📁</div>
                                <h3>Drop file here</h3>
                                <p>Supports .log, .txt, .yaml, .yml, .md</p>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
