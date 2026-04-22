import { useState, useEffect } from 'react';
import { apiClient } from '../api/client';

interface LlmConfig {
  provider: string;
  openaiBaseUrl: string;
  openaiApiKey: string;
  openaiModel: string;
  anthropicBaseUrl: string;
  anthropicApiKey: string;
  anthropicModel: string;
}

interface EmbeddingConfig {
  baseUrl: string;
  apiKey: string;
  model: string;
  dim: number;
}

const KEY_PLACEHOLDER = '••••••••';

export default function Settings() {
  const [llm, setLlm] = useState<LlmConfig>({
    provider: 'openai',
    openaiBaseUrl: 'https://api.openai.com/v1',
    openaiApiKey: '',
    anthropicBaseUrl: 'https://api.anthropic.com',
    anthropicApiKey: '',
    openaiModel: 'gpt-4o',
    anthropicModel: 'claude-sonnet-4-6',
  });
  const [emb, setEmb] = useState<EmbeddingConfig>({
    baseUrl: 'http://localhost:8084/v1',
    apiKey: '',
    model: 'Qwen3-Embedding',
    dim: 1024,
  });

  const [llmModels, setLlmModels] = useState<string[]>([]);
  const [embModels, setEmbModels] = useState<string[]>([]);
  const [detectingLlm, setDetectingLlm] = useState(false);
  const [detectingEmb, setDetectingEmb] = useState(false);
  const [llmModelError, setLlmModelError] = useState('');
  const [embModelError, setEmbModelError] = useState('');

  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [loaded, setLoaded] = useState(false);

  // Track whether API keys have been changed from the placeholder
  const [llmKeyEdited, setLlmKeyEdited] = useState(false);
  const [anthropicKeyEdited, setAnthropicKeyEdited] = useState(false);
  const [embKeyEdited, setEmbKeyEdited] = useState(false);

  useEffect(() => {
    apiClient.getSettings().then((data) => {
      setLlm({
        provider: data.llm_provider || 'openai',
        openaiBaseUrl: data.openai_base_url || 'https://api.openai.com/v1',
        openaiApiKey: data.has_openai_key ? KEY_PLACEHOLDER : '',
        openaiModel: data.openai_model || 'gpt-4o',
        anthropicBaseUrl: data.anthropic_base_url || 'https://api.anthropic.com',
        anthropicApiKey: data.has_anthropic_key ? KEY_PLACEHOLDER : '',
        anthropicModel: data.anthropic_model || 'claude-sonnet-4-6',
      });
      setEmb({
        baseUrl: data.embedding_base_url || 'http://localhost:8084/v1',
        apiKey: data.has_embedding_key ? KEY_PLACEHOLDER : '',
        model: data.embedding_model || 'Qwen3-Embedding',
        dim: data.embedding_dim || 1024,
      });
      setLoaded(true);
    }).catch(() => {
      setLoaded(true);
    });
  }, []);

  const detectLlmModels = async () => {
    const baseUrl = llm.provider === 'openai' ? llm.openaiBaseUrl : llm.anthropicBaseUrl;
    const apiKey = llm.provider === 'openai' ? llm.openaiApiKey : llm.anthropicApiKey;
    if (!baseUrl) return;
    setDetectingLlm(true);
    setLlmModelError('');
    try {
      // Don't send placeholder to the backend
      const key = apiKey === KEY_PLACEHOLDER ? '' : apiKey;
      const res = await apiClient.listModels(baseUrl, key);
      const models = res.models || [];
      setLlmModels(models);
      if (res.error) setLlmModelError(res.error);
      // Auto-select first model if current model not in list
      const currentModel = llm.provider === 'openai' ? llm.openaiModel : llm.anthropicModel;
      if (models.length > 0 && !models.includes(currentModel)) {
        if (llm.provider === 'openai') setLlm((p) => ({ ...p, openaiModel: models[0] }));
        else setLlm((p) => ({ ...p, anthropicModel: models[0] }));
      }
    } catch (err: any) {
      setLlmModelError(err.message || 'Failed to detect models');
    } finally {
      setDetectingLlm(false);
    }
  };

  const detectEmbModels = async () => {
    if (!emb.baseUrl) return;
    setDetectingEmb(true);
    setEmbModelError('');
    try {
      const key = emb.apiKey === KEY_PLACEHOLDER ? '' : emb.apiKey;
      const res = await apiClient.listModels(emb.baseUrl, key);
      const models = res.models || [];
      setEmbModels(models);
      if (res.error) setEmbModelError(res.error);
      // Auto-select first model if current model not in list
      if (models.length > 0 && !models.includes(emb.model)) {
        setEmb((p) => ({ ...p, model: models[0] }));
      }
    } catch (err: any) {
      setEmbModelError(err.message || 'Failed to detect models');
    } finally {
      setDetectingEmb(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setSaved(false);
    try {
      const data: Record<string, any> = {
        llm_provider: llm.provider,
        openai_base_url: llm.openaiBaseUrl,
        openai_model: llm.openaiModel,
        anthropic_base_url: llm.anthropicBaseUrl,
        anthropic_model: llm.anthropicModel,
        embedding_base_url: emb.baseUrl,
        embedding_model: emb.model,
        embedding_dim: emb.dim,
      };
      // Only send API keys if they were actually edited (not placeholder)
      if (llmKeyEdited && llm.openaiApiKey && llm.openaiApiKey !== KEY_PLACEHOLDER) {
        data.openai_api_key = llm.openaiApiKey;
      }
      if (anthropicKeyEdited && llm.anthropicApiKey && llm.anthropicApiKey !== KEY_PLACEHOLDER) {
        data.anthropic_api_key = llm.anthropicApiKey;
      }
      if (embKeyEdited && emb.apiKey && emb.apiKey !== KEY_PLACEHOLDER) {
        data.embedding_api_key = emb.apiKey;
      }

      await apiClient.updateSettings(data);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err: any) {
      alert('Save failed: ' + (err.message || err));
    } finally {
      setSaving(false);
    }
  };

  const sectionStyle: React.CSSProperties = {
    marginTop: '1.5rem',
    padding: '1rem',
    border: '1px solid #e0e0e0',
    borderRadius: '8px',
  };

  const labelStyle: React.CSSProperties = {
    display: 'block',
    marginBottom: '0.25rem',
    fontSize: '0.85rem',
    fontWeight: 500,
  };

  const inputStyle: React.CSSProperties = {
    padding: '0.4rem',
    borderRadius: '4px',
    border: '1px solid #ccc',
    width: '100%',
    boxSizing: 'border-box',
  };

  const currentModel = llm.provider === 'openai' ? llm.openaiModel : llm.anthropicModel;

  if (!loaded) return <div style={{ padding: '2rem' }}>Loading settings...</div>;

  return (
    <div style={{ padding: '2rem', maxWidth: '700px', margin: '0 auto' }}>
      <h1>Settings</h1>

      {/* LLM Configuration */}
      <div style={sectionStyle}>
        <h3 style={{ marginTop: 0 }}>LLM Configuration</h3>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>Provider</label>
          <select
            value={llm.provider}
            onChange={(e) => setLlm((p) => ({ ...p, provider: e.target.value }))}
            style={{ ...inputStyle, width: 'auto' }}
          >
            <option value="openai">OpenAI-Compatible</option>
            <option value="anthropic">Anthropic</option>
          </select>
        </div>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>Base URL</label>
          <input
            type="text"
            value={llm.provider === 'openai' ? llm.openaiBaseUrl : llm.anthropicBaseUrl}
            onChange={(e) => {
              if (llm.provider === 'openai') setLlm((p) => ({ ...p, openaiBaseUrl: e.target.value }));
              else setLlm((p) => ({ ...p, anthropicBaseUrl: e.target.value }));
            }}
            style={inputStyle}
            placeholder={llm.provider === 'openai' ? 'https://api.openai.com/v1' : 'https://api.anthropic.com'}
          />
        </div>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>API Key</label>
          <input
            type="password"
            value={llm.provider === 'openai' ? llm.openaiApiKey : llm.anthropicApiKey}
            onChange={(e) => {
              if (llm.provider === 'openai') {
                setLlmKeyEdited(true);
                setLlm((p) => ({ ...p, openaiApiKey: e.target.value }));
              } else {
                setAnthropicKeyEdited(true);
                setLlm((p) => ({ ...p, anthropicApiKey: e.target.value }));
              }
            }}
            style={inputStyle}
            placeholder="Enter API key..."
          />
        </div>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>Model</label>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {llmModels.length > 0 ? (
              <select
                value={currentModel}
                onChange={(e) => {
                  if (llm.provider === 'openai') setLlm((p) => ({ ...p, openaiModel: e.target.value }));
                  else setLlm((p) => ({ ...p, anthropicModel: e.target.value }));
                }}
                style={inputStyle}
              >
                {llmModels.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
                {!llmModels.includes(currentModel) && (
                  <option value={currentModel}>{currentModel} (current)</option>
                )}
              </select>
            ) : (
              <input
                type="text"
                value={currentModel}
                onChange={(e) => {
                  if (llm.provider === 'openai') setLlm((p) => ({ ...p, openaiModel: e.target.value }));
                  else setLlm((p) => ({ ...p, anthropicModel: e.target.value }));
                }}
                style={inputStyle}
                placeholder="Model name"
              />
            )}
            <button
              onClick={detectLlmModels}
              disabled={detectingLlm}
              style={{ whiteSpace: 'nowrap', padding: '0.4rem 0.75rem' }}
            >
              {detectingLlm ? 'Detecting...' : 'Detect'}
            </button>
          </div>
          {llmModelError && <p style={{ color: 'red', fontSize: '0.8rem', margin: '0.25rem 0 0' }}>{llmModelError}</p>}
        </div>
      </div>

      {/* Embedding Configuration */}
      <div style={sectionStyle}>
        <h3 style={{ marginTop: 0 }}>Embedding Configuration</h3>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>Base URL</label>
          <input
            type="text"
            value={emb.baseUrl}
            onChange={(e) => setEmb((p) => ({ ...p, baseUrl: e.target.value }))}
            style={inputStyle}
            placeholder="http://localhost:8084/v1"
          />
        </div>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>API Key</label>
          <input
            type="password"
            value={emb.apiKey}
            onChange={(e) => {
              setEmbKeyEdited(true);
              setEmb((p) => ({ ...p, apiKey: e.target.value }));
            }}
            style={inputStyle}
            placeholder="Enter API key (optional)..."
          />
        </div>

        <div style={{ marginBottom: '0.75rem' }}>
          <label style={labelStyle}>Model</label>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {embModels.length > 0 ? (
              <select
                value={emb.model}
                onChange={(e) => setEmb((p) => ({ ...p, model: e.target.value }))}
                style={inputStyle}
              >
                {embModels.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
                {!embModels.includes(emb.model) && (
                  <option value={emb.model}>{emb.model} (current)</option>
                )}
              </select>
            ) : (
              <input
                type="text"
                value={emb.model}
                onChange={(e) => setEmb((p) => ({ ...p, model: e.target.value }))}
                style={inputStyle}
                placeholder="Embedding model name"
              />
            )}
            <button
              onClick={detectEmbModels}
              disabled={detectingEmb}
              style={{ whiteSpace: 'nowrap', padding: '0.4rem 0.75rem' }}
            >
              {detectingEmb ? 'Detecting...' : 'Detect'}
            </button>
          </div>
          {embModelError && <p style={{ color: 'red', fontSize: '0.8rem', margin: '0.25rem 0 0' }}>{embModelError}</p>}
        </div>

        <div>
          <label style={labelStyle}>Dimension</label>
          <input
            type="number"
            value={emb.dim}
            onChange={(e) => setEmb((p) => ({ ...p, dim: parseInt(e.target.value) || 1024 }))}
            style={{ ...inputStyle, width: '120px' }}
          />
        </div>
      </div>

      {/* Save button */}
      <div style={{ marginTop: '1.5rem' }}>
        <button
          onClick={handleSave}
          disabled={saving}
          style={{ padding: '0.5rem 1.5rem', cursor: 'pointer', border: '1px solid #ccc', borderRadius: '4px' }}
        >
          {saving ? 'Saving...' : 'Save Settings'}
        </button>
        {saved && <span style={{ marginLeft: '1rem', color: 'green', fontSize: '0.85rem' }}>Settings saved! Changes take effect immediately.</span>}
      </div>
    </div>
  );
}
