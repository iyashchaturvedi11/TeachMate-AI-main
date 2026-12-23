import { useRef, useState } from 'react'
import { uploadDocument } from '../services/api'
import { DocumentUploadResult } from '../types'

interface Props {
  onDocumentReady: (doc: DocumentUploadResult | null) => void
}

export default function DocumentUpload({ onDocumentReady }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<DocumentUploadResult | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0] || null
    setFile(selected)
    setError(null)
    setResult(null)
    onDocumentReady(null)
  }

  const handleUpload = async () => {
    if (!file) {
      setError('Please choose a PDF file first.')
      return
    }
    setUploading(true)
    setError(null)
    setResult(null)
    try {
      const doc = await uploadDocument(file)
      setResult(doc)
      onDocumentReady(doc)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to upload the document.')
    } finally {
      setUploading(false)
    }
  }

  const clearFile = () => {
    setFile(null)
    setError(null)
    setResult(null)
    onDocumentReady(null)
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <div className="tm-card p-6">
      <div className="flex items-center justify-between gap-3 mb-1">
        <h3 className="text-lg font-bold text-slate-900">Learn from your material</h3>
        {file && (
          <button
            type="button"
            onClick={clearFile}
            className="text-xs font-medium text-slate-400 hover:text-rose-600 transition-colors"
          >
            Remove
          </button>
        )}
      </div>
      <p className="text-sm text-slate-500 mb-4 leading-relaxed">
        Upload a PDF and get a lesson grounded in its pages.
      </p>

      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        onChange={handleFileChange}
        className="sr-only"
        id="pdf-upload-input"
      />

      <label
        htmlFor="pdf-upload-input"
        className="group flex flex-col items-center justify-center border-2 border-dashed border-indigo-200 rounded-2xl px-6 py-8 text-center cursor-pointer transition-colors hover:border-indigo-400 hover:bg-indigo-50/50"
      >
        <div className="flex justify-center mb-3">
          <span className="flex items-center justify-center w-12 h-12 rounded-2xl bg-indigo-100 text-indigo-600 transition-transform group-hover:scale-105">
            <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
            </svg>
          </span>
        </div>
        <p className="text-sm font-medium text-slate-700">
          {file ? (
            <>
              <span className="text-indigo-600 font-semibold">{file.name}</span> selected
            </>
          ) : (
            'Click to choose a PDF'
          )}
        </p>
        <p className="text-xs text-slate-400 mt-1">PDF only, up to 20 MB</p>
      </label>

      {error && (
        <div className="tm-err mt-3 tm-rise" role="alert">
          <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5 shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
          <div>
            <p className="font-semibold">Couldn&apos;t process that file.</p>
            <p className="mt-0.5 text-sm">{error}</p>
          </div>
        </div>
      )}

      {result && (
        <div className="mt-3 tm-rise flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
          <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5 shrink-0 mt-0.5 text-emerald-600" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path fillRule="evenodd" d="M2.25 12c0-5.385 4.365-9.75 9.75-9.75s9.75 4.365 9.75 9.75-4.365 9.75-9.75 9.75S2.25 17.385 2.25 12zm13.36-1.814a.75.75 0 10-1.22-.872l-3.236 4.53L9.53 12.22a.75.75 0 00-1.06 1.06l2.25 2.25a.75.75 0 001.14-.094l3.75-5.25z" clipRule="evenodd" />
          </svg>
          <div>
            <p className="font-semibold">Document processed</p>
            <p className="mt-0.5">
              {result.pages} page{result.pages === 1 ? '' : 's'} · {result.chunks} sections indexed
            </p>
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={handleUpload}
        disabled={!file || uploading}
        className="tm-btn-primary w-full mt-4 py-3"
      >
        {uploading ? (
          <>
            <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" aria-hidden="true">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            Processing your document…
          </>
        ) : (
          <>
            Upload PDF
            {file && <span aria-hidden="true">→</span>}
          </>
        )}
      </button>
    </div>
  )
}