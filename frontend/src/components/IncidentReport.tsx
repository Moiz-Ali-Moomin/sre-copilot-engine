'use client';

import React from 'react';
import type { IncidentAnalysis, SeverityLevel } from '@/lib/types';

interface IncidentReportProps {
    analysis: IncidentAnalysis;
}

const severityConfig: Record<SeverityLevel, { emoji: string; className: string }> = {
    Critical: { emoji: '🔴', className: 'critical' },
    High: { emoji: '🟠', className: 'high' },
    Medium: { emoji: '🟡', className: 'medium' },
    Low: { emoji: '🟢', className: 'low' },
};

export default function IncidentReport({ analysis }: IncidentReportProps) {
    const severity = severityConfig[analysis.severity] || severityConfig.Medium;
    const confidencePercent = Math.round(analysis.confidence_score * 100);

    const copySlackMessage = async () => {
        try {
            await navigator.clipboard.writeText(analysis.suggested_slack_message);
        } catch {
            // Fallback: select text
            const el = document.getElementById('slack-message-content');
            if (el) {
                const range = document.createRange();
                range.selectNodeContents(el);
                window.getSelection()?.removeAllRanges();
                window.getSelection()?.addRange(range);
            }
        }
    };

    return (
        <div className="incident-report" id="incident-report">
            {/* Header: Severity + Confidence */}
            <div className="incident-report-header">
                <span className={`severity-badge ${severity.className}`}>
                    {severity.emoji} {analysis.severity} Severity
                </span>
                <div className="confidence-meter">
                    <span>Confidence</span>
                    <div className="confidence-bar">
                        <div
                            className="confidence-fill"
                            style={{ width: `${confidencePercent}%` }}
                        />
                    </div>
                    <span>{confidencePercent}%</span>
                </div>
            </div>

            {/* Root Cause */}
            <div className="report-section">
                <div className="report-section-title">🔍 Root Cause</div>
                <div className="report-section-content">{analysis.root_cause}</div>
            </div>

            {/* Explanation */}
            <div className="report-section">
                <div className="report-section-title">📋 Explanation</div>
                <div className="report-section-content">{analysis.explanation}</div>
            </div>

            {/* Remediation Steps */}
            {analysis.remediation_steps.length > 0 && (
                <div className="report-section">
                    <div className="report-section-title">🛠️ Remediation Steps</div>
                    <ol className="remediation-steps">
                        {analysis.remediation_steps.map((step, i) => (
                            <li key={i} className="remediation-step">
                                <span>{step}</span>
                            </li>
                        ))}
                    </ol>
                </div>
            )}

            {/* Slack Message */}
            {analysis.suggested_slack_message && (
                <div className="report-section">
                    <div className="report-section-title">💬 Suggested Slack Message</div>
                    <div className="slack-preview">
                        <div className="slack-preview-header">
                            <span className="slack-preview-label">Preview</span>
                            <button className="copy-btn" onClick={copySlackMessage} id="copy-slack-btn">
                                📋 Copy
                            </button>
                        </div>
                        <div className="slack-preview-content" id="slack-message-content">
                            {analysis.suggested_slack_message}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
