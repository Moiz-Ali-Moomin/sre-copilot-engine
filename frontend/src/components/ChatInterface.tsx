'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import type { FileAttachment } from '@/lib/types';
import { useChat } from '@/hooks/useChat';
import MessageBubble from './MessageBubble';
import FileUpload from './FileUpload';

const HINT_QUERIES = [
    { emoji: '💥', text: 'My pods are in CrashLoopBackOff after the last deployment' },
    { emoji: '🐏', text: 'Getting OOMKilled errors on the payment service' },
    { emoji: '🖼️', text: 'ImagePullBackOff on staging — can\'t pull our private registry images' },
    { emoji: '⏱️', text: 'API latency spiked to 5s on the user-service endpoints' },
];

export default function ChatInterface() {
    const {
        messages,
        isStreaming,
        attachments,
        error,
        sendMessage,
        handleFileUpload,
        removeAttachment,
        setError,
    } = useChat();

    const [input, setInput] = useState('');
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const textareaRef = useRef<HTMLTextAreaElement>(null);
    const [isDragging, setIsDragging] = useState(false);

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
        try {
            await handleFileUpload(file);
        } catch {
            // Error already set by hook
        }
    }, [handleFileUpload]);

    // Global drag and drop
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
                    {/* Error Banner */}
                    {error && (
                        <div className="error-banner">
                            <span>⚠️ {error}</span>
                            <button className="error-dismiss" onClick={() => setError(null)}>✕</button>
                        </div>
                    )}

                    {/* Attachment Chips */}
                    {attachments.length > 0 && (
                        <div className="attachments-preview">
                            {attachments.map((att: FileAttachment, i: number) => (
                                <span key={i} className="attachment-chip">
                                    📎 {att.name}
                                    <button
                                        className="attachment-remove"
                                        onClick={() => removeAttachment(i)}
                                    >
                                        ✕
                                    </button>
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
                        Press Enter to send, Shift+Enter for new line. Upload .log, .yaml, .txt, .md files for analysis.
                    </div>
                </div>
            </div>

            {/* Drag Overlay */}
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
    );
}
