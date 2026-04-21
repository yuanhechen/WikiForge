import { useState, useEffect } from 'react';

const STORAGE_KEY = 'wikiforge_settings';

interface SettingsState {
  llmProvider: string;
  apiKey: string;
}

function loadSettings(): SettingsState {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) return JSON.parse(stored);
  } catch {
    // ignore parse errors
  }
  return { llmProvider: 'openai', apiKey: '' };
}

function saveSettings(settings: SettingsState) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
}

export default function Settings() {
  const [settings, setSettings] = useState<SettingsState>(loadSettings);
  const [saved, setSaved] = useState(false);

  // Persist to localStorage whenever settings change
  useEffect(() => {
    saveSettings(settings);
  }, [settings]);

  const handleSave = () => {
    saveSettings(settings);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div style={{ padding: '2rem', maxWidth: '600px', margin: '0 auto' }}>
      <h1>Settings</h1>
      <div style={{ marginTop: '1rem' }}>
        <label style={{ display: 'block', marginBottom: '0.5rem' }}>LLM Provider</label>
        <select
          value={settings.llmProvider}
          onChange={(e) => setSettings((prev) => ({ ...prev, llmProvider: e.target.value }))}
          style={{ padding: '0.5rem', width: '100%' }}
        >
          <option value="openai">OpenAI</option>
          <option value="anthropic">Anthropic</option>
        </select>
      </div>
      <div style={{ marginTop: '1rem' }}>
        <label style={{ display: 'block', marginBottom: '0.5rem' }}>API Key</label>
        <input
          type="password"
          value={settings.apiKey}
          onChange={(e) => setSettings((prev) => ({ ...prev, apiKey: e.target.value }))}
          style={{ padding: '0.5rem', width: '100%' }}
          placeholder="Enter API key..."
        />
      </div>
      <button
        onClick={handleSave}
        style={{ marginTop: '1rem', padding: '0.5rem 1rem', cursor: 'pointer', border: '1px solid #ccc', borderRadius: '4px' }}
      >
        Save Settings
      </button>
      {saved && <span style={{ marginLeft: '1rem', color: 'green', fontSize: '0.85rem' }}>Saved!</span>}
      <p style={{ marginTop: '2rem', color: '#999', fontSize: '0.85rem' }}>
        Settings are saved to browser localStorage as fallback. For production, configure via backend .env file.
      </p>
    </div>
  );
}
