import React, { useState, useRef } from 'react'
import ReactCrop, { centerCrop, makeAspectCrop } from 'react-image-crop'
import 'react-image-crop/dist/ReactCrop.css'
import { X, Check } from 'lucide-react'

// Helper to center crop
function centerAspectCrop(mediaWidth, mediaHeight, aspect) {
    return centerCrop(
        makeAspectCrop(
            { unit: '%', width: 90 },
            aspect,
            mediaWidth,
            mediaHeight
        ),
        mediaWidth,
        mediaHeight
    )
}

export default function CropModal({ imageUrl, onClose, onSave }) {
    const [crop, setCrop] = useState()
    const [completedCrop, setCompletedCrop] = useState()
    const imgRef = useRef(null)

    function onImageLoad(e) {
        const { width, height } = e.currentTarget
        // Start with full image selected (or almost full)
        setCrop({
            unit: '%',
            x: 0,
            y: 0,
            width: 100,
            height: 100
        })
    }

    async function handleSave() {
        if (!completedCrop || !imgRef.current) return

        const image = imgRef.current
        const canvas = document.createElement('canvas')
        const ctx = canvas.getContext('2d')

        if (!ctx) return

        const scaleX = image.naturalWidth / image.width
        const scaleY = image.naturalHeight / image.height

        canvas.width = completedCrop.width * scaleX
        canvas.height = completedCrop.height * scaleY

        ctx.drawImage(
            image,
            completedCrop.x * scaleX,
            completedCrop.y * scaleY,
            completedCrop.width * scaleX,
            completedCrop.height * scaleY,
            0,
            0,
            completedCrop.width * scaleX,
            completedCrop.height * scaleY,
        )

        // Convert to blob
        canvas.toBlob((blob) => {
            if (!blob) return
            onSave(blob)
        }, 'image/png')
    }

    return (
        <div style={{
            position: 'fixed', inset: 0, zIndex: 1000,
            background: 'rgba(0,0,0,0.85)', display: 'flex',
            alignItems: 'center', justifyContent: 'center'
        }}>
            <div style={{ background: 'white', padding: 20, borderRadius: 12, maxWidth: '90vw', maxHeight: '90vh', display: 'flex', flexDirection: 'column', gap: 16 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <h3 style={{ margin: 0 }}>Crop Image</h3>
                    <button onClick={onClose} style={{ background: 'none', border: 'none', cursor: 'pointer' }}><X /></button>
                </div>

                <div style={{ overflow: 'auto', maxHeight: '70vh', border: '1px solid #eee', display: 'flex', justifyContent: 'center' }}>
                    <ReactCrop crop={crop} onChange={(c) => setCrop(c)} onComplete={(c) => setCompletedCrop(c)}>
                        <img src={imageUrl} ref={imgRef} onLoad={onImageLoad} style={{ maxWidth: '100%', maxHeight: '60vh' }} crossOrigin="anonymous" />
                    </ReactCrop>
                </div>

                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 12 }}>
                    <button onClick={onClose} style={{ padding: '8px 16px', borderRadius: 8, border: '1px solid #ddd', background: 'white', cursor: 'pointer' }}>Cancel</button>
                    <button onClick={handleSave} style={{ padding: '8px 16px', borderRadius: 8, border: 'none', background: '#2563eb', color: 'white', cursor: 'pointer', display: 'flex', gap: 8, alignItems: 'center' }}>
                        <Check size={16} /> Crop & Save
                    </button>
                </div>
            </div>
        </div>
    )
}
