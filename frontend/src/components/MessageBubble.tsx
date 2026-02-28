'use client';

import React from 'react';
import type { Message } from '@/lib/types';
import IncidentReport from './IncidentReport';

interface MessageBubbleProps {
    message: Message;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
    const isUser = message.role === 'user';

    return (
        <div className="message" id={`message-${message.id}`}>
            <div className={`message-avatar ${message.role}`}>
                {isUser ? '👤' : '🤖'}
            </div>
            <div className="message-body">
                {/* Attachments */}
                {message.attachments && message.attachments.length > 0 && (
                    <div className="message-attachments">
                        {message.attachments.map((att, i) => (
                            <span key={i} className="attachment-badge">
                                📎 {att.name} ({(att.size / 1024).toFixed(1)} KB)
                            </span>
                        ))}
                    </div>
                )}

                {/* Tool Steps */}
                {message.toolSteps && message.toolSteps.length > 0 && (
                    <div className="tool-steps">
                        {message.toolSteps.map((step, i) => (
                            <div key={i} className={`tool-step ${step.status}`}>
                                <span className="tool-step-icon">
                                    {step.status === 'running' ? '⏳' : step.status === 'complete' ? '✅' : '❌'}
                                </span>
                                <span>{step.message}</span>
                            </div>
                        ))}
                    </div>
                )}

                {/* Message Content */}
                {message.content && !message.analysis && (
                    <div className="message-content">
                        {message.content.split('\n').map((line, i) => (
                            <p key={i}>{line || '\u00A0'}</p>
                        ))}
                    </div>
                )}

                {/* Streaming Indicator */}
                {message.isStreaming && !message.analysis && (
                    <div className="streaming-indicator">
                        <div className="streaming-dot" />
                        <div className="streaming-dot" />
                        <div className="streaming-dot" />
                    </div>
                )}

                {/* Incident Report */}
                {message.analysis && (
                    <IncidentReport analysis={message.analysis} />
                )}
            </div>
        </div>
    );
}
