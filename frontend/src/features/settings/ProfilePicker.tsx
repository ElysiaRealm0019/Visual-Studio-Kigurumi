import Dialog from "@mui/material/Dialog";
import { IconAsterisk, IconBrandOpenai, IconCheck, IconChevronDown, IconCopy, IconKey, IconPencil,
  IconPlus, IconSearch, IconServer, IconTrash, IconVolcano, IconX } from "@tabler/icons-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Library, Profile, ProfileRole } from "./settingsApi";
import { ModelCatalog } from "./ModelCatalog";

const marks = { openai_compatible: IconBrandOpenai, anthropic: IconAsterisk, ark: IconVolcano };
const protocols = { llm: ["openai_compatible", "anthropic"], image: ["ark", "openai_compatible"] } as const;

export function profileTitle(p: Pick<Profile, "kind" | "provider">) {
  return p.kind === "image" && p.provider === "openai_compatible" ? "openai_image" : p.provider;
}

type Props = {
  library: Library;
  role: ProfileRole;
  disabled: boolean;
  onChange: (library: Library) => void;
};

function newId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, "0")).join("");
}

export function ProfilePicker({ library, role, disabled, onChange }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<Profile | null>(null);
  const [removing, setRemoving] = useState<Profile | null>(null);
  const kind = role === "image" ? "image" : "llm";
  const profiles = library.profiles.filter(p => p.kind === kind);
  const selected = profiles.find(p => p.id === library.selected[role]);
  const original = profiles.find(p => p.id === editing?.id);
  const matches = profiles.filter(p => `${p.name} ${p.model} ${p.base_url}`.toLowerCase().includes(query.trim().toLowerCase()));
  const activeRoles = (p: Profile) => Object.entries(library.selected).filter(([, id]) => id === p.id)
    .map(([key]) => t(`settings.${key}Section`)).join(" · ");
  const protocolName = (p: Pick<Profile, "kind" | "provider">) => t(`settings.providers.${profileTitle(p)}`);

  function close() {
    setOpen(false);
    setQuery("");
    setEditing(null);
    setRemoving(null);
  }
  function choose(id?: string) {
    const next = { ...library.selected };
    if (id) next[role] = id;
    else delete next[role];
    if (id !== library.selected[role]) onChange({ ...library, selected: next });
    close();
  }
  function create(copy?: Profile) {
    setEditing({
      id: newId(), kind, provider: copy?.provider ?? protocols[kind][0], name: copy ? `${copy.name} (2)` : "",
      base_url: copy?.base_url ?? "", model: copy?.model ?? "", models: copy?.models, extra_body: copy?.extra_body ?? "",
      key_set: false, hint: "",
    });
    setOpen(true);
  }
  function remove(p: Profile) {
    const selected = Object.fromEntries(Object.entries(library.selected).filter(([, id]) => id !== p.id));
    onChange({ profiles: library.profiles.filter(item => item.id !== p.id), selected });
    close();
  }
  function submit(p: Profile) {
    const profile = { ...p, name: p.name.trim(), model: p.model.trim(), base_url: p.base_url.trim().replace(/\/+$/, "") };
    onChange({
      profiles: original ? library.profiles.map(item => item.id === p.id ? profile : item) : [...library.profiles, profile],
      selected: original ? library.selected : { ...library.selected, [role]: p.id },
    });
    close();
  }
  const title = removing ? "remove" : editing ? original ? "edit" : "add" : "manage";
  const scope = t(`settings.${role}Section`);
  return (
    <div className="profile-picker">
      <button className="ide-button profile-trigger" type="button" disabled={disabled} aria-haspopup="dialog"
        aria-label={`${scope} · ${t("profiles.manage")}`} onClick={() => setOpen(true)}>
        <IconServer size={16} /><span>{selected?.name ?? t("profiles.default")}</span>
        <small>{profiles.length + 1}</small><IconChevronDown size={14} />
      </button>
      {selected && <button type="button" className="ide-icon-button" disabled={disabled} title={t("profiles.edit")}
        aria-label={t("profiles.edit")} onClick={() => { setEditing(selected); setOpen(true); }}><IconPencil size={16} /></button>}
      <button type="button" className="ide-button" disabled={disabled} onClick={() => create()}>
        <IconPlus size={15} />{t("profiles.add")}
      </button>
      <Dialog open={open} onClose={close} aria-label={t(`profiles.${title}`)} fullWidth maxWidth="sm"
        slotProps={{ paper: { className: "profile-dialog" } }}>
        <header><IconServer size={21} /><h2>{t(`profiles.${title}`)}</h2>
          <button type="button" className="ide-icon-button" aria-label={t("workspace.cancel")} onClick={close}><IconX size={18} /></button>
        </header>
        {removing ? <>
          <p>{t("profiles.confirm", { name: removing.name })}</p>
          {activeRoles(removing) && <p className="settings-warning">{t("profiles.revert", { roles: activeRoles(removing) })}</p>}
          <footer><button className="ide-button" onClick={() => setRemoving(null)}>{t("workspace.cancel")}</button>
            <button className="ide-button ide-button-danger" onClick={() => remove(removing)}>{t("profiles.remove")}</button></footer>
        </> : editing ? (
          <ProfileEditor draft={editing} original={original} profiles={profiles} roles={activeRoles(editing)}
            onCancel={close} onSubmit={submit} />
        ) : <>
          <p className="settings-caption">{scope} · {t("profiles.choose")}</p>
          <label className="profile-search"><IconSearch size={16} /><input className="ide-input" type="search"
            value={query} onChange={e => setQuery(e.target.value)} placeholder={t("profiles.search")} /></label>
          <div className="profile-list">
            {!query && <button type="button" className="profile-item" aria-pressed={!selected} onClick={() => choose()}>
              <IconServer size={19} /><span>{t("profiles.default")}</span>{!selected && <IconCheck size={16} />}
            </button>}
            {matches.map(p => {
              const Mark = marks[p.provider];
              return <div key={p.id} className="profile-row">
                <button className="profile-item" aria-pressed={p === selected} onClick={() => choose(p.id)}>
                  <Mark size={19} /><span>{p.name}<small>{protocolName(p)} · {p.model}</small>
                    {activeRoles(p) && <small>{activeRoles(p)}</small>}</span>{p === selected && <IconCheck size={16} />}
                </button>
                <button className="ide-icon-button" aria-label={t("profiles.edit")} title={t("profiles.edit")} onClick={() => setEditing(p)}><IconPencil size={16} /></button>
                <button className="ide-icon-button" aria-label={t("profiles.copy")} title={t("profiles.copy")} onClick={() => create(p)}><IconCopy size={16} /></button>
                <button className="ide-icon-button" aria-label={t("profiles.remove")} title={t("profiles.remove")} onClick={() => setRemoving(p)}><IconTrash size={16} /></button>
              </div>;
            })}
            {!matches.length && query && <p className="settings-caption">{t("profiles.empty")}</p>}
          </div>
          <footer><button className="ide-button ide-button-primary" onClick={() => create()}><IconPlus size={15} />{t("profiles.add")}</button></footer>
        </>}
      </Dialog>
    </div>
  );
}

