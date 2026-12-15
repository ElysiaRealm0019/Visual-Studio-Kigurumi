import { IconBoltFilled, IconBrain, IconCheck, IconChevronDown, IconCpu } from "@tabler/icons-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Menu, MenuItem } from "../../ui/mui";
import { getBackendSettings } from "../settings/settingsApi";
import type { ChatSelection } from "./agentApi";

const efforts = ["auto", "low", "medium", "high", "overdrive"] as const;
const initial: ChatSelection = { profile_id: "", model: "", effort: "auto" };

function readChoice(key: string): ChatSelection {
  try {
    const raw = JSON.parse(localStorage.getItem(key) ?? "null");
    if (typeof raw?.model === "string" && typeof raw.profile_id === "string" && efforts.includes(raw.effort)) return raw;
  } catch { /* Ignore invalid preferences. */ }
  return initial;
}

export function useChatOptions(projectId: string | null) {
  const key = `vsk.chat.${projectId}`;
  const [current, setCurrent] = useState(() => ({ key, value: readChoice(key) }));
  const saved = key === current.key ? current.value : readChoice(key);
  const { data } = useQuery({ queryKey: ["backend-settings"], queryFn: getBackendSettings, enabled: !!projectId });
  const profiles = data?.library?.profiles.filter(p => p.kind === "llm") ?? [];
  const active = profiles.find(p => p.id === data?.library?.selected.agent);
  const prefix = data?.values.agent_llm_provider === "anthropic" ? "agent_anthropic" : "agent_llm";
  const defaultModel = active?.model ?? data?.values[`${prefix}_model`] ?? "";
  const models = profiles.flatMap(p => [p.model, ...(p.models ?? [])].map(model => ({ profile_id: p.id, name: p.name, model })));
  if (!active) {
    const extra = (data?.values[`${prefix}_models`] ?? "").split("\n").map(m => m.trim()).filter(Boolean);
    models.unshift(...Array.from(new Set([defaultModel, ...extra])).filter(Boolean).map(model => ({ profile_id: "", name: "", model })));
  }
  const selected = models.find(m => m.profile_id === saved.profile_id && m.model === saved.model);
  const selection = !selected && data ? { ...initial, effort: saved.effort } : saved;
  function update(next: ChatSelection) {
    setCurrent({ key, value: next });
    localStorage.setItem(key, JSON.stringify(next));
  }
  return { selection, update, models, defaultModel, name: selected?.name ?? active?.name, ready: Boolean(data) };
}

export function ChatOptions({ chat, disabled }: { chat: ReturnType<typeof useChatOptions>; disabled: boolean }) {
  const { t } = useTranslation();
  const [menu, setMenu] = useState<{ el: HTMLElement; kind: "model" | "effort" } | null>(null);
  const [filter, setFilter] = useState("");
  const { selection, update, models, defaultModel } = chat;
  const name = chat.name || t("profiles.default");
  const model = selection.model || defaultModel || t("settings.model");
  const boosted = selection.effort === "overdrive";
  const [igniting, setIgniting] = useState(false);
  const effortLabel = boosted ? "Overdrive" : t(`chatOptions.${selection.effort}`);
  const pick = (next: ChatSelection) => {
    if (next.effort !== selection.effort) setIgniting(next.effort === "overdrive");
    update(next);
    setMenu(null);
  };
  const right = menu?.kind === "effort";
  return (
    <div className="chat-options" data-boost={boosted} data-ignite={boosted && igniting}
      onAnimationEnd={event => { if (event.animationName === "drive-launch") setIgniting(false); }}>
      <button type="button" disabled={disabled || !chat.ready} aria-haspopup="menu" aria-expanded={menu?.kind === "model"}
        aria-label={`${t("settings.model")} · ${name} · ${model}`} title={`${name} · ${model}`}
        onClick={e => { setFilter(""); setMenu({ el: e.currentTarget, kind: "model" }); }}>
        <IconCpu size={15} /><span>{model}</span><IconChevronDown size={12} />
      </button>
      <button type="button" className="effort-switch" disabled={disabled} aria-haspopup="menu" aria-expanded={right}
        aria-label={`${t("chatOptions.effort")} · ${effortLabel}`} title={t("chatOptions.effort")}
        onClick={e => setMenu({ el: e.currentTarget, kind: "effort" })}>
        {boosted ? <IconBoltFilled className="drive-bolt" size={15} /> : <IconBrain size={15} />}<span>{effortLabel}</span><IconChevronDown size={12} />
      </button>
      <Menu anchorEl={menu?.el ?? null} open={!!menu} onClose={() => setMenu(null)}
        anchorOrigin={{ vertical: "top", horizontal: right ? "right" : "left" }}
        transformOrigin={{ vertical: "bottom", horizontal: right ? "right" : "left" }}
        slotProps={{ paper: { className: "ide-language-menu chat-menu" }, list: { disablePadding: true } }}>
        <div className="chat-menu-heading">{right ? t("chatOptions.effort") :
          <input type="search" className="ide-input" aria-label={t("profiles.search")} value={filter}
            placeholder={t("settings.model")} onChange={event => setFilter(event.target.value)}
            onKeyDown={event => { if (!["Escape", "Tab", "ArrowDown", "ArrowUp"].includes(event.key)) event.stopPropagation(); }} />}</div>
        {right ? efforts.map(effort => (
          <MenuItem key={effort} className={effort === "overdrive" ? "drive-entry" : undefined}
            selected={selection.effort === effort} onClick={() => pick({ ...selection, effort })}>
            {effort === "overdrive" ? <span><IconBoltFilled size={16} />Overdrive</span> : t(`chatOptions.${effort}`)}
            {selection.effort === effort && <IconCheck size={15} />}
          </MenuItem>
        )) : [
          <MenuItem key="default" selected={!selection.model} onClick={() => pick({ ...initial, effort: selection.effort })}>
            <span>{t("chatOptions.follow")}<small>{defaultModel}</small></span>{!selection.model && <IconCheck size={15} />}
          </MenuItem>,
          ...models.filter(item => `${item.name} ${item.model}`.toLowerCase().includes(filter.trim().toLowerCase())).map(item => {
            const checked = selection.profile_id === item.profile_id && selection.model === item.model;
            return <MenuItem key={`${item.profile_id}:${item.model}`} selected={checked}
              onClick={() => pick({ ...selection, model: item.model, profile_id: item.profile_id })}>
              <span>{item.model}<small>{item.name || t("profiles.default")}</small></span>{checked && <IconCheck size={15} />}
            </MenuItem>;
          }),
        ]}
      </Menu>
    </div>
  );
}
