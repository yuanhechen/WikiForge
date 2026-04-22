import { useState, useRef } from 'react';
import { apiClient } from '../api/client';

export default function Upload() {
  const [files, setFiles] = useState<FileList | null>(null);
  const [status, setStatus] = useState<string>('');
  const [uploadId, setUploadId] = useState<string>('');
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState<string>('');
  const folderInputRef = useRef<HTMLInputElement>(null);

  // Compile state
  const [category, setCategory] = useState('');
  const [compiling, setCompiling] = useState(false);
  const [compileStatus, setCompileStatus] = useState('');
  const [compileResult, setCompileResult] = useState<any>(null);

  const handleUpload = async () => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setStatus('Uploading...');
    setProgress(`0/${files.length} files`);
    // Reset compile state on new upload
    setCompileStatus('');
    setCompileResult(null);
    setCategory('');

    try {
      const fileArray = Array.from(files);
      setProgress(`Uploading ${fileArray.length} files...`);
      const result = await apiClient.upload(fileArray);
      setUploadId(result.upload_id);
      setStatus(`Uploaded ${result.files.length} files. ID: ${result.upload_id}`);
      setProgress(`${result.files.length}/${fileArray.length} files processed`);
    } catch (err: any) {
      setStatus(`Upload failed: ${err.message || err}`);
    } finally {
      setUploading(false);
    }
  };

  const handleCompile = async () => {
    if (!uploadId || !category.trim()) return;
    setCompiling(true);
    setCompileStatus('pending');
    setCompileResult(null);

    try {
      await apiClient.compile(uploadId, category.trim());

      const poll = async () => {
        try {
          const res = await apiClient.getCompileStatus(uploadId);
          setCompileStatus(res.status);
          if (res.status === 'completed') {
            setCompileResult(res.result);
            setCompiling(false);
          } else if (res.status === 'failed') {
            setCompileResult(res.error || 'Compilation failed');
            setCompiling(false);
          } else {
            setTimeout(poll, 2000);
          }
        } catch {
          setTimeout(poll, 2000);
        }
      };
      poll();
    } catch (err: any) {
      setCompileStatus('failed');
      setCompileResult(err.message || err);
      setCompiling(false);
    }
  };

  return (
    <div style={{ padding: '2rem' }}>
      <h1>WikiForge - Upload</h1>
      <div style={{ marginTop: '1rem', display: 'flex', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <div>
          <label style={{ display: 'block', marginBottom: '0.25rem', fontSize: '0.85rem' }}>Files</label>
          <input type="file" multiple onChange={(e) => setFiles(e.target.files)} disabled={uploading} />
        </div>
        <div>
          <label style={{ display: 'block', marginBottom: '0.25rem', fontSize: '0.85rem' }}>Folder</label>
          <input
            ref={folderInputRef}
            type="file"
            onChange={(e) => setFiles(e.target.files)}
            disabled={uploading}
            style={{ display: 'none' }}
            // @ts-expect-error webkitdirectory is a non-standard attribute for folder upload
            webkitdirectory=""
          />
          <button onClick={() => folderInputRef.current?.click()} disabled={uploading}>
            Select Folder
          </button>
        </div>
        <button onClick={handleUpload} disabled={!files || uploading} style={{ alignSelf: 'flex-end' }}>
          {uploading ? 'Uploading...' : 'Upload'}
        </button>
      </div>
      {progress && <p style={{ fontSize: '0.85rem', color: '#666' }}>{progress}</p>}
      {status && <p>{status}</p>}

      {/* Compile section — shown after upload succeeds */}
      {uploadId && compileStatus !== 'completed' && (
        <div style={{ marginTop: '1rem', padding: '1rem', border: '1px solid #ddd', borderRadius: '4px' }}>
          <p>Upload ID: <strong>{uploadId}</strong></p>
          <p>Files saved. Enter a category and compile:</p>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <input
              type="text"
              placeholder="Category name"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              disabled={compiling}
              style={{ padding: '0.4rem', borderRadius: '4px', border: '1px solid #ccc' }}
            />
            <button
              onClick={handleCompile}
              disabled={compiling || !category.trim()}
              style={{ padding: '0.4rem 1rem' }}
            >
              {compiling ? 'Compiling...' : 'Compile'}
            </button>
          </div>
          {compileStatus === 'pending' && (
            <p style={{ marginTop: '0.5rem', color: '#666' }}>Compilation in progress...</p>
          )}
          {compileStatus === 'failed' && (
            <p style={{ marginTop: '0.5rem', color: 'red' }}>Compilation failed: {compileResult}</p>
          )}
        </div>
      )}

      {/* Compile completed */}
      {compileStatus === 'completed' && uploadId && (
        <div style={{ marginTop: '1rem' }}>
          <p style={{ color: 'green' }}>
            Compilation complete: {compileResult?.pages_created} pages created
            ({compileResult?.processed} processed, {compileResult?.failed} failed).
          </p>
          <p><a href="/wiki">View Wiki</a></p>
        </div>
      )}
    </div>
  );
}