function ProfileEditor({ draft, original, profiles, roles, onSubmit, onCancel }: {
  draft: Profile; original?: Profile; profiles: Profile[]; roles: string;
  onSubmit: (profile: Profile) => void; onCancel: () => void;
}) {
  const { t } = useTranslation();
  const [p, set] = useState(draft);
  const duplicate = profiles.some(item => item.id !== p.id && item.name.toLowerCase() === p.name.trim().toLowerCase());
  const changedEndpoint = original?.key_set && (original.provider !== p.provider || original.base_url !== p.base_url.trim().replace(/\/+$/, ""));
  const needsKey = changedEndpoint && p.api_key === undefined;
  const urlPlaceholder = p.provider === "anthropic" ? "https://api.anthropic.com/v1" :
    p.provider === "ark" ? "https://ark.cn-beijing.volces.com/api/v3" : "https://api.openai.com/v1";
  let invalidJson = false;
  if (p.extra_body.trim()) {
    try {
      const params = JSON.parse(p.extra_body);
      invalidJson = !params || typeof params !== "object" || Array.isArray(params);
    } catch { invalidJson = true; }
  }
  return (
    <form className="settings-fields" onSubmit={event => {
      event.preventDefault();
      if (!duplicate && !needsKey && !invalidJson) onSubmit(p);
    }}>
      <label>{t("profiles.name")}<input autoFocus required maxLength={64} className="ide-input" value={p.name}
        onChange={e => set({ ...p, name: e.target.value })} /></label>
      {duplicate && <p className="settings-warning">{t("profiles.duplicate")}</p>}
      <div className="settings-options">
        {protocols[p.kind].map(provider => {
          const Mark = marks[provider];
          return <label key={provider}><input type="radio" name="protocol" className="sr-only" checked={p.provider === provider}
            onChange={() => set({ ...p, provider, extra_body: "", api_key: undefined })} />
            <Mark aria-hidden size={18} />
            <span>{t(`settings.providers.${profileTitle({ kind: p.kind, provider })}`)}</span>
            {p.provider === provider && <IconCheck aria-hidden className="provider-check" size={16} />}
          </label>;
        })}
      </div>
      <label>{t("settings.baseUrl")}<input type="url" required pattern="https?://.+" maxLength={512} className="ide-input" value={p.base_url}
        placeholder={urlPlaceholder} onChange={e => set({ ...p, base_url: e.target.value, api_key: undefined })} /></label>
      <label><span><IconKey size={15} />{t("settings.apiKey")} {p.key_set && p.api_key === undefined && p.hint}</span>
        <input type="password" autoComplete="new-password" className="ide-input" maxLength={4096} value={p.api_key ?? ""}
          pattern="\S*" placeholder={p.api_key === "" ? t("profiles.clearing") : p.key_set ? t("settings.keyReplace") : t("settings.keyEnter")}
          onChange={e => set({ ...p, api_key: e.target.value.trim() || undefined })} /></label>
      {p.key_set && <button type="button" className="profile-key" onClick={() => set({ ...p, api_key: p.api_key === "" ? undefined : "" })}>
        {t(p.api_key === "" ? "settings.keyUndoClear" : "settings.keyClear")}</button>}
      {needsKey && <p className="settings-warning">{t("profiles.newKey")}</p>}
      <ModelCatalog source={{ provider: p.provider, base_url: p.base_url, profile_id: p.id,
        api_key: p.api_key ?? (p.key_set ? undefined : "") }} savedKey={p.key_set && !changedEndpoint}
        model={p.model} extra={p.kind === "llm" ? p.models ?? [] : undefined}
        onChange={(model, models) => set({ ...p, model, models })} />
      <label>{t("catalog.default")}<input required maxLength={300} className="ide-input" value={p.model} onChange={e => set({ ...p, model: e.target.value })} /></label>
      {p.kind === "llm" && p.provider === "openai_compatible" && <details><summary>{t("settings.extraBody")}</summary>
        <input aria-label="JSON" maxLength={2048} className="ide-input" placeholder="{}" value={p.extra_body} onChange={e => set({ ...p, extra_body: e.target.value })} />
      </details>}
      {invalidJson && <p className="settings-warning">{t("profiles.invalidJson")}</p>}
      <p className="settings-caption">{roles ? t("profiles.shared", { roles }) : t("profiles.applyHint")}</p>
      <footer><button type="button" className="ide-button" onClick={onCancel}>{t("workspace.cancel")}</button>
        <button type="submit" className="ide-button ide-button-primary" disabled={!p.name.trim() || !p.model.trim() || duplicate || needsKey || invalidJson}>
          {t(original ? "profiles.apply" : "profiles.use")}</button></footer>
    </form>
  );
}
