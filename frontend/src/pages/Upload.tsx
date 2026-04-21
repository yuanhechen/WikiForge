import { useState } from 'react';
import { apiClient } from '../api/client';

export default function Upload() {
  const [files, setFiles] = useState<FileList | null>(null);
  const [status, setStatus] = useState<string>('');
  const [uploadId, setUploadId] = useState<string>('');

  const handleUpload = async () => {
    if (!files || files.length === 0) return;
    setStatus('Uploading...');
    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append('files', files[i]);
    }
    try {
      const result = await apiClient.upload(formData);
      setUploadId(result.upload_id);
      setStatus(`Uploaded ${result.files.length} files. ID: ${result.upload_id}`);
    } catch (err) {
      setStatus(`Upload failed: ${err}`);
    }
  };

  return (
    <div style={{ padding: '2rem' }}>
      <h1>WikiForge - Upload</h1>
      <input type="file" multiple onChange={(e) => setFiles(e.target.files)} />
      <button onClick={handleUpload} disabled={!files} style={{ marginLeft: '1rem' }}>Upload Folder</button>
      {status && <p>{status}</p>}
      {uploadId && <p>Processing started. <a href="/wiki">View Wiki</a></p>}
    </div>
  );
}
