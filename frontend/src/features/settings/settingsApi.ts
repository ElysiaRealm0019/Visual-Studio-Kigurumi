import { z } from "zod";

const profileSchema = z.object({
  id: z.string(), name: z.string(), kind: z.enum(["llm", "image"]),
  provider: z.enum(["openai_compatible", "anthropic", "ark"]),
  base_url: z.string(), model: z.string(), extra_body: z.string(),
  models: z.array(z.string()).optional(),
  key_set: z.boolean(), hint: z.string(),
});
export type Profile = z.infer<typeof profileSchema> & { api_key?: string };
export type ProfileRole = "agent" | "analysis" | "image";
export type Library = { profiles: Profile[]; selected: Partial<Record<ProfileRole, string>> };

export const backendSettingsSchema = z.object({
  writable: z.boolean(),
  values: z.record(z.string(), z.string()),
  // API keys are write-only: only whether they are set, where from, and the last characters.
  secrets: z.record(z.string(), z.object({ set: z.boolean(), source: z.string(), hint: z.string() })),
  overridden: z.array(z.string()),
  options: z.record(z.string(), z.array(z.string())),
  status: z.record(z.string(), z.boolean()),
  library: z.object({ profiles: z.array(profileSchema), selected: z.record(z.string(), z.string()) }).optional(),
});

export type BackendSettings = z.infer<typeof backendSettingsSchema>;

export const probeResultSchema = z.object({
  ok: z.boolean(),
  model: z.string(),
  base_url: z.string(),
  latency_ms: z.number().nullable().default(null),
  checks: z.array(z.object({ id: z.string(), status: z.enum(["ok", "warn", "fail"]), detail: z.string().default("") })),
});

export type ProbeResult = z.infer<typeof probeResultSchema>;
export type ProbeRole = "agent" | "analysis";

export type ModelSource = {
  provider: string; base_url: string; profile_id?: string; prefix?: string; api_key?: string;
};

export async function discoverModels(source: ModelSource, signal: AbortSignal) {
  const response = await send("/models", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(source), signal,
  });
  return z.array(z.object({ id: z.string(), name: z.string() })).parse(response);
}

async function send(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(`/api/settings${path}`, init);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // keep the status text
    }
    throw new Error(detail || `HTTP ${response.status}`);
  }
  return response.json();
}

async function request(init?: RequestInit): Promise<BackendSettings> {
  return backendSettingsSchema.parse(await send("", init));
}

/** Sends one small test request with the saved settings (costs a few tokens). */
export async function probeBackend(role: ProbeRole): Promise<ProbeResult> {
  return probeResultSchema.parse(await send(`/probe/${role}`, { method: "POST" }));
}

export function getBackendSettings() {
  return request();
}

/** A null value drops the saved override, so the .env value applies again. */
export function updateBackendSettings(values: Record<string, string | null>, draft?: Library) {
  const library = draft && {
    selected: draft.selected,
    profiles: draft.profiles.map(({ key_set, hint, ...profile }) => profile),
  };
  return request({ method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ values, library }) });
}

export function resetBackendSettings() {
  return request({ method: "DELETE" });
}
