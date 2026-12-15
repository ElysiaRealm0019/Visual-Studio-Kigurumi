import { IconAlertTriangle, IconArrowLeft, IconCircleCheck, IconCircleX, IconPlugConnected, IconFolderOpen, IconRefresh, IconPhoto } from "@tabler/icons-react";
import { IconBrandOpenai, IconAsterisk, IconVolcano, IconTerminal2, IconMessages, IconScanEye,
  IconPhotoSpark, IconKey, IconLink, IconBox, IconCode, IconRestore, IconDeviceFloppy, IconLock, IconCheck } from "@tabler/icons-react";
import "./settings.css";
import { ProfilePicker, profileTitle } from "./ProfilePicker";
import { ModelCatalog } from "./ModelCatalog";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { LanguageSelector } from "../i18n/LanguageSelector";
import { ConfirmDialog } from "../../ui/IdeDialog";
import { ThemeToggle } from "../workspace/ThemeToggle";
import {
  getBackendSettings,
  probeBackend,
  resetBackendSettings,
  updateBackendSettings,
  type BackendSettings,
  type Library,
  type ProbeResult,
  type ProbeRole,
} from "./settingsApi";

const settingsQueryKey = ["backend-settings"];
const roles = [
  { id: "agent", key: "agent_llm_provider", icon: IconMessages },
  { id: "analysis", key: "llm_provider", icon: IconScanEye },
  { id: "image", key: "image_provider", icon: IconPhotoSpark },
] as const;
const providers = {
  openai_compatible: IconBrandOpenai, anthropic: IconAsterisk, ark: IconVolcano, codex: IconTerminal2,
};

function providerLabel(role: string, value: string) {
  return role === "image" && value === "openai_compatible" ? "openai_image" : value;
}

type Notice = { tone: "success" | "error"; text: string } | null;

