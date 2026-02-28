'use client';

import React, { useCallback, useRef, useState } from 'react';

interface FileUploadProps {
    onFileSelect: (file: File) => void;
    accept?: string;
    disabled?: boolean;
}

const ACCEPTED_EXTENSIONS = '.log,.txt,.yaml,.yml,.md';

export default function FileUpload({ onFileSelect, accept, disabled }: FileUploadProps) {
    const inputRef = useRef<HTMLInputElement>(null);
    const [isDragging, setIsDragging] = useState(false);

    const handleClick = () => {
        if (!disabled) {
            inputRef.current?.click();
        }
    };

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (file) {
            onFileSelect(file);
            // Reset so the same file can be re-uploaded
            e.target.value = '';
        }
    };

    const handleDragOver = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(true);
    }, []);

    const handleDragLeave = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);
    }, []);

    const handleDrop = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);

        const file = e.dataTransfer.files?.[0];
        if (file && !disabled) {
            onFileSelect(file);
        }
    }, [disabled, onFileSelect]);

    return (
        <>
            <input
                ref={inputRef}
                type="file"
                accept={accept || ACCEPTED_EXTENSIONS}
                onChange={handleChange}
                className="hidden-input"
                id="file-upload-input"
                disabled={disabled}
            />

            <button
                type="button"
                className="upload-btn"
                onClick={handleClick}
                disabled={disabled}
                title="Upload file (.log, .txt, .yaml, .yml, .md)"
                id="upload-trigger-btn"
            >
                📎
            </button>

            {isDragging && (
                <div
                    className="file-drop-overlay"
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                >
                    <div className="file-drop-content">
                        <div className="file-drop-content-icon">📁</div>
                        <h3>Drop file here</h3>
                        <p>Supports .log, .txt, .yaml, .yml, .md</p>
                    </div>
                </div>
            )}
        </>
    );
}
