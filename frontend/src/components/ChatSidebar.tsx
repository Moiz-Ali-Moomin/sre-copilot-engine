'use client';

import React from 'react';
import type { ChatSession } from '@/lib/types';

interface ChatSidebarProps {
    sessions: ChatSession[];
    activeSessionId: string | null;
    onNewChat: () => void;
    onSelectSession: (sessionId: string) => void;
}

function formatDate(date: Date): string {
    const now = new Date();
    const d = new Date(date);
    const diffMs = now.getTime() - d.getTime();
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;

    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours}h ago`;

    const diffDays = Math.floor(diffHours / 24);
    if (diffDays < 7) return `${diffDays}d ago`;

    return d.toLocaleDateString();
}

export default function ChatSidebar({
    sessions,
    activeSessionId,
    onNewChat,
    onSelectSession,
}: ChatSidebarProps) {
    return (
        <aside className="sidebar" id="chat-sidebar">
            <div className="sidebar-header">
                <h2>Chat History</h2>
                <button className="new-chat-btn" onClick={onNewChat} id="new-chat-btn">
                    ➕ New Incident
                </button>
            </div>

            <div className="session-list" id="session-list">
                {sessions.length === 0 && (
                    <div style={{ padding: '16px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                        No conversations yet. Start a new incident analysis.
                    </div>
                )}
                {sessions.map(session => (
                    <div
                        key={session.id}
                        className={`session-item ${session.id === activeSessionId ? 'active' : ''}`}
                        onClick={() => onSelectSession(session.id)}
                    >
                        <div className="session-item-title">
                            🔍 {session.title || 'New Incident'}
                        </div>
                        <div className="session-item-date">
                            {formatDate(session.createdAt)}
                        </div>
                    </div>
                ))}
            </div>
        </aside>
    );
}
