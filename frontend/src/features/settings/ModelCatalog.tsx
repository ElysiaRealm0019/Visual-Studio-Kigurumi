import { IconCheck, IconCpu, IconPlus, IconRefresh, IconSearch, IconStar, IconStarFilled } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { discoverModels, type ModelSource } from "./settingsApi";

type Props = {
  source: ModelSource;
  model: string;
  extra?: string[];
  disabled?: boolean;
  savedKey: boolean;
  onChange: (model: string, extra: string[]) => void;
};

export function ModelCatalog({ source, model, extra, savedKey, onChange, disabled }: Props) {
  const { t } = useTranslation();
  const { provider, base_url, api_key, prefix, profile_id } = source;
  const [open, setOpen] = useState(Boolean(profile_id));
  const [revision, setRevision] = useState(0);
  const [remote, setRemote] = useState<{ id: string; name: string }[]>([]);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const multi = extra !== undefined;
  const enabled = Array.from(new Set([model, ...(extra ?? [])].map(m => m.trim()).filter(Boolean)));
  const validUrl = /^https?:\/\/[^\s/]+/.test(base_url.trim());
  const canLoad = validUrl && !disabled;
  const auto = Boolean(api_key || (api_key === undefined && savedKey));
  const fetchEnabled = canLoad && (revision > 0 || (auto && (open || !!api_key)));

  useEffect(() => {
    setRemote([]);
    setRevision(0);
    setStatus("");
  }, [provider, base_url, prefix, profile_id, api_key]);

  useEffect(() => {
    if (!fetchEnabled) {
      setStatus(previous => previous === "loading" ? "" : previous);
      return;
    }
    const abort = new AbortController();
    const timer = window.setTimeout(async () => {
      setStatus("loading");
      try {
        const models = await discoverModels({ provider, base_url, prefix, profile_id, api_key }, abort.signal);
        if (!abort.signal.aborted) {
          setRemote(models);
          if (api_key) setOpen(true);
          setStatus(models.length ? "loaded" : "empty");
        }
      } catch (error) {
        if (!abort.signal.aborted) {
          const reason = error instanceof Error ? error.message : "";
          setStatus(["auth", "unsupported", "new_key", "invalid_url"].includes(reason) ? reason : "unavailable");
        }
      }
    }, revision ? 0 : 750);
    return () => { abort.abort(); window.clearTimeout(timer); };
  }, [provider, base_url, prefix, profile_id, api_key, fetchEnabled, revision]);

  const names = new Map(remote.map(m => [m.id, m.name]));
  const search = query.trim();
  const ids = Array.from(new Set([...enabled, ...names.keys()])).filter(id =>
    `${id} ${names.get(id) ?? ""}`.toLowerCase().includes(search.toLowerCase()));
  const limit = multi && (enabled.length >= 101 || (!profile_id && enabled.join("\n").length + search.length >= 10000));
  function choose(id: string, primary: boolean) {
    if (primary || !multi || !model.trim()) {
      onChange(id, multi ? enabled.filter(m => m !== id) : []);
    } else {
      const others = enabled.filter(m => m !== model.trim());
      onChange(model.trim(), others.includes(id) ? others.filter(m => m !== id) : [...others, id]);
    }
  }
  const add = () => { if (search && !enabled.includes(search) && !limit) { choose(search, false); setQuery(""); } };
  return (
    <div className="model-catalog">
      <div className="catalog-bar">
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
          <IconCpu size={16} />{t("catalog.title")}<small>{enabled.length}{remote.length ? ` / ${new Set([...enabled, ...names.keys()]).size}` : ""}</small>
        </button>
        <button type="button" disabled={!canLoad || status === "loading"} onClick={() => { setOpen(true); setRevision(n => n + 1); }}>
          <IconRefresh size={15} className={status === "loading" ? "animate-spin" : ""} />{t(remote.length ? "catalog.refresh" : "catalog.fetch")}
        </button>
      </div>
      {!open && status && !["loading", "loaded"].includes(status) && <div className="catalog-note">{t(`catalog.${status}`)}</div>}
      {open && <div className="catalog-body">
        <div className="catalog-search"><IconSearch size={15} />
          <input type="search" maxLength={300} placeholder={t("catalog.search")} aria-label={t("catalog.search")} value={query}
            onChange={event => setQuery(event.target.value)} onKeyDown={event => {
              if (event.key === "Enter" && !event.nativeEvent.isComposing) { event.preventDefault(); if (!disabled) add(); }
            }} />
          <button type="button" className="ide-icon-button" aria-label={t("catalog.add")} title={t("catalog.add")}
            disabled={disabled || !search || enabled.includes(search) || limit} onClick={add}><IconPlus size={16} /></button>
        </div>
        <div className="catalog-list">
          {ids.map(id => {
            const checked = enabled.includes(id);
            const primary = model.trim() === id;
            const Star = primary ? IconStarFilled : IconStar;
            const blocked = !checked && (limit || (multi && !profile_id && enabled.join("\n").length + id.length > 10000));
            return <div className="catalog-row" key={id}>
              <button type="button" role={multi ? "checkbox" : "radio"} aria-checked={checked} disabled={disabled || primary || blocked}
                onClick={() => choose(id, false)}>
                <span className="catalog-tick">{checked && <IconCheck size={13} />}</span>
                <span>{id}{names.has(id) && names.get(id) !== id && <small>{names.get(id)}</small>}</span>
              </button>
              {multi && <button type="button" className="ide-icon-button" title={t("catalog.default")} aria-pressed={primary}
                aria-label={`${t("catalog.default")} ${id}`} disabled={disabled || blocked} onClick={() => choose(id, true)}><Star size={16} /></button>}
            </div>;
          })}
        </div>
        <div className="catalog-note" aria-live="polite">{limit ? t("catalog.limit") : status && status !== "loaded" ? t(`catalog.${status}`) : t(multi ? "catalog.hint" : "catalog.single")}</div>
      </div>}
    </div>
  );
}
