import { useEffect, useState } from "react";
import { useToast } from "../lib/toast";
import { getLlmSettings, putLlmSettings, testLlmSettings, testTavily } from "../lib/api";
import type { LlmSettings, LlmTestResponse, TavilyTestResponse } from "../lib/types";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Badge } from "../components/Badge";
import { Spinner } from "../components/Spinner";

const PROVIDERS = [
  { value: "local", label: "Local LM Studio" },
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Anthropic" },
  { value: "google", label: "Google" },
];

const DEFAULTS = { provider: "local", base_url: "http://localhost:1234/v1", model: "gemma" };

export function SettingsScreen() {
  const toast = useToast();

  const [provider, setProvider] = useState(DEFAULTS.provider);
  const [baseUrl, setBaseUrl] = useState(DEFAULTS.base_url);
  const [model, setModel] = useState(DEFAULTS.model);
  const [apiKey, setApiKey] = useState("");
  const [keySet, setKeySet] = useState(false);
  const [source, setSource] = useState<string>("");

  // Tavily (web research) key
  const [tavilyKey, setTavilyKey] = useState("");
  const [tavilyKeySet, setTavilyKeySet] = useState(false);
  const [tavilyTesting, setTavilyTesting] = useState(false);
  const [tavilyResult, setTavilyResult] = useState<TavilyTestResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<LlmTestResponse | null>(null);

  function applySettings(s: LlmSettings) {
    setProvider(s.provider || DEFAULTS.provider);
    setBaseUrl(s.base_url || DEFAULTS.base_url);
    setModel(s.model || DEFAULTS.model);
    setKeySet(s.key_set);
    setTavilyKeySet(!!s.tavily_key_set);
    setSource(s.source);
  }

  useEffect(() => {
    let cancelled = false;
    getLlmSettings()
      .then((s) => {
        if (!cancelled) applySettings(s);
      })
      .catch((e) => {
        if (!cancelled) setLoadError(e instanceof Error ? e.message : "Failed to load settings.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function payload() {
    return {
      provider,
      base_url: baseUrl,
      model,
      // Never send an empty key — that would imply clearing. Blank = keep existing.
      ...(apiKey ? { api_key: apiKey } : {}),
      ...(tavilyKey ? { tavily_api_key: tavilyKey } : {}),
    };
  }

  async function save() {
    setSaving(true);
    setTestResult(null);
    try {
      const s = await putLlmSettings(payload());
      applySettings(s);
      setApiKey("");
      setTavilyKey("");
      toast.success("Settings saved.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  }

  async function testTavilyKey() {
    setTavilyTesting(true);
    setTavilyResult(null);
    try {
      const res = await testTavily(tavilyKey || undefined);
      setTavilyResult(res);
    } catch (e) {
      setTavilyResult({ ok: false, reason: e instanceof Error ? e.message : "Test failed." });
    } finally {
      setTavilyTesting(false);
    }
  }

  async function test() {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await testLlmSettings(payload());
      setTestResult(res);
    } catch (e) {
      setTestResult({ ok: false, reason: e instanceof Error ? e.message : "Test failed." });
    } finally {
      setTesting(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-display-md font-display">Settings</h1>
        <p className="mt-1 text-text-secondary">
          Configure the language model and web research.
        </p>
      </header>

      <Card>
        <h2 className="label-text mb-3">Language model</h2>
        {loading ? (
          <div className="flex items-center gap-2 text-sm text-text-secondary">
            <Spinner size={16} /> Loading…
          </div>
        ) : loadError ? (
          <p role="alert" className="text-sm text-error">
            {loadError}
          </p>
        ) : (
          <div className="space-y-3">
            <label className="block">
              <span className="label-text mb-1 block">Provider</span>
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
                className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text"
              >
                {PROVIDERS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="label-text mb-1 block">Base URL</span>
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text"
              />
            </label>

            <label className="block">
              <span className="label-text mb-1 block">Model</span>
              <input
                value={model}
                onChange={(e) => setModel(e.target.value)}
                className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text"
              />
            </label>

            <label className="block">
              <span className="label-text mb-1 block">API key</span>
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                autoComplete="off"
                placeholder={keySet ? "•••••••• (key is set)" : "Enter API key"}
                className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text placeholder:text-text-secondary"
              />
              <span className="mt-1 block text-xs text-text-secondary">
                {keySet ? "A key is set." : "No key set."}
                {source ? ` Source: ${source}.` : ""} Leave blank to keep the existing key.
              </span>
            </label>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button onClick={save} loading={saving}>
                Save
              </Button>
              <Button variant="secondary" onClick={test} loading={testing}>
                Test connection
              </Button>
              {testResult && (
                <span>
                  {testResult.ok ? (
                    <Badge tone="success">
                      Connected{testResult.model_name ? ` · ${testResult.model_name}` : ""}
                    </Badge>
                  ) : (
                    <Badge tone="error">{testResult.reason || testResult.detail || "Failed"}</Badge>
                  )}
                </span>
              )}
            </div>
          </div>
        )}
      </Card>

      <Card>
        <h2 className="label-text mb-3">Web research (Tavily)</h2>
        <p className="mb-3 text-sm text-text-secondary">
          Powers web-grounded research, chat, and narratives. Off by default — with no key set there
          is no outbound web access. Research queries leave this machine when used.
        </p>
        <label className="block">
          <span className="label-text mb-1 block">Tavily API key</span>
          <input
            type="password"
            value={tavilyKey}
            onChange={(e) => setTavilyKey(e.target.value)}
            autoComplete="off"
            placeholder={tavilyKeySet ? "•••••••• (key is set)" : "Enter Tavily API key"}
            className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text placeholder:text-text-secondary"
          />
          <span className="mt-1 block text-xs text-text-secondary">
            {tavilyKeySet ? "A key is set." : "No key set."} Saved with the button above. Leave blank
            to keep the existing key.
          </span>
        </label>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Button variant="secondary" onClick={testTavilyKey} loading={tavilyTesting}>
            Test Tavily
          </Button>
          {tavilyResult && (
            <span>
              {tavilyResult.ok ? (
                <Badge tone="success">Connected</Badge>
              ) : (
                <Badge tone="error">{tavilyResult.reason || tavilyResult.detail || "Failed"}</Badge>
              )}
            </span>
          )}
        </div>
      </Card>
    </div>
  );
}