export function SettingsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: settingsQueryKey, queryFn: getBackendSettings, refetchOnWindowFocus: false });
  const [form, setForm] = useState<Record<string, string>>({});
  const [draft, setDraft] = useState<Library>();
  // New API keys typed by the user; null clears the key saved on this page.
  const [secrets, setSecrets] = useState<Record<string, string | null>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  const [confirmingReset, setConfirmingReset] = useState(false);

  useEffect(() => {
    if (settings.data) {
      setForm(settings.data.values);
      setDraft(undefined);
      setSecrets({});
    }
  }, [settings.data]);

  const data = settings.data;
  const library: Library = draft ?? data?.library ?? { profiles: [], selected: {} };
  const active = (role: keyof Library["selected"]) => library.profiles.find(p => p.id === library.selected[role]);
  const changed = data ? Object.keys(form).filter((key) => form[key] !== data.values[key]) : [];
  const changedSecrets = Object.entries(secrets).filter(([, value]) => value === null || value.trim() !== "");
  const unsaved = Boolean(draft) || changed.length + changedSecrets.length > 0;
  const disabled = busy || !data?.writable;

  async function apply(action: () => Promise<BackendSettings>) {
    setBusy(true);
    setNotice(null);
    try {
      const saved = await action();
      queryClient.setQueryData(settingsQueryKey, saved);
      setForm(saved.values);
      setDraft(undefined);
      setSecrets({});
      setNotice({ tone: "success", text: t("settings.saved") });
    } catch (error) {
      setNotice({ tone: "error", text: t("settings.saveFailed", { error: error instanceof Error ? error.message : String(error) }) });
    } finally {
      setBusy(false);
    }
  }

  function save() {
    void apply(() =>
      updateBackendSettings({
        ...Object.fromEntries(changed.map((key) => [key, form[key].trim()])),
        ...Object.fromEntries(changedSecrets.map(([key, value]) => [key, value === null ? null : value.trim()])),
      }, draft),
    );
  }

  function reset() {
    setConfirmingReset(false);
    void apply(resetBackendSettings);
  }

  const set = (key: string) => (value: string) => {
    setNotice(null);
    if (key.endsWith("_base_url")) {
      const secret = key.replace(/_base_url$/, "_api_key");
      setSecrets(current => {
        if (!current[secret]) return current;
        const next = { ...current };
        delete next[secret];
        return next;
      });
    }
    setForm((current) => ({ ...current, [key]: value }));
  };
  const secretField = (key: string, hint?: string) =>
    data ? (
      <SecretField
        disabled={disabled}
        hint={hint}
        onChange={(value) => { setNotice(null); setSecrets((current) => ({ ...current, [key]: value })); }}
        pending={secrets[key]}
        saved={data.secrets[key]}
      />
    ) : null;

  return (
    <div className="ide-home">
      <header className="ide-titlebar" style={{ height: 44 }}>
        <Link aria-label={t("workspace.home")} className="ide-icon-button" title={t("workspace.home")} to="/">
          <IconArrowLeft size={16} />
        </Link>
        <img alt="Visual Studio Kigurumi" className="h-6 w-6" src="/logo.png" />
        <span className="text-sm font-semibold">{t("settings.title")}</span>
        <span className="flex-1" />
        <ThemeToggle />
        <LanguageSelector compact />
      </header>
      <main className="ide-home-main settings-main">
        <h1 className="text-xl font-semibold">{t("settings.title")}</h1>
        <p className="settings-caption">{t("settings.intro")}</p>
        {settings.isError && <p role="alert">{t("settings.loadFailed")}</p>}
        {data && !data.writable && <p role="alert">{t("settings.readOnly")}</p>}
        {data && (
          <div className="settings-layout">
            <nav aria-label={t("settings.title")}>
              {roles.map(({ id, key, icon: Icon }) => (
                <button type="button" key={id} onClick={() => document.getElementById(key)?.scrollIntoView({ block: "start" })}>
                  <Icon size={19} />
                  <span>{t(`settings.${id}Section`)}
                    <small>{active(id)?.name ?? t(`settings.providers.${providerLabel(id, form[key] || data.values[key])}`)}</small>
                  </span>
                </button>
              ))}
              {window.vskGuides && <button type="button" onClick={() => document.getElementById("guide-folder")?.scrollIntoView({ block: "start" })}>
                <IconPhoto size={19} /><span>{t("guides.title")}</span>
              </button>}
              <p><IconLock size={15} />{t("settings.keyStorageNote")}</p>
            </nav>
            <div className="settings-stack">
              {roles.map(({ id, key, icon: Icon }) => {
                const profile = active(id);
                const selected = form[key] || data.values[key];
                const image = id === "image";
                const analysis = id === "analysis";
                const protocol = selected === "anthropic" ? "anthropic" : "llm";
                const prefix = image ? (selected === "ark" ? "ark" : "openai_image") : `${id}_${protocol}`;
                const endpoint = `${prefix}_base_url`;
                const model = selected === "ark" ? "ark_image_model" : `${prefix}_model`;
                const secret = `${prefix}_api_key`;
                const title = t(`settings.${id}Section`);
                const hint = (field: string) => analysis ? t("settings.sameAsAgent", { value: form[`agent_${protocol}_${field}`] }) : undefined;
                const status = image ? (selected === "codex" ? "codex_cli" : `${prefix}_key`) : `${id}_llm_key`;
                const missing = data.status[status] === false && !secrets[secret] && (image || selected === data.values[key]);
                return (
                  <section id={key} key={key}>
                    <div className="settings-heading">
                      <Icon size={21} />
                      <h2>{title}</h2>
                      {profile ? <span className="ide-badge">{t(`settings.providers.${profileTitle(profile)}`)}</span> :
                        data.overridden.includes(key) && <span className="ide-badge">{t("settings.overridden")}</span>}
                    </div>
                    <p className="settings-caption">{t(`settings.${id}Hint`)}</p>
                    <ProfilePicker role={id} library={library} disabled={disabled} onChange={next => { setDraft(next); setNotice(null); }} />
                    {profile ? (
                      <div className="settings-fields" key={profile.id}>
                        <div className="profile-summary">
                          <p><IconBox size={15} />{profile.model}{!!profile.models?.length && <span className="ide-badge">+{profile.models.length}</span>}</p>
                          <p><IconLink size={15} />{profile.base_url}</p>
                          <p><IconKey size={15} />{profile.api_key !== undefined ? t(profile.api_key ? "profiles.newSecret" : "profiles.clearing") :
                            profile.key_set ? t("settings.keyFromPage", { hint: profile.hint }) : t("settings.keyMissing")}</p>
                        </div>
                        {!image && <ProbePanel key={settings.dataUpdatedAt} disabled={disabled} role={id} unsaved={unsaved} />}
                      </div>
                    ) : <>
                    <div className="settings-options" role="radiogroup" aria-label={title}>
                      {data.options[key].map((option) => {
                        const Mark = providers[option as keyof typeof providers];
                        const label = t(`settings.providers.${providerLabel(id, option)}`);
                        return Mark && (
                          <label key={option}>
                            <input className="sr-only" aria-label={label} checked={selected === option} disabled={disabled}
                              name={key} onChange={() => set(key)(option)} type="radio" value={option} />
                            <Mark aria-hidden size={21} />
                            <span>{label}</span>
                            {selected === option && <IconCheck aria-hidden className="provider-check" size={16} />}
                          </label>
                        );
                      })}
                    </div>
                    <div className="settings-fields" key={selected}>
                      {selected === "codex" ? (
                        <p className="settings-caption"><IconTerminal2 size={16} /> {t("settings.localHint")}</p>
                      ) : (
                        <>
                          <div className="settings-endpoint">
                            <TextField icon={IconLink} disabled={disabled} label={t("settings.baseUrl")} onChange={set(endpoint)}
                              placeholder={hint("base_url")} value={form[endpoint]} />
                            <TextField icon={IconBox} disabled={disabled} label={t("settings.model")} onChange={set(model)}
                              placeholder={hint("model")} value={form[model]} />
                          </div>
                          {secretField(secret, analysis ? t("settings.analysisKeyHint") : id === "agent" && protocol === "llm" ? t("settings.agentKeyHint") : undefined)}
                          <ModelCatalog disabled={disabled} model={form[model] ?? ""}
                            source={{ provider: selected, prefix, base_url: form[endpoint] || (analysis ? form[`agent_${protocol}_base_url`] : "") || "",
                              api_key: secrets[secret] === null ? "" : secrets[secret] || undefined }}
                            savedKey={!!data.secrets[secret]?.set || data.status[status] === true}
                            extra={id === "agent" ? (form[`${prefix}_models`] ?? "").split("\n").filter(Boolean) : undefined}
                            onChange={(value, extra) => {
                              set(model)(value);
                              if (id === "agent") set(`${prefix}_models`)(extra.join("\n"));
                            }} />
                          {analysis && <p className="settings-caption">{t("settings.visionRequired")}</p>}
                          {id === "agent" && protocol === "llm" && (
                            <details>
                              <summary><IconCode size={15} /> {t("settings.extraBody")}</summary>
                              <TextField icon={IconCode} disabled={disabled} label="JSON" hint={t("settings.extraBodyHint")}
                                onChange={set("agent_llm_extra_body")} placeholder="{}" value={form.agent_llm_extra_body} />
                            </details>
                          )}
                        </>
                      )}
                      {missing && <p className="settings-warning"><IconAlertTriangle size={14} /> {t(`settings.status.${status}`)}</p>}
                      {selected === "codex" && !missing && <p className="settings-ready"><IconCircleCheck size={15} /> {t("settings.ready")}</p>}
                      {!image && <ProbePanel key={settings.dataUpdatedAt} disabled={disabled} role={id} unsaved={unsaved} />}
                    </div>
                    </>}
                  </section>
                );
              })}
              {window.vskGuides && <GuideFolder unsaved={unsaved || busy} />}
            </div>
          </div>
        )}
      </main>
      {data && (
        <footer className="settings-footer">
          <button className="ide-button" disabled={disabled || (!data.overridden.length && !Object.keys(data.library?.selected ?? {}).length)} onClick={() => setConfirmingReset(true)} type="button">
            <IconRestore size={15} />{t("settings.reset")}
          </button>
          <span className="flex-1" />
          {notice && <span role="status" className={notice.tone === "error" ? "settings-warning" : "settings-ready"}>{notice.text}</span>}
          {unsaved && !notice && <span className="settings-warning">{t("settings.unsaved")}</span>}
          {unsaved && <button className="ide-button" disabled={disabled} type="button" onClick={() => {
            setForm(data.values); setSecrets({}); setDraft(undefined); setNotice(null);
          }}>{t("profiles.discard")}</button>}
          <button className="ide-button ide-button-primary" disabled={disabled || !unsaved} onClick={save} type="button">
            <IconDeviceFloppy size={16} />{t("settings.save")}
          </button>
        </footer>
      )}
      {confirmingReset ? (
        <ConfirmDialog
          confirmLabel={t("settings.reset")}
          message={t("settings.confirmReset")}
          onCancel={() => setConfirmingReset(false)}
          onConfirm={reset}
          title={t("settings.reset")}
        />
      ) : null}
    </div>
  );
}

