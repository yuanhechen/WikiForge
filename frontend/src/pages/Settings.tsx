export default function Settings() {
  return (
    <div style={{ padding: '2rem', maxWidth: '600px', margin: '0 auto' }}>
      <h1>Settings</h1>
      <div style={{ marginTop: '1rem' }}>
        <label style={{ display: 'block', marginBottom: '0.5rem' }}>LLM Provider</label>
        <select style={{ padding: '0.5rem', width: '100%' }}>
          <option value="openai">OpenAI</option>
          <option value="anthropic">Anthropic</option>
        </select>
      </div>
      <div style={{ marginTop: '1rem' }}>
        <label style={{ display: 'block', marginBottom: '0.5rem' }}>API Key</label>
        <input type="password" style={{ padding: '0.5rem', width: '100%' }} placeholder="Enter API key..." />
      </div>
      <p style={{ marginTop: '2rem', color: '#999', fontSize: '0.85rem' }}>
        Settings are configured via environment variables in the backend .env file.
      </p>
    </div>
  );
}
