'use client';

import React, { useEffect, useState } from 'react';
import { checkHealth } from '@/lib/api';

export default function Header() {
    const [isConnected, setIsConnected] = useState(false);
    const [version, setVersion] = useState('');

    useEffect(() => {
        const check = async () => {
            try {
                const health = await checkHealth();
                setIsConnected(health.status === 'healthy');
                setVersion(health.version);
            } catch {
                setIsConnected(false);
            }
        };

        check();
        const interval = setInterval(check, 30000);
        return () => clearInterval(interval);
    }, []);

    return (
        <header className="header" id="app-header">
            <div className="header-logo">
                <div className="header-logo-icon">🚨</div>
                <h1 className="header-title">AI DevOps Incident Copilot</h1>
            </div>
            <div className="header-status">
                <div className={`status-dot ${isConnected ? '' : 'disconnected'}`} />
                <span>
                    {isConnected ? `Connected${version ? ` (v${version})` : ''}` : 'Disconnected'}
                </span>
            </div>
        </header>
    );
}