type GuideInfo = {
  total: number;
  analyzed: number;
  visuals: string[];
  features: Record<string, string> | null;
};

function GuideFolder({ unsaved }: { unsaved: boolean }) {
  const { t } = useTranslation();
  const [failed, setFailed] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState(false);
  const guides = useQuery({
    queryKey: ["product-guides", unsaved],
    refetchInterval: analyzing ? 5000 : false,
    queryFn: async (): Promise<GuideInfo> => {
      const response = await fetch("/api/settings/product-guides");
      if (!response.ok) throw new Error(response.statusText);
      return response.json();
    },
  });
  useEffect(() => {
    const refresh = () => void guides.refetch();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, [guides.refetch]);
  async function open() {
    try { setFailed(!await window.vskGuides?.open()); } catch { setFailed(true); }
  }
  async function analyze() {
    setAnalyzing(true);
    setAnalysisError(false);
    try {
      const response = await fetch("/api/settings/product-guides/analyze", { method: "POST" });
      if (!response.ok) setAnalysisError(true);
    } catch { setAnalysisError(true); }
    finally { setAnalyzing(false); void guides.refetch(); }
  }
  const info = guides.data;
  return <section id="guide-folder">
    <div className="settings-heading"><IconPhoto size={21} /><h2>{t("guides.title")}</h2>
      <span className="ide-badge">{t("guides.progress", { done: info?.analyzed ?? 0, total: info?.total ?? 0 })}</span>
    </div>
    <p className="settings-caption">{t("guides.hint")}</p>
    <div className="profile-picker">
      <button type="button" className="ide-button" onClick={open}><IconFolderOpen size={16} />{t("guides.open")}</button>
      <button type="button" className="ide-button ide-button-primary" onClick={analyze}
        disabled={unsaved || analyzing || !info?.total || !!info.features}>
        <IconScanEye size={16} />{t(analyzing ? "guides.analyzing" : info?.features ? "guides.ready" : "guides.analyze")}
      </button>
      <button type="button" className="ide-icon-button" disabled={guides.isFetching} title={t("catalog.refresh")} aria-label={t("catalog.refresh")} onClick={() => void guides.refetch()}><IconRefresh size={16} /></button>
    </div>
    {analysisError && <p role="alert" className="settings-warning">{t("guides.error")}</p>}
    {unsaved && <p className="settings-caption">{t("guides.saveFirst")}</p>}
    {failed || guides.isError ? <p className="settings-warning">{t("guides.failed")}</p> :
      info?.total ? <>
        <div className="profile-summary"><strong>{t("guides.visuals")}</strong>
          {info.visuals.map(name => <p key={name}><IconPhoto size={15} />{name}</p>)}
        </div>
        {info.features && <dl className="guide-features">{Object.entries(info.features).map(([field, description]) =>
          description && <div key={field}><dt>{t(`guides.${field}`)}</dt><dd>{description}</dd></div>)}</dl>}
      </> :
        <p className="settings-caption">{t("guides.empty")}</p>}
  </section>;
}

function TextField({
  icon: Icon,
  label,
  value,
  placeholder,
  hint,
  disabled,
  onChange,
}: {
  icon: typeof IconBox;
  label: string;
  value: string | undefined;
  placeholder?: string;
  hint?: string;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs text-[var(--ide-text-muted)]">
      <span><Icon aria-hidden size={15} /> {label}</span>
      <input className="ide-input text-sm" disabled={disabled} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} value={value ?? ""} />
      {hint ? <span>{hint}</span> : null}
    </label>
  );
}

const probeIcons = {
  ok: <IconCircleCheck className="shrink-0 text-[var(--ide-success)]" size={14} />,
  warn: <IconAlertTriangle className="shrink-0 text-[var(--ide-warning)]" size={14} />,
  fail: <IconCircleX className="shrink-0 text-[var(--ide-danger)]" size={14} />,
};

/** Tests the saved settings of one LLM role with a real request and lists what works. */
function ProbePanel({ role, unsaved, disabled }: { role: ProbeRole; unsaved: boolean; disabled: boolean }) {
  const { t } = useTranslation();
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<ProbeResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      setResult(await probeBackend(role));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setRunning(false);
    }
  }

  function describe(check: ProbeResult["checks"][number]) {
    if (check.id === "connection" && check.status === "fail") {
      const [reason, ...rest] = check.detail.split(": ");
      return t(`settings.probeReason.${reason}`, { defaultValue: check.detail, detail: rest.join(": ") });
    }
    return t(`settings.probeCheck.${check.id}.${check.status}`, { detail: check.detail });
  }

  return (
    <div className="flex flex-col gap-2" data-testid={`probe-${role}`}>
      <div className="flex items-center gap-2">
        <button className="ide-button" disabled={disabled || running || unsaved} onClick={() => void run()} type="button">
          <IconPlugConnected size={14} />
          {running ? t("settings.probing") : t("settings.probe")}
        </button>
        <span className="text-xs text-[var(--ide-text-muted)]">
          {unsaved ? t("settings.probeSaveFirst") : t("settings.probeHint")}
        </span>
      </div>
      {error ? <p className="text-xs text-[var(--ide-danger)]">{error}</p> : null}
      {result ? (
        <div className="flex flex-col gap-1 rounded-md border border-[var(--ide-border)] p-2 text-xs" role="status">
          <div className="font-semibold">
            {result.ok
              ? t("settings.probeOk", { model: result.model, ms: result.latency_ms ?? "-" })
              : t("settings.probeFailed", { model: result.model || "-" })}
          </div>
          {result.checks.map((check) => (
            <div className="flex items-start gap-1.5" key={check.id}>
              {probeIcons[check.status]}
              <span className="break-all">{describe(check)}</span>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function SecretField({
  saved,
  pending,
  hint,
  disabled,
  onChange,
}: {
  saved: BackendSettings["secrets"][string] | undefined;
  pending: string | null | undefined;
  hint?: string;
  disabled: boolean;
  onChange: (value: string | null) => void;
}) {
  const { t } = useTranslation();
  const clearing = pending === null;
  const state = clearing
    ? t("settings.keyClearing")
    : saved?.set
      ? t(saved.source === "override" ? "settings.keyFromPage" : "settings.keyFromEnv", { hint: saved.hint })
      : t("settings.keyMissing");
  return (
    <div className="flex flex-col gap-1 text-xs text-[var(--ide-text-muted)]">
      <label className="flex flex-col gap-1">
        <span>
          <IconKey aria-hidden size={15} /> {t("settings.apiKey")} · {state}
        </span>
        <input
          autoComplete="off"
          className="ide-input text-sm"
          disabled={disabled || clearing}
          onChange={(event) => onChange(event.target.value)}
          placeholder={saved?.set ? t("settings.keyReplace") : t("settings.keyEnter")}
          spellCheck={false}
          type="password"
          value={pending ?? ""}
        />
      </label>
      {hint ? <span>{hint}</span> : null}
      {saved?.source === "override" || clearing ? (
        <button
          className="self-start text-[var(--ide-accent)] hover:underline disabled:opacity-50"
          disabled={disabled}
          onClick={() => onChange(clearing ? "" : null)}
          type="button"
        >
          {clearing ? t("settings.keyUndoClear") : t("settings.keyClear")}
        </button>
      ) : null}
    </div>
  );
}
